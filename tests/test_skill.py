"""Regression tests for bugs found in the v4 audit. Run: python3 -m unittest discover tests   (needs ffmpeg)"""
import json, re, subprocess as sp, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "skill" / "cut-and-code-styles"
sys.path.insert(0, str(ROOT / "scripts"))
sys.dont_write_bytecode = True
from motion import cli, craft  # noqa: E402
import styles  # noqa: E402

LINE = "Most people quit in month two because the graph looks flat but it doubles every single year".split()


def timed(words, start=.3, step=.35):
    return [{"w": w, "s": round(start + i * step, 3), "e": round(start + i * step + .28, 3)} for i, w in enumerate(words)]


def cc(cwd, *args):
    return sp.run([sys.executable, str(ROOT / "scripts" / "cc.py"), *map(str, args)], cwd=cwd, capture_output=True, text=True)


class Case(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name)

    def tearDown(self):
        self._t.cleanup()

    def words(self, w, name="w.json"):
        (self.d / name).write_text(json.dumps(w, ensure_ascii=False), encoding="utf-8")
        return name

    def json(self, name):
        return json.loads((self.d / name).read_text(encoding="utf-8"))


class Words(Case):
    def test_hindi_words_survive_the_rough_cut(self):
        n = self.words(timed("मैं आज आपको एक नया तरीका बताने वाला हूँ दोस्तों".split()))
        r = cc(self.d, "motion", "roughcut", "--words", n, "--out", "cut")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.json("cut/words.json")), 10)

    def test_srt_and_wrapped_words_load(self):
        (self.d / "a.srt").write_text("1\n00:00:00,300 --> 00:00:01,500\nhello big world\n", encoding="utf-8")
        self.assertEqual([w["w"] for w in cli.load_words(self.d / "a.srt")], ["hello", "big", "world"])
        self.assertEqual(len(cli.load_words(self.d / self.words({"words": timed(LINE)}))), len(LINE))

    def test_words_follow_the_cut(self):
        out = cli.to_output_times([{"w": "a", "s": 1.0, "e": 1.2}, {"w": "gone", "s": 3.0, "e": 3.2}, {"w": "b", "s": 5.0, "e": 5.2}], {"shots": [{"frames": [12, 48]}, {"frames": [96, 144]}]})
        self.assertEqual([(w["w"], w["s"]) for w in out], [("a", .5), ("b", 2.5)])


class Plan(Case):
    def test_every_style_plans_without_double_captions_or_drift(self):
        w = timed(LINE)
        for x in w[8:]:
            x["s"] += 2; x["e"] += 2  # a pause that dna plan tightens
        n = self.words(w)
        for s in styles.catalog():
            with self.subTest(s["id"]):
                out = s["id"]
                r = cc(self.d, "dna", "plan", "--style", out, "--words", n, "--out", out)
                self.assertEqual(r.returncode, 0, r.stderr)
                r = cc(self.d, "motion", "plan", "--style", out, "--words", f"{out}/words.json", "--edit", f"{out}/edit.json", "--out", f"{out}/motion.json", "--camera")
                self.assertEqual(r.returncode, 0, r.stderr)
                edit, m = self.json(f"{out}/edit.json"), self.json(f"{out}/motion.json")
                loose = [l for x in edit["shots"] if x.get("shade", 0) < .9 for l in x.get("layers", []) if l.get("kind", "text") == "text" and "image" not in l]
                self.assertEqual(loose, [])
                self.assertLessEqual(m["captions"]["words"][-1]["s"], cli.shot_table(edit)[-1][1])

    def test_raw_words_on_a_cut_edit_are_refused(self):
        self.words(timed(LINE)); (self.d / "e.json").write_text(json.dumps({"shots": [{"frames": [0, 48]}]}))
        r = cc(self.d, "motion", "plan", "--style", "podcast", "--words", "w.json", "--edit", "e.json", "--out", "m.json")
        self.assertIn("drift", r.stderr)


