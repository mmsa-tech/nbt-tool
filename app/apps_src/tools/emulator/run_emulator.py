# SPDX-License-Identifier: GPL-3.0-only
"""Start BMW-NBT-Emulator's own viewer with the image make_emulator_image.py built.

    py -3 tools/emulator/run_emulator.py --emulator <BMW-NBT-Emulator folder> [viewer options, e.g. --smoke-test 120]

The viewer is the emulator's own program: it is only told to boot our copy instead of its original image.
Nothing in the emulator folder is changed.

--script presses iDrive keys by itself once the controller is ready and saves screens, for checking pages without
a person at the window. Steps, comma-separated:
    wait:<seconds>   pause
    <action>[*n]     a controller action of the viewer (up, down, select, back, menu, option, tilt_left, ...)
    shot:<name>      save the current screen as <shots>/<name>.png
    quit             close the viewer
e.g. --script "wait:20,menu,wait:2,shot:menu,down*3,select,wait:2,shot:page,quit" --shots C:/temp/shots
"""
import argparse
import os
import sys
import threading
import time
from pathlib import Path

OUTPUT = "outputs/mmsa-apps/nbt_mmsa_apps.ifs"


def parse_script(text):
    steps = []
    for raw in filter(None, (part.strip() for part in text.split(","))):
        name, _, value = raw.partition(":")
        if name == "wait":
            steps.append(("wait", float(value)))
        elif name == "shot":
            if not value or any(c in value for c in "\\/:"):
                raise SystemExit("shot needs a plain name: %s" % raw)
            steps.append(("shot", value))
        elif name == "quit":
            steps.append(("quit", None))
        else:
            action, _, count = raw.partition("*")
            steps.extend([("action", action)] * (int(count) if count else 1))
    return steps


def attach_script(viewer, steps, shots):
    """run the steps on every LiveViewer the emulator's main() creates"""
    original = viewer.LiveViewer.__init__

    def init(self, root, *args, **kwargs):
        original(self, root, *args, **kwargs)
        threading.Thread(target=run, args=(self, root), daemon=True).start()

    def run(self, root):
        while not (getattr(self, "controller", None) and self.controller.ready and self.run_directory):
            if self.stop_event.is_set():
                return
            time.sleep(0.5)
        for kind, value in steps:
            if self.stop_event.is_set():
                return
            if kind == "wait":
                time.sleep(value)
            elif kind == "action":
                if value not in viewer.VIEWER_ACTIONS:
                    print("SCRIPT unknown action %s" % value, flush=True)
                    continue
                root.after(0, self._send_action, value, "script")
                time.sleep(0.6)
            elif kind == "shot":
                save_shot(self.run_directory / "frame.ppm", shots / (value + ".png"))
            elif kind == "quit":
                root.after(0, self.request_close, "script_done")
                return

    viewer.LiveViewer.__init__ = init


def save_shot(frame, target):
    from PIL import Image
    for _ in range(10):
        try:
            Image.open(frame).save(target)
            print("SCRIPT shot %s" % target, flush=True)
            return
        except (OSError, ValueError):
            time.sleep(0.2)
    print("SCRIPT shot failed %s" % target, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--emulator", type=Path, required=True, help="the BMW-NBT-Emulator folder")
    parser.add_argument("--script", help="keys to press and screens to save, see above")
    parser.add_argument("--shots", type=Path, help="folder for the screens of --script")
    args, rest = parser.parse_known_args()
    emulator = args.emulator.resolve()
    image = emulator / OUTPUT
    runner = emulator / "work/graphics-port/hmi-runner"
    if not image.is_file():
        raise SystemExit("no image yet: run make_emulator_image.py first (%s)" % image)
    if not (runner / "viewer.py").is_file():
        raise SystemExit("not a BMW-NBT-Emulator folder: %s" % emulator)
    steps = parse_script(args.script) if args.script else []
    if steps and not args.shots and any(kind == "shot" for kind, _ in steps):
        raise SystemExit("--script with shot needs --shots")
    shots = args.shots.resolve() if args.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    os.chdir(emulator)
    sys.path.insert(0, str(runner))
    import viewer
    viewer.DEFAULT_IFS = image
    viewer.DEFAULT_PROFILE_FILES = (image,) + tuple(viewer.DEFAULT_PROFILE_FILES[1:])
    if steps:
        attach_script(viewer, steps, shots)
    sys.argv = [str(runner / "viewer.py"), "--original", *rest]
    viewer.main()


if __name__ == "__main__":
    main()
