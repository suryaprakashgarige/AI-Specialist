# Video 01 — I built a faster go-kart (Episode 6: KART-125)

## 1. Metadata
- **Filename:** `I built a faster go-kart. So did Claude.Mine has two rockets and a stripe.Its has six gears, a r.mp4`
- **Duration:** `64.6 s` | **Resolution:** `720×1280` | **Size:** `12.04 MB`
- **Episode:** Episode 6 (`fast_kart.blend`, `KART-125`)
- **Subject:** Step-up vehicle modeling (`10 hp / 1 gear → 45 hp / 6 gears / 125 cc`), real functional subsystems (`radiator`, `expansion pipe`, `gear lever`, `front brake rotors`), **`1,297` parts**

## 2. Transcript & Exact Numbers
- First kart: `1` gear, ~`10 hp`, rear brakes only.
- `KART-125` (#24): **`6` gears**, **`45 hp`**, **`125 cc`**, expansion-chamber exhaust, water radiator, hand shift lever, **front + rear disc brakes** (`glow: for this video only`).
- Exploded part count (`parts.csv`): **`1,297` separate parts** (made by Claude Opus 5.6).
- Career step `2` (`KART-1 → KART-125 → ... → Formula One`).

## 3. Frame-by-Frame Visual Breakdown
- `00:00–00:08`: Blocky rocket-kart joke vs crisp `#24` shifter kart with diamond-plate floor, welded orange tubular chassis, braided fuel lines, exposed 125 cc cylinder head.
- `00:12–00:26`: Close-ups of real mechanical subsystems: finned cylinder + cooling fins, welded expansion chamber exhaust with discoloration band, front radiator with blue silicone hoses, articulated gear lever with tie-rod, glowing drilled front brake disc & red caliper.
- `00:32–00:40`: Exploded `1,297`-part breakdown → clay driver fit → painted livery with helmet visor reflection & crisp tire sidewall lettering.

## 4. Technical Techniques & Engineering Lessons
1. **Every Upgrade Changes Physics *and* Hardware Together:** 4.5× more power mandates radiator, expansion exhaust, 6-speed gearbox, and front brakes — never just multiply `maxThrust` on a starter model.
2. **Real Mechanical Storytelling:** Braided hoses, welded beads, tie-rods, drilled rotors, and diamond-plate texture carry realism at close macro angles.
3. **Glow Disclaimer Integrity:** Explicitly label stylized video-only FX (`glow: for this video only`) rather than faking glowing physics in gameplay!

## 5. Direct Applicability to SYNC-PILOT (`Godot 4.8` + `JSBSim`)
- **Model-Physics Pairing Rule:** Every aircraft upgrade in SYNC-PILOT pairs real hardware + matching JSBSim XML (e.g., `DA40NG` turbo-diesel `engAE300.xml` + `prop_MTV6_187.xml` matching the chin radiator + 3-blade prop — NOT reusing `c172r`!).
- **High-LOD Standard:** Confirms our `DA40NG_Trainer_v4`, `Airbus_A320neo_v2`, and `F16C_Block50_v4` approach (separate real hardware parts, fasteners, discs, struts, clearcoat paint, crisp sidewall lettering).
