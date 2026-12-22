import numpy as np, scipy.signal as sig, scipy.io.wavfile as wav

from motion import sfxpack
from motion.sfx import PEAK as SFX_PEAK


def compose(x, shots, N, folder, music_on, effects, bpm=120):
    fs = 48000
    rng = np.random.default_rng(44)
    l = round(N * fs / 24)
    mix = np.zeros((l, 2))
    hits = np.zeros_like(mix)

    def track(d):
        return np.arange(int(fs * d)) / fs

    def noise(t, lo, hi):
        a = sig.sosfilt(
            sig.butter(2, [lo, hi], btype="bandpass", fs=fs, output="sos"),
            rng.normal(size=len(t)),
        )
        return a / np.std(a)

    sin = lambda x: np.sin(2 * np.pi * x)

    def add(start, arr, amp, pan=0, fx=False):
        n = round(fs * start)
        k = max(0, -n)
        end = min(n + len(arr), l)
        if end <= 0 or n >= l:
            return
        t = arr[k : end - n].copy() * amp
        t[-min(len(t), 120) :] *= np.linspace(1, 0, min(len(t), 120))
        m = hits if fx else mix
        m[max(0, n) : end] += t[:, None] * np.sqrt([1 - pan, 1 + pan])

    def note(a):
        return 440 * 2 ** ((a - 69) / 12)

    def kick(start, amp):
        t = track(0.34)
        a = np.exp(-13 * t) * sin(48 * t - 1.6 * np.exp(-42 * t)) + 0.19 * noise(
            t, 1200, 6400
        ) * np.exp(-185 * t)
        add(start, a, amp)

    def snare(start, amp):
        t = track(0.27)
        a = sin(173 * t - 1 * np.exp(-42 * t)) * np.exp(-25 * t) + 0.75 * noise(
            t, 1100, 8500
        ) * np.exp(-23 * t)
        add(start, a, amp)
        add(start + 0.013, a, 0.25 * amp, -0.36)

    def hat(start, amp, d=42):
        t = track(0.26)
        add(start, noise(t, 5800, 12600) * np.exp(-t * d), amp, 0.32)

    def bass(start, n, d, amp):
        t = track(d)
        f = note(n)
        a = sum(
            sin(f * i * t - 0.07 * i * np.exp(-65 * t)) * np.exp(-t * 6 * i) / i
            for i in range(1, 6)
        )
        add(
            start,
            np.tanh(1.45 * a) * np.minimum(1, 500 * t) * np.minimum(1, (d - t) * 37),
            amp,
        )

    def keys(start, chord, amp, pan, decay):
        t = track(0.96)
        for j, n in enumerate(chord):
            f = note(n)
            v = f * t + 0.001 * f * sin(3.6 * t)
            a = sum(
                sin(i * v + 0.035 * i * np.exp(-15 * t))
                * np.exp(-decay * t * (1 + i * 0.21))
                * (1 if i == 1 else 0.45 / i)
                for i in [1, 2, 3, 5]
            )
            a = a * np.minimum(1, t * 300)
            add(start + 0.006 * j, a, amp, pan)
            add(start + 0.136 + 0.006 * j, a, amp * 0.19, -pan)

    beat = 60 / bpm
    chords = [
        (38, [53, 60, 64, 69]),
        (43, [53, 59, 64, 69]),
        (36, [52, 59, 62, 67]),
        (33, [52, 58, 61, 67]),
    ]
    for bar in range(int(np.ceil(N / (24 * 4 * beat)))):
        base = 0.06 + bar * 4 * beat
        root, chord = chords[bar % 4]
        if bar % 8 == 5:
            limit = 2
        else:
            limit = 4
        for tick in np.arange(0, limit, 0.5):
            ts = base + tick * beat
            if tick % 1 == 0:
                hat(ts, 0.052)
            else:
                hat(ts + 0.012, 0.094, 26 if tick == 3.5 else 51)
            if tick in [0, 2.5] or (tick == 1.5 and bar % 2 == 0):
                kick(ts, 0.98)
            if tick in (1, 3):
                snare(ts + 0.008, 0.46)
        for pos, pitch, d in [
            (0, root, 0.32),
            (0.75, root + 12, 0.1),
            (1.5, root + 7, 0.16),
            (2.5, root, 0.31),
            (3.5, root + 10, 0.13),
        ]:
            if pos < limit:
                bass(base + pos * beat, pitch, d, 0.49)
        for pos in ([0, 0.75, 2.5, 3.25] if bar % 2 == 0 else [0.5, 1.75, 3]):
            if pos < limit:
                keys(base + pos * beat, chord, 0.23, -0.34, 7 if pos == 0 else 14)
        if bar % 8 in (1, 3, 7):
            for pos, ix in [(2.75, 0), (3, 2), (3.5, 1)]:
                keys(base + pos * beat, [chord[ix] + 12], 0.17, 0.5, 7)

    pack, turn = sfxpack.load(), {}

    def sample(kind, at, gain):
        """Place a sound from the pack with its peak on `at`. False when this copy has no pack."""
        got = sfxpack.pick(pack, kind, turn)
        if not got:
            return False
        x, peak = got
        n = round(fs * (at - peak))
        k, end = max(0, -n), min(n + len(x), l)
        if end > max(0, n):
            hits[max(0, n) : end] += x[k : end - n] * gain
        return True

    def whoosh(st, amp, d=0.32):
        if sample("whoosh-big", st, 0.7):
            return
        t = track(d)
        a = (noise(t, 250, 2700) * 0.4 + noise(t, 80, 480)) * (
            np.sin(np.pi * t / d) ** 2
        )
        add(st - d * 0.68, a, amp, 0.23, True)

    def tick(st, amp, mt):
        if sample("click", st, 0.7):
            return
        t = track(0.125)
        add(
            st,
            (noise(t, 900, 6700) * 0.48 + sin(mt * t) + 0.46 * sin(mt * 1.381 * t))
            * np.exp(-65 * t),
            amp,
            -0.08,
            True,
        )

    def pop(st, f, amp):
        if sample("pop", st, 1):
            return
        t = track(0.29)
        add(
            st,
            sin(f * t - 1.8 * np.exp(-39 * t))
            * np.exp(-19 * t)
            * np.minimum(1, t * 600),
            amp,
            0,
            True,
        )

    cursor = 0
    for i, (a, b, scene) in enumerate(shots):
        # whoosh only where the picture really cuts: a source jump, or a card/footage switch.
        # Contiguous word-by-word caption shots (same footage, same background) stay silent.
        if i and (shots[i - 1][0:2][1] != a or shots[i - 1][2].get("bg") != scene.get("bg")):
            whoosh(cursor, 0.06)
        for delay in sorted(
            set(
                round(l["delay"], 2)
                for l in scene["layers"]
                if not l["hidden"] and l["delay"] > 0.06
            )
        ):
            tick(cursor + delay, 0.115, rng.uniform(440, 1140))
        for layer in scene["layers"]:
            if layer["font"] == "Poster" and not layer["hidden"]:
                pop(cursor + layer["delay"], 105 + 40 * (i % 2), 0.28)
        cursor += (b - a) / 24
    for i, nn in enumerate([] if pack else [74, 81]):  # closing chime, only without a pack
        t = track(0.56)
        add(
            max(0, cursor - 0.53) + i * 0.089,
            sin(note(nn) * t) * np.exp(-8 * t) * np.minimum(t * 850, 1),
            0.09,
            -0.25 + i * 0.5,
            True,
        )

    def rms(t):
        return max(0.00001, np.sqrt((t * t).mean()))

    z = []
    for a, b, *_ in shots:
        u = x[2000 * a : 2000 * b].copy()
        if not z or shots[len(z) - 1][1] != a:
            u[:175] *= np.linspace(0, 1, 175)
        if len(z) + 1 == len(shots) or shots[len(z) + 1][0] != b:
            u[-175:] *= np.linspace(1, 0, 175)
        z.append(u)
    voice = np.concatenate(z)
    voice = np.pad(voice, (0, l - len(voice)))
    voice = sig.sosfilt(sig.butter(2, 72, btype="highpass", fs=fs, output="sos"), voice)
    env = np.sqrt(
        np.maximum(0, sig.fftconvolve(voice**2, np.ones(4800) / 4800, mode="same"))
    )
    voice = voice * (0.185 / np.maximum(0.13, env)) ** 0.56
    mix *= np.minimum(np.maximum(0, (l - np.arange(l) - 1400) / (fs * 0.45)), 1)[
        :, None
    ]
    score = mix * (0.044 if music_on else 0) / rms(mix)
    # the same ceiling as the motion pass, so one setting rules every effect in the reel
    sfx = hits * (10 ** (SFX_PEAK / 20) if effects else 0) / max(1e-5, np.abs(hits).max())
    music = score + sfx
    voice = voice * min(4, 0.158 / rms(voice))
    y = voice[:, None] + music
    y = np.tanh(1.13 * y) * 0.887
    wav.write(str(folder / "mix.wav"), fs, (y * 32767).astype("int16"))
    for name, arr in [("Dialogue", voice), ("Music", score), ("Effects", sfx)]:
        wav.write(str(folder / (name + ".wav")), fs, (arr * 0.5).astype("float32"))
