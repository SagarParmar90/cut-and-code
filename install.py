"""Shortcut: runs the installer inside the skill folder. Usage: python3 install.py [--agent claude|codex|cursor|gemini|antigravity|all] [--project] [--no-model]"""
import runpy, sys
from pathlib import Path
script = Path(__file__).resolve().parent / "skill" / "cut-and-code-styles" / "install.py"
sys.argv[0] = str(script)
runpy.run_path(str(script), run_name="__main__")
