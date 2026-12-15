"""Optional private studio render. Only fixed, reviewed prompts leave this machine."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, HTTPRedirectHandler, Request
import wave


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def settings():
    path = Path("local/.env")
    values = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, _, value = line.partition("=")
            if key.strip() in {"ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID"}:
                values[key.strip()] = value.strip().strip("\"'")
    return {**values, **os.environ}


def scripts():
    guide = json.loads(Path("web/src/guide.json").read_text(encoding="utf-8"))
    return {"intro": "Training exercise. No emergency call was made.",
            "check": "The exercise has stopped. Are you injured? Select I'm okay, or request help.",
            "assist": "Help requested. Ask someone nearby for help. No emergency service has been contacted.",
            **{k: v["text"].replace("106", "one zero six").replace("SAMU", "Sah moo")
               for k, v in guide.items()}}


def render(generate=False):
    options = settings()
    voice = options.get("ELEVENLABS_VOICE_ID", "JBFqnCBsd6RMkjVDRZzb")
    if not re.fullmatch("[A-Za-z0-9]{12,48}", voice):
        raise SystemExit("Invalid voice ID")
    cache = Path("local/voice")
    target = Path("web/dist/audio")
    if generate:
        cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    target.mkdir(parents=True, exist_ok=True)
    clips = {}
    for name, script in scripts().items():
        payload = json.dumps(dict(text=script, model_id="eleven_multilingual_v2",
                                  voice_settings=dict(stability=0.64, similarity_boost=0.76, speed=0.94))).encode()
        path = cache / (sha256(voice.encode() + payload).hexdigest() + ".pcm")
        if not path.is_file():
            if not generate:
                continue
            token = options.get("ELEVENLABS_API_KEY", "")
            if not re.fullmatch("[A-Za-z0-9_-]{20,200}", token):
                raise SystemExit("Configure ELEVENLABS_API_KEY privately")
            request = Request("https://api.elevenlabs.io/v1/text-to-speech/" + voice +
                              "?output_format=pcm_22050", data=payload,
                              headers={"Content-Type": "application/json", "xi-api-key": token})
            try:
                with build_opener(Direct()).open(request, timeout=45) as response:
                    audio = response.read(6000000)
            except HTTPError as exc:
                try:
                    reason = json.loads(exc.read(4096))["detail"]["status"]
                    if reason not in ("quota_exceeded", "invalid_api_key", "missing_permissions",
                                      "unusual_activity", "voice_not_found", "payment_required"):
                        reason = "request refused"
                except (KeyError, TypeError, ValueError):
                    reason = "request refused"
                raise SystemExit(f"Studio HTTP {exc.code} ({reason})") from None
            except (URLError, TimeoutError, OSError):
                raise SystemExit("Studio network unavailable") from None
            if not 44100 < len(audio) < 6000000 or len(audio) % 2 or not any(audio):
                raise SystemExit("Invalid studio PCM")
            path.write_bytes(audio)
            print("Rendered", name, flush=True)
        clips[name] = path.read_bytes()
    for name, audio in clips.items():
        if name == "intro":
            continue
        if name in ("check", "assist"):
            files = {name: audio}
        else:
            files = {"help-" + name: audio}
            if "intro" in clips:
                files["drill-" + name] = clips["intro"] + bytes(15434) + audio
        for stem, pcm in files.items():
            dest = target / (stem + ".wav")
            with wave.open(str(dest.with_suffix(".tmp")), "wb") as out:
                out.setparams((1, 2, 22050, 0, "NONE", "PCM"))
                out.writeframes(pcm)
            dest.with_suffix(".tmp").replace(dest)
    print(f"Private studio prompts available: {len(clips)}/{len(scripts())}")


if __name__ == "__main__":
    render(sys.argv[1:] == ["--generate"])
