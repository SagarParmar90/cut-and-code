"""Person matte for text-behind-subject, via Robust Video Matting (RVM, GPL-3.0) run as a separate model.

  python3 matte.py IN.mp4 OUT_matte.mp4 --model rvm_mobilenetv3_fp32.onnx [--work 540]

The model is NOT bundled (GPL-3.0). Download once from the RVM GitHub releases:
  https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx
Needs `pip install onnxruntime`. Output is a white-person/black-background grayscale video with the input's
framing and length: pass it as top-level "matte" in edit.json, then layers with "behind": true sit behind the
speaker. Only this wrapper (original code) ships with the skill; the model runs as an external program/file.
"""
import argparse, subprocess as sp, numpy as np, cv2

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("src"); ap.add_argument("out"); ap.add_argument("--model", required=True)
    ap.add_argument("--work", type=int, default=540, help="inference width (540 is a good CPU trade-off)")
    a = ap.parse_args()
    import onnxruntime as ort
    s = ort.InferenceSession(a.model, providers=ort.get_available_providers())
    info = sp.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate", "-of", "csv=p=0", a.src]).decode().strip().split(",")
    W, H = int(info[0]), int(info[1]); fr = info[2]
    w = a.work; h = int(round(H * w / W / 2) * 2)
    dec = sp.Popen(["ffmpeg", "-v", "error", "-i", a.src, "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"], stdout=sp.PIPE)
    enc = sp.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-r", fr, "-i", "pipe:0",
                    "-vf", f"scale={W}:{H}:flags=bicubic", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", a.out], stdin=sp.PIPE)
    rec = [np.zeros((1, 1, 1, 1), np.float32)] * 4; ds = np.array([min(1.0, 0.5 * 540 / w)], np.float32); n = 0
    while True:
        buf = dec.stdout.read(w * h * 3)
        if len(buf) < w * h * 3: break
        x = np.frombuffer(buf, np.uint8).reshape(h, w, 3).transpose(2, 0, 1)[None].astype(np.float32) / 255
        fgr, pha, *rec = s.run(None, {"src": x, "r1i": rec[0], "r2i": rec[1], "r3i": rec[2], "r4i": rec[3], "downsample_ratio": ds})
        enc.stdin.write((np.clip(pha[0, 0], 0, 1) * 255).astype(np.uint8).tobytes()); n += 1
    enc.stdin.close(); enc.wait(); dec.wait(); print({"frames": n})

if __name__ == "__main__":
    main()
