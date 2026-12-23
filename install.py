"""Install the Cut & Code skill into the coding agents on this computer. Needs only Python 3.10+.

  python3 install.py                     every agent, for your user
  python3 install.py --project DIR       only inside one project folder
  python3 install.py --agent claude      only one: claude, agents or antigravity
  python3 install.py --list              show where it would go

`agents` is the shared Agent Skills folder that Codex, Cursor, Gemini CLI, GitHub Copilot, Antigravity and others read.
"""
import argparse, shutil, sys
from pathlib import Path

NAME = "cut-and-code-styles"
SRC = Path(__file__).resolve().parent / "skill" / NAME
USER = {"claude": ".claude/skills", "agents": ".agents/skills", "antigravity": ".gemini/config/skills"}
PROJECT = {"claude": ".claude/skills", "agents": ".agents/skills"}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--agent", choices=["all", *USER], default="all")
    p.add_argument("--project", type=Path)
    p.add_argument("--list", action="store_true")
    a = p.parse_args()
    table, root = (PROJECT, a.project.resolve()) if a.project else (USER, Path.home())
    if a.project and not a.project.is_dir():
        sys.exit(f"Folder not found: {a.project}")
    if a.agent != "all" and a.agent not in table:
        sys.exit(f"{a.agent} has no project folder of its own. Use --agent agents, it reads that one.")
    for agent in table if a.agent == "all" else [a.agent]:
        dest = root / table[agent] / NAME
        if a.list:
            print(f"{agent:12} {dest}{'  (installed)' if dest.exists() else ''}")
            continue
        if dest.exists():
            if not (dest / "SKILL.md").is_file():
                sys.exit(f"{dest} exists but is not this skill. Move it first.")
            old = dest.with_name(NAME + ".old")  # kept outside the skill list by its missing SKILL.md
            if old.exists():
                shutil.rmtree(old)
            dest.rename(old)
            (old / "SKILL.md").rename(old / "SKILL.old.md")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(SRC, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "originals"))
        # The public copy carries no sounds or reference sheets. An update must not lose the ones this computer has.
        for part, sign in (("assets/sfx", "pack.json"), ("assets/dna-evidence/cut-and-code", "1-type.jpg")):
            kept = dest.with_name(NAME + ".old") / part
            if (kept / sign).is_file() and not (dest / part / sign).is_file():
                shutil.copytree(kept, dest / part, dirs_exist_ok=True)
        print(f"{agent:12} {dest}")
    if not a.list:
        print('\nDone. Restart your agent, then say: "Edit this video with Cut & Code".')


if __name__ == "__main__":
    main()
