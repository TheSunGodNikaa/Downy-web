"""Build the portable Windows runtime from installed dependencies."""
from importlib.metadata import distribution
import json
from pathlib import Path
import shutil
import subprocess
import sys

OUT = Path(__file__).resolve().parent / "runtime"
PACKAGES = """Flask Werkzeug yt-dlp requests Pillow blinker click colorama itsdangerous
Jinja2 MarkupSafe certifi charset-normalizer idna urllib3""".split()


def build():
    base = Path(sys.base_prefix)
    version = f"python{sys.version_info.major}{sys.version_info.minor}"
    tools = {exe: shutil.which(exe) for exe in ("ffmpeg.exe", "ffprobe.exe")}
    if not all(tools.values()):
        raise SystemExit("Install FFmpeg and FFprobe before building.")
    packages = [distribution(name) for name in PACKAGES]
    OUT.mkdir(exist_ok=False)
    for name in ["python.exe", "python3.dll", version+".dll", "LICENSE.txt"]:
        shutil.copy2(base / name, OUT)
    for file in base.glob("vcruntime*.dll"):
        shutil.copy2(file, OUT)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "site-packages", "test",
                                   "tests", "idlelib", "tkinter", "ensurepip", "turtledemo")
    for folder in ("Lib", "DLLs"):
        shutil.copytree(base / folder, OUT / folder, ignore=ignore)
    site = OUT / "Lib" / "site-packages"
    for dist in packages:
        for item in dist.files:
            if ".." in item.parts or item.is_absolute() or item.suffix == ".pyc":
                continue
            source = Path(dist.locate_file(item))
            if not source.is_file():
                continue
            path = site / item
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, path)
    (OUT / (version+"._pth")).write_text(
        ".\nDLLs\nLib\nLib\\site-packages\n..\n", encoding="ascii")
    (OUT / "bin").mkdir()
    manifest = {"python": sys.version, "packages": {p.name:p.version for p in packages}}
    for name, src in tools.items():
        target = OUT / "bin" / name
        shutil.copy2(src, target)
        manifest[name] = subprocess.check_output([str(target), "-version"], text=True).splitlines()[0]
    (OUT / "versions.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")


if __name__ == "__main__":
    build()
