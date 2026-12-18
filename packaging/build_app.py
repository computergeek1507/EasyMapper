"""Build EasyMapper.exe: the page, the server and the matcher in one Windows program (no Python needed to run it).

    backend\.venv\Scripts\pip install -e "backend[app]"
    backend\.venv\Scripts\python packaging\build_app.py

The result is dist\EasyMapper.exe at the repository root (or in the folder given as the first argument).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent


def main() -> None:
    out = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "dist"
    npm = shutil.which("npm") or shutil.which("npm.cmd")
    if npm is None:
        sys.exit("npm not found: Node is needed to build the page")
    subprocess.run([npm, "run", "build"], cwd=ROOT / "frontend", check=True)
    icon = HERE / "easymapper.ico"
    args = [
        sys.executable, "-m", "PyInstaller", str(HERE / "launch.py"),
        "--name", "EasyMapper", "--onefile", "--windowed", "--noconfirm", "--clean",
        "--distpath", str(out), "--workpath", str(ROOT / "build"), "--specpath", str(ROOT / "build"),
        "--add-data", f"{ROOT / 'frontend' / 'dist'}{';' if sys.platform == 'win32' else ':'}frontend_dist",
        "--paths", str(ROOT / "backend"),
        "--collect-submodules", "uvicorn", "--collect-submodules", "seqmapper",
        "--hidden-import", "webview",
    ]
    if icon.is_file():
        args += ["--icon", str(icon)]
    subprocess.run(args, check=True)
    print("built", out / ("EasyMapper.exe" if sys.platform == "win32" else "EasyMapper"))


if __name__ == "__main__":
    main()
