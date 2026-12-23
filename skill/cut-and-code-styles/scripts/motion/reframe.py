"""Face-aware 16:9 -> 9:16 reframe (locked-off per window, eased re-centres). Original code.

  python3 reframe.py IN.mp4 OUT.mp4 [--headroom 200] [--hold 2.0]

Why: the engine centre-crops, which loses off-centre speakers. Editors keep a locked frame and only
re-centre when the subject drifts, with a short eased move, never a jittery follow.
Output is 1080x1920, 24 fps, with the source audio. Run before `cc.py build`.
"""
import argparse, subprocess as sp, numpy as np, cv2

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("src"); ap.add_argument("out")
    ap.add_argument("--headroom", default="auto", help="black pixels added on top. auto adds them only when the top of the picture is already black"); ap.add_argument("--hold", type=float, default=2.0)
    ap.add_argument("--bias", type=float, default=0.5, help="where the face sits horizontally in the crop, 0..1")
    ap.add_argument("--prefer", default="speaker", choices=["speaker", "largest", "left", "right"], help="which face to follow when several are visible")
    a = ap.parse_args()
    global args_prefer; args_prefer = a.prefer
    info = sp.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", a.src]).decode().strip().split(",")
    W0, H0 = int(info[0]), int(info[1])
    if W0 / H0 <= 9 / 16 + .02:  # already vertical: normalise size and frame rate, never squeeze it
        sp.check_call(["ffmpeg", "-v", "error", "-y", "-i", a.src, "-vf", "fps=24,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1",
                       "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-b:a", "192k", a.out])
        print({"already_vertical": True}); return
    if a.headroom == "auto":
        top = sp.check_output(["ffmpeg", "-v", "error", "-i", a.src, "-vf", "fps=1,crop=iw:ih/12:0:0,scale=64:4", "-frames:v", "20", "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1"])
        a.headroom = 200 if top and np.frombuffer(top, np.uint8).mean() < 14 else 0
    a.headroom = int(a.headroom); HH = H0 + a.headroom; cw = int(round(HH * 9 / 16 / 2) * 2)
    dec = sp.Popen(["ffmpeg", "-v", "error", "-i", a.src, "-vf", "fps=24", "-f", "rawvideo", "-pix_fmt", "bgr24", "pipe:1"], stdout=sp.PIPE)
    casc = [cv2.CascadeClassifier(cv2.data.haarcascades + n) for n in ("haarcascade_frontalface_default.xml", "haarcascade_profileface.xml")]
    n = 0; dets = []; grays = []; seams = []
    # pass 1: detect faces (every 4th frame, half size), keep a small grey copy for speaker activity + split-screen seams
    import tempfile, os
    store = tempfile.NamedTemporaryFile(delete=False, suffix=".raw"); sz = W0 * H0 * 3
    while True:
        buf = dec.stdout.read(sz)
        if len(buf) < sz: break
        store.write(buf)
        if n % 4 == 0:
            fr = np.frombuffer(buf, np.uint8).reshape(H0, W0, 3)
            g = cv2.equalizeHist(cv2.cvtColor(cv2.resize(fr, (W0 // 2, H0 // 2)), cv2.COLOR_BGR2GRAY))
            faces = []
            for c in casc:
                for (x, y, w, h) in c.detectMultiScale(g, 1.1, 5, minSize=(H0 // 14, H0 // 14)):
                    cx = (x + w / 2) * 2
                    if all(abs(cx - f[0]) > w for f in faces): faces.append((cx, y * 2, w * 2, h * 2))
            dets.append((n, faces)); grays.append(cv2.resize(g, (W0 // 4, H0 // 4)))
            # split-screen seam: a column whose left/right neighbours differ far more than anywhere else
            col = np.abs(np.diff(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY).astype(np.int16)[::4], axis=1)).mean(0)
            mid = slice(int(W0 * .3), int(W0 * .7)); k = int(np.argmax(col[mid])) + int(W0 * .3)
            xs_f = sorted(f[0] for f in faces)
            two = len(xs_f) >= 2 and xs_f[0] < k < xs_f[-1]   # a split screen shows a face on each side of the seam
            seams.append(k if two and col[k] > 6 * (np.median(col) + 1) else None)
        n += 1
    store.close(); dec.wait()
    # seam per frame: majority over ~1 s of samples (split screens come and go between shots)
    sidx = np.array([k for k, _ in dets]); seam_f = np.full(n, -1)
    for j, (k, _) in enumerate(dets):
        win = [x for x in seams[max(0, j - 3):j + 4] if x is not None]
        if len(win) >= 4: seam_f[k:k + 4] = int(np.median(win)) + 1
    seam = int(np.median(seam_f[seam_f > 0])) if (seam_f > 0).any() else None
    # active speaker: per detection, mouth-region motion vs the previous sample; track by x cluster
    def activity(i, f):
        if i == 0: return 0.0
        x, y, w, h = [int(v / 4) for v in f]; x0 = max(0, x - w // 2); y0 = y + int(h * .62)
        a1 = grays[i][y0:y0 + h // 2, x0:x0 + w]; a0 = grays[i - 1][y0:y0 + h // 2, x0:x0 + w]
        return float(np.abs(a1.astype(np.int16) - a0).mean()) if a1.size and a1.shape == a0.shape else 0.0
    pick = []
    for i, (k, faces) in enumerate(dets):
        if args_prefer == "largest" or len(faces) < 2: f = max(faces, key=lambda f: f[2]) if faces else None
        elif args_prefer in ("left", "right"): f = sorted(faces)[0 if args_prefer == "left" else -1]
        else: f = max(faces, key=lambda f: activity(i, f) + 1e-3 * f[2])
        pick.append((k, f))
    xs = np.array([np.nan if f is None else f[0] for _, f in pick]); idx = np.array([k for k, _ in pick])
    # smooth speaker choice: median over ~1.5 s so one noisy sample can't flip the frame
    if len(xs) > 9:
        from scipy.ndimage import median_filter
        ok = ~np.isnan(xs); xs[ok] = median_filter(xs[ok], size=9, mode="nearest")
    good = ~np.isnan(xs)
    full = np.interp(np.arange(n), idx[good], xs[good]) if good.any() else np.full(n, W0 / 2)
    # locked windows: median per hold window, re-centre only if it moved > 12% of crop width
    win = int(a.hold * 24); target = np.zeros(n); cur = None
    for s in range(0, n, win):
        m = float(np.median(full[s:s + win]))
        if cur is None or abs(m - cur) > 0.12 * cw: cur = m
        target[s:s + win] = cur
    # ease between targets over 10 frames
    path = target.copy(); k = 0
    for i in range(1, n):
        if target[i] != target[i - 1]:
            a0, a1 = target[i - 1], target[i]
            for j in range(10):
                if i + j < n: u = (j + 1) / 10; e = 1 - (1 - u) ** 3; path[i + j] = a0 + (a1 - a0) * e
    left = np.clip(path - cw * a.bias, 0, W0 - cw)
    for i in range(n):  # keep the crop inside the panel that holds the subject
        sm = seam_f[i]
        if sm > 0:
            left[i] = np.clip(left[i], sm, W0 - cw) if path[i] >= sm else np.clip(left[i], 0, max(0, sm - cw))
    left = left.astype(int)
    enc = sp.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "1080x1920", "-r", "24", "-i", "pipe:0", "-i", a.src,
                    "-map", "0:v", "-map", "1:a:0?", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-b:a", "192k", "-shortest", a.out], stdin=sp.PIPE)
    with open(store.name, "rb") as f:
        for i in range(n):
            fr = np.frombuffer(f.read(sz), np.uint8).reshape(H0, W0, 3)
            if a.headroom: fr = cv2.copyMakeBorder(fr, a.headroom, 0, 0, 0, cv2.BORDER_CONSTANT, value=0)
            crop = fr[:, left[i]:left[i] + cw]
            enc.stdin.write(cv2.resize(crop, (1080, 1920), interpolation=cv2.INTER_LANCZOS4).tobytes())
    enc.stdin.close(); enc.wait(); os.unlink(store.name)
    print({"frames": n, "crop_w": cw, "headroom": a.headroom, "recentres": int((np.diff(target) != 0).sum()), "split_screen_seam": seam})

if __name__ == "__main__":
    main()
