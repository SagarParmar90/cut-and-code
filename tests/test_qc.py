"""Broken-file tests for `motion qc`: one good reel, then one broken file per check that must fail that check and no other.

Run: python3 -m unittest discover tests   (needs ffmpeg and Chrome, no speech model)"""
import contextlib, copy, io, json, subprocess as sp, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1] / "skill" / "cut-and-code-styles"
sys.path.insert(0, str(ROOT / "scripts"))
sys.dont_write_bytecode = True
from motion import craft, prep, qc, zones  # noqa: E402

SECONDS = 9
WORDS = [{"w": f"word{i}", "s": round(.5 + i * .5, 2), "e": round(.9 + i * .5, 2)} for i in range(16)]
FACE = (340.0, 300.0, 400.0, 500.0)  # x, y, w, h of the pretend face
TEXT = {"type": "text", "t": [1, 4], "text": "in the zone", "size": 90, "x": 540, "y": 1000, "in": "pop-oversize", "out": "accel-up"}


def ff(*a):
    sp.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], check=True)


class BrokenFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._t = tempfile.TemporaryDirectory(); cls.d = d = Path(cls._t.name)
        # a voice-like sound: noise that comes and goes, at the level of a finished reel
        ff("-f", "lavfi", "-i", f"anoisesrc=d={SECONDS}:c=pink:r=48000:seed=7", "-af", "volume='0.35+0.65*abs(sin(2.3*t)*sin(5.1*t))':eval=frame,loudnorm=I=-14:TP=-2,volume=1.2dB,aresample=48000", "-ac", "2", d / "voice.wav")
        ff("-f", "lavfi", "-i", f"testsrc2=s=1080x1920:r=24:d={SECONDS}", "-i", d / "voice.wav", *cls.enc(), d / "source.mp4")
        (d / "project.json").write_text(json.dumps({"duration": SECONDS, "scenes": [{"duration": SECONDS, "name": "a"}]}))
        cls.motion = {"fps": 24, "elements": [TEXT], "captions": {"style": "pop", "y": 1200, "words": WORDS}}

    @classmethod
    def tearDownClass(cls):
        cls._t.cleanup()

    @staticmethod
    def enc(rate="48000"):
        return ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", rate]

    def make(self, name, *args):
        out = self.d / name; ff("-i", self.d / "source.mp4", *args, *([] if "-c" in args else self.enc()), out); return out

    def qc(self, video=None, motion=None, heard=None, language="en", face=FACE):
        """{check: (result, detail)}. The speech model and the face finder are replaced, everything else is real."""
        (self.d / "motion.json").write_text(json.dumps(motion or self.motion))

        def hear(x, lang=None, script="roman", found=None):
            found["language"] = language; return copy.deepcopy(WORDS if heard is None else heard)
        with mock.patch.object(prep, "hear", hear), mock.patch.object(prep, "speech", lambda x: [(0, SECONDS)]), mock.patch.object(prep, "settle", lambda w, *a: w), \
             mock.patch.object(craft, "find_faces", lambda v, ts: [(t, face) for t in ts] if face else []), contextlib.redirect_stdout(io.StringIO()):
            self.code = qc.run(self.d, video or self.d / "source.mp4")
        rep = json.loads((self.d / "qc.json").read_text()); self.assertTrue((self.d / "qc.md").is_file())
        return {c["check"]: (c["result"], c["detail"]) for c in rep["checks"]}

    def only(self, broken, r):
        self.assertEqual({k: v[1] for k, v in r.items() if v[0] == "FAIL"}, {broken: r[broken][1]}); self.assertEqual(self.code, 1)

    def test_a_good_reel_passes_everything(self):
        r = self.qc(); self.assertEqual({k: v for k, v in r.items() if v[0] != "PASS"}, {}); self.assertEqual((len(r), self.code), (8, 0))

    def test_a_cut_short_reel(self):
        self.only("Duration", self.qc(self.make("short.mp4", "-t", "8")))

    def test_sound_that_runs_past_the_picture(self):
        r = self.qc(self.make("late.mp4", "-af", "apad=pad_dur=1")); self.only("Duration", r); self.assertIn("past the picture", r["Duration"][1])

    def test_sound_that_stops_early(self):
        r = self.qc(self.make("early.mp4", "-af", "atrim=0:8.2")); self.only("Duration", r); self.assertIn("before the picture", r["Duration"][1])

    def test_wrong_format(self):
        for name, args, says in (("fps", ["-r", "30"], "30 fps"), ("size", ["-vf", "scale=720:1280"], "720x1280"), ("mono", ["-ac", "1", "-af", "pan=mono|c0=c0,volume=2.5dB,alimiter=limit=0.7:level=0"], "1 channel")):
            with self.subTest(name):
                r = self.qc(self.make(name + ".mp4", *args)); self.only("Format", r); self.assertIn(says, r["Format"][1])
        out = self.d / "rate.mp4"; ff("-i", self.d / "source.mp4", *self.enc("44100"), out); r = self.qc(out); self.only("Format", r); self.assertIn("44100", r["Format"][1])

    def test_the_project_frame_rate_is_the_standard(self):
        r = self.qc(self.make("thirty.mp4", "-r", "30"), {**self.motion, "fps": 30}); self.assertEqual(r["Format"][0], "PASS", r["Format"][1])

    def test_black_frames_but_not_an_ink_scene(self):
        paint = lambda c, a, b: f"drawbox=c={c}:t=fill:enable='between(t,{a},{b})'"
        self.only("Black frames", self.qc(self.make("black.mp4", "-vf", paint("black", 4, 4.2))))
        self.assertEqual(self.qc(self.make("ink.mp4", "-vf", paint("0x0D0D0D", 4, 5)))["Black frames"][0], "PASS")

    def test_too_loud_and_too_quiet(self):
        for db in (-6, 3):
            with self.subTest(db): self.only("Loudness", self.qc(self.make(f"v{db}.mp4", "-af", f"volume={db}dB")))

    def test_late_captions(self):
        late = [{**w, "s": round(w["s"] - .3, 2), "e": round(w["e"] - .3, 2)} for w in WORDS]; self.only("Caption sync", self.qc(heard=late))

    def test_few_recognised_words_fail_in_english_only(self):
        few = [w if i % 4 == 0 else {**w, "w": "zzzz"} for i, w in enumerate(WORDS)]
        self.only("Caption sync", self.qc(heard=few)); r = self.qc(heard=few, language="hi")
        self.assertEqual((r["Caption sync"][0], self.code), ("NOT CHECKED", 2))

    def test_shifted_sound(self):
        r = self.qc(self.make("shift.mp4", "-af", "adelay=125:all=1,atrim=0:9")); self.only("Sound offset", r); self.assertIn("3.0 frames", r["Sound offset"][1])

    def test_words_outside_the_safe_zone(self):
        for name, change, edge in (("low", {"y": 1530}, "bottom"), ("high", {"y": 240}, "top"), ("wide", {"x": 200}, "left"), ("turned", {"y": 1400, "rot": 60}, "bottom")):
            with self.subTest(name):
                r = self.qc(motion={**self.motion, "elements": [{**TEXT, **change}]}, face=(900.0, 300.0, 60.0, 80.0)); self.only("Safe zones", r); self.assertIn(edge + " edge", r["Safe zones"][1])

    def test_end_card_and_sliding_rows_are_no_false_alarm(self):
        els = [{"type": "rank", "t": [1, 6], "y": 700, "items": [{"label": "First", "at": 1.2}, {"label": "Second", "at": 2.4}]}, {"type": "endcard", "t": [7, 9], "line": "Automation win"}]
        r = self.qc(motion={**self.motion, "elements": els}, face=(900.0, 300.0, 60.0, 80.0)); self.assertEqual(r["Safe zones"][0], "PASS", r["Safe zones"][1])

    def test_a_card_over_the_face_and_one_behind_it(self):
        card = {"type": "prompt", "t": [1, 4], "x": 120, "y": 400, "w": 840, "h": 340, "title": "prompt", "lines": [{"text": "over the face", "at": 1.3, "cps": 16}]}
        self.only("Face coverage", self.qc(motion={**self.motion, "elements": [card]}))
        self.assertEqual(self.qc(motion={**self.motion, "elements": [{**card, "behind": True}]})["Face coverage"][0], "PASS")

    def test_no_face_is_never_a_pass(self):
        r = self.qc(face=None); self.assertEqual((r["Face coverage"][0], self.code), ("NOT CHECKED", 2))

    def test_a_file_from_an_older_revision_is_refused(self):
        old = self.d / "exports" / "motion-20260101-000000-000000000000"; old.mkdir(parents=True); (old / "reel.mp4").write_bytes((self.d / "source.mp4").read_bytes())
        with self.assertRaisesRegex(ValueError, "revision"): self.qc(old / "reel.mp4")


if __name__ == "__main__":
    unittest.main()
