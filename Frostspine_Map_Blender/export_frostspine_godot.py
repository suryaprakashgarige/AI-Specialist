"""
Export patched Frostspine world (1:1 meter scale, VEX=1.0) into compact runtime assets
for Godot 4.8 (sync_pilot_godot/assets/frostspine/).

Coordinate convention in Godot (+X East, +Y Up, -Z North, +Z South):
    ORIGIN_X = 12800.0 m   (e = 0 km -> x = +12800 m, e = 61.44 km -> x = +74240 m)
    CENTER_Z =     0.0 m   (n = 30.72 km -> z = 0 m, n = 61.44 km -> z = -30720 m)
    VEX      =     1.0     (true flight-sim elevation scale, sea level Y = 0.0 m)

Run:
    blender -b --python-exit-code 1 -P export_frostspine_godot.py
"""
import bpy, bmesh, os, sys, re, base64, json, math, random, tempfile
import numpy as np
from mathutils import Vector, Matrix, noise as mnoise

HTML_PATH = r"C:\Users\Surya\Downloads\Frostspine world, 3D map (2).html"
OUT_DIR = r"c:\AI_Specialist\sync_pilot_godot\assets\frostspine"
os.makedirs(OUT_DIR, exist_ok=True)

S = 61.44          # km
S_M = 61440.0      # m
M = 512
VEX = 1.0          # true 1:1 real-world elevation scale
ORIGIN_X = 12800.0 # attach flush at east edge of intl_hub_v1 Surroundings_Terrain_Skirt
CENTER_Z = 0.0     # n=30.72 km aligns with z=0 m
RES = 1024         # internal build height grid (60 m spacing)
T = 2048           # exported albedo resolution (30 m/px)
TM = 1024          # exported mask/roughness resolution (60 m/px)
H_GRID = 513       # exported collider heightmap resolution (120 m spacing, 1.05 MB)
MESH_RES = 512     # exported terrain GLB cells/side (120 m grid, 4x4 tiles, 524k tris)
TILES = 4

rng = np.random.default_rng(7)
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ------------------------------------------------------------------ source data
src = open(HTML_PATH, encoding="utf-8").read()
H0 = np.frombuffer(base64.b64decode(re.search(r'atob\("([^"]+)"', src).group(1)), "<i2").reshape(M, M).astype(np.float32)
tmp = os.path.join(tempfile.gettempdir(), "frost_godot_src.jpg")
open(tmp, "wb").write(base64.b64decode(re.search(r'data:image/jpeg;base64,([^"]+)"', src).group(1)))
im = bpy.data.images.load(tmp)
tw, th = im.size
buf = np.empty(tw * th * 4, np.float32); im.pixels.foreach_get(buf)
TEX = buf.reshape(th, tw, 4)[..., :3].copy()   # row 0 = south, like H0
bpy.data.images.remove(im)
os.remove(tmp)

# ------------------------------------------------------------------ numpy helpers (matches frostspine_blender.py)
def sample(a, x, y):
    h, w = a.shape[:2]
    x = np.clip(x, 0, w - 1.001).astype(np.float32); y = np.clip(y, 0, h - 1.001).astype(np.float32)
    c, r = x.astype(np.int32), y.astype(np.int32)
    fx, fy = x - c, y - r
    if a.ndim == 3: fx, fy = fx[..., None], fy[..., None]
    return (a[r, c] * (1 - fx) + a[r, c + 1] * fx) * (1 - fy) + (a[r + 1, c] * (1 - fx) + a[r + 1, c + 1] * fx) * fy

def cubic_axis(a, n, axis):
    m = a.shape[axis]
    t = np.clip(np.linspace(0, 1, n) * m - 0.5, 0, m - 1)
    i = np.floor(t).astype(int); f = (t - i).astype(np.float32)
    w = [((-0.5*f + 1.0)*f - 0.5)*f, (1.5*f - 2.5)*f*f + 1.0, ((-1.5*f + 2.0)*f + 0.5)*f, (0.5*f - 0.5)*f*f]
    out = 0
    for k in range(4):
        shape = [1, 1]; shape[axis] = n
        out = out + np.take(a, np.clip(i + k - 1, 0, m - 1), axis=axis) * w[k].reshape(shape)
    return out.astype(np.float32)

def cubic(a, n):
    return cubic_axis(cubic_axis(a, n, 0), n, 1)

def vnoise(n, cells, seed):
    g = np.random.default_rng(seed).random((cells + 2, cells + 2), np.float32)
    t = np.linspace(0, cells, n, dtype=np.float32)
    i = np.minimum(t.astype(int), cells); f = t - i; f = f * f * (3 - 2 * f)
    top = g[i][:, i] * (1 - f) + g[i][:, i + 1] * f
    bot = g[i + 1][:, i] * (1 - f) + g[i + 1][:, i + 1] * f
    return top * (1 - f[:, None]) + bot * f[:, None]

def fbm(n, cells, octs, seed, ridged=False, gain=0.5):
    out = np.zeros((n, n), np.float32); amp = 1.0; tot = 0.0; weight = 1.0
    for o in range(octs):
        v = vnoise(n, cells * 2**o, seed + o)
        if ridged:
            v = (1 - np.abs(v * 2 - 1)) ** 2 * weight
            weight = np.clip(v * 2.0, 0, 1)
        out += v * amp; tot += amp; amp *= gain
    return out / tot

def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

def box_blur(a, passes=2):
    a = a.astype(np.float32)
    for _ in range(passes):
        p = np.pad(a, 1, mode="edge")
        a = (p[:-2, :-2] + p[:-2, 1:-1] + p[:-2, 2:] +
             p[1:-1, :-2] + p[1:-1, 1:-1] + p[1:-1, 2:] +
             p[2:, :-2] + p[2:, 1:-1] + p[2:, 2:]) / 9.0
    return a

