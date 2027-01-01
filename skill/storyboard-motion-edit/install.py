#!/usr/bin/env python3
"""Install this skill into your coding agents.

  python3 install.py                     every agent found on this computer
  python3 install.py --agent codex       codex, antigravity, claude, cursor, gemini or all (commas for several)
  python3 install.py --project FOLDER    only for one project folder
  python3 install.py --setup             also download what the first edit needs (about 1 GB)
"""
import argparse, shutil, subprocess as sp, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent; NAME = "storyboard-motion-edit"; HOME = Path.home()
SHARED = HOME / ".agents" / "skills"  # read by Codex, Antigravity, Cursor and Gemini CLI, so one copy serves them all
AGENTS = {"codex": (".codex", SHARED), "antigravity": (".gemini", SHARED), "gemini": (".gemini", SHARED), "cursor": (".cursor", SHARED), "claude": (".claude", HOME / ".claude" / "skills")}

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--agent", default="auto"); p.add_argument("--project"); p.add_argument("--setup", action="store_true"); a = p.parse_args()
if sys.version_info < (3, 10): sys.exit("Python 3.10 or newer is needed. This is " + sys.version.split()[0])
if a.project: q = Path(a.project).expanduser().resolve(); roots = [q / ".agents/skills", q / ".claude/skills"]
else:
    want = list(AGENTS) if a.agent == "all" else [k for k, (d, _) in AGENTS.items() if (HOME / d).exists()] if a.agent == "auto" else a.agent.split(",")
    bad = [w for w in want if w not in AGENTS]
    if bad: sys.exit("Unknown agent: " + ", ".join(bad) + ". Use: " + ", ".join(AGENTS))
    roots = list(dict.fromkeys(AGENTS[w][1] for w in want)) or [SHARED]
for r in roots:
    d = r / NAME
    if d.resolve() == HERE: print("Already here:", d); continue
    if d.exists():  # keep the old copy, but outside the skills folder so agents do not see it twice
        old = HOME / ".storyboard-motion-edit-old" / time.strftime("%Y%m%d-%H%M%S") / str(roots.index(r)); old.parent.mkdir(parents=True, exist_ok=True); shutil.move(str(d), str(old)); print("Old copy kept in", old)
    shutil.copytree(HERE, d, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")); print("Installed:", d)
if a.setup: sys.exit(sp.run([sys.executable, str(HERE / "scripts/run.py"), "setup"]).returncode)
print("\nRestart your agent, then say: Use storyboard-motion-edit on my video.")
