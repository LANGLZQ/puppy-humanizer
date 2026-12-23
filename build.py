#!/usr/bin/env python3
import subprocess, sys
cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed",
       "--name", "puppy-humanizer", "--collect-all", "humanizercore", "puppy_humanizer.py"]
print("Running:", " ".join(cmd)); raise SystemExit(subprocess.call(cmd))