def erode(h, drops=50000, batches=6, steps=56):
    n = h.shape[0]; h = h.copy()
    for _ in range(batches):
        x = rng.random(drops, np.float32) * (n - 3) + 1; y = rng.random(drops, np.float32) * (n - 3) + 1
        dx = np.zeros(drops, np.float32); dy = dx.copy(); sed = dx.copy(); vel = dx + 1; water = dx + 1
        delta = np.zeros(n * n, np.float32)
        for _s in range(steps):
            c, r = x.astype(np.int32), y.astype(np.int32); fx, fy = x - c, y - r
            h00, h10, h01, h11 = h[r, c], h[r, c+1], h[r+1, c], h[r+1, c+1]
            gx = (h10 - h00) * (1 - fy) + (h11 - h01) * fy
            gy = (h01 - h00) * (1 - fx) + (h11 - h10) * fx
            old = (h00*(1-fx) + h10*fx)*(1-fy) + (h01*(1-fx) + h11*fx)*fy
            dx = dx * 0.1 - gx * 0.9; dy = dy * 0.1 - gy * 0.9
            L = np.sqrt(dx*dx + dy*dy) + 1e-6; dx /= L; dy /= L
            x = np.clip(x + dx, 1, n - 2.001); y = np.clip(y + dy, 1, n - 2.001)
            diff = sample(h, x, y) - old
            cap = np.maximum(-diff, 0.5) * vel * water * 0.35
            dep = np.where((sed > cap) | (diff > 0),
                           np.where(diff > 0, np.minimum(diff, sed), (sed - cap) * 0.25),
                           -np.minimum((cap - sed) * 0.3, np.maximum(-diff, 0)))
            dep = np.where(old <= 1.0, 0, np.clip(dep, -6, 6))
            sed -= dep
            i = r * n + c
            for off, w in ((0, (1-fx)*(1-fy)), (1, fx*(1-fy)), (n, (1-fx)*fy), (n+1, fx*fy)):
                delta += np.bincount(i + off, dep * w, n * n).astype(np.float32)
            vel = np.sqrt(np.maximum(vel*vel - diff * 0.05, 0.1)); water *= 0.97
        h += np.clip(delta.reshape(n, n), -25, 25)
    return h

# ------------------------------------------------------------------ heights (patched pipeline, VEX=1.0)
print("heights...")
N = RES + 1
tex_small = sample(TEX, *np.meshgrid(np.linspace(0, tw-1, N), np.linspace(0, th-1, N)))
R_, G_, B_ = tex_small[..., 0], tex_small[..., 1], tex_small[..., 2]
h = cubic(H0, N)
wet_tex = (B_ > R_ + 0.06) & (B_ > G_ + 0.02) & (B_ > 0.30) & (h > 3)
wet_soft = np.clip(box_blur(wet_tex.astype(np.float32), passes=10), 0, 1)
gy, gx = np.gradient(h, S / RES * 1000)
sl = np.hypot(gx, gy)
rough = np.clip(smooth(0.08, 0.6, sl) * 0.8 + smooth(1200, 4500, h) * 0.5, 0, 1)
xx, yy = np.meshgrid(np.arange(N, dtype=np.float32), np.arange(N, dtype=np.float32))
ridg = fbm(N, 24, 6, 11, ridged=True)
ridg = sample(ridg, xx + (fbm(N, 16, 4, 40) - 0.5) * 45, yy + (fbm(N, 16, 4, 50) - 0.5) * 45)
h2 = h + (ridg - ridg.mean()) * 650 * rough * (1.0 - wet_soft)
h2 = np.where(h > 3, np.maximum(h2, 3), h)
print("erosion...")
h2 = erode(h2)
H = (h * wet_soft + h2 * (1.0 - wet_soft)).astype(np.float32)

