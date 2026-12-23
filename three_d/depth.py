"""Depth maps for a picture or every frame of a clip, with Depth Anything V2 small. Runs on the processor.

  python three_d/depth.py picture.png depth.png
  python three_d/depth.py clip.mp4 depth.npy
"""
import hashlib, os, sys, urllib.request
import _path  # noqa: F401
import studio_config as cfg
import cv2
import numpy as np

URL = "https://github.com/fabio-sim/Depth-Anything-ONNX/releases/download/v2.0.0/depth_anything_v2_vits.onnx"
SHA = "d2b11a11c1d4a12b47608fa65a17ee9a4c605b55ee1730c8e3b526304f2562be"


def session():
    import onnxruntime as ort
    path = os.path.join(cfg.folder("models"), "depth_anything_v2_vits.onnx")
    if not os.path.exists(path):
        print("downloading the depth model (99 MB)")
        urllib.request.urlretrieve(URL, path + ".part")
        if hashlib.sha256(open(path + ".part", "rb").read()).hexdigest() != SHA:
            os.remove(path + ".part")
            raise SystemExit("the depth model did not match its checksum, so it was not used")
        os.replace(path + ".part", path)
    return ort.InferenceSession(path, providers=["CPUExecutionProvider"])


def depth(s, bgr):
    x = cv2.resize(bgr, (518, 518), interpolation=cv2.INTER_AREA)[:, :, ::-1].astype(np.float32) / 255
    x = ((x - np.array([.485, .456, .406], np.float32)) / np.array([.229, .224, .225], np.float32)).transpose(2, 0, 1)[None]
    return np.squeeze(s.run(None, {s.get_inputs()[0].name: x})[0]).astype(np.float32)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    src, out = sys.argv[1:3]
    s = session()
    if out.endswith(".npy"):
        v, all_ = cv2.VideoCapture(src), []
        while True:
            ok, f = v.read()
            if not ok:
                break
            all_.append(depth(s, f))
        np.save(out, np.array(all_))
        print(len(all_), "frames saved to", out)
    else:
        im = cv2.imread(src)
        d = cv2.resize(depth(s, im), (im.shape[1], im.shape[0]), interpolation=cv2.INTER_CUBIC)
        cv2.imwrite(out, ((d - d.min()) / (np.ptp(d) + 1e-6) * 65535).astype(np.uint16))
        print("saved", out)
