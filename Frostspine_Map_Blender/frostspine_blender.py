"""
Frostspine world -> Blender scene generator (Blender 4.2+ / 5.x).

Keep this file next to the original map HTML, then run:
    blender -b -P frostspine_blender.py -- --res 2048
or open it in Blender's Text Editor and press Run Script.

Options (after "--"):
    --html PATH    map file (default: first *.html with 'Frostspine' in its name)
    --res N        LOD0 terrain cells per side: 1024 (60 m), 2048 (30 m), 4096 (15 m)
    --vex F        vertical exaggeration (map default 1.5; use 1.0 for a flight sim)
    --out PATH     .blend to save

Scene units: 1 Blender unit = 1 km. X = east, Y = north, Z = up, origin at map centre.
"""
import bpy, bmesh, sys, os, re, base64, math, glob, random, argparse, tempfile
import numpy as np
from mathutils import Vector, Matrix, noise as mnoise

# ------------------------------------------------------------------ args
ap = argparse.ArgumentParser()
ap.add_argument("--html"); ap.add_argument("--res", type=int, default=2048)
ap.add_argument("--vex", type=float, default=1.5); ap.add_argument("--out")
args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = bpy.path.abspath("//")
if args.html is None:
    hits = glob.glob(os.path.join(HERE, "*rostspine*.html"))
    if not hits:
        raise SystemExit("Put the Frostspine map .html next to this script, or pass --html")
    args.html = hits[0]
OUT = args.out or os.path.join(HERE, f"frostspine_{args.res}.blend")

S, M, VEX = 61.44, 512, args.vex
rng = np.random.default_rng(7)
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ------------------------------------------------------------------ source data
src = open(args.html, encoding="utf-8").read()
H0 = np.frombuffer(base64.b64decode(re.search(r'atob\("([^"]+)"', src).group(1)), "<i2").reshape(M, M).astype(np.float32)
tmp = os.path.join(tempfile.gettempdir(), "frost_src.jpg")
open(tmp, "wb").write(base64.b64decode(re.search(r'data:image/jpeg;base64,([^"]+)"', src).group(1)))
im = bpy.data.images.load(tmp)
tw, th = im.size
buf = np.empty(tw * th * 4, np.float32); im.pixels.foreach_get(buf)
TEX = buf.reshape(th, tw, 4)[..., :3].copy()          # row 0 = south, like H0
bpy.data.images.remove(im)

# ------------------------------------------------------------------ numpy helpers
def sample(a, x, y):
    """bilinear sample at pixel coords"""
    h, w = a.shape[:2]
    x = np.clip(x, 0, w - 1.001).astype(np.float32); y = np.clip(y, 0, h - 1.001).astype(np.float32)
    c, r = x.astype(np.int32), y.astype(np.int32)
    fx, fy = x - c, y - r
    if a.ndim == 3: fx, fy = fx[..., None], fy[..., None]
    return (a[r, c] * (1 - fx) + a[r, c + 1] * fx) * (1 - fy) + (a[r + 1, c] * (1 - fx) + a[r + 1, c + 1] * fx) * fy

def cubic_axis(a, n, axis):
    """Catmull-Rom resize along one axis (cell-centred source, endpoint-inclusive output)"""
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
    out = np.zeros((n, n), np.float32); amp = 1.0; tot = 0.0
    weight = 1.0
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

# ------------------------------------------------------------------ erosion (vectorised droplets)
def erode(h, drops=50000, batches=6, steps=56):
    n = h.shape[0]; h = h.copy()
    for _ in range(batches):
        x = rng.random(drops, np.float32) * (n - 3) + 1; y = rng.random(drops, np.float32) * (n - 3) + 1
        dx = np.zeros(drops, np.float32); dy = dx.copy(); sed = dx.copy(); vel = dx + 1; water = dx + 1
        delta = np.zeros(n * n, np.float32)
        for s in range(steps):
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
            dep = np.where(old <= 1.0, 0, np.clip(dep, -6, 6))     # leave the sea floor alone
            sed -= dep
            i = r * n + c
            for off, w in ((0, (1-fx)*(1-fy)), (1, fx*(1-fy)), (n, (1-fx)*fy), (n+1, fx*fy)):
                delta += np.bincount(i + off, dep * w, n * n).astype(np.float32)
            vel = np.sqrt(np.maximum(vel*vel - diff * 0.05, 0.1)); water *= 0.97
        h += np.clip(delta.reshape(n, n), -25, 25)
    return h

# ------------------------------------------------------------------ terrain heights
print("heights...")
N = args.res + 1
tex_small = sample(TEX, *np.meshgrid(np.linspace(0, tw-1, 1025), np.linspace(0, th-1, 1025)))
R_, G_, B_ = tex_small[..., 0], tex_small[..., 1], tex_small[..., 2]

h = cubic(H0, 1025)
wet_tex = (B_ > R_ + 0.06) & (B_ > G_ + 0.02) & (B_ > 0.30) & (h > 3)   # lakes and rivers above sea level
def box_blur(a, passes=2):
    a = a.astype(np.float32)
    for _ in range(passes):
        p = np.pad(a, 1, mode="edge")
        a = (p[:-2, :-2] + p[:-2, 1:-1] + p[:-2, 2:] +
             p[1:-1, :-2] + p[1:-1, 1:-1] + p[1:-1, 2:] +
             p[2:, :-2] + p[2:, 1:-1] + p[2:, 2:]) / 9.0
    return a
wet_soft = np.clip(box_blur(wet_tex.astype(np.float32), passes=10), 0, 1)
gy, gx = np.gradient(h, S / 1024 * 1000)
sl = np.hypot(gx, gy)
# mountain structure: warped ridged noise, scaled by steepness and altitude
rough = np.clip(smooth(0.08, 0.6, sl) * 0.8 + smooth(1200, 4500, h) * 0.5, 0, 1)
xx, yy = np.meshgrid(np.arange(1025, dtype=np.float32), np.arange(1025, dtype=np.float32))
ridg = fbm(1025, 24, 6, 11, ridged=True)
ridg = sample(ridg, xx + (fbm(1025, 16, 4, 40) - 0.5) * 45, yy + (fbm(1025, 16, 4, 50) - 0.5) * 45)
h2 = h + (ridg - ridg.mean()) * 650 * rough * (1.0 - wet_soft)
h2 = np.where(h > 3, np.maximum(h2, 3), h)
print("erosion...")
h2 = erode(h2)
h2 = h * wet_soft + h2 * (1.0 - wet_soft)

