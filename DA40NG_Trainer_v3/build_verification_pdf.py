"""Assemble all 12 DA40NG_Trainer_v3 Cycles renders + audit summary into one PDF."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
from matplotlib.backends.backend_pdf import PdfPages

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE / "output"
PDF_PATH = OUT_DIR / "DA40NG_Trainer_v3_Verification_Pack.pdf"

VIEWS = [
    ("Cam_Hero_Front34.png", "1. Hero Front 3/4 View"),
    ("Cam_Rear34.png", "2. Rear 3/4 View"),
    ("Cam_Side_Profile.png", "3. Starboard (+X) Side Profile"),
    ("Extra_Left_Side_Profile.png", "4. Port (-X) Side Profile"),
    ("Cam_Top_Plan.png", "5. Top Planform View"),
    ("Cam_Nose_Macro.png", "6. Nose Cowling, Intakes, Prop & Exhaust Macro"),
    ("Cam_Gear_Wingtip.png", "7. Main Gear, Wheel Pant & Wing Root"),
    ("Extra_Tail_Empennage.png", "8. T-Tail Empennage, Rudder, Elevator & Ventral Fin"),
    ("Extra_Wingtip_Left_Nav.png", "9. Left Winglet, Nav/Strobe Light & Static Wicks"),
    ("Extra_Underbelly_Gear.png", "10. Underbelly, Antennas, Stirrup Steps & Gear Legs"),
    ("Cam_VR_Cockpit.png", "11. VR Pilot Cockpit (G1000 PFD/MFD, Switches, Console)"),
    ("Extra_Cockpit_RearView.png", "12. Cockpit Rear Interior (Seats, Harnesses, Rear Windows)"),
]

def main():
    glb = json.loads((OUT_DIR / "glb_audit.json").read_text(encoding="utf-8"))
    qa = json.loads((OUT_DIR / "qa_report.json").read_text(encoding="utf-8"))
    bb = qa["bounding_box_blender"]

    with PdfPages(PDF_PATH) as pdf:
        # Cover / Summary Sheet
        fig = plt.figure(figsize=(11, 6.5), dpi=150)
        fig.patch.set_facecolor("#0E141B")
        ax = fig.add_axes([0.05, 0.05, 0.90, 0.90])
        ax.set_facecolor("#131B24")
        ax.axis("off")

        ax.text(0.04, 0.88, "DA40NG_Trainer_v3 — Full Aircraft Visual Verification Pack",
                color="#FFFFFF", fontsize=19, fontweight="bold", transform=ax.transAxes)
        ax.text(0.04, 0.81, "Generated in Blender 5.2.2 LTS (Cycles OptiX / AgX) for Gemini QA Verification",
                color="#7FB8FF", fontsize=11, transform=ax.transAxes)

        summary = (
            f"GLB File Size         : {glb['file_mb']} MB  (pass={glb['pass']}, issues={len(glb['issues'])})\n"
            f"Triangles             : {qa['total_triangles']:,}  (budget_ok={qa['budget_ok']})\n"
            f"Meshes / Nodes        : {glb['meshes']} meshes / {glb['nodes']} nodes\n"
            f"Images / Textures     : {glb['images']} images / {glb['textures']} textures / {glb['materials']} materials\n"
            f"Required Movables     : {glb['required_movables_found']} / {glb['required_movables_total']}\n"
            f"Bounding Box (m)      : Span {bb['span_x_m']} m  |  Length {bb['length_y_m']} m  |  Height {bb['height_z_m']} m\n"
            f"Ground Plane Z        : {bb['min_xyz'][2]} m\n\n"
            f"Included Verification Views (12 Total):\n"
        ) + "\n".join(f"  {title}" for _, title in VIEWS)

        ax.text(0.04, 0.72, summary, color="#DCE6F0", fontsize=10.5, family="monospace",
                va="top", ha="left", linespacing=1.45, transform=ax.transAxes)
        pdf.savefig(fig, facecolor=fig.get_facecolor())
        plt.close(fig)

        # One crisp full-bleed labeled page per view
        for fname, title in VIEWS:
            img_path = OUT_DIR / fname
            if not img_path.exists():
                print(f"[SKIP MISSING] {fname}")
                continue
            img = mpimg.imread(str(img_path))
            fig = plt.figure(figsize=(11, 6.7), dpi=150)
            fig.patch.set_facecolor("#0E141B")
            fig.suptitle(f"DA40NG_Trainer_v3  —  {title}", color="#FFFFFF",
                         fontsize=13, fontweight="bold", y=0.965)
            ax = fig.add_axes([0.02, 0.03, 0.96, 0.89])
            ax.imshow(img)
            ax.axis("off")
            pdf.savefig(fig, facecolor=fig.get_facecolor())
            plt.close(fig)

    print(f"[PDF SAVED] {PDF_PATH} ({PDF_PATH.stat().st_size / (1024*1024):.2f} MB)")

if __name__ == "__main__":
    main()