gy, gx = np.gradient(H, S / (N - 1) * 1000); sl = np.hypot(gx, gy)
detail = fbm(N, min(N // 6, 420), 3, 90) - 0.5
H += detail * (4 + 55 * smooth(0.15, 0.9, sl)) * (H > 8)

# raise rocky skerry islet under lighthouse at (17, 12)
axis = np.linspace(0, S, N, dtype=np.float32)
lh_e, lh_n = 17.0, 12.0
dx_lh, dy_lh = axis[None, :] - lh_e, axis[:, None] - lh_n
ang_lh = np.arctan2(dy_lh, dx_lh)
wob_lh = 1.0 + 0.16 * np.sin(ang_lh * 3 + 0.7) + 0.09 * np.sin(ang_lh * 5 - 1.2)
d_lh = np.hypot(dx_lh, dy_lh) / wob_lh
k_lh = 1.0 - smooth(0.08, 0.62, d_lh)
lh_top = 14.0 + 6.0 * (1.0 - smooth(0.0, 0.22, d_lh))
H = np.where(d_lh < 0.70, H * (1.0 - k_lh) + lh_top * k_lh, H)

# flatten airfields
FIELDS = [("Port Aurora", 18.5, 26.0, 3.0), ("Kingsvale", 30.0, 38.5, 1.3), ("Dustfall", 47.0, 24.0, 1.3),
          ("Skyhold", 43.0, 54.0, 1.6), ("Gull Island", 8.0, 28.0, 0.9)]
field_z = {}
for name, e, nn, L in FIELDS:
    z = float(sample(H, np.float32(e / S * (N-1)), np.float32(nn / S * (N-1))))
    z = max(z, 12.0); field_z[name] = z
    qx = np.maximum(np.abs(axis - e) - 0.42, 0); qy = np.maximum(np.abs(axis - nn) - (L/2 + 0.22), 0)
    k = 1 - smooth(0.0, 0.55, np.hypot(qx[None, :], qy[:, None]))
    H = H * (1 - k) + z * k

# flatten sky temple terrace
st_e, st_n = 55.0, 53.0
st_z = float(sample(H, np.float32(st_e / S * (N-1)), np.float32(st_n / S * (N-1))))
qx_st = np.maximum(np.abs(axis - st_e) - 0.38, 0); qy_st = np.maximum(np.abs(axis - st_n) - 0.30, 0)
k_st = 1.0 - smooth(0.0, 0.32, np.hypot(qx_st[None, :], qy_st[:, None]))
H = H * (1.0 - k_st) + st_z * k_st

def alt(e, n):
    return float(sample(H, np.float32(e / S * (N-1)), np.float32(n / S * (N-1))))

def to_godot(e, n, y_m=None):
    if y_m is None:
        y_m = max(alt(e, n), 0.0) * VEX
    return [round(ORIGIN_X + e * 1000.0, 2), round(float(y_m), 2), round(CENTER_Z + (30.72 - n) * 1000.0, 2)]

def pt_m(e, n, lift_m=0.0):
    # Blender local meter space centered at map center (export_yup=True maps Y->-Z, Z->Y)
    return Vector(((e - S/2) * 1000.0, (n - S/2) * 1000.0, max(alt(e, n), 0.0) * VEX + lift_m))

# ------------------------------------------------------------------ export heightmap binary (row 0 = north)
H_exp = sample(H, *np.meshgrid(np.linspace(0, N-1, H_GRID), np.linspace(0, N-1, H_GRID))).astype(np.float32)
H_exp_north = np.flipud(H_exp).astype(np.float32)
H_exp_north.tofile(os.path.join(OUT_DIR, "frostspine_height_513.f32"))
print(f"wrote frostspine_height_513.f32 min={H_exp_north.min():.1f}m max={H_exp_north.max():.1f}m")

# ------------------------------------------------------------------ textures (albedo 2048, masks 1024, row 0 = north)
print("textures...")
u = np.linspace(0, 1, T, dtype=np.float32)
wx = (fbm(T, 48, 4, 200) - 0.5) * 40; wy = (fbm(T, 48, 4, 210) - 0.5) * 40
xs, ys = np.meshgrid(u * (tw-1), u * (th-1))
tex = sample(TEX, xs + wx, ys + wy).astype(np.float32)
del xs, ys, wx, wy
r, g, b = tex[..., 0], tex[..., 1], tex[..., 2]
Z = sample(H, *np.meshgrid(u * (N-1), u * (N-1))).astype(np.float32)
gy, gx = np.gradient(Z, S / (T-1) * 1000)
slope = np.hypot(gx, gy).astype(np.float32); del gx, gy
e_km = u[None, :] * S; n_km = u[:, None] * S

forest = ((g > r * 1.35) & (g < 0.48) & (b < 0.34)).astype(np.float32)
grass = ((g > r * 1.05) & (g >= 0.45) & (g > b * 1.3)).astype(np.float32)
desert = smooth(0.18, 0.30, r - b) * smooth(1.09, 1.18, r / np.maximum(g, 1e-3))
redrock = desert * smooth(0.60, 0.72, 1 - g) * (r > 0.45)
water_in = (smooth(0.01, 0.08, b - r) * smooth(-0.01, 0.04, b - g) * smooth(0.28, 0.36, b) * (Z > 3)).astype(np.float32)

n1 = fbm(T, 90, 4, 300); n2 = fbm(T, 512, 3, 310); n3 = fbm(T, 14, 4, 320)
def lerp(c, col, k):
    k = np.clip(k, 0, 1)[..., None]
    c += (np.array(col, np.float32) - c) * k

col = np.empty((T, T, 3), np.float32); col[:] = (0.30, 0.33, 0.17)
lerp(col, (0.42, 0.40, 0.22), smooth(0.45, 0.65, n3))
lerp(col, (0.22, 0.30, 0.13), grass * smooth(0.35, 0.65, n1))
lerp(col, (0.10, 0.15, 0.08), forest)
lerp(col, (0.33, 0.27, 0.18), smooth(1500, 2800, Z + n1*900) * (1 - desert))
lerp(col, (0.58, 0.48, 0.34), smooth(1.0, 1.10, r / np.maximum(g, 1e-3)) * smooth(0.06, 0.18, r - b) * smooth(36.0, 39.0, e_km) * smooth(30.0, 26.0, n_km))
sand = np.stack([0.72 + 0.08*(n3-0.5), 0.57 + 0.08*(n3-0.5), 0.37 + 0.05*(n3-0.5)], -1).astype(np.float32)
col += (sand - col) * desert[..., None]; del sand
lerp(col, (0.60, 0.31, 0.18), redrock)
beach = smooth(28, 6, Z + (n1-0.5)*18) * (Z > -4)
lerp(col, (0.72, 0.66, 0.50), beach * (1 - smooth(0.25, 0.5, slope)))
rock_base = smooth(0.42, 0.85, slope + (n1-0.5)*0.45 + (n2-0.5)*0.22) * (Z > 4)
rock_des = smooth(0.54, 0.95, slope + (n1-0.5)*0.28 + (n2-0.5)*0.16) * (Z > 4)
rockm = (rock_base * (1.0 - desert) + rock_des * desert) * (1.0 - smooth(0.05, 0.35, water_in))
zw = Z + (n3 - 0.5) * 420.0 + (n1 - 0.5) * 140.0
strata = 0.5 + 0.5 * np.sin(zw / 95.0 + n3 * 7.0) * np.sin(zw / 31.0 + n1 * 4.0)
strata = 0.5 + (strata - 0.5) * (0.35 + 0.65 * n1)
rock = np.stack([0.30 + 0.12*strata, 0.28 + 0.10*strata, 0.265 + 0.08*strata], -1).astype(np.float32)
drock = np.stack([0.50 + 0.22*strata, 0.28 + 0.16*strata, 0.17 + 0.10*strata], -1).astype(np.float32)
rock += (drock - rock) * desert[..., None]
col += (rock - col) * rockm[..., None]; del rock, drock, rock_base, rock_des, zw
lerp(col, (0.42, 0.39, 0.35), smooth(0.3, 0.45, slope) * (1-rockm) * smooth(2000, 3200, Z) * n2)
snowline = 3900 + (n3-0.5)*1500 + (n1-0.5)*600
snow = smooth(snowline - 150, snowline + 350, Z) * (1 - smooth(0.65, 1.15, slope + (n2-0.5)*0.4))
lerp(col, (0.88, 0.90, 0.94), snow)
dv = np.hypot(e_km - 6.0, n_km - 13.0).astype(np.float32)
volc = smooth(5.2, 3.0, dv + (n1-0.5)*2.2) * (Z > 0)
lerp(col, (0.11, 0.095, 0.09), volc)
ang = np.arctan2(n_km - 13.0, e_km - 6.0).astype(np.float32)
streak = smooth(0.93, 1.0, np.sin(ang*7 + n1*11 + dv*1.5)) * smooth(3.2, 0.6, dv) * (n2 > 0.42)
lava = np.clip(np.maximum(streak, smooth(0.48, 0.25, dv)), 0, 1).astype(np.float32) * (Z > 0)
lerp(col, (0.95, 0.26, 0.025), lava)
lerp(col, (0.045, 0.13, 0.17), smooth(0.25, 0.7, water_in))
col *= (0.84 + 0.32 * n2)[..., None]
col = np.clip(col, 0, 1)
rgh = np.full((T, T), 0.93, np.float32)
rgh += (0.62 - rgh) * snow; rgh += (0.12 - rgh) * smooth(0.25, 0.7, water_in)

# Ocean connectivity mask (landlocked Mirror Lake gets 0 surf foam)
Z_c = sample(Z, *np.meshgrid(np.linspace(0, T-1, 512), np.linspace(0, T-1, 512)))
wet_c = Z_c <= 8.0
oc = np.zeros_like(wet_c)
oc[0, :] = wet_c[0, :]; oc[-1, :] = wet_c[-1, :]; oc[:, 0] = wet_c[:, 0]; oc[:, -1] = wet_c[:, -1]
while True:
    nxt = oc.copy()
    nxt[1:, :] |= oc[:-1, :]; nxt[:-1, :] |= oc[1:, :]
    nxt[:, 1:] |= oc[:, :-1]; nxt[:, :-1] |= oc[:, 1:]
    nxt &= wet_c
    if np.array_equal(nxt, oc): break
    oc = nxt
is_ocean = sample(oc.astype(np.float32), *np.meshgrid(u * 511, u * 511)).astype(np.float32)

def save_png(path, arr_rgba_south_up, colorspace="sRGB"):
    # Blender image.pixels is south-up (row 0 = bottom), save_render/save writes standard north-up PNG!
    h_, w_ = arr_rgba_south_up.shape[:2]
    img = bpy.data.images.new("tmp_save", w_, h_, alpha=True)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(arr_rgba_south_up.astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)

alb_rgba = np.ones((T, T, 4), np.float32); alb_rgba[..., :3] = col
save_png(os.path.join(OUT_DIR, "frostspine_albedo.png"), alb_rgba, "sRGB")

um = np.linspace(0, 1, TM, dtype=np.float32)
xs_m, ys_m = np.meshgrid(um * (T - 1), um * (T - 1))
mask_rgba = np.stack([
    sample(lava, xs_m, ys_m),
    sample(np.clip(-Z / 300.0, 0, 1), xs_m, ys_m),
    sample(smooth(-45, 0, Z) * is_ocean, xs_m, ys_m),
    sample(rgh, xs_m, ys_m),
], -1).astype(np.float32)
save_png(os.path.join(OUT_DIR, "frostspine_masks.png"), mask_rgba, "Non-Color")
print("saved albedo + masks PNGs")

# ------------------------------------------------------------------ sample trees for Godot MultiMesh (~12,000 clumps)
cnt = 140000
pu = rng.random(cnt, np.float32); pv = rng.random(cnt, np.float32)
ci_ = (pu * (T - 1)).astype(int); ri_ = (pv * (T - 1)).astype(int)
copse = vnoise(1024, 110, 777)[(pv * 1023).astype(int), (pu * 1023).astype(int)]
grass_d = grass * (1 - desert)
p_tree = np.maximum(forest[ri_, ci_], grass_d[ri_, ci_] * (copse > 0.66) * 0.55)
zz = sample(H, pu * (N - 1), pv * (N - 1))
ok = (rng.random(cnt) < p_tree * 0.55) & (zz > 14) & (zz < 2900) & (slope[ri_, ci_] < 0.7) & (snow[ri_, ci_] < 0.1) & (water_in[ri_, ci_] < 0.05)
pe, pn = pu * S, pv * S
for _name, e, nn, L in FIELDS:
    ok &= ~((np.abs(pe - e - 0.1) < 0.65) & (np.abs(pn - nn) < L/2 + 0.5))
ex, ny, half_span = 13.6, 33.85, 1.85
we, wn = 58.0, 9.0
ok &= ~((np.abs(pe - ex) < half_span + 0.2) & (np.abs(pn - ny) < 0.35))
ok &= ~(np.hypot(pe - lh_e, pn - lh_n) < 0.4)
ok &= ~(np.hypot(pe - st_e, pn - st_n) < 0.7)
ok &= ~((np.abs(pe - 27.0) < 1.2) & (np.abs(pn - 32.85) < 0.4))
ok &= ~(np.hypot(pe - we, pn - wn) < 1.35)
pe_ok, pn_ok, zz_ok = pe[ok], pn[ok], zz[ok]
if len(pe_ok) > 12000:
    sel = rng.choice(len(pe_ok), 12000, replace=False)
    pe_ok, pn_ok, zz_ok = pe_ok[sel], pn_ok[sel], zz_ok[sel]
conif = ((zz_ok + rng.random(len(pe_ok)) * 1200 > 1200) | (pn_ok > 36.72)).astype(int)
trees_out = []
for i in range(len(pe_ok)):
    gp = to_godot(float(pe_ok[i]), float(pn_ok[i]), float(zz_ok[i]) * VEX)
    trees_out.append([round(gp[0], 1), round(gp[1], 1), round(gp[2], 1),
                      round(float(rng.uniform(0.85, 1.55)), 2), round(float(rng.uniform(0.0, 6.283)), 2), int(conif[i])])
with open(os.path.join(OUT_DIR, "frostspine_trees.json"), "w") as f:
    json.dump(trees_out, f, separators=(",", ":"))
print(f"wrote frostspine_trees.json: {len(trees_out)} trees")

# ------------------------------------------------------------------ export tiled terrain GLB (1:1 meters, seamless global normals)
Hm = sample(H, *np.meshgrid(np.linspace(0, N-1, MESH_RES + 1), np.linspace(0, N-1, MESH_RES + 1))).astype(np.float32) * VEX
axis_m = np.linspace(-S_M/2, S_M/2, MESH_RES + 1, dtype=np.float32)
dzy, dzx = np.gradient(Hm, S_M / MESH_RES)
nl = np.sqrt(dzx*dzx + dzy*dzy + 1.0)
N_glob = np.stack([-dzx/nl, -dzy/nl, 1.0/nl], axis=-1).astype(np.float32)

C_terr = bpy.data.collections.new("TerrainExport")
scene.collection.children.link(C_terr)
cells = MESH_RES // TILES
for ty in range(TILES):
    for tx in range(TILES):
        i0, j0 = tx * cells, ty * cells
        ii = np.arange(i0, i0 + cells + 1); jj = np.arange(j0, j0 + cells + 1)
        k = len(ii)
        X, Y = np.meshgrid(axis_m[ii], axis_m[jj])
        V = np.stack([X, Y, Hm[np.ix_(jj, ii)]], -1).reshape(-1, 3)
        VN = N_glob[np.ix_(jj, ii)].reshape(-1, 3)
        idx = np.arange(k * k).reshape(k, k)
        F = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
        me = bpy.data.meshes.new(f"fs_tile_{tx}_{ty}")
        me.vertices.add(len(V)); me.vertices.foreach_set("co", V.ravel())
        me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
        me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, F.size, 4, dtype=np.int32))
        # UV matches north-up PNG (V=0 north, V=1 south) in Blender/glTF (Blender V=1 is top/north -> glTF V=0 is top/north!)
        uv_x = (V[F.ravel(), 0] + S_M/2) / S_M
        uv_y = (V[F.ravel(), 1] + S_M/2) / S_M
        uv = np.stack([uv_x, uv_y], axis=-1).astype(np.float32)
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.ravel())
        me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
        me.update(calc_edges=True)
        me.normals_split_custom_set_from_vertices(VN.tolist())
        ob = bpy.data.objects.new(f"fs_tile_{tx}_{ty}", me)
        C_terr.objects.link(ob)

