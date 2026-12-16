from pathlib import Path
import subprocess
import sys
from make_bell import make_bell

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    make_bell(root/"bell.wav")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm",
                    "--onedir", "--windowed", "--name", "DaoFaClassroom",
                    "--add-data", "index.html:.", "--add-data", "bell.wav:.",
                    "--log-level", "WARN", "main.py"], cwd=root, check=True)
