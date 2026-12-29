import os
from pathlib import Path

_HAVE_COLLIDERS = (Path(__file__).parent / "shared" / "world_colliders").is_dir()
if not _HAVE_COLLIDERS:
    os.environ["SYNCPILOT_ALLOW_NO_COLLISION"] = "1"
collect_ignore = [] if _HAVE_COLLIDERS else ["tests/test_world_collision.py"]