bpy.ops.export_scene.gltf(
    filepath=os.path.join(OUT_DIR, "frostspine_terrain_lod0.glb"),
    export_format="GLB",
    use_selection=False,
    export_yup=True,
    export_apply=True,
    export_materials="NONE",
    export_normals=True,
    export_texcoords=True,
)
print("exported frostspine_terrain_lod0.glb")

# Clear terrain before exporting landmarks
for ob in list(C_terr.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
bpy.data.collections.remove(C_terr)

# ------------------------------------------------------------------ build landmarks at 1:1 METER scale (VEX=1.0)
def lin(c):
    return tuple((v/12.92 if v <= 0.04045 else ((v+0.055)/1.055)**2.4) for v in c) + (1,)

def pbr(name, rgb, rough=0.8, metal=0.0, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
    if not m.node_tree: m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = lin(rgb)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if emit:
        p.inputs["Emission Color"].default_value = lin(emit)
        p.inputs["Emission Strength"].default_value = strength
    return m

C_land = bpy.data.collections.new("Landmarks")
scene.collection.children.link(C_land)

def obj_from(name, verts, faces, mat=None, smooth_=False):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if smooth_:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if mat: me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); C_land.objects.link(ob)
    return ob

class Builder:
    def __init__(self, scale_m=1000.0):
        self.v, self.f, self.m, self.mats = [], [], [], []
        self.sc = scale_m
    def mid(self, mat):
        if mat not in self.mats: self.mats.append(mat)
        return self.mats.index(mat)
    def add(self, verts, faces, mat):
        b = len(self.v); k = self.mid(mat)
        s = self.sc
        self.v += [(p[0]*s, p[1]*s, p[2]*s) for p in verts]
        self.f += [tuple(b + i for i in f) for f in faces]; self.m += [k] * len(faces)
    def box(self, c, size, mat, rz=0.0):
        cx, cy, cz = c; sx, sy, sz = (s/2 for s in size); ca, sa = math.cos(rz), math.sin(rz)
        vs = [(cx + x*ca - y*sa, cy + x*sa + y*ca, cz + z) for z in (-sz, sz)
              for x, y in ((-sx, -sy), (sx, -sy), (sx, sy), (-sx, sy))]
        self.add(vs, [(0,3,2,1), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)], mat)
    def cyl(self, c, r0, r1, hgt, mat, seg=20):
        cx, cy, cz = c; vs = []
        for rr, z in ((r0, cz), (r1, cz + hgt)):
            vs += [(cx + rr*math.cos(2*math.pi*i/seg), cy + rr*math.sin(2*math.pi*i/seg), z) for i in range(seg)]
        fs = [(i, (i+1) % seg, seg + (i+1) % seg, seg + i) for i in range(seg)]
        fs += [tuple(range(seg-1, -1, -1)), tuple(range(seg, 2*seg))]
        self.add(vs, fs, mat)
    def beam(self, a, b, r, mat, seg=6):
        a, b = Vector(a), Vector(b); d = b - a
        q = d.to_track_quat("Z", "Y")
        vs = [a + q @ Vector((r*math.cos(2*math.pi*i/seg), r*math.sin(2*math.pi*i/seg), z))
              for z in (0, d.length) for i in range(seg)]
        self.add(vs, [(i, (i+1) % seg, seg + (i+1) % seg, seg + i) for i in range(seg)], mat)
    def build(self, name, loc_m=(0, 0, 0), smooth_=False):
        ob = obj_from(name, self.v, self.f, None, smooth_)
        for mt in self.mats: ob.data.materials.append(mt)
        ob.data.polygons.foreach_set("material_index", self.m)
        ob.location = loc_m
        return ob