H = cubic(h2, N) if N != 1025 else h2.copy()
H = H.astype(np.float32)
# fine detail only where the grid can carry it
gy, gx = np.gradient(H, S / (N - 1) * 1000); sl = np.hypot(gx, gy)
detail = fbm(N, min(N // 6, 420), 3, 90) - 0.5
H += detail * (4 + 55 * smooth(0.15, 0.9, sl)) * (H > 8)

# raise a rocky skerry islet under the lighthouse at (17, 12)
axis = np.linspace(0, S, N, dtype=np.float32)
lh_e, lh_n = 17.0, 12.0
dx_lh, dy_lh = axis[None, :] - lh_e, axis[:, None] - lh_n
ang_lh = np.arctan2(dy_lh, dx_lh)
wob_lh = 1.0 + 0.16 * np.sin(ang_lh * 3 + 0.7) + 0.09 * np.sin(ang_lh * 5 - 1.2)
d_lh = np.hypot(dx_lh, dy_lh) / wob_lh
k_lh = 1.0 - smooth(0.08, 0.62, d_lh)
lh_top = 14.0 + 6.0 * (1.0 - smooth(0.0, 0.22, d_lh))
H = np.where(d_lh < 0.70, H * (1.0 - k_lh) + lh_top * k_lh, H)

# flatten the airfields and sky temple terrace
FIELDS = [("Port Aurora", 18.5, 26, 3.0), ("Kingsvale", 30, 38.5, 1.3), ("Dustfall", 47, 24, 1.3),
          ("Skyhold", 43, 54, 1.6), ("Gull Island", 8, 28, 0.9)]
field_z = {}
for name, e, nn, L in FIELDS:
    z = float(sample(H, np.float32(e / S * (N-1)), np.float32(nn / S * (N-1))))
    z = max(z, 12.0); field_z[name] = z
    qx = np.maximum(np.abs(axis - e) - 0.42, 0); qy = np.maximum(np.abs(axis - nn) - (L/2 + 0.22), 0)
    d = np.hypot(qx[None, :], qy[:, None])
    k = 1 - smooth(0.0, 0.55, d)
    H = H * (1 - k) + z * k

# flatten a compact terrace pad for the sky temple at (55, 53)
st_e, st_n = 55.0, 53.0
st_z = float(sample(H, np.float32(st_e / S * (N-1)), np.float32(st_n / S * (N-1))))
qx_st = np.maximum(np.abs(axis - st_e) - 0.38, 0); qy_st = np.maximum(np.abs(axis - st_n) - 0.30, 0)
k_st = 1.0 - smooth(0.0, 0.32, np.hypot(qx_st[None, :], qy_st[:, None]))
H = H * (1.0 - k_st) + st_z * k_st

def alt(e, n):
    return float(sample(H, np.float32(e / S * (N-1)), np.float32(n / S * (N-1))))

def pt(e, n, lift=0.0):
    return Vector((e - S/2, n - S/2, max(alt(e, n), 0) / 1000 * VEX + lift))

# ------------------------------------------------------------------ surface maps
print("textures...")
T = min(4096, max(2048, args.res * 2))
u = np.linspace(0, 1, T, dtype=np.float32)
def up(a):
    xs, ys = np.meshgrid(u * (a.shape[1]-1), u * (a.shape[0]-1))
    return sample(a, xs, ys).astype(np.float32)

# warp the flat painted map so biome borders break up naturally
wx = (fbm(T, 48, 4, 200) - 0.5) * 40; wy = (fbm(T, 48, 4, 210) - 0.5) * 40
xs, ys = np.meshgrid(u * (tw-1), u * (th-1))
tex = sample(TEX, xs + wx, ys + wy).astype(np.float32)
del xs, ys, wx, wy
r, g, b = tex[..., 0], tex[..., 1], tex[..., 2]

Z = up(H)
gy, gx = np.gradient(Z, S / (T-1) * 1000)
slope = np.hypot(gx, gy).astype(np.float32); del gx, gy
e_km = u[None, :] * S; n_km = u[:, None] * S

forest = ((g > r * 1.35) & (g < 0.48) & (b < 0.34)).astype(np.float32)
grass = ((g > r * 1.05) & (g >= 0.45) & (g > b * 1.3)).astype(np.float32)
desert = smooth(0.18, 0.30, r - b) * smooth(1.09, 1.18, r / np.maximum(g, 1e-3))
redrock = desert * smooth(0.60, 0.72, 1 - g) * (r > 0.45)
water_in = (smooth(0.01, 0.08, b - r) * smooth(-0.01, 0.04, b - g) *
            smooth(0.28, 0.36, b) * (Z > 3)).astype(np.float32)

n1 = fbm(T, 90, 4, 300); n2 = fbm(T, 700, 3, 310); n3 = fbm(T, 14, 4, 320)

def lerp(c, col, k):
    k = np.clip(k, 0, 1)[..., None]
    c += (np.array(col, np.float32) - c) * k

col = np.empty((T, T, 3), np.float32); col[:] = (0.30, 0.33, 0.17)   # temperate meadow
lerp(col, (0.42, 0.40, 0.22), smooth(0.45, 0.65, n3))                # dry patches
lerp(col, (0.22, 0.30, 0.13), grass * smooth(0.35, 0.65, n1))
lerp(col, (0.10, 0.15, 0.08), forest)                                # forest floor
lerp(col, (0.33, 0.27, 0.18), smooth(1500, 2800, Z + n1*900) * (1 - desert))   # alpine tundra
# canyon floor transition fill so anti-aliased sand/river edges never show meadow green
lerp(col, (0.58, 0.48, 0.34), smooth(1.0, 1.10, r / np.maximum(g, 1e-3)) * smooth(0.06, 0.18, r - b) * smooth(36.0, 39.0, e_km) * smooth(30.0, 26.0, n_km))
sand = np.stack([0.72 + 0.08*(n3-0.5), 0.57 + 0.08*(n3-0.5), 0.37 + 0.05*(n3-0.5)], -1).astype(np.float32)
col += (sand - col) * desert[..., None]; del sand
lerp(col, (0.60, 0.31, 0.18), redrock)
# beaches
beach = smooth(28, 6, Z + (n1-0.5)*18) * (Z > -4)
lerp(col, (0.72, 0.66, 0.50), beach * (1 - smooth(0.25, 0.5, slope)))
# rock with warped layered strata (avoid zebra bands and false desert ripples)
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
# scree
lerp(col, (0.42, 0.39, 0.35), smooth(0.3, 0.45, slope) * (1-rockm) * smooth(2000, 3200, Z) * n2)
# snow: altitude line, sheds off cliffs
snowline = 3900 + (n3-0.5)*1500 + (n1-0.5)*600
snow = smooth(snowline - 150, snowline + 350, Z) * (1 - smooth(0.65, 1.15, slope + (n2-0.5)*0.4))
lerp(col, (0.88, 0.90, 0.94), snow)
# volcano: basalt with glowing crater and lava streaks
dv = np.hypot(e_km - 6.0, n_km - 13.0).astype(np.float32)
volc = smooth(5.2, 3.0, dv + (n1-0.5)*2.2) * (Z > 0)
lerp(col, (0.11, 0.095, 0.09), volc)
ang = np.arctan2(n_km - 13.0, e_km - 6.0).astype(np.float32)
streak = smooth(0.93, 1.0, np.sin(ang*7 + n1*11 + dv*1.5)) * smooth(3.2, 0.6, dv) * (n2 > 0.42)
lava = np.clip(np.maximum(streak, smooth(0.48, 0.25, dv)), 0, 1).astype(np.float32) * (Z > 0)
lerp(col, (0.95, 0.26, 0.025), lava)
# lakes and rivers
lerp(col, (0.045, 0.13, 0.17), smooth(0.25, 0.7, water_in))
col *= (0.84 + 0.32 * n2)[..., None]
col = np.clip(col, 0, 1)
rgh = np.full((T, T), 0.93, np.float32)
rgh += (0.62 - rgh) * snow; rgh += (0.12 - rgh) * smooth(0.25, 0.7, water_in)

def make_image(name, rgb, noncolor=False):
    img = bpy.data.images.new(name, T, T, alpha=True)
    if noncolor: img.colorspace_settings.name = "Non-Color"
    px = np.ones((T, T, 4), np.float32)
    px[..., :3] = rgb if rgb.ndim == 3 else rgb[..., None]
    img.pixels.foreach_set(px.ravel()); img.pack()
    return img

# ocean connectivity mask on 512x512 grid so landlocked Mirror Lake gets no ocean surf foam
Z_c = sample(Z, *np.meshgrid(np.linspace(0, T-1, 512), np.linspace(0, T-1, 512)))
wet_c = Z_c <= 8.0
oc = np.zeros_like(wet_c)
oc[0, :] = wet_c[0, :]; oc[-1, :] = wet_c[-1, :]
oc[:, 0] = wet_c[:, 0]; oc[:, -1] = wet_c[:, -1]
while True:
    nxt = oc.copy()
    nxt[1:, :] |= oc[:-1, :]; nxt[:-1, :] |= oc[1:, :]
    nxt[:, 1:] |= oc[:, :-1]; nxt[:, :-1] |= oc[:, 1:]
    nxt &= wet_c
    if np.array_equal(nxt, oc): break
    oc = nxt
is_ocean = sample(oc.astype(np.float32), *np.meshgrid(u * 511, u * 511)).astype(np.float32)

albedo = make_image("frost_albedo", col)
rough_img = make_image("frost_roughness", rgh, True)
# mask map: R = lava, G = sea depth (0..300 m), B = ocean shore proximity (0 in inland lakes)
mask = np.stack([lava, np.clip(-Z/300, 0, 1), smooth(-45, 0, Z) * is_ocean], -1).astype(np.float32)
mask_img = make_image("frost_masks", mask, True)
del Z_c, wet_c, oc, is_ocean

# tree placement data is taken before the big arrays are freed
forest_d, snow_d, slope_d, Z_d = forest.copy(), snow, slope, Z
grass_d = grass * (1 - desert)
del col, mask, tex, n2

# ------------------------------------------------------------------ materials
def nodes_of(name):
    m = bpy.data.materials.new(name)
    if not m.node_tree: m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    return m, nt

def N_(nt, kind, **kw):
    nd = nt.nodes.new(kind)
    for k, v in kw.items():
        setattr(nd, k, v)
    return nd

def math_(nt, op, a, b=None, clamp=False):
    nd = N_(nt, "ShaderNodeMath", operation=op, use_clamp=clamp)
    for i, v in enumerate((a, b)):
        if v is None: continue
        if isinstance(v, (int, float)): nd.inputs[i].default_value = v
        else: nt.links.new(v, nd.inputs[i])
    return nd.outputs[0]

def lin(c):
    return tuple((v/12.92 if v <= 0.04045 else ((v+0.055)/1.055)**2.4) for v in c) + (1,)

HAZE_COL = lin((0.48, 0.62, 0.80))
def finish(nt, shader):
    """aerial perspective: fade to sky colour with camera distance, thinner with altitude"""
    cam = N_(nt, "ShaderNodeCameraData"); geo = N_(nt, "ShaderNodeNewGeometry")
    sep = N_(nt, "ShaderNodeSeparateXYZ"); nt.links.new(geo.outputs["Position"], sep.inputs[0])
    low = math_(nt, "SUBTRACT", 1.0, math_(nt, "DIVIDE", sep.outputs["Z"], 12.0, True))
    dens = math_(nt, "MULTIPLY", math_(nt, "ADD", low, 0.25), 0.0028)
    od = math_(nt, "MULTIPLY", cam.outputs["View Distance"], dens)
    fog = math_(nt, "SUBTRACT", 1.0, math_(nt, "POWER", 2.718, math_(nt, "MULTIPLY", od, -1.0)))
    lp = N_(nt, "ShaderNodeLightPath")
    fog = math_(nt, "MULTIPLY", fog, lp.outputs["Is Camera Ray"])
    em = N_(nt, "ShaderNodeEmission"); em.inputs["Color"].default_value = HAZE_COL
    mix = N_(nt, "ShaderNodeMixShader")
    nt.links.new(fog, mix.inputs[0]); nt.links.new(shader, mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
    out = N_(nt, "ShaderNodeOutputMaterial"); nt.links.new(mix.outputs[0], out.inputs["Surface"])

def simple(name, rgb, rough=0.8, metal=0.0, emit=None, strength=0.0):
    m, nt = nodes_of(name)
    p = N_(nt, "ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = lin(rgb)
    p.inputs["Roughness"].default_value = rough; p.inputs["Metallic"].default_value = metal
    if emit:
        p.inputs["Emission Color"].default_value = lin(emit); p.inputs["Emission Strength"].default_value = strength
    finish(nt, p.outputs[0]); m.diffuse_color = lin(rgb)
    return m

def terrain_material():
    m, nt = nodes_of("Terrain")
    p = N_(nt, "ShaderNodeBsdfPrincipled")
    p.inputs["Specular IOR Level"].default_value = 0.25
    ta = N_(nt, "ShaderNodeTexImage", image=albedo, extension="EXTEND")
    tr = N_(nt, "ShaderNodeTexImage", image=rough_img, extension="EXTEND")
    tm = N_(nt, "ShaderNodeTexImage", image=mask_img, extension="EXTEND")
    geo = N_(nt, "ShaderNodeNewGeometry")
    detail = N_(nt, "ShaderNodeTexNoise"); detail.inputs["Scale"].default_value = 9.0
    detail.inputs["Detail"].default_value = 8.0; detail.inputs["Roughness"].default_value = 0.65
    nt.links.new(geo.outputs["Position"], detail.inputs["Vector"])
    mr = N_(nt, "ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.3; mr.inputs["From Max"].default_value = 0.7
    mr.inputs["To Min"].default_value = 0.78; mr.inputs["To Max"].default_value = 1.2
    nt.links.new(detail.outputs["Fac"], mr.inputs["Value"])
    mul = N_(nt, "ShaderNodeVectorMath", operation="SCALE")
    nt.links.new(ta.outputs["Color"], mul.inputs[0]); nt.links.new(mr.outputs[0], mul.inputs["Scale"])
    nt.links.new(mul.outputs[0], p.inputs["Base Color"])
    nt.links.new(tr.outputs["Color"], p.inputs["Roughness"])
    bump = N_(nt, "ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.035; bump.inputs["Strength"].default_value = 0.6
    nt.links.new(detail.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], p.inputs["Normal"])
    sep = N_(nt, "ShaderNodeSeparateColor"); nt.links.new(tm.outputs["Color"], sep.inputs[0])
    nt.links.new(ta.outputs["Color"], p.inputs["Emission Color"])
    nt.links.new(math_(nt, "MULTIPLY", sep.outputs["Red"], 3.5), p.inputs["Emission Strength"])
    finish(nt, p.outputs[0])
    return m

def water_material(outer=False):
    m, nt = nodes_of("OuterSea" if outer else "Sea")
    p = N_(nt, "ShaderNodeBsdfPrincipled")
    p.inputs["Roughness"].default_value = 0.13; p.inputs["IOR"].default_value = 1.33
    geo = N_(nt, "ShaderNodeNewGeometry")
    if outer:
        p.inputs["Base Color"].default_value = lin((0.02, 0.10, 0.19))
    else:
        tm = N_(nt, "ShaderNodeTexImage", image=mask_img, extension="EXTEND")
        sep = N_(nt, "ShaderNodeSeparateColor"); nt.links.new(tm.outputs["Color"], sep.inputs[0])
        ramp = N_(nt, "ShaderNodeValToRGB"); cr = ramp.color_ramp
        cr.elements[0].position = 0.0; cr.elements[0].color = lin((0.16, 0.50, 0.50))
        cr.elements[1].position = 0.12; cr.elements[1].color = lin((0.05, 0.27, 0.36))
        cr.elements.new(0.6).color = lin((0.02, 0.10, 0.19))
        nt.links.new(sep.outputs["Green"], ramp.inputs[0])
        foam_n = N_(nt, "ShaderNodeTexNoise"); foam_n.inputs["Scale"].default_value = 14.0
        nt.links.new(geo.outputs["Position"], foam_n.inputs["Vector"])
        foam = math_(nt, "MULTIPLY", math_(nt, "POWER", sep.outputs["Blue"], 6.0),
                     math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", foam_n.outputs["Fac"], 0.42), 6.0, True), True)
        mix = N_(nt, "ShaderNodeMix", data_type="RGBA")
        nt.links.new(foam, mix.inputs[0]); nt.links.new(ramp.outputs[0], mix.inputs[6])
        mix.inputs[7].default_value = lin((0.85, 0.88, 0.9))
        nt.links.new(mix.outputs[2], p.inputs["Base Color"])
    waves = N_(nt, "ShaderNodeTexNoise"); waves.inputs["Scale"].default_value = 6.0
    waves.inputs["Detail"].default_value = 5.0
    nt.links.new(geo.outputs["Position"], waves.inputs["Vector"])
    bump = N_(nt, "ShaderNodeBump"); bump.inputs["Distance"].default_value = 0.05
    bump.inputs["Strength"].default_value = 0.35
    nt.links.new(waves.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs[0], p.inputs["Normal"])
    finish(nt, p.outputs[0])
    return m

def waterfall_material():
    m, nt = nodes_of("Waterfall")
    p = N_(nt, "ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = lin((0.88, 0.94, 0.98))
    p.inputs["Roughness"].default_value = 0.25
    p.inputs["Emission Color"].default_value = lin((0.72, 0.86, 0.96))
    p.inputs["Emission Strength"].default_value = 0.15
    tc = N_(nt, "ShaderNodeTexCoord"); sep = N_(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    no = N_(nt, "ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 18.0
    no.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Generated"], no.inputs[0])
    fade_bot = N_(nt, "ShaderNodeMapRange")
    fade_bot.inputs["From Min"].default_value = 0.0; fade_bot.inputs["From Max"].default_value = 0.55
    nt.links.new(sep.outputs["Z"], fade_bot.inputs["Value"])
    alpha = math_(nt, "MULTIPLY", fade_bot.outputs[0],
                  math_(nt, "ADD", 0.35, math_(nt, "MULTIPLY", no.outputs["Fac"], 0.65)), True)
    transp = N_(nt, "ShaderNodeBsdfTransparent")
    mix = N_(nt, "ShaderNodeMixShader")
    nt.links.new(alpha, mix.inputs[0]); nt.links.new(transp.outputs[0], mix.inputs[1]); nt.links.new(p.outputs[0], mix.inputs[2])
    finish(nt, mix.outputs[0]); m.diffuse_color = lin((0.85, 0.93, 0.97))
    return m

MAT_T = terrain_material()
MAT_SEA = water_material(outer=False)
MAT_OUTER_SEA = water_material(outer=True)

# ------------------------------------------------------------------ collections
def coll(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or scene.collection).children.link(c)
    return c

C_terr = coll("Terrain"); C_lod = [coll(f"Terrain_LOD{i}", C_terr) for i in range(3)]
C_land = coll("Landmarks"); C_air = coll("Airfields"); C_veg = coll("Vegetation"); C_env = coll("Environment")

def obj_from(name, verts, faces, mat=None, c=None, smooth_=False, uvs=None):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if smooth_:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if mat: me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); (c or C_land).objects.link(ob)
    return ob

# ------------------------------------------------------------------ tiled LOD terrain (8 x 8 tiles, 3 levels)
print("terrain mesh...")
TILES = 8
Zk = (H / 1000.0 * VEX).astype(np.float32)
# global terrain vertex normals so adjacent tiles share identical normals across seams
_dzy, _dzx = np.gradient(Zk, S / (N - 1))
_nl = np.sqrt(_dzx * _dzx + _dzy * _dzy + 1.0)
N_global = np.stack([-_dzx / _nl, -_dzy / _nl, 1.0 / _nl], axis=-1).astype(np.float32)
del _dzy, _dzx, _nl

def grid_mesh(name, i0, j0, cells, step, skirt):
    ii = np.arange(i0, i0 + cells + 1, step); jj = np.arange(j0, j0 + cells + 1, step)
    k = len(ii)
    X, Y = np.meshgrid(axis[ii] - S/2, axis[jj] - S/2)
    V = np.stack([X, Y, Zk[np.ix_(jj, ii)]], -1).reshape(-1, 3)
    VN = N_global[np.ix_(jj, ii)].reshape(-1, 3)
    idx = np.arange(k*k).reshape(k, k)
    F = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    if skirt:                                   # unshared skirt vertices avoid creasing top tile normals
        ring = np.concatenate([idx[0, :-1], idx[:-1, -1], idx[-1, :0:-1], idx[:0:-1, 0]])
        side_n = np.concatenate([
            np.tile([0.0, -1.0, 0.0], (k - 1, 1)),
            np.tile([1.0, 0.0, 0.0], (k - 1, 1)),
            np.tile([0.0, 1.0, 0.0], (k - 1, 1)),
            np.tile([-1.0, 0.0, 0.0], (k - 1, 1)),
        ]).astype(np.float32)
        top_s = V[ring].copy(); low_s = top_s.copy(); low_s[:, 2] -= skirt
        bt = len(V); bl = bt + len(ring)
        V = np.concatenate([V, top_s, low_s])
        VN = np.concatenate([VN, side_n, side_n])
        a = bt + np.arange(len(ring)); b2 = bt + (np.arange(len(ring)) + 1) % len(ring)
        la = bl + np.arange(len(ring)); lb = bl + (np.arange(len(ring)) + 1) % len(ring)
        F = np.concatenate([F, np.stack([b2, a, la, lb], -1)])
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V)); me.vertices.foreach_set("co", V.astype(np.float32).ravel())
    me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", np.arange(0, F.size, 4, dtype=np.int32))
    uv = ((V[F.ravel(), :2] + S/2) / S).astype(np.float32)
    uv = uv * (T - 1) / T + 0.5 / T
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
    me.materials.append(MAT_T); me.update(calc_edges=True)
    me.normals_split_custom_set_from_vertices(VN.tolist())
    return me

cells = args.res // TILES
for lod, step in enumerate((1, 2, 4)):
    for ty in range(TILES):
        for tx in range(TILES):
            name = f"terrain_x{tx}_y{ty}_LOD{lod}"
            ob = bpy.data.objects.new(name, grid_mesh(name, tx*cells, ty*cells, cells, step, 0.06 * step))
            C_lod[lod].objects.link(ob)
for i in (1, 2):
    C_lod[i].hide_render = True
    bpy.context.view_layer.layer_collection.children["Terrain"].children[f"Terrain_LOD{i}"].hide_viewport = True

# sea and base block
h_ = S / 2
sea = obj_from("sea", [(-h_, -h_, 0.004), (h_, -h_, 0.004), (h_, h_, 0.004), (-h_, h_, 0.004)], [(0, 1, 2, 3)], MAT_SEA, C_env)
uvl = sea.data.uv_layers.new(name="UVMap")
for li, uvc in zip(range(4), [(0, 0), (1, 0), (1, 1), (0, 1)]):
    uvl.data[li].uv = uvc
# outer ocean frame flush with inner sea plane (no border seam or z-fighting)
o = 500
ov = [(-o, -o, 0.004), (o, -o, 0.004), (o, o, 0.004), (-o, o, 0.004),
      (-h_, -h_, 0.004), (h_, -h_, 0.004), (h_, h_, 0.004), (-h_, h_, 0.004)]
of = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
obj_from("ocean_outer", ov, of, MAT_OUTER_SEA, C_env)

# map edge walls, so the land never floats above the outer ocean
ring_i = np.concatenate([np.arange(N-1), np.full(N-1, N-1), np.arange(N-1, 0, -1), np.zeros(N-1, int)])
ring_j = np.concatenate([np.zeros(N-1, int), np.arange(N-1), np.full(N-1, N-1), np.arange(N-1, 0, -1)])
top_v = [(float(axis[i] - h_), float(axis[j] - h_), float(Zk[j, i])) for i, j in zip(ring_i, ring_j)]
L_ = len(top_v)
obj_from("edge_walls", top_v + [(x, y, -0.4) for x, y, _ in top_v],
         [(k, L_ + k, L_ + (k+1) % L_, (k+1) % L_) for k in range(L_)],
         simple("Bedrock", (0.23, 0.19, 0.16), 0.95), C_env)

# ------------------------------------------------------------------ mesh building blocks
class Builder:
    def __init__(self): self.v, self.f, self.m, self.mats = [], [], [], []
    def mid(self, mat):
        if mat not in self.mats: self.mats.append(mat)
        return self.mats.index(mat)
    def add(self, verts, faces, mat):
        b = len(self.v); k = self.mid(mat)
        self.v += [tuple(p) for p in verts]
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
    def build(self, name, c, loc=(0, 0, 0), smooth_=False):
        ob = obj_from(name, self.v, self.f, None, c, smooth_)
        for mt in self.mats: ob.data.materials.append(mt)
        ob.data.polygons.foreach_set("material_index", self.m)
        ob.location = loc
        return ob

concrete = simple("Concrete", (0.62, 0.61, 0.58), 0.85)
wet_concrete = simple("WetConcrete", (0.36, 0.38, 0.40), 0.32)
asphalt = simple("Asphalt", (0.14, 0.14, 0.15), 0.9)
paint = simple("RunwayPaint", (0.9, 0.9, 0.86), 0.7)
white = simple("WhiteWash", (0.9, 0.89, 0.85), 0.7)
red = simple("BridgeRed", (0.62, 0.20, 0.11), 0.45, 0.4)
steel = simple("Steel", (0.45, 0.47, 0.50), 0.35, 0.8)
glass = simple("Glass", (0.10, 0.18, 0.24), 0.05, 0.6)
stone = simple("TempleStone", (0.83, 0.77, 0.62), 0.75)
gold = simple("Gold", (0.95, 0.72, 0.30), 0.3, 1.0)
wood = simple("WreckWood", (0.30, 0.17, 0.11), 0.8)
rust = simple("Rust", (0.42, 0.24, 0.16), 0.75, 0.3)
rockm_ = simple("IsleRock", (0.42, 0.37, 0.32), 0.92)
turf = simple("IsleTurf", (0.24, 0.35, 0.14), 0.95)
fall = waterfall_material()
lamp_w = simple("LampWarm", (1, 0.9, 0.6), 0.4, emit=(1, 0.85, 0.5), strength=14)
lamp_r = simple("LampRed", (1, 0.2, 0.15), 0.4, emit=(1, 0.15, 0.1), strength=14)

# ------------------------------------------------------------------ airfields
for name, e, nn, L in FIELDS:
    b = Builder(); z = field_z[name] / 1000 * VEX + 0.006
    b.box((0, 0, 0), (0.06, L, 0.004), asphalt)                       # 60 m runway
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
    b.box((0.13, 0, 0), (0.022, L*0.9, 0.003), asphalt)               # taxiway
    for y in (-L*0.45, 0, L*0.45):
        b.box((0.075, y, 0), (0.09, 0.022, 0.003), asphalt)
    b.box((0.20, 0, 0), (0.12, min(L*0.4, 0.7), 0.003), concrete)     # apron
    nh = 5 if L > 2 else 2
    for i in range(nh):                                               # arched hangars
        cy = (i - (nh-1)/2) * 0.085
        seg = 12; vs = []
        for x in (0.265, 0.33):
            vs += [(x, cy + 0.032*math.cos(math.pi*k/seg), 0.028*math.sin(math.pi*k/seg)) for k in range(seg+1)]
        b.add(vs, [(k, k+1, seg+2+k, seg+1+k) for k in range(seg)], steel)
        b.add(vs, [tuple(range(seg+1)), tuple(range(2*seg+1, seg, -1))], concrete)
    ty = min(L*0.25, 0.4) + 0.06                                      # control tower
    b.cyl((0.22, ty, 0), 0.011, 0.008, 0.07, concrete)
    b.cyl((0.22, ty, 0.07), 0.015, 0.019, 0.014, glass, 8)
    b.cyl((0.22, ty, 0.084), 0.02, 0.012, 0.006, white, 8)
    b.beam((0.22, ty, 0.09), (0.22, ty, 0.115), 0.0008, steel)
    if L > 2:                                                         # terminal
        b.box((0.30, -0.33, 0.016), (0.07, 0.17, 0.032), white)
        b.box((0.264, -0.33, 0.018), (0.003, 0.16, 0.022), glass)
    y = -L/2
    while y <= L/2 + 1e-4:                                            # low-profile edge lights
        for x in (-0.034, 0.034):
            b.box((x, y, 0.0024), (0.0009, 0.0009, 0.0011), lamp_r if abs(y) > L/2 - 0.03 else lamp_w)
        y += 0.06
    b.build(f"airfield_{name.replace(' ', '_')}", C_air, (e - S/2, nn - S/2, z))

# ------------------------------------------------------------------ great bridge (island-to-mainland strait crossing)
b = Builder()
ex, ny = 13.6, 33.85
half_span = 1.85                                   # spans e=11.75 (island) to e=15.45 (mainland)
g_west = alt(ex - half_span, ny) / 1000 * VEX
g_east = alt(ex + half_span, ny) / 1000 * VEX
deck = max(g_west, g_east) + 0.04
b.box((0, 0, deck), (half_span * 2, 0.07, 0.022), asphalt)
for side in (-0.04, 0.04):
    b.box((0, side, deck - 0.02), (half_span * 2, 0.008, 0.05), red)
x = -half_span
while x < half_span - 0.01:                        # warren truss under the deck
    for s_ in (-0.04, 0.04):
        b.beam((x, s_, deck - 0.05), (x + 0.05, s_, deck), 0.003, red)
        b.beam((x + 0.05, s_, deck), (x + 0.1, s_, deck - 0.05), 0.003, red)
    x += 0.1
top = deck + 0.52
for tx_ in (-1.05, 0.95):                          # towers at island rim & mainland shore
    base = min(alt(ex + tx_, ny), 0) / 1000 * VEX - 0.12 if alt(ex + tx_, ny) < 0 else alt(ex + tx_, ny) / 1000 * VEX - 0.05
    caisson_z = 0.02 if alt(ex + tx_, ny) < 0 else alt(ex + tx_, ny) / 1000 * VEX + 0.01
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
    else:
        return top - (top - deck) * (x - 0.95) / (half_span - 0.95)
for s_ in (-0.05, 0.05):
    pts = [(-half_span + i * (2 * half_span / 80), s_, cable_z(-half_span + i * (2 * half_span / 80))) for i in range(81)]
    for p0, p1 in zip(pts, pts[1:]):
        b.beam(p0, p1, 0.007, red)
    for p0 in pts[2:-2]:
        if min(abs(p0[0] + 1.05), abs(p0[0] - 0.95)) > 0.05:
            b.beam(p0, (p0[0], s_, deck), 0.0016, steel, 4)
for side_x in (-half_span, half_span):
    g_ = alt(ex + side_x, ny) / 1000 * VEX
    ab_bot = g_ - 0.08
    ab_top = deck + 0.012
    b.box((side_x, 0, (ab_top + ab_bot)/2), (0.18, 0.16, ab_top - ab_bot), concrete)
b.build("great_bridge", C_land, (ex - S/2, ny - S/2, 0))

# ------------------------------------------------------------------ lighthouse (grounded on rocky skerry islet)
b = Builder()
b.cyl((0, 0, -0.09), 0.095, 0.052, 0.115, rockm_, 24)
for i in range(6):
    r0 = 0.028 - i*0.0022
    b.cyl((0, 0, 0.022 + i*0.022), r0, r0 - 0.0022, 0.022, red if i % 2 else white, 40)
b.cyl((0, 0, 0.154), 0.024, 0.024, 0.005, steel, 40)
b.cyl((0, 0, 0.159), 0.012, 0.012, 0.02, lamp_w, 24)
b.cyl((0, 0, 0.179), 0.017, 0.002, 0.018, red, 40)
for i in range(16):
    a = 2*math.pi*i/16
    b.beam((0.022*math.cos(a), 0.022*math.sin(a), 0.159), (0.022*math.cos(a), 0.022*math.sin(a), 0.169), 0.0007, steel, 4)
b.box((0.055, 0.018, 0.018), (0.04, 0.03, 0.032), white)
b.cyl((0.055, 0.018, 0.034), 0.028, 0.002, 0.016, red, 4)
b.build("lighthouse", C_land, pt(lh_e, lh_n, -0.008))

# ------------------------------------------------------------------ sky temple (grounded on flattened terrace pad)
b = Builder()
b.box((0, 0, -0.04), (0.68, 0.52, 0.08), stone)                 # solid retaining foundation
for i in range(4):
    b.box((0, 0, 0.012 + i*0.024), (0.62 - i*0.045, 0.46 - i*0.045, 0.024), stone)
floor = 0.096
def column(x, y):
    b.box((x, y, floor + 0.006), (0.032, 0.032, 0.012), stone)
    b.cyl((x, y, floor + 0.012), 0.012, 0.0095, 0.13, white, 24)
    b.box((x, y, floor + 0.148), (0.032, 0.032, 0.012), stone)
for i in range(8):
    for y in (-0.13, 0.13):
        column(-0.20 + i*0.0571, y)
for y in (-0.065, 0, 0.065):
    for x in (-0.20, 0.1997):
        column(x, y)
b.box((0, 0, floor + 0.07), (0.27, 0.15, 0.14), stone)
b.box((0, 0, floor + 0.17), (0.45, 0.31, 0.032), stone)
z0, z1 = floor + 0.186, floor + 0.26
b.add([(-0.23, -0.165, z0), (0.23, -0.165, z0), (0.23, 0.165, z0), (-0.23, 0.165, z0), (-0.23, 0, z1), (0.23, 0, z1)],
      [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4), (0, 3, 2, 1)], rust)
for x in (-0.23, 0.23):
    b.cyl((x, 0, z1 - 0.005), 0.012, 0.001, 0.04, gold, 10)
b.build("sky_temple", C_land, pt(st_e, st_n, -0.005))

# ------------------------------------------------------------------ airship wreck (slope-aligned + terrain-snapped debris)
b = Builder()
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
for i in range(18):                                  # surviving skin panels
    for k in range(20):
        if random.random() < 0.45 and not 5 <= i <= 11:
            a0, a1 = 2*math.pi*k/20, 2*math.pi*(k+1)/20
            b.add([hull(i/18, a0), hull((i+1)/18, a0), hull((i+1)/18, a1), hull(i/18, a1)], [(0, 1, 2, 3)], wood)
b.box((0.05, 0, 0.02), (0.4, 0.1, 0.07), wood, 0.12)
for s_ in (-1, 1):
    b.box((0.82, s_*0.17, 0.22), (0.18, 0.2, 0.012), wood, s_*0.3)
b.box((0.82, 0, 0.42), (0.18, 0.012, 0.2), wood)
we, wn = 58.0, 9.0
eps = 0.6
dgx = (alt(we + eps, wn) - alt(we - eps, wn)) / (2 * eps * 1000) * VEX
dgy = (alt(we, wn + eps) - alt(we, wn - eps)) / (2 * eps * 1000) * VEX
n_w = Vector((-dgx, -dgy, 1.0)).normalized()
fwd_w = Vector((math.cos(0.5), math.sin(0.5), 0.0))
fwd_w = (fwd_w - n_w * fwd_w.dot(n_w)).normalized()
side_w = n_w.cross(fwd_w).normalized()
rot_w = Matrix((fwd_w, side_w, n_w)).transposed()
wreck_loc = pt(we, wn, -0.025)
random.seed(9)
for i in range(90):                                  # debris field snapped to exact terrain surface
    ox, oy = random.uniform(-1.4, 1.2), random.uniform(-0.7, 0.7)
    ca, sa = math.cos(0.5), math.sin(0.5)
    de, dn = we + ox*ca - oy*sa, wn + ox*sa + oy*ca
    dp = Vector((de - S/2, dn - S/2, max(alt(de, dn), 0)/1000*VEX + 0.002))
    dl = rot_w.transposed() @ (dp - wreck_loc)
    b.box(tuple(dl), (random.uniform(0.015, 0.09), random.uniform(0.006, 0.025), 0.008),
          random.choice([wood, rust]), random.random()*6)
wreck = b.build("airship_wreck", C_land, wreck_loc)
wreck.rotation_euler = rot_w.to_euler()

# ------------------------------------------------------------------ dam below Mirror Lake (anchored into bedrock + spillway)
b = Builder()
seg = 28
def arc(i, rr, z):
    a = math.radians(-60 + 120*i/seg)
    return (rr*math.sin(a)*1.0, -rr*math.cos(a) + 0.9, z)
for i in range(seg):
    vs = [arc(i, 1.06, -0.45), arc(i+1, 1.06, -0.45), arc(i+1, 0.99, -0.45), arc(i, 0.99, -0.45),
          arc(i, 1.025, 0.2), arc(i+1, 1.025, 0.2), arc(i+1, 1.0, 0.2), arc(i, 1.0, 0.2)]
    b.add(vs, [(0,1,5,4), (2,3,7,6), (4,5,6,7), (1,2,6,5), (3,0,4,7)], concrete)
    if i % 3 == 0:
        p = arc(i, 1.04, -0.05)
        b.box(p, (0.025, 0.05, 0.52), concrete, math.radians(-60 + 120*i/seg))
for i in range(12, 15):                              # damp concrete spillway cleanly inside central bay
    vs = [arc(i, 1.063, -0.42), arc(i+1, 1.063, -0.42), arc(i+1, 1.055, -0.42), arc(i, 1.055, -0.42),
          arc(i, 1.028, 0.175), arc(i+1, 1.028, 0.175), arc(i+1, 1.020, 0.175), arc(i, 1.020, 0.175)]
    b.add(vs, [(0,1,5,4), (2,3,7,6), (4,5,6,7), (1,2,6,5), (3,0,4,7)], wet_concrete)
b.build("dam", C_land, pt(27, 32.8, 0.02))

# ------------------------------------------------------------------ floating isles
def rock_isle(name, radius, loc, seed):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.0)
    off = Vector((seed*13.1, seed*7.7, seed*3.3))
    for v in bm.verts:
        p = v.co.copy()
        n = mnoise.fractal(p*1.7 + off, 1.0, 2.1, 6)
        rad = radius * (1 + 0.22*n)
        if p.z >= 0:
            v.co = Vector((p.x*rad, p.y*rad, min(p.z*radius, radius*(0.09 + 0.05*mnoise.noise(p*5 + off)))))
        else:
            spike = 1 + 0.75*max(mnoise.noise(Vector((p.x*4.5, p.y*4.5, 0)) + off), 0)
            taper = 1 - 0.55*(-p.z)**1.5
            v.co = Vector((p.x*rad*taper, p.y*rad*taper, -(-p.z)**0.85*radius*1.5*spike + 0.04*radius*n))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(rockm_); me.materials.append(turf)
    for poly in me.polygons:
        poly.material_index = 1 if (poly.normal.z > 0.6 and poly.center.z > -0.02*radius) else 0
    ob = bpy.data.objects.new(name, me); C_land.objects.link(ob); ob.location = loc
    return ob

isle_tops = []
for k, (e, nn, rad, y) in enumerate([(33, 31, 1.1, 4.6), (34.8, 32.4, 0.6, 5.4), (31.6, 32.6, 0.45, 4.0)]):
    loc = Vector((e - S/2, nn - S/2, y*VEX))
    rock_isle(f"floating_isle_{k}", rad, loc, k + 1)
    isle_tops.append((loc, rad))
    b = Builder()                                   # tapered frothy waterfall ribbons
    for s_ in range(7):
        x0 = 0.86*rad + random.uniform(-0.01, 0.01); y0 = (s_ - 3)*0.014
        fall_h = min(1.85*rad + s_*0.05, 2.2)
        b.beam((x0, y0, 0.05*rad), (x0 + 0.06 + s_*0.005, y0*2.1, -fall_h), 0.0065, fall, 6)
    b.build(f"waterfall_{k}", C_land, loc, smooth_=True)

# ------------------------------------------------------------------ vegetation: clump models instanced by Geometry Nodes
print("vegetation...")
bark = simple("Bark", (0.26, 0.18, 0.12), 0.95)
pine = [simple(f"Pine{i}", c, 0.9) for i, c in enumerate([(0.09, 0.19, 0.10), (0.12, 0.23, 0.11)])]
leaf = [simple(f"Leaf{i}", c, 0.9) for i, c in enumerate([(0.19, 0.30, 0.10), (0.27, 0.34, 0.12)])]

def clump(name, c, conifer, variant):
    random.seed(100 + variant)
    b = Builder()
    for _ in range(9):
        x, y = random.uniform(-0.045, 0.045), random.uniform(-0.045, 0.045)
        s = random.uniform(0.65, 1.2)
        b.cyl((x, y, -0.006), 0.0018*s, 0.0012*s, 0.014*s, bark, 5)
        if conifer:
            for t in range(3):
                b.cyl((x, y, (0.007 + 0.010*t)*s), (0.012 - 0.0028*t)*s, 0.0004, 0.018*s, pine[variant % 2], 7)
        else:
            mat = leaf[variant % 2]
            for t in range(3):
                cx, cy = x + random.uniform(-.006, .006), y + random.uniform(-.006, .006)
                cz, rr = (0.019 + 0.004*t)*s, 0.010*s
                top_, bot = (cx, cy, cz + rr), (cx, cy, cz - rr*0.8)
                ring = [(cx + rr*math.cos(k*math.pi/3), cy + rr*math.sin(k*math.pi/3), cz) for k in range(6)]
                b.add([top_, bot] + ring, [(0, 2+k, 2+(k+1) % 6) for k in range(6)] +
                      [(1, 2+(k+1) % 6, 2+k) for k in range(6)], mat)
    ob = b.build(name, c)
    return ob

C_pine = bpy.data.collections.new("PineProtos"); C_leaf = bpy.data.collections.new("LeafProtos")
for i in range(3):
    clump(f"proto_pine_{i}", C_pine, True, i); clump(f"proto_leaf_{i}", C_leaf, False, i)

def scatter_nodes(name, source):
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nt = ng
    gi = nt.nodes.new("NodeGroupInput"); go = nt.nodes.new("NodeGroupOutput")
    ci = nt.nodes.new("GeometryNodeCollectionInfo"); ci.inputs["Collection"].default_value = source
    ci.inputs["Separate Children"].default_value = True; ci.inputs["Reset Children"].default_value = True
    iop = nt.nodes.new("GeometryNodeInstanceOnPoints"); iop.inputs["Pick Instance"].default_value = True
    def rnd(lo, hi, seed):
        nd = nt.nodes.new("FunctionNodeRandomValue"); nd.data_type = "FLOAT"
        ins = [s for s in nd.inputs if s.enabled]
        vals = {s.name: s for s in ins}
        vals["Min"].default_value = lo; vals["Max"].default_value = hi; vals["Seed"].default_value = seed
        return next(s for s in nd.outputs if s.enabled)
    rot = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(rnd(0.0, 6.283, 1), rot.inputs["Z"])
    e2r = nt.nodes.new("FunctionNodeEulerToRotation"); nt.links.new(rot.outputs[0], e2r.inputs[0])
    nt.links.new(gi.outputs[0], iop.inputs["Points"])
    nt.links.new(ci.outputs[0], iop.inputs["Instance"])
    nt.links.new(e2r.outputs[0], iop.inputs["Rotation"])
    nt.links.new(rnd(0.75, 1.35, 2), iop.inputs["Scale"])
    nt.links.new(iop.outputs[0], go.inputs[0])
    return ng

def scatter(name, pts, source):
    me = bpy.data.meshes.new(name); me.vertices.add(len(pts))
    me.vertices.foreach_set("co", np.asarray(pts, np.float32).ravel()); me.update()
    ob = bpy.data.objects.new(name, me); C_veg.objects.link(ob)
    md = ob.modifiers.new("scatter", "NODES"); md.node_group = scatter_nodes(name + "_nodes", source)
    return ob

# candidate points: dense in forest, sparse copses on meadows
cnt = 900000
pu = rng.random(cnt, np.float32); pv = rng.random(cnt, np.float32)
ci_ = (pu*(T-1)).astype(int); ri_ = (pv*(T-1)).astype(int)
copse = vnoise(1024, 110, 777)[(pv*1023).astype(int), (pu*1023).astype(int)]
p_tree = np.maximum(forest_d[ri_, ci_], grass_d[ri_, ci_] * (copse > 0.66) * 0.55)
zz = sample(H, pu*(N-1), pv*(N-1))
ok = (rng.random(cnt) < p_tree*0.8) & (zz > 14) & (zz < 2900) & (slope_d[ri_, ci_] < 0.7) & (snow_d[ri_, ci_] < 0.1) \
     & (water_in[ri_, ci_] < 0.05)
pe, pn = pu*S, pv*S
for name, e, nn, L in FIELDS:
    ok &= ~((np.abs(pe - e - 0.1) < 0.60) & (np.abs(pn - nn) < L/2 + 0.45))
# exclude trees from landmark footprints (bridge corridor, lighthouse islet, dam, temple, wreck)
ok &= ~((np.abs(pe - ex) < half_span + 0.15) & (np.abs(pn - ny) < 0.28))
ok &= ~(np.hypot(pe - lh_e, pn - lh_n) < 0.35)
ok &= ~(np.hypot(pe - st_e, pn - st_n) < 0.65)
ok &= ~((np.abs(pe - 27.0) < 1.15) & (np.abs(pn - 32.85) < 0.35))
ok &= ~(np.hypot(pe - we, pn - wn) < 1.25)
pts = np.stack([pe - S/2, pn - S/2, zz/1000*VEX], -1)[ok]
conif = (zz[ok] + rng.random(len(pts))*1200 > 1200) | (pts[:, 1] > 6)
scatter("forest_pines", pts[conif], C_pine)
scatter("forest_broadleaf", pts[~conif], C_leaf)
# trees on the floating isles
top_pts = []
for loc, rad in isle_tops:
    for _ in range(int(260*rad)):
        a, d = random.random()*6.283, math.sqrt(random.random())*rad*0.72
        top_pts.append((loc.x + d*math.cos(a), loc.y + d*math.sin(a), loc.z + rad*0.085))
scatter("isle_trees", top_pts, C_leaf)
print("tree clumps:", len(pts))

# ------------------------------------------------------------------ smoke, dust, clouds (volumes)
def volume_blob(name, loc, scale, color, density, seed, c=C_env):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    m, nt = nodes_of(name + "_mat")
    tc = N_(nt, "ShaderNodeTexCoord")
    ln = N_(nt, "ShaderNodeVectorMath", operation="LENGTH"); nt.links.new(tc.outputs["Object"], ln.inputs[0])
    no = N_(nt, "ShaderNodeTexNoise", noise_dimensions="4D")
    no.inputs["Scale"].default_value = 2.6; no.inputs["Detail"].default_value = 5.0; no.inputs["W"].default_value = seed
    nt.links.new(tc.outputs["Object"], no.inputs["Vector"])
    fall_ = math_(nt, "SUBTRACT", 1.0, ln.outputs["Value"], True)
    d = math_(nt, "SUBTRACT", math_(nt, "ADD", fall_, math_(nt, "MULTIPLY", no.outputs["Fac"], 1.6)), 1.12, True)
    vol = N_(nt, "ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = lin(color); vol.inputs["Anisotropy"].default_value = 0.3
    nt.links.new(math_(nt, "MULTIPLY", d, density), vol.inputs["Density"])
    out = N_(nt, "ShaderNodeOutputMaterial"); nt.links.new(vol.outputs[0], out.inputs["Volume"])
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me); c.objects.link(ob)
    ob.location = loc; ob.scale = scale; ob.display_type = "BOUNDS"
    return ob

vtop = pt(6, 13)
for i in range(9):
    k = i/8
    volume_blob(f"ash_{i}", vtop + Vector((k*k*4.2, math.sin(i*2.1)*k*0.5, 0.48 + k*3.1)),
                (0.35 + k*1.2,)*3, (0.84, 0.81, 0.78), 2.6 - 1.7*k, i*3.1)
random.seed(21)
for i in range(16):                                   # scattered cumulus
    e, nn = random.uniform(3, 58), random.uniform(3, 58)
    volume_blob(f"cloud_{i}", Vector((e - S/2, nn - S/2, 11.0 + random.random()*1.2)),
                (random.uniform(1.4, 3.2), random.uniform(1.2, 2.6), random.uniform(0.45, 0.8)),
                (0.98, 0.98, 0.99), 2.6, i*7.7)

lava_light = bpy.data.lights.new("crater_glow", "POINT"); lava_light.energy = 45; lava_light.color = (1, 0.3, 0.06)
lo = bpy.data.objects.new("crater_glow", lava_light); C_env.objects.link(lo); lo.location = vtop + Vector((0, 0, 0.15))

# ------------------------------------------------------------------ sun, sky, cameras, render settings
sun = bpy.data.lights.new("Sun", "SUN"); sun.energy = 4.6; sun.color = (1.0, 0.88, 0.72); sun.angle = math.radians(0.53)
so = bpy.data.objects.new("Sun", sun); C_env.objects.link(so)
so.rotation_euler = Vector((-0.62, 0.38, -0.50)).to_track_quat("-Z", "Y").to_euler()   # light from south-east

world = bpy.data.worlds.new("Sky"); scene.world = world
if not world.node_tree: world.use_nodes = True
nt = world.node_tree; nt.nodes.clear()
tc = N_(nt, "ShaderNodeTexCoord"); sep = N_(nt, "ShaderNodeSeparateXYZ")
nt.links.new(tc.outputs["Generated"], sep.inputs[0])
ramp = N_(nt, "ShaderNodeValToRGB"); cr = ramp.color_ramp
cr.elements[0].position = 0.0; cr.elements[0].color = HAZE_COL
cr.elements[1].position = 0.18; cr.elements[1].color = lin((0.36, 0.56, 0.80))
cr.elements.new(0.8).color = lin((0.14, 0.28, 0.58))
nt.links.new(sep.outputs["Z"], ramp.inputs[0])
bg = N_(nt, "ShaderNodeBackground"); bg.inputs["Strength"].default_value = 1.0
nt.links.new(ramp.outputs[0], bg.inputs[0])
wo = N_(nt, "ShaderNodeOutputWorld"); nt.links.new(bg.outputs[0], wo.inputs["Surface"])

def camera(name, target, offset, lens):
    cam = bpy.data.cameras.new(name); cam.lens = lens; cam.clip_start = 0.01; cam.clip_end = 2000
    ob = bpy.data.objects.new(name, cam); C_env.objects.link(ob)
    ob.location = Vector(target) + Vector(offset)
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat("-Z", "Y").to_euler()
    return ob

scene.camera = camera("cam_overview", (0, -1.5, 0), (-14, -58, 46), 40)
camera("cam_frostspine", pt(27, 47, -1.0), (-6, -17, 6.5), 34)
camera("cam_volcano", pt(6, 13, -0.6), (7, -11, 5.0), 40)
camera("cam_canyon", pt(46, 15), (-7, -9, 6.5), 35)
camera("cam_bridge", (ex - S/2, ny - S/2, deck + 0.12), (-2.1, -4.3, 1.35), 42)
camera("cam_isles", (33.2 - S/2, 31.6 - S/2, 5.6), (-4.5, -7.5, 1.0), 42)
camera("cam_airport", pt(18.6, 25.9), (1.5, -2.2, 0.9), 40)
camera("cam_temple", pt(st_e, st_n, 0.12), (-0.75, -1.1, 0.38), 50)

scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
for backend in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
    try:
        prefs.compute_device_type = backend
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type == backend]
        if gpus:
            for d in prefs.devices: d.use = (d.type == backend)
            scene.cycles.device = "GPU"
            print("GPU enabled:", backend, [d.name for d in gpus])
            break
    except Exception:
        pass
scene.cycles.samples = 128
scene.cycles.use_denoising = True
scene.cycles.volume_bounces = 2
if hasattr(scene.cycles, "volume_biased"):       # ray-marched volumes: far faster for clouds
    scene.cycles.volume_biased = True
    scene.cycles.volume_step_rate = 2.0
scene.render.resolution_x, scene.render.resolution_y = 2560, 1440
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"

# comfortable viewport defaults for a kilometre-scale scene
for scr in bpy.data.screens:
    for area in scr.areas:
        if area.type == "VIEW_3D":
            area.spaces[0].clip_end = 2000

bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print("saved", OUT)