class Craft(unittest.TestCase):
    cap = {"words": timed(LINE * 3), "hero": ["doubles"], "y": 1360, "size": 90}

    def issues(self, els, dur=20, **kw):
        return " | ".join(craft.check({"elements": els, "captions": self.cap}, dur, **kw)[0])

    def test_title_and_captions_alone_fail(self):
        self.assertIn("subtitle file", self.issues([{"type": "title", "t": [0, 3], "lines": [{"text": "Hi"}], "why": "hook"}]))

    def test_broken_elements_fail(self):
        said = self.issues([{"type": "nonsense", "t": [1, 2]}, {"type": "arrow", "t": [1, 2]}, {"type": "stat", "t": [50, 52], "from": 0, "to": 9, "why": "x"},
                            {"type": "text", "t": [4, 6], "text": "One big line", "y": 700, "why": "x"}, {"type": "text", "t": [4, 6], "text": "Another line", "y": 720, "why": "x"}])
        for part in ("unknown type", "missing from, to", "after the reel ends", "cover each other"):
            self.assertIn(part, said)

    def test_text_on_the_face_fails_unless_behind(self):
        el = {"type": "text", "t": [1, 3], "text": "RIGHT HERE", "y": 700, "size": 160, "why": "x"}
        face = [(2.0, (380, 480, 320, 400))]
        self.assertIn("covers the speaker's face", self.issues([el], faces=face))
        self.assertNotIn("covers the speaker's face", self.issues([{**el, "behind": True}], faces=face))


    def test_captions_behind_do_not_collide_with_graphics(self):
        el = {"type": "steps", "t": [1, 9], "y": 1100, "h": 400, "title": "x", "items": [{"label": "a", "at": 1}], "why": "x"}
        self.assertIn("captions run through it", self.issues([el]))
        both = craft.check({"elements": [el], "captions": {**self.cap, "behind": True}}, 20)[0]
        self.assertNotIn("captions run through it", " | ".join(both))


class HouseLook(Case):
    def test_it_is_the_default_and_directs_a_first_draft(self):
        self.words(timed(LINE * 3)); (self.d / "e.json").write_text(json.dumps({"shots": [{"frames": [0, 200]}, {"frames": [200, 420]}]}))
        r = cc(self.d, "motion", "plan", "--words", "w.json", "--edit", "e.json", "--out", "m.json", "--hero", "looks,doubles")
        self.assertEqual(r.returncode, 0, r.stderr)
        m = self.json("m.json")
        self.assertEqual((m["style"], m["theme"]["accent"].upper(), m["captions"]["preset"]), ("cut-and-code", "#D4F542", "lockup"))
        self.assertTrue({"giant", "endcard"} <= {e["type"] for e in m["elements"]})

    def test_strobing_is_refused(self):
        flash = [{"type": "look", "kind": "invert", "t": [1 + i * .2, 1.1 + i * .2], "why": "x"} for i in range(5)]
        said = " | ".join(craft.check({"elements": flash, "captions": Craft.cap}, 20)[0])
        self.assertIn("flash", said)


class Sounds(Case):
    def test_pack_sounds_peak_on_the_movement(self):
        import numpy as np
        from motion import sfx, sfxpack
        from scipy.io import wavfile
        lib = self.d / "lib"; lib.mkdir(); x = np.zeros(48000); x[14400:14500] = .5  # a click 0.3 s in
        wavfile.write(lib / "a.wav", 48000, (x * 32767).astype(np.int16))
        sfxpack.build([{"kind": "whoosh", "src": "a.wav", "to": .9}], lib, self.d / "pack")
        pack, real = sfxpack.load(str(self.d / "pack")), sfxpack.load
        try:
            sfxpack.load = lambda *a: pack
            self.assertEqual(sfx.render([{"t": 1.0, "kind": "whoosh", "gain": 1, "land": .1}], 3, self.d / "o.wav"), "pack")
        finally:
            sfxpack.load = real
        self.assertAlmostEqual(abs(wavfile.read(self.d / "o.wav")[1][:, 0].astype(float)).argmax() / 48000, 1.1, 1)

    def test_no_pack_means_silence_not_generated_sounds(self):
        import numpy as np
        from motion import sfx, sfxpack
        from scipy.io import wavfile
        real, sfxpack.load = sfxpack.load, lambda *a: {}
        try:
            self.assertEqual(sfx.render([{"t": 1.0, "kind": "whoosh", "gain": 1}], 2, self.d / "o.wav", stand_ins=False), "none")
        finally:
            sfxpack.load = real
        self.assertEqual(int(np.abs(wavfile.read(self.d / "o.wav")[1]).max()), 0)

    def test_big_sounds_do_not_pile_up(self):
        from motion import sfx
        ev = sfx.events_from({"elements": [{"type": "cutzoom", "t": [1, 1.4], "at": 1.2}, {"type": "field", "t": [1.2, 3]}, {"type": "text", "t": [1.1, 2]}]})
        self.assertEqual([e["kind"] for e in ev], ["whoosh-big"])