concrete = pbr("FS_Concrete", (0.62, 0.61, 0.58), 0.85)
wet_conc = pbr("FS_WetConcrete", (0.36, 0.38, 0.40), 0.32)
asphalt = pbr("FS_Asphalt", (0.14, 0.14, 0.15), 0.9)
paint = pbr("FS_RunwayPaint", (0.9, 0.9, 0.86), 0.7)
white = pbr("FS_WhiteWash", (0.9, 0.89, 0.85), 0.7)
red = pbr("FS_BridgeRed", (0.62, 0.20, 0.11), 0.45, 0.4)
steel = pbr("FS_Steel", (0.45, 0.47, 0.50), 0.35, 0.8)
glass = pbr("FS_Glass", (0.10, 0.18, 0.24), 0.08, 0.6)
stone = pbr("FS_TempleStone", (0.83, 0.77, 0.62), 0.75)
gold = pbr("FS_Gold", (0.95, 0.72, 0.30), 0.3, 1.0)
wood = pbr("FS_WreckWood", (0.30, 0.17, 0.11), 0.8)
rust = pbr("FS_Rust", (0.42, 0.24, 0.16), 0.75, 0.3)
rockm_ = pbr("FS_IsleRock", (0.42, 0.37, 0.32), 0.92)
turf = pbr("FS_IsleTurf", (0.24, 0.35, 0.14), 0.95)
fall_m = pbr("FS_Waterfall", (0.88, 0.94, 0.98), 0.25, emit=(0.72, 0.86, 0.96), strength=0.35)
lamp_w = pbr("FS_LampWarm", (1, 0.9, 0.6), 0.4, emit=(1, 0.85, 0.5), strength=8)
lamp_r = pbr("FS_LampRed", (1, 0.2, 0.15), 0.4, emit=(1, 0.15, 0.1), strength=8)

