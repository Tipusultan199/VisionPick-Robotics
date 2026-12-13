"""Offline pose measurement for a calibrated fixture. Does not issue commands."""

import argparse, json
from pathlib import Path
import cv2 as cv
import numpy as np
from visionpick.camera import calibrate, detect, annotate


def measure(image, config, output):
    c = json.loads(Path(config).read_text())
    im = cv.imread(str(image))
    if im is None or list(im.shape[:2]) != c["image_hw"]:
        raise ValueError("Unreadable image or mismatched calibration dimensions")
    cam, report = calibrate(
        c["xyz_mm"], c["uv_px"], np.asarray(c["K"], float), np.asarray(c["D"], float)
    )
    items = detect(im, cam)
    result = dict(calibration=report, parts=items)
    output = Path(output)
    output.mkdir(exist_ok=True, parents=True)
    (output / "poses.json").write_text(json.dumps(result, indent=2))
    if not cv.imwrite(str(output / "overlay.jpg"), annotate(im, cam, items)):
        raise RuntimeError("Cannot save overlay")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", default="samples/lot.png")
    parser.add_argument("--config", default="samples/calibration.json")
    parser.add_argument("--output", default="measured")
    print(json.dumps(measure(**vars(parser.parse_args())), indent=2))
