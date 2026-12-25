"""Install the Cut & Code skill into your coding agents, then set up everything it needs.

  python3 install.py                 pick the agents that are on this computer, copy the skill, install packages
  python3 install.py --agent claude  only Claude Code     (also: codex, antigravity, cursor, gemini, all)
  python3 install.py --project       copy into ./.agents/skills and ./.claude/skills of the current folder instead
  python3 install.py --no-setup      copy only; the first edit will install the packages then
  python3 install.py --no-model      skip the speech model download (about 460 MB, fetched on first use instead)

Needs only Python 3.10 or newer (tested on 3.10 to 3.13). On Windows type `py -3 install.py`.
"""
import argparse, shutil, subprocess as sp, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "cut-and-code-styles"
HOME = Path.home()
TARGETS = {  # agent -> (folder that shows the agent is installed, skills folder)
    "claude": (HOME / ".claude", HOME / ".claude" / "skills"),
    "codex": (HOME / ".codex", HOME / ".agents" / "skills"),
    "cursor": (HOME / ".cursor", HOME / ".agents" / "skills"),
    "gemini": (HOME / ".gemini", HOME / ".agents" / "skills"),
    "antigravity": (HOME / ".gemini", HOME / ".gemini" / "config" / "skills"),
}
PROJECT = [Path.cwd() / ".agents" / "skills", Path.cwd() / ".claude" / "skills"]


def copy(dest_root):
    dest = dest_root / NAME
    if dest.resolve() == HERE: return dest
    dest_root.mkdir(parents=True, exist_ok=True)
    if dest.exists(): shutil.move(str(dest), str(dest) + ".old")  # never delete someone's copy
    shutil.copytree(HERE, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"))
    print("Installed:", dest)
    return dest


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--agent", default="auto", help="claude, codex, cursor, gemini, antigravity, all or auto")
    p.add_argument("--project", action="store_true")
    p.add_argument("--no-setup", action="store_true")
    p.add_argument("--no-model", action="store_true")
    a = p.parse_args()
    if sys.version_info < (3, 10): sys.exit("Cut & Code needs Python 3.10 or newer (tested on 3.10 to 3.13). This is " + sys.version.split()[0])
    if a.project: roots = PROJECT
    else:
        want = list(TARGETS) if a.agent == "all" else [k for k, (seen, _) in TARGETS.items() if seen.exists()] if a.agent == "auto" else a.agent.split(",")
        bad = [w for w in want if w not in TARGETS]
        if bad: sys.exit("Unknown agent: " + ", ".join(bad))
        roots = []
        for w in want:
            if TARGETS[w][1] not in roots: roots.append(TARGETS[w][1])
        if not roots:
            sys.exit("No coding agent was found in your home folder. Run again with --agent claude, codex, antigravity or all, or copy this folder yourself (see INSTALL.md).")
    last = None
    for r in roots: last = copy(r)
    if a.no_setup: return
    run = (last or HERE) / "scripts" / "run.py"
    sp.check_call([sys.executable, str(run), "doctor" if a.no_model else "setup"])
    print("\nReady. Restart your agent, then say: Edit raw.mp4 with Cut & Code. (No subtitle file is needed.)")


if __name__ == "__main__":
    main()