# 5 airfields (elevations in exact meters!)
airfield_meta = []
for name, e, nn, L in FIELDS:
    b = Builder(1000.0); z = field_z[name] + 1.5
    b.box((0, 0, 0), (0.06, L, 0.004), asphalt)
    for side in (-1, 1):
        b.box((side*0.027, 0, 0.0022), (0.0016, L - 0.04, 0.0005), paint)
    y = -L/2 + 0.2
    while y < L/2 - 0.2:
        b.box((0, y, 0.0022), (0.0018, 0.03, 0.0005), paint); y += 0.06
    for end in (-1, 1):
        for i in range(-4, 5):
            if i: b.box((i*0.0058, end*(L/2 - 0.035), 0.0022), (0.0028, 0.04, 0.0005), paint)
        for i in (-1, 1):
            b.box((i*0.012, end*(L/2 - 0.3), 0.0022), (0.008, 0.05, 0.0005), paint)
    b.box((0.13, 0, 0), (0.022, L*0.9, 0.003), asphalt)
    for y in (-L*0.45, 0, L*0.45):
        b.box((0.075, y, 0), (0.09, 0.022, 0.003), asphalt)
    b.box((0.20, 0, 0), (0.12, min(L*0.4, 0.7), 0.003), concrete)
    nh = 5 if L > 2 else 2
    for i in range(nh):
        cy = (i - (nh-1)/2) * 0.085; seg = 12; vs = []
        for x in (0.265, 0.33):
            vs += [(x, cy + 0.032*math.cos(math.pi*k/seg), 0.028*math.sin(math.pi*k/seg)) for k in range(seg+1)]
        b.add(vs, [(k, k+1, seg+2+k, seg+1+k) for k in range(seg)], steel)
        b.add(vs, [tuple(range(seg+1)), tuple(range(2*seg+1, seg, -1))], concrete)
    ty = min(L*0.25, 0.4) + 0.06
    b.cyl((0.22, ty, 0), 0.011, 0.008, 0.07, concrete)
    b.cyl((0.22, ty, 0.07), 0.015, 0.019, 0.014, glass, 8)
    b.cyl((0.22, ty, 0.084), 0.02, 0.012, 0.006, white, 8)
    b.beam((0.22, ty, 0.09), (0.22, ty, 0.115), 0.0008, steel)
    if L > 2:
        b.box((0.30, -0.33, 0.016), (0.07, 0.17, 0.032), white)
        b.box((0.264, -0.33, 0.018), (0.003, 0.16, 0.022), glass)
    y = -L/2
    while y <= L/2 + 1e-4:
        for x in (-0.034, 0.034):
            b.box((x, y, 0.0024), (0.0009, 0.0009, 0.0011), lamp_r if abs(y) > L/2 - 0.03 else lamp_w)
        y += 0.06
    b.build(f"airfield_{name.replace(' ', '_')}", ((e - S/2)*1000.0, (nn - S/2)*1000.0, z))
    gp = to_godot(e, nn, field_z[name] + 3.5)
    airfield_meta.append({
        "name": name, "x": gp[0], "y": gp[1], "z": gp[2],
        "elev_m": round(field_z[name], 1), "len_m": round(L * 1000.0, 0), "width_m": 60.0, "hdg_deg": 0.0,
    })

# Great Bridge (island-to-mainland strait at e=13.6, n=33.85)
b = Builder(1000.0)
g_west = alt(ex - half_span, ny) / 1000.0 * VEX
g_east = alt(ex + half_span, ny) / 1000.0 * VEX
deck = max(g_west, g_east) + 0.04
b.box((0, 0, deck), (half_span * 2, 0.07, 0.022), asphalt)
for side in (-0.04, 0.04):
    b.box((0, side, deck - 0.02), (half_span * 2, 0.008, 0.05), red)
x = -half_span
while x < half_span - 0.01:
    for s_ in (-0.04, 0.04):
        b.beam((x, s_, deck - 0.05), (x + 0.05, s_, deck), 0.003, red)
        b.beam((x + 0.05, s_, deck), (x + 0.1, s_, deck - 0.05), 0.003, red)
    x += 0.1
top = deck + 0.52
for tx_ in (-1.05, 0.95):
    ga = alt(ex + tx_, ny)
    base = (min(ga, 0) / 1000.0 * VEX - 0.12) if ga < 0 else (ga / 1000.0 * VEX - 0.05)
    caisson_z = 0.02 if ga < 0 else (ga / 1000.0 * VEX + 0.01)
    for s_ in (-0.055, 0.055):
        b.box((tx_, s_, (top + base)/2), (0.07, 0.03, top - base), red)
    for zz in (deck - 0.06, deck + 0.16, deck + 0.34, top - 0.02):
        b.box((tx_, 0, zz), (0.05, 0.14, 0.03), red)
    b.box((tx_, 0, (caisson_z + base)/2), (0.2, 0.24, max(caisson_z - base, 0.12)), concrete)
    b.box((tx_, 0, top + 0.02), (0.02, 0.02, 0.02), lamp_r)
def cable_z(x):
    if -1.05 <= x <= 0.95:
        u_ = (x + 0.05) / 1.0
        return deck + 0.03 + (top - deck - 0.03) * (u_ * u_)
    elif x < -1.05:
        return top - (top - deck) * (-1.05 - x) / (half_span - 1.05)
    return top - (top - deck) * (x - 0.95) / (half_span - 0.95)
for s_ in (-0.05, 0.05):
    pts = [(-half_span + i * (2 * half_span / 80), s_, cable_z(-half_span + i * (2 * half_span / 80))) for i in range(81)]
    for p0, p1 in zip(pts, pts[1:]):
        b.beam(p0, p1, 0.007, red)
    for p0 in pts[2:-2]:
        if min(abs(p0[0] + 1.05), abs(p0[0] - 0.95)) > 0.05:
            b.beam(p0, (p0[0], s_, deck), 0.0016, steel, 4)
