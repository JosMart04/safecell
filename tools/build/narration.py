"""Render fixed English narration locally. Never open an audio device."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import wave

root = Path("build/h3/speech").resolve()
lib = root / "usr/lib/x86_64-linux-gnu"
exe = root / "usr/bin/espeak-ng"


def install():
    if shutil.which("espeak-ng") or exe.exists():
        return
    root.mkdir(parents=True, exist_ok=True)
    packages = ["espeak-ng", "espeak-ng-data", "libespeak-ng1", "libpcaudio0", "libsonic0"]
    subprocess.run(["apt-get", "download", *packages], cwd=root, check=True)
    for package in packages:
        file, = root.glob(package + "_*_*.deb")
        subprocess.run(["dpkg-deb", "-x", file, root], check=True)


def render():
    command = ["espeak-ng"]
    env = os.environ.copy()
    if exe.exists():
        command = [str(exe), "--path=" + str(lib)]
        env["LD_LIBRARY_PATH"] = str(lib)
    elif not shutil.which("espeak-ng"):
        print("Offline voice files unavailable. The guide will try a local browser voice.")
        return
    out = Path("web/dist/audio")
    out.mkdir(parents=True, exist_ok=True)
    guide = json.loads(Path("web/src/guide.json").read_text())
    for key, text in {"check": "Exercise stopped. Are you injured? Confirm or request help.",
                      "assist": "Help requested. Ask someone nearby for help. No emergency service was contacted."}.items():
        subprocess.run([*command, "-v", "en-us", "-s", "145", "-w", out / f"{key}.wav", text],
                       env=env, check=True)
    for key, step in guide.items():
        for mode in ("drill", "help"):
            target = out / f"{mode}-{key}.wav"
            message = "Training only. No call was made. " if mode == "drill" else ""
            message += step["text"].replace("106", "one zero six").replace("SAMU", "Sah moo")
            subprocess.run([*command, "-v", "en-us", "-s", "150", "-w", target, message],
                           env=env, check=True)
            with wave.open(str(target)) as audio:
                if audio.getnframes() < audio.getframerate() or not any(audio.readframes(audio.getnframes())):
                    raise ValueError("Empty narration")
    print(f"PASS  Rendered {len(guide)*2} local guide recordings")


if __name__ == "__main__":
    if "--install" in sys.argv:
        install()
    else:
        render()