class Level(Case):
    def test_effects_never_pass_the_ceiling(self):
        import numpy as np
        from motion import render
        from scipy.io import wavfile
        wavfile.write(self.d / "fx.wav", 48000, (np.sin(np.arange(96000) / 9) * 9000).astype(np.int16).repeat(2).reshape(-1, 2))  # stereo, like the real track
        for peak in (-22.0, -45.0):
            f = self.d / "v.mp4"  # a silent voice, so all that is left is the effects
            sp.check_call(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=s=64x64:r=24:d=2", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "2", "-c:a", "aac", str(f)])
            render.level(f, -14.0, self.d / "fx.wav", peak)
            raw = sp.check_output(["ffmpeg", "-v", "error", "-i", str(f), "-f", "f32le", "-"])
            self.assertAlmostEqual(20 * np.log10(np.abs(np.frombuffer(raw, np.float32)).max()), peak, delta=1.5)


class Layers(Case):
    def setUp(self):
        super().setUp()
        w = self.d / "work" / "t"; w.mkdir(parents=True)
        (w / "project.json").write_text("{}"); (w / "motion.json").write_text('{"elements": []}')

    def layer(self, *a):
        return cc(self.d, "motion", "layer", "t", *a)

    def test_add_change_remove_and_log(self):
        e = {"type": "giant", "t": [1, 2], "text": "hey", "y": 450, "why": "the promise"}
        self.assertEqual(self.layer("add", json.dumps(e), "--by", "Ann").returncode, 0)
        self.assertEqual(self.layer("set", "1", '{"text": "you"}').returncode, 0)
        self.assertEqual(self.json("work/t/motion.json")["elements"][0]["text"], "you")
        log = [json.loads(x) for x in (self.d / "work/t/activity.jsonl").read_text().splitlines()]
        self.assertEqual((log[0]["by"], log[0]["el"]["type"]), ("Ann", "giant"))
        self.assertEqual(self.layer("remove", "1").returncode, 0)
        self.assertEqual(self.json("work/t/motion.json")["elements"], [])

    def test_bad_layers_are_refused_and_leave_the_file_alone(self):
        for bad in ('{"type": "nope", "t": [0, 1]}', '{"type": "giant", "t": [0, 1], "text": "x", "y": 400}', '{"type": "giant"}', "not json"):
            r = self.layer("add", bad)
            self.assertNotEqual(r.returncode, 0, bad); self.assertNotIn("Traceback", r.stderr)
        self.assertNotEqual(self.layer("remove", "7").returncode, 0)
        self.assertEqual(self.json("work/t/motion.json")["elements"], [])

    def test_agents_working_at_once_lose_nothing(self):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(6) as ex:
            rs = list(ex.map(lambda i: self.layer("add", json.dumps({"type": "burst", "t": [i, i + .5], "x": 540, "y": 900}), "--by", f"A{i}"), range(6)))
        self.assertEqual([r.returncode for r in rs], [0] * 6, rs[0].stderr)
        self.assertEqual(len(self.json("work/t/motion.json")["elements"]), 6)


class Build(Case):
    def test_studio_project_from_a_chat_plan(self):
        """Edit that runs past the file, a speaker card, and Studio serving only with its token."""
        sp.check_call(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=540x960:r=24:d=2", "-f", "lavfi", "-i", "sine=d=2", "-shortest", str(self.d / "raw.mp4")])
        plan = {"edit": {"shots": [{"frames": [0, 24]}, {"frames": [24, 52], "layout": {"card": [60, 250, 960, 600]}}]}, "motion": {"elements": []}}
        (self.d / "plan.json").write_text(json.dumps(plan)); self.words(timed(["one", "two", "three"]))
        p = sp.Popen([sys.executable, str(ROOT / "scripts" / "cc.py"), "studio", "--video", "raw.mp4", "--words", "w.json", "--plan", "plan.json", "--name", "t", "--no-open"], cwd=self.d, stdout=sp.PIPE, stderr=sp.PIPE, text=True)
        try:
            url = next((json.loads(l)["editor"] for l in p.stdout if l.startswith('{"editor"')), None)
            self.assertIsNotNone(url, "Studio did not start")
            from urllib.request import urlopen
            from urllib.error import HTTPError
            data = json.load(urlopen(url.replace("/?", "/motion?")))
            self.assertEqual(len(data["motion"]["captions"]["words"]), 3)
            self.assertAlmostEqual(data["duration"], 52 / 24, 2)
            with self.assertRaises(HTTPError):
                urlopen(re.sub(r"k=.*", "k=wrong", url))
        finally:
            p.terminate(); p.communicate()


if __name__ == "__main__":
    unittest.main()