for side_x in (-half_span, half_span):
    g_ = alt(ex + side_x, ny) / 1000.0 * VEX
    ab_bot = g_ - 0.08; ab_top = deck + 0.012
    b.box((side_x, 0, (ab_top + ab_bot)/2), (0.18, 0.16, ab_top - ab_bot), concrete)
b.build("great_bridge", ((ex - S/2)*1000.0, (ny - S/2)*1000.0, 0.0))

# Lighthouse
b = Builder(1000.0)
b.cyl((0, 0, -0.09), 0.095, 0.052, 0.115, rockm_, 24)
for i in range(6):
    r0 = 0.028 - i*0.0022
    b.cyl((0, 0, 0.022 + i*0.022), r0, r0 - 0.0022, 0.022, red if i % 2 else white, 32)
b.cyl((0, 0, 0.154), 0.024, 0.024, 0.005, steel, 32)
b.cyl((0, 0, 0.159), 0.012, 0.012, 0.02, lamp_w, 20)
b.cyl((0, 0, 0.179), 0.017, 0.002, 0.018, red, 32)
for i in range(16):
    a = 2*math.pi*i/16
    b.beam((0.022*math.cos(a), 0.022*math.sin(a), 0.159), (0.022*math.cos(a), 0.022*math.sin(a), 0.169), 0.0007, steel, 4)
b.box((0.055, 0.018, 0.018), (0.04, 0.03, 0.032), white)
b.cyl((0.055, 0.018, 0.034), 0.028, 0.002, 0.016, red, 4)
b.build("lighthouse", pt_m(lh_e, lh_n, -8.0))

# Sky Temple
b = Builder(1000.0)
b.box((0, 0, -0.04), (0.68, 0.52, 0.08), stone)
for i in range(4):
    b.box((0, 0, 0.012 + i*0.024), (0.62 - i*0.045, 0.46 - i*0.045, 0.024), stone)
fl = 0.096
def column(x, y):
    b.box((x, y, fl + 0.006), (0.032, 0.032, 0.012), stone)
    b.cyl((x, y, fl + 0.012), 0.012, 0.0095, 0.13, white, 20)
    b.box((x, y, fl + 0.148), (0.032, 0.032, 0.012), stone)
for i in range(8):
    for y in (-0.13, 0.13):
        column(-0.20 + i*0.0571, y)
for y in (-0.065, 0, 0.065):
    for x in (-0.20, 0.1997):
        column(x, y)
b.box((0, 0, fl + 0.07), (0.27, 0.15, 0.14), stone)
b.box((0, 0, fl + 0.17), (0.45, 0.31, 0.032), stone)
z0, z1 = fl + 0.186, fl + 0.26
b.add([(-0.23, -0.165, z0), (0.23, -0.165, z0), (0.23, 0.165, z0), (-0.23, 0.165, z0), (-0.23, 0, z1), (0.23, 0, z1)],
      [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4), (0, 3, 2, 1)], rust)
for x in (-0.23, 0.23):
    b.cyl((x, 0, z1 - 0.005), 0.012, 0.001, 0.04, gold, 10)
b.build("sky_temple", pt_m(st_e, st_n, -5.0))

# Airship wreck (slope-aligned, terrain-snapped debris)
b = Builder(1000.0)
def hull(t, a):
    r = 0.23 * max(math.sin(math.pi*(0.04 + 0.92*t)), 0)**0.6
    return (-0.9 + 1.8*t, r*math.cos(a), 0.19 + r*math.sin(a)*0.85)
for i in range(19):
    t = i/18
    for k in range(20):
        a0, a1 = 2*math.pi*k/20, 2*math.pi*(k+1)/20
        if not (6 < i < 11 and k < 8):
            b.beam(hull(t, a0), hull(t, a1), 0.006, rust, 5)
for k in range(0, 20, 2):
    for i in range(18):
        if not (6 <= i < 11 and k < 9):
            b.beam(hull(i/18, 2*math.pi*k/20), hull((i+1)/18, 2*math.pi*k/20), 0.004, rust, 4)
random.seed(3)
for i in range(18):
    for k in range(20):
        if random.random() < 0.45 and not 5 <= i <= 11:
            a0, a1 = 2*math.pi*k/20, 2*math.pi*(k+1)/20
            b.add([hull(i/18, a0), hull((i+1)/18, a0), hull((i+1)/18, a1), hull(i/18, a1)], [(0, 1, 2, 3)], wood)
b.box((0.05, 0, 0.02), (0.4, 0.1, 0.07), wood, 0.12)
for s_ in (-1, 1):
    b.box((0.82, s_*0.17, 0.22), (0.18, 0.2, 0.012), wood, s_*0.3)
b.box((0.82, 0, 0.42), (0.18, 0.012, 0.2), wood)
eps = 0.6
dgx = (alt(we + eps, wn) - alt(we - eps, wn)) / (2 * eps * 1000.0) * VEX
dgy = (alt(we, wn + eps) - alt(we, wn - eps)) / (2 * eps * 1000.0) * VEX
n_w = Vector((-dgx, -dgy, 1.0)).normalized()
fwd_w = Vector((math.cos(0.5), math.sin(0.5), 0.0))
fwd_w = (fwd_w - n_w * fwd_w.dot(n_w)).normalized()
side_w = n_w.cross(fwd_w).normalized()
rot_w = Matrix((fwd_w, side_w, n_w)).transposed()
wreck_loc_m = pt_m(we, wn, -25.0)
random.seed(9)
for i in range(90):
    ox, oy = random.uniform(-1.4, 1.2), random.uniform(-0.7, 0.7)
    ca, sa = math.cos(0.5), math.sin(0.5)
    de, dn = we + ox*ca - oy*sa, wn + ox*sa + oy*ca
    dp_m = Vector(((de - S/2)*1000.0, (dn - S/2)*1000.0, max(alt(de, dn), 0.0)*VEX + 2.0))
    dl = (rot_w.transposed() @ (dp_m - wreck_loc_m)) / 1000.0
    b.box(tuple(dl), (random.uniform(0.015, 0.09), random.uniform(0.006, 0.025), 0.008),
          random.choice([wood, rust]), random.random()*6)
wreck = b.build("airship_wreck", wreck_loc_m)
wreck.rotation_euler = rot_w.to_euler()

