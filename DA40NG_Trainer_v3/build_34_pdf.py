"""Compile all 34 DA40NG_Trainer_v3 inspection images + summary into one PDF."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
from matplotlib.backends.backend_pdf import PdfPages

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE / "output"
PDF_PATH = OUT_DIR / "DA40NG_Trainer_v3_Full_34View_Pack.pdf"

VIEWS = [
    ("Cam_Hero_Front34.png",       "01. Hero Front 3/4 Overview"),
    ("Cam_Rear34.png",             "02. Rear 3/4 Overview"),
    ("Cam_Side_Profile.png",       "03. Starboard (+X) Side Profile"),
    ("Extra_Left_Side_Profile.png","04. Port (-X) Side Profile"),
    ("P01_Front_StraightOn.png",   "05. Front Straight-On (Dihedral & Track Symmetry)"),
    ("P02_Rear_StraightOn.png",    "06. Rear Straight-On (T-Tail & Winglets Symmetry)"),
    ("Cam_Top_Plan.png",           "07. Top Planform View"),
    ("P03_Bottom_Plan_Full.png",   "08. Bottom Planform View (Full Underside)"),
    ("Cam_Nose_Macro.png",         "09. Nose Cowling & Prop Macro"),
    ("P04_Nose_Spinner_Close.png", "10. Spinner Ogive, Carbon Collar & 10 Bolts"),
    ("P05_Prop_Blade_Carbon.png",  "11. Carbon Scimitar Prop Blade & Red Tip"),
    ("P06_Intake_Starboard.png",   "12. Starboard Radiator Intake & Louvered Core"),
    ("P07_Intake_Port.png",        "13. Port Cooling Intake & Oil Hatch Seam"),
    ("P08_Intake_Chin.png",        "14. Lower Chin Cooling Intake"),
    ("P09_Exhaust_Heatshield.png", "15. Hollow Stainless Exhaust Stub & Scuff Plate"),
    ("P10_NoseGear_WheelPant.png", "16. Nose Gear Strut, Tire & Wheel Pant"),
    ("Cam_Gear_Wingtip.png",       "17. Main Gear, Wheel Pant & Wing Root"),
    ("P11_MainGear_Left_Macro.png","18. Left Main Gear Leg, Belly/Ankle Fairing & Tire"),
    ("P12_MainGear_Right_Macro.png","19. Right Main Gear Leg & Wheel Pant Symmetry"),
    ("Extra_Underbelly_Gear.png",  "20. Underbelly Overview (Antennas, Gear, Exhaust)"),
    ("P13_Boarding_Stirrup_Steps.png","21. Boarding Stirrup Steps & Wing-Walk Grip"),
    ("P14_WingRoot_Fillet_L.png",  "22. Left Karman Wing-Root Fillet"),
    ("P15_Wing_FuelCap_Pitot.png", "23. Left Wing Fuel Cap & Under-Wing Pitot Tube"),
    ("P16_Wing_LandingLight.png",  "24. Recessed LED Landing/Taxi Light & Reflectors"),
    ("P17_Wing_Flap_Aileron_L.png","25. Left Flap, Flap-Track Canoes & Aileron Gap"),
    ("Extra_Wingtip_Left_Nav.png", "26. Left Winglet, Red Nav/Strobe & Static Wicks"),
    ("P18_Wingtip_Right_Nav.png",  "27. Right Winglet, Green Nav/Strobe & Static Wicks"),
    ("Extra_Tail_Empennage.png",   "28. T-Tail Empennage, Rudder & Elevator"),
    ("P19_TTail_Junction_Close.png","29. T-Tail Bullet Fairing & Dorsal Fillet"),
    ("P20_TailSkid_TieDown.png",   "30. Aft Ventral Fin, Tail Skid & Tie-Down Ring"),
    ("P21_Canopy_RearWindows.png", "31. Rear Frit Windows, Grab Handle & VHF Antenna"),
    ("Cam_VR_Cockpit.png",         "32. VR Pilot Cockpit (G1000 PFD/MFD, Switches)"),
    ("P22_Cockpit_Console_Close.png","33. Center Console (Throttle, Flap, Trim, Fuel)"),
    ("Extra_Cockpit_RearView.png", "34. Cockpit Rear Interior (Seats, Harnesses, Glass)"),
]

def main():
    glb = json.loads((OUT_DIR / "glb_audit.json").read_text(encoding="utf-8"))
    qa = json.loads((OUT_DIR / "qa_report.json").read_text(encoding="utf-8"))
    bb = qa["bounding_box_blender"]

    with PdfPages(PDF_PATH) as pdf:
        # Cover + Index
        fig = plt.figure(figsize=(11, 6.8), dpi=140)
        fig.patch.set_facecolor("#0E141B")
        ax = fig.add_axes([0.04, 0.04, 0.92, 0.92])
        ax.set_facecolor("#131B24")
        ax.axis("off")

        ax.text(0.03, 0.90, "DA40NG_Trainer_v3 — Complete 34-View Verification Pack",
                color="#FFFFFF", fontsize=18, fontweight="bold", transform=ax.transAxes)
        ax.text(0.03, 0.84, "Full part-by-part Blender 5.2.2 LTS (Cycles / AgX) visual audit for Gemini",
                color="#7FB8FF", fontsize=10.5, transform=ax.transAxes)

        meta = (
            f"GLB: {glb['file_mb']} MB | pass={glb['pass']} | issues={len(glb['issues'])} | "
            f"Triangles: {qa['total_triangles']:,} | Movables: {glb['required_movables_found']}/{glb['required_movables_total']}\n"
            f"Bounding Box: Span {bb['span_x_m']} m x Length {bb['length_y_m']} m x Height {bb['height_z_m']} m | Ground Z = {bb['min_xyz'][2]} m"
        )
        ax.text(0.03, 0.77, meta, color="#A8F0C6", fontsize=9.2, family="monospace", transform=ax.transAxes)

        col1 = "\n".join(t for _, t in VIEWS[:17])
        col2 = "\n".join(t for _, t in VIEWS[17:])
        ax.text(0.03, 0.69, col1, color="#DCE6F0", fontsize=8.4, family="monospace", va="top", linespacing=1.55, transform=ax.transAxes)
        ax.text(0.51, 0.69, col2, color="#DCE6F0", fontsize=8.4, family="monospace", va="top", linespacing=1.55, transform=ax.transAxes)
        pdf.savefig(fig, facecolor=fig.get_facecolor())
        plt.close(fig)

        # Full-page labeled image for every view
        count = 0
        for fname, title in VIEWS:
            img_path = OUT_DIR / fname
            if not img_path.exists():
                print(f"[SKIP MISSING] {fname}")
                continue
            img = mpimg.imread(str(img_path))
            fig = plt.figure(figsize=(11, 6.7), dpi=130)
            fig.patch.set_facecolor("#0E141B")
            fig.suptitle(f"DA40NG_Trainer_v3  —  {title}", color="#FFFFFF",
                         fontsize=12.5, fontweight="bold", y=0.965)
            ax = fig.add_axes([0.02, 0.03, 0.96, 0.89])
            ax.imshow(img)
            ax.axis("off")
            pdf.savefig(fig, facecolor=fig.get_facecolor())
            plt.close(fig)
            count += 1

    print(f"[PDF SAVED] {PDF_PATH} | {count} views + cover | {PDF_PATH.stat().st_size / (1024*1024):.2f} MB")

if __name__ == "__main__":
    main()
