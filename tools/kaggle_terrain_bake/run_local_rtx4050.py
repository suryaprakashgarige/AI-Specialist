import os, json, zipfile
nb = json.load(open(r"c:\AI_Specialist\tools\kaggle_terrain_bake\kaggle_aaa_terrain_bake.ipynb", "r", encoding="utf-8"))
OUT_WORK = r"c:\AI_Specialist\tools\kaggle_terrain_bake\local_bake"
os.makedirs(OUT_WORK, exist_ok=True)
IN_ROOT = r"c:\AI_Specialist\sync_pilot_godot\assets"
OUT_DIR = os.path.join(OUT_WORK, "out")
os.makedirs(os.path.join(OUT_DIR, "aegis"), exist_ok=True)
os.makedirs(os.path.join(OUT_DIR, "ironhorn"), exist_ok=True)

# Execute cells 2..5 verbatim with local paths (zero changes to GPU erosion math!)
ns = {"IN_ROOT": IN_ROOT, "OUT_DIR": OUT_DIR}
for idx in [1, 2, 3, 4, 5]:
    src = "".join(nb["cells"][idx]["source"])
    if idx == 1:
        # Override only IO path discovery to point directly at local assets
        src = "\n".join([
            "import os, glob, json, math, time, zipfile",
            "import numpy as np",
            "from PIL import Image",
            "import torch",
            "import torch.nn.functional as F",
            "DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')",
            "print('PyTorch:', torch.__version__, '| Device:', DEVICE)",
            "if DEVICE.type == 'cuda': print('GPU:', torch.cuda.get_device_name(0))",
        ])
    elif idx == 5:
        src = src.replace("/kaggle/working/kaggle_qa_preview.png", os.path.join(OUT_WORK, "local_qa_preview.png").replace("\\", "/"))
        src = src.replace("/kaggle/working/sync_pilot_kaggle_baked.zip", os.path.join(OUT_WORK, "sync_pilot_kaggle_baked.zip").replace("\\", "/"))
    print(f"--- Running cell {idx} ---")
    exec(compile(src, f"cell_{idx}", "exec"), ns)
