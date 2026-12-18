import cv2, numpy as np, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from motion import camera

cv2.setNumThreads(2)
H, W = 1920, 1080


def key(img, lo, top, warm):
    # Build a luminance key from the neutral cyc wall, restore skin and fine hair.
    b, g, r = cv2.split(img)
    m = cv2.max(
        cv2.threshold(g, lo, 255, cv2.THRESH_BINARY_INV)[1],
        cv2.threshold(cv2.subtract(r, b), 11, 255, cv2.THRESH_BINARY)[1],
    )
    m[:top] = 0
    ctrs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    matte = np.zeros_like(m)
    cv2.drawContours(
        matte, [c for c in ctrs if cv2.contourArea(c) > 50000], -1, 255, -1
    )
    # chair negative spaces
    neg = cv2.bitwise_and(matte, cv2.bitwise_not(m))
    cs, _ = cv2.findContours(neg, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(
        matte,
        [c for c in cs if cv2.boundingRect(c)[1] > 1040 and cv2.contourArea(c) > 1350],
        -1,
        0,
        -1,
    )
    matte = cv2.medianBlur(matte, 3)
    matte = cv2.erode(matte, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    matte = cv2.GaussianBlur(matte, (7, 7), 1.22)
    if not warm:
        return cv2.merge([b, g, r, matte])
    # mild decontamination near the old neutral wall, warm side key, soft edge light
    rim = cv2.subtract(
        matte, cv2.GaussianBlur(cv2.erode(matte, np.ones((9, 9), "uint8")), (27, 27), 6)
    )
    lut = np.arange(256).astype(float)
    out = []
    for i, c in enumerate([b, g, r]):
        curve = np.interp(
            lut,
            [0, 13, 28, 64, 123, 180, 223, 255],
            [
                [8, 15, 26, 58, 109, 160, 202, 239],
                [6, 12, 25, 62, 123, 178, 224, 252],
                [5, 11, 27, 69, 138, 197, 241, 255],
            ][i],
        )
        t = cv2.LUT(c, curve.astype("uint8"))
        out.append(cv2.addWeighted(t, 1, rim, [0.03, 0.105, 0.21][i], 0))
    return cv2.merge(out + [matte])


import subprocess as sp
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def decoder(file, limit, mask=False):
    fmt = "gray" if mask else "bgr24"
    f = sp.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(file),
            "-an",
            "-frames:v",
            str(limit),
            "-vf",
            "fps=24,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1",
            "-pix_fmt",
            fmt,
            "-f",
            "rawvideo",
            "pipe:1",
        ],
        stdout=sp.PIPE,
    )
    pos = -1

    def read(k):
        nonlocal pos
        while pos < k:
            raw = f.stdout.read(W * H * (1 if mask else 3))
            if len(raw) != W * H * (1 if mask else 3):
                raise ValueError(
                    f"{file} ended before frame {k}. Shorten the last shot."
                )
            pos += 1
        return np.frombuffer(raw, np.uint8).reshape((H, W) if mask else (H, W, 3))

    try:
        yield read
    finally:
        if f.poll() is None:
            f.terminate()
        f.stdout.close()
        try:
            f.wait(3)
        except sp.TimeoutExpired:
            f.kill()
            f.wait()


def background(value, root):
    if value.startswith("#"):
        b, g, r = bytes.fromhex(value[1:])[::-1]
        return np.full((H, W, 3), (b, g, r), np.uint8)
    im = cv2.imread(str(root / value))
    if im is None:
        raise ValueError("Missing plate " + value)
    h, w = im.shape[:2]
    z = max(W / w, H / h)
    return cv2.GaussianBlur(
        cv2.warpAffine(
            im, np.float32([[z, 0, (W - w * z) / 2], [0, z, (H - h * z) / 2]]), (W, H)
        ),
        (0, 0),
        4,
    )


