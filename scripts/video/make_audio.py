"""Voice-over for the demo video with Azure AI Speech neural voices (US English), signed in with the app's own Entra credential.

A scene's text may be split into cues with " | ": each cue is spoken separately and the start time of every cue is written to
cues.json, so the animated scenes can reveal each element exactly when the voice reaches it.
"""
import json, os, re, subprocess, sys, time
from pathlib import Path
from xml.sax.saxutils import escape
import httpx
from backend.ai_client import entra_credential
from backend.domain import Settings

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
ONLY = set(sys.argv[2:])
FFMPEG = (OUT.parent / "ffmpeg_path.txt").read_text().strip()
# The Azure AI Services (or Speech) resource, e.g. https://<resource>.cognitiveservices.azure.com
ENDPOINT = os.environ["AZURE_SPEECH_ENDPOINT"].rstrip("/") + "/tts/cognitiveservices/v1"
RATE = 24000
token = entra_credential(Settings()).get_token("https://cognitiveservices.azure.com/.default").token


def speak(text: str, voice: str, rate: str) -> bytes:
    body = escape(text).replace(". ", ". <break time='260ms'/>").replace(": ", ": <break time='160ms'/>")
    body = body.replace("Kyndryl", "<phoneme alphabet='ipa' ph='ˈkɪndrɪl'>Kyndryl</phoneme>")  # the company name, never spelled out
    body = body.replace("HacKyn", "<phoneme alphabet='ipa' ph='ˈhækɪn'>HacKyn</phoneme>")  # the team name
    ssml = (f"<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='en-US'><voice name='{voice}'>"
            f"<prosody rate='{rate}'>{body}</prosody></voice></speak>")
    for attempt in range(5):   # retry transient network errors
        try:
            r = httpx.post(ENDPOINT, content=ssml.encode(), timeout=120, headers={"Authorization": f"Bearer {token}", "Content-Type": "application/ssml+xml",
                           "X-Microsoft-OutputFormat": "raw-24khz-16bit-mono-pcm", "User-Agent": "behave-video"})
            r.raise_for_status()
            return r.content
        except (httpx.TransportError, httpx.HTTPStatusError) as error:
            if attempt == 4:
                raise
            print("  retrying after:", type(error).__name__)
            time.sleep(2 + attempt * 3)


durations = json.loads((OUT / "durations.json").read_text()) if ONLY and (OUT / "durations.json").exists() else {}
all_cues = json.loads((OUT / "cues.json").read_text()) if ONLY and (OUT / "cues.json").exists() else {}
all_spans = json.loads((OUT / "spans.json").read_text()) if ONLY and (OUT / "spans.json").exists() else {}
for scene in json.loads(Path(__file__).with_name("narration.json").read_text()):
    if ONLY and scene["id"] not in ONLY:
        continue
    pcm, cues, spans = b"", [], []
    for chunk in [c.strip() for c in scene["text"].split("|")]:
        cues.append(round(len(pcm) / 2 / RATE, 3))
        voice = speak(chunk, scene["voice"], scene.get("rate", "0%"))
        if scene.get("tight"):   # trim the silence the voice adds around each chunk, so short words follow briskly
            import array
            samples = array.array("h", voice)
            loud = [i for i, v in enumerate(samples) if abs(v) > 500]
            if loud:
                margin = int(0.04 * RATE)
                samples = samples[max(0, loud[0] - margin): loud[-1] + margin]
            voice = samples.tobytes()
        spans.append([cues[-1], round((len(pcm) + len(voice)) / 2 / RATE, 3), chunk])  # for the captions
        pcm += voice
        gap = 0.1 if chunk.endswith(",") else 0.3
        if scene.get("tight"):
            gap = 0.4 if len(chunk.split()) == 1 else 0.6
        pcm += b"\0\0" * int(gap * RATE)
    pcm = pcm[: len(pcm) - int(0.3 * RATE) * 2]  # no trailing gap
    path = OUT / f"{scene['id']}.wav"
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", "-", str(path)], input=pcm, check=True)
    durations[scene["id"]] = round(len(pcm) / 2 / RATE, 3)
    all_cues[scene["id"]] = cues
    all_spans[scene["id"]] = spans
    print(scene["id"], scene["voice"][6:-6], durations[scene["id"]], "s", "cues", cues if len(cues) > 1 else "")
(OUT / "durations.json").write_text(json.dumps(durations))
(OUT / "cues.json").write_text(json.dumps(all_cues))
(OUT / "spans.json").write_text(json.dumps(all_spans, ensure_ascii=False))
print("total narration:", round(sum(durations.values()), 1), "s")
