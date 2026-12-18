"""Make a visual reference board and report likely hard cuts, not semantic judgments."""

from pathlib import Path
import subprocess as sp
import studio as st


def analyze(src, out):
    import cv2, numpy as np

    cv2.setNumThreads(1)
    info = st.probe(src)
    v = next(i for i in info["streams"] if i["codec_type"] == "video")
    duration = float(info["format"]["duration"])
    check = st.check
    check(not out.exists(), "Choose a fresh analysis folder")
    out.mkdir(parents=True)
    w, h = 240, 224
    # Preserve rotation and proportions in a fixed-size cell.
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(src),
        "-vf",
        f"fps=8,scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black",
        "-an",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "pipe:1",
    ]
    board = np.zeros((h * 4, w * 5, 3), np.uint8)
    prev = None
    cuts = []
    n = 0
    last = -1
    with sp.Popen(cmd, stdout=sp.PIPE) as stream:
        while True:
            buf = stream.stdout.read(w * h * 3)
            if not buf:
                break
            img = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            small = cv2.resize(img, (60, 56))
            if prev is not None:
                change = float(cv2.absdiff(prev, small).mean())
                if change > 15 and (not cuts or n / 8 - cuts[-1] >= 0.25):
                    cuts.append(n / 8)
            prev = small
            slot = min(19, int(20 * n / (8 * duration)))
            if last != slot:
                last = slot
                x, y = slot % 5 * w, slot // 5 * h
                cell = board[y : y + h, x : x + w]
                cell[:] = img
                for thickness, color in [(3, (0, 0, 0)), (1, (255, 255, 255))]:
                    cv2.putText(
                        cell,
                        f"{n/8:.2f}s",
                        (5, 18),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.46,
                        color,
                        thickness,
                        cv2.LINE_AA,
                    )
            n += 1
        if stream.wait() != 0 or not n:
            raise ValueError("Unable to sample source")
    if not cv2.imwrite(str(out / "frames.jpg"), board):
        raise IOError("Unable to write frame grid")
    details = dict(
        seconds=duration,
        encoded=[v["width"], v["height"]],
        rate=v["avg_frame_rate"],
        possible_changes_seconds=cuts,
        audio=any(i["codec_type"] == "audio" for i in info["streams"]),
    )
    st.write(out / "analysis.json", details)
    return details
