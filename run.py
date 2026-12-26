"""Bootstrap a project-local interpreter, including from a newer system Python."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def launch():
    os.chdir(ROOT)
    exe = ROOT / ".venv/Scripts/python.exe"
    stamp = ROOT / ".venv/requirements.txt"
    req = Path("requirements.txt").read_bytes()
    if not exe.exists() or not stamp.exists() or stamp.read_bytes() != req:
        uv = ROOT / ".bootstrap/bin/uv.exe"
        if not uv.exists():
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "--target", ".bootstrap", "uv"]
            )
        if not exe.exists():
            subprocess.check_call([uv, "venv", "--python", "3.12", ".venv"])
        subprocess.check_call(
            [uv, "pip", "install", "--python", exe, "-r", "requirements.txt"]
        )
        stamp.write_bytes(req)
    return subprocess.call([exe, "main.py", *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(launch())