# Dam
b = Builder(1000.0)
seg = 28
def arc(i, rr, z):
    a = math.radians(-60 + 120*i/seg)
    return (rr*math.sin(a), -rr*math.cos(a) + 0.9, z)
for i in range(seg):
    vs = [arc(i, 1.06, -0.45), arc(i+1, 1.06, -0.45), arc(i+1, 0.99, -0.45), arc(i, 0.99, -0.45),
          arc(i, 1.025, 0.2), arc(i+1, 1.025, 0.2), arc(i+1, 1.0, 0.2), arc(i, 1.0, 0.2)]
    b.add(vs, [(0,1,5,4), (2,3,7,6), (4,5,6,7), (1,2,6,5), (3,0,4,7)], concrete)
    if i % 3 == 0:
        b.box(arc(i, 1.04, -0.05), (0.025, 0.05, 0.52), concrete, math.radians(-60 + 120*i/seg))
for i in range(12, 15):
    vs = [arc(i, 1.063, -0.42), arc(i+1, 1.063, -0.42), arc(i+1, 1.055, -0.42), arc(i, 1.055, -0.42),
          arc(i, 1.028, 0.175), arc(i+1, 1.028, 0.175), arc(i+1, 1.020, 0.175), arc(i, 1.020, 0.175)]
    b.add(vs, [(0,1,5,4), (2,3,7,6), (4,5,6,7), (1,2,6,5), (3,0,4,7)], wet_conc)
b.build("dam", pt_m(27.0, 32.8, 20.0))

# Floating isles + waterfalls (subdivisions=5 for crisp game LOD)
for k, (e, nn, rad, y) in enumerate([(33.0, 31.0, 1.1, 4.6), (34.8, 32.4, 0.6, 5.4), (31.6, 32.6, 0.45, 4.0)]):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
    off = Vector(((k+1)*13.1, (k+1)*7.7, (k+1)*3.3))
    for v in bm.verts:
        p = v.co.copy()
        n = mnoise.fractal(p*1.7 + off, 1.0, 2.1, 6)
        r_m = rad * 1000.0 * (1 + 0.22*n)
        if p.z >= 0:
            v.co = Vector((p.x*r_m, p.y*r_m, min(p.z*rad*1000.0, rad*1000.0*(0.09 + 0.05*mnoise.noise(p*5 + off)))))
        else:
            spike = 1 + 0.75*max(mnoise.noise(Vector((p.x*4.5, p.y*4.5, 0)) + off), 0)
            taper = 1 - 0.55*(-p.z)**1.5
            v.co = Vector((p.x*r_m*taper, p.y*r_m*taper, -(-p.z)**0.85*rad*1500.0*spike + 40.0*rad*n))
    me = bpy.data.meshes.new(f"floating_isle_{k}"); bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(rockm_); me.materials.append(turf)
    for poly in me.polygons:
        poly.material_index = 1 if (poly.normal.z > 0.6 and poly.center.z > -20.0*rad) else 0
    loc_m = ((e - S/2)*1000.0, (nn - S/2)*1000.0, y*1000.0*VEX)
    ob = bpy.data.objects.new(f"floating_isle_{k}", me); C_land.objects.link(ob); ob.location = loc_m
    b = Builder(1000.0)
    for s_ in range(7):
        x0 = 0.86*rad + random.uniform(-0.01, 0.01); y0 = (s_ - 3)*0.014
        fall_h = min(1.85*rad + s_*0.05, 2.2)
        b.beam((x0, y0, 0.05*rad), (x0 + 0.06 + s_*0.005, y0*2.1, -fall_h), 0.0065, fall_m, 6)
    b.build(f"waterfall_{k}", loc_m, smooth_=True)

bpy.ops.export_scene.gltf(
    filepath=os.path.join(OUT_DIR, "frostspine_landmarks.glb"),
    export_format="GLB",
    use_selection=False,
    export_yup=True,
    export_apply=True,
    export_materials="EXPORT",
    export_normals=True,
)
print("exported frostspine_landmarks.glb")

# ------------------------------------------------------------------ metadata JSON (exact Godot coords)
v_gp = to_godot(6.0, 13.0)
landmarks_meta = [
    {"name": "Volcano", "label": "VOLC", "pos": v_gp, "color": [1.0, 0.42, 0.18]},
    {"name": "Great Bridge", "label": "BRG", "pos": to_godot(ex, ny, deck * 1000.0), "color": [0.95, 0.56, 0.30]},
    {"name": "Lighthouse", "label": "LH", "pos": to_godot(lh_e, lh_n, 20.0), "color": [1.0, 0.85, 0.35]},
    {"name": "Floating Isles", "label": "ISLES", "pos": to_godot(33.0, 31.0, 4600.0 * VEX), "color": [0.46, 0.92, 0.82]},
    {"name": "Mirror Lake Dam", "label": "DAM", "pos": to_godot(27.0, 32.8), "color": [0.58, 0.78, 0.96]},
    {"name": "Frostspine Peaks", "label": "PEAKS", "pos": to_godot(27.0, 47.0), "color": [0.88, 0.94, 1.0]},
    {"name": "Sky Temple", "label": "TMPL", "pos": to_godot(st_e, st_n), "color": [1.0, 0.84, 0.46]},
    {"name": "Airship Wreck", "label": "WRECK", "pos": to_godot(we, wn), "color": [0.82, 0.58, 0.42]},
    {"name": "Serpent Canyon", "label": "CANYN", "pos": to_godot(46.0, 15.0), "color": [0.94, 0.64, 0.42]},
]
meta = {
    "origin_x_m": ORIGIN_X,
    "center_z_m": CENTER_Z,
    "world_size_m": S_M,
    "x_min_m": ORIGIN_X,
    "x_max_m": ORIGIN_X + S_M,
    "z_min_m": CENTER_Z - S_M / 2.0,
    "z_max_m": CENTER_Z + S_M / 2.0,
    "vex": VEX,
    "height_grid_n": H_GRID,
    "height_min_m": round(float(H_exp_north.min()), 2),
    "height_max_m": round(float(H_exp_north.max()), 2),
    "volcano_crater": v_gp,
    "airfields": airfield_meta,
    "landmarks": landmarks_meta,
}
with open(os.path.join(OUT_DIR, "frostspine_meta.json"), "w") as f:
    json.dump(meta, f, indent=2)
print("wrote frostspine_meta.json")
print("EXPORT_DONE")
