"""Load the unmodified v2e pixel model without its GUI and file-writing parts.

v2e is by Hu, Delbruck et al., MIT licence: https://github.com/SensorsINI/v2e
Only two of its files are needed. They are fetched at one pinned commit and
checked, so every recording is simulated by exactly the same code.
"""

import hashlib
import sys
import types
import urllib.request
from pathlib import Path

COMMIT = "fb299ab69952fc47ab80238442c85d39c1cba769"  # v2e 1.8.5
FILES = {
    "emulator.py": "b7130ef7a1c57f85ab4b9735e3a19d3470558e2f5fa21338e050c461bbcb91f4",
    "emulator_utils.py": "064cb7dcbf0cc300aa6cd3fb53c572fe3c119c6c50d87133539cb276bb628de9",
}


def fetch(folder):
    folder = Path(folder) / "v2ecore"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "__init__.py").touch()
    for name, want in FILES.items():
        path = folder / name
        if not path.exists():
            url = f"https://raw.githubusercontent.com/SensorsINI/v2e/{COMMIT}/v2ecore/{name}"
            path.write_bytes(urllib.request.urlopen(url, timeout=60).read())
        found = hashlib.sha256(path.read_bytes()).hexdigest()
        if found != want:
            raise RuntimeError(f"{name} checksum mismatch: {found}")
    return folder.parent


def _unused(*args, **kwargs):
    raise RuntimeError("this part of v2e is not loaded")


def load(folder):
    """Return v2e's EventEmulator class. Call fetch(folder) first."""
    def stub(name, **items):
        if name not in sys.modules:
            module = types.ModuleType(name)
            module.__dict__.update(items)
            sys.modules[name] = module

    stub("screeninfo", get_monitors=lambda: [])
    for name in ("cv2", "h5py"):
        try:
            __import__(name)
        except ImportError:
            stub(name, VideoWriter=object)
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
    import v2ecore  # noqa: F401
    stub("v2ecore.output")
    stub("v2ecore.output.ae_text_output", DVSTextOutput=_unused)
    stub("v2ecore.output.aedat2_output", AEDat2Output=_unused)
    stub("v2ecore.output.aedat4_output", AEDat4Output=_unused)
    stub("v2ecore.v2e_utils", checkAddSuffix=_unused, normalize_dvs_params=_unused,
         v2e_quit=_unused, video_writer=object)
    from v2ecore.emulator import EventEmulator
    return EventEmulator