def composite(src, recipe, root, folder, depth):
    from contextlib import ExitStack

    total = 0
    if depth:
        (folder / "masks").mkdir()
    with ExitStack() as stack:
        limit = recipe["shots"][-1]["frames"][1]
        read = stack.enter_context(decoder(src, limit))
        matte = (
            stack.enter_context(decoder(root / recipe["matte"], limit, True))
            if recipe.get("matte")
            else None
        )
        pipe = sp.Popen(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "bgr24",
                "-s",
                "1080x1920",
                "-r",
                "24",
                "-i",
                "pipe:0",
                "-an",
                "-c:v",
                "libx264",
                "-threads",
                "4",
                "-preset",
                "veryfast",
                "-crf",
                "15",
                "-vf",
                "scale=out_color_matrix=bt709,format=yuv420p",
                "-colorspace",
                "bt709",
                "-color_primaries",
                "bt709",
                "-color_trc",
                "bt709",
                str(folder / "base.mp4"),
            ],
            stdin=sp.PIPE,
        )
        try:
            for si, s in enumerate(recipe["shots"]):
                a, b = s["frames"]
                n = b - a
                bg = background(s["plate"], root) if s.get("plate") else None
                z0, z1 = s.get("zoom", [1, 1])
                x, y = s.get("offset", [0, 0])
                print(
                    "Compositing shot", si + 1, "of", len(recipe["shots"]), flush=True
                )
                keys = camera.keys_for_shot(s, n / 24) if "cam" in s or "move" in s else None
                for k in range(a, b):
                    img = read(k)
                    u = (k - a) / max(1, n - 1)
                    def trans_at(kk):
                        # returns affine for fractional frame kk (shot-relative frames)
                        uu = kk / max(1, n - 1)
                        if keys:
                            z, fx, fy, px, py = camera.pose(keys, kk / 24, W, H)
                            tx = fx * (1 - z) + px + x
                            ty = fy * (1 - z) + py + y
                        else:
                            z = z0 + (z1 - z0) * (0.6 * uu + 0.4 * (1 - (1 - uu) ** 4))
                            tx = W * (1 - z) / 2 + x
                            ty = H * (1 - z) / 2 + y
                        if "hair" in s:
                            hair, desired = s["hair"]
                            ty = desired - hair * z - 32 * uu + y if not keys else ty
                        if bg is None:
                            tx = float(np.clip(tx, W * (1 - z), 0))
                            ty = float(np.clip(ty, H * (1 - z), 0))
                        return np.float32([[z, 0, tx], [0, z, ty]]), z
                    trans, zc = trans_at(k - a)
                    if matte:
                        img = cv2.merge([*cv2.split(img), matte(k)])
                    elif depth:
                        img = key(
                            img,
                            s.get("key", recipe.get("key")),
                            s.get("clearTop", 0),
                            recipe.get("warm", False),
                        )
                    interp = cv2.INTER_CUBIC if keys else cv2.INTER_LINEAR
                    fg = cv2.warpAffine(img, trans, (W, H), flags=interp)
                    if keys and not depth and s.get("blur", True):
                        # 180-degree shutter: blend sub-frame poses when the camera moves fast
                        ta, _ = trans_at(k - a - 0.25)
                        tb, _ = trans_at(k - a + 0.25)
                        if np.abs(tb - ta).max() > 1.6 or abs(tb[0, 0] - ta[0, 0]) > 0.006:
                            fa = cv2.warpAffine(img, ta, (W, H), flags=interp)
                            fb = cv2.warpAffine(img, tb, (W, H), flags=interp)
                            fg = cv2.addWeighted(cv2.addWeighted(fa, 0.5, fb, 0.5, 0), 0.5, fg, 0.5, 0)
                    shot = fg[:, :, :3]
                    if depth:
                        m = fg[:, :, 3]
                        if bg is not None:
                            mask = cv2.merge([m] * 3)
                            shot = cv2.add(
                                cv2.multiply(shot, mask, scale=1 / 255),
                                cv2.multiply(bg, cv2.bitwise_not(mask), scale=1 / 255),
                            )
                        mm = np.zeros((960, 540, 4), np.uint8)
                        mm[:, :, 3] = cv2.resize(
                            m, (540, 960), interpolation=cv2.INTER_AREA
                        )
                        if not cv2.imwrite(
                            str(folder / "masks" / f"{total:04d}.png"),
                            mm,
                            [cv2.IMWRITE_PNG_COMPRESSION, 3],
                        ):
                            raise IOError("Mask write failed")
                    if s.get("flash") and k - a < 2:
                        shot = cv2.addWeighted(
                            shot,
                            1.075 if k == a else 1.022,
                            shot,
                            0,
                            6 if k == a else 2,
                        )
                    pipe.stdin.write(shot.tobytes())
                    total += 1
            for _ in range(recipe.get("tail", 0)):
                if depth:
                    import shutil

                    shutil.copyfile(
                        folder / "masks" / f"{total-1:04d}.png",
                        folder / "masks" / f"{total:04d}.png",
                    )
                pipe.stdin.write(shot.tobytes())
                total += 1
        finally:
            pipe.stdin.close()
            code = pipe.wait()
        if code:
            raise RuntimeError("Video encoding failed")
    return total
