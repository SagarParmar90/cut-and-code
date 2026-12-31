"""Plain helpers for agents: the activity log and safe single-layer edits of motion.json."""
import json, os, time
from pathlib import Path


def note(project_dir, by, text, at=None, el=None):
    row = {**({"el": el} if el else {}), "ts": round(time.time(), 2), "by": str(by)[:40], "text": str(text)[:300], **({"at": round(at, 2)} if at is not None else {})}
    with open(Path(project_dir) / "activity.jsonl", "a", encoding="utf-8") as f: f.write(json.dumps(row, ensure_ascii=False) + "\n")


def edit_layers(motion_path, change):
    """Read, change and save a plan as one step, so agents working at the same time never lose each other's layers."""
    lock = motion_path.with_suffix(".lock")
    for _ in range(200):
        try: os.close(os.open(lock, os.O_CREAT | os.O_EXCL)); break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > 10: lock.unlink()  # left behind by a program that died
            except FileNotFoundError: pass
            time.sleep(.05)
    else: raise SystemExit("Another program is holding the plan file. Try again.")
    try:
        m = json.loads(motion_path.read_text(encoding="utf-8")); out = change(m)
        tmp = motion_path.with_suffix(".tmp"); tmp.write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8"); os.replace(tmp, motion_path)
        return out
    finally: lock.unlink(missing_ok=True)


def activity(project_dir, last=200):
    f = Path(project_dir) / "activity.jsonl"; out = []
    if f.is_file():
        for line in f.read_text(encoding="utf-8").splitlines()[-last:]:
            try: out.append(json.loads(line))
            except ValueError: continue  # a half-written line from an agent
    return out
