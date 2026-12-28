import shutil
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
tools = [shutil.which(name) for name in ("ffmpeg", "ffprobe")]
if not all(tools):
    raise SystemExit("Install FFmpeg and add both tools to PATH.")
command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir", "--windowed", "--name", "FetchFlow", "--collect-all", "yt_dlp"]
for path in tools:
    command += ["--add-binary", f"{path};bin"]
command += ["--icon", "assets/fetchflow.ico", "--add-data", "assets;assets", "app.py"]
subprocess.run(command, cwd=root, check=True)
