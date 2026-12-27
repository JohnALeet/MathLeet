#!/usr/bin/env python3
"""Compare whole-page photos. key.json pairs the six lines (by size) with each camera's photo or error."""
import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from ava_session import shown

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("MATHLEET_DATA", ROOT / "data"))
PAGE = {"normal": ["x² + ½ = 4", "x³ − ⅓ = 7", "2x + ¼ = 3"],
        "half size": ["x³ − ¼ = 5", "3x + ⅓ = 2", "x² − ½ = 9"]}


def main():
    # deskshot stores its choice and its page memory in MATHLEET_DATA. Never change the student's copies.
    with tempfile.TemporaryDirectory() as settings:
        env = {**os.environ, "MATHLEET_DATA": settings}
        (Path(settings) / "voice").write_text("off\n")

        def shot(*args, timeout=10):
            return subprocess.run([ROOT / "bin/deskshot", *args], env=env, check=True,
                                  capture_output=True, text=True, timeout=timeout).stdout
        try:
            devices = json.loads(shot("--camera", "--json"))
        except FileNotFoundError:
            raise SystemExit("Run make build first.")
        cameras = [d for d in devices if d["kind"] in ("desk view", "webcam", "phone")]
        if not cameras: raise SystemExit("No page camera found. Connect a webcam or iPhone, or open the lid for Desk View.")
        folder = DATA / "handwriting" / datetime.now().strftime("%Y-%m-%d-%H%M%S-%f-cameras")
        folder.mkdir(parents=True)
        print(f"Session folder: {folder}", flush=True)
        key = {"page": PAGE, "cameras": []}
        def save():
            tmp = folder / "key.tmp"
            tmp.write_text(json.dumps(key, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(folder / "key.json")
        save()
        print("Write these six lines once on one blank page. Cover other notes.")
        for size, lines in PAGE.items():
            print(f"\n{size}:\n" + "\n".join(map(shown, lines)))
        input("\nKeep this page for every camera. Press Return when ready. ")
        for i, device in enumerate(cameras, 1):
            name, kind = device["name"], device["kind"]
            print(f"\n{name} ({kind}). " + ("Point the iPhone straight down. " if kind == "phone" else "") +
                  "Fit all four corners. Click the camera window and press Space, or double tap a blank margin. Move your hand away.", flush=True)
            row = {"name": name, "kind": kind}
            photo = Path(settings) / f"{i}.jpg"
            try:
                shot("--camera", device["id"])
                shot("--tap", "--again", "--whole", photo, timeout=90)
                if not photo.is_file(): raise OSError("no photo saved")
                shutil.move(str(photo), folder / photo.name)  # leave any tap close-up with the temporary settings
                row["photo"] = photo.name
            except subprocess.TimeoutExpired:
                row["error"] = "camera timed out"
            except (OSError, subprocess.CalledProcessError) as e:
                row["error"] = (getattr(e, "stderr", None) or str(e)).strip()
            if "error" in row:
                print(f"Skipping {name}: {row['error']}")
            key["cameras"].append(row)
            save()
        print(f"\nSession folder: {folder}\nTell Claude: the camera comparison is done.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit("\nStopped. Your camera choice hasn't changed.")
