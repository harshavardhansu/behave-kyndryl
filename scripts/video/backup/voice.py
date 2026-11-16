"""Voice-over for one backup video with an Azure AI Speech neural voice, signed in with the app's own Entra credential.

    AZURE_SPEECH_ENDPOINT=https://<resource>.cognitiveservices.azure.com python scripts/video/backup/voice.py <flow> <work-dir>

Each step's text is spoken sentence by sentence; the start and end of every sentence is written to spans.json for the captions.
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from xml.sax.saxutils import escape

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from backend.ai_client import entra_credential  # noqa: E402
from backend.domain import Settings  # noqa: E402

FLOW, WORK = sys.argv[1], Path(sys.argv[2])
ONLY = set(sys.argv[3:])
HERE = Path(__file__).parent
FF = (HERE.parents[2] / "video-output/work-v2/ffmpeg_path.txt").read_text().strip()
OUT = WORK / FLOW / "audio"
OUT.mkdir(parents=True, exist_ok=True)
ENDPOINT = os.environ["AZURE_SPEECH_ENDPOINT"].rstrip("/") + "/tts/cognitiveservices/v1"
VOICE, RATE_PCT, SR = "en-US-AndrewNeural", "+4%", 24000
token = entra_credential(Settings()).get_token("https://cognitiveservices.azure.com/.default").token

SAY = {  # spoken forms, so the voice reads names and numbers naturally
    "Kyndryl": "<phoneme alphabet='ipa' ph='ˈkɪndrɪl'>Kyndryl</phoneme>",
    "HacKyn": "<phoneme alphabet='ipa' ph='ˈhækɪn'>HacKyn</phoneme>",
    "app.js": "app dot J S", "3.8.1": "three point eight point one", "2.14.0": "two point fourteen",
    "invoice.py": "invoice dot pie", "stock.py": "stock dot pie", "ZIP": "zip", "RCA": "R C A", "SKU": "S K U",
}


def speak(text: str) -> bytes:
    body = escape(text)
    for word, spoken in SAY.items():
        body = body.replace(word, spoken)
    ssml = (f"<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='en-US'><voice name='{VOICE}'>"
            f"<prosody rate='{RATE_PCT}'>{body}</prosody></voice></speak>")
    for attempt in range(5):
        try:
            r = httpx.post(ENDPOINT, content=ssml.encode(), timeout=120, headers={
                "Authorization": f"Bearer {token}", "Content-Type": "application/ssml+xml",
                "X-Microsoft-OutputFormat": "raw-24khz-16bit-mono-pcm", "User-Agent": "behave-video"})
            r.raise_for_status()
            return r.content
        except (httpx.TransportError, httpx.HTTPStatusError) as error:
            if attempt == 4:
                raise
            print("  retrying after:", type(error).__name__)
            time.sleep(2 + attempt * 3)


def trim(pcm: bytes) -> bytes:
    import array
    samples = array.array("h", pcm)
    loud = [i for i, v in enumerate(samples) if abs(v) > 400]
    if not loud:
        return pcm
    margin = int(0.05 * SR)
    return samples[max(0, loud[0] - margin): loud[-1] + margin].tobytes()


script = json.loads((HERE / "narration.json").read_text())[FLOW]
spans_path = OUT / "spans.json"
spans = json.loads(spans_path.read_text()) if ONLY and spans_path.exists() else {}
texts = {"title": script["title_voice"], **script["steps"], "closing": script["closing_voice"]}
for sid, text in texts.items():
    if ONLY and sid not in ONLY:
        continue
    pcm, rows = b"", []
    for sentence in [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]:
        voice = trim(speak(sentence))
        start = len(pcm) / 2 / SR
        pcm += voice
        rows.append([round(start, 3), round(len(pcm) / 2 / SR, 3), sentence])
        pcm += b"\0\0" * int(0.32 * SR)
    pcm = pcm[: len(pcm) - int(0.32 * SR) * 2]
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    str(OUT / f"{sid}.wav")], input=pcm, check=True)
    spans[sid] = {"length": round(len(pcm) / 2 / SR, 3), "spans": rows}
    print(f"{sid}: {spans[sid]['length']} s")
spans_path.write_text(json.dumps(spans, indent=1, ensure_ascii=False))
print("total voice:", round(sum(v["length"] for v in spans.values()), 1), "s")
