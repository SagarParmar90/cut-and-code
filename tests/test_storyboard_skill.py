"""Packaging checks for skill/storyboard-motion-edit. Uses only the standard library."""
import os, re, subprocess as sp, sys, tempfile, unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skill" / "storyboard-motion-edit"


class StoryboardSkill(unittest.TestCase):
    def test_skill_file_fits_every_agent(self):
        s = (SKILL / "SKILL.md").read_text(encoding="utf-8"); head = s.split("---")[1]
        self.assertIn("name: " + SKILL.name, head)
        d = re.search(r'description: "(.*)"', head)[1]; self.assertLess(len(d), 1024); self.assertNotRegex(d, "[<>]")
        self.assertLess(len(s.encode()), 24000)  # Antigravity cuts longer files

    def test_links_exist(self):
        for f in [SKILL / "SKILL.md", *(SKILL / "references").glob("*.md")]:
            for link in re.findall(r"\]\((?!http)([^)#]+)\)", f.read_text(encoding="utf-8")):
                self.assertTrue((f.parent / link).exists(), f"{f.name}: {link}")

    def test_install_twice_leaves_one_copy(self):
        with tempfile.TemporaryDirectory() as h:
            env = {**os.environ, "HOME": h, "USERPROFILE": h}
            for _ in range(2): sp.run([sys.executable, str(SKILL / "install.py"), "--agent", "codex,antigravity"], env=env, check=True, capture_output=True)
            self.assertEqual([p.name for p in (Path(h) / ".agents/skills").iterdir()], [SKILL.name])


if __name__ == "__main__": unittest.main()
