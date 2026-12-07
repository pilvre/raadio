"""Transkriptsioon whisper.cpp serveriga (whisper-server, OpenAI-laadne /v1/audio/transcriptions).

Heli läheb ainult kasutaja enda serverisse (vaikimisi samas Macis, 127.0.0.1:8091).
"""

import json
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from urllib.parse import urlparse

DEFAULT_URL = "http://127.0.0.1:8091/v1/audio/transcriptions"
CHUNK_S = 600  # 10 min jupid: server töötleb päringuid järjest, teised kasutajad (CastREC) ei jää kauaks ootama
TIMEOUT_S = 3600  # protsessoril töötav server võib olla aeglane


# muusika peale mõtleb mudel juttu välja: kindlus (avg_logprob) on siis −1,5…−7, päris jutul üle −1
MIN_LOGPROB = -1.2
JUNK = re.compile(r"\W*|\* \*\d+:\d\d.*", re.S)  # ainult kirjavahemärgid või väljamõeldud ajatempel „* *02:40 - 02:29:* …“


def text_key(key):
    """rec/x.mp3 -> text/x.json"""
    return "text/" + key[len("rec/"):-len(".mp3")] + ".json"


def alive(url):
    """Kas server vastab? (ka HTTP viga tähendab, et ta töötab)"""
    u = urlparse(url)
    try:
        urllib.request.urlopen(f"{u.scheme}://{u.netloc}/", timeout=3).close()
    except urllib.error.HTTPError:
        pass
    except Exception:
        return False
    return True


def parse_segments(data, offset=0):
    """whisper-serveri vastus -> [[algus sekundites, tekst]]"""
    out = []
    for s in data.get("segments") or []:
        text = " ".join(str(s.get("text") or "").split())
        if JUNK.fullmatch(text) or (s.get("avg_logprob") or 0) < MIN_LOGPROB or (out and out[-1][1] == text):  # sama rida järjest = mudel jäi kordama
            continue
        start = float(s.get("start") or 0)
        # muusika järel venib lõigu algus muusika peale; DTW (sajandikud) teab, millal sõna tegelikult öeldi
        dtw = next((w["t_dtw"] / 100 for w in s.get("words") or [] if w.get("t_dtw", -1) >= 0), None)
        if dtw is not None and start < dtw <= float(s.get("end") or 0):
            start = dtw
        out.append([round(offset + start, 1), text])
    return out


def post_wav(url, path):
    b = uuid.uuid4().hex
    # max_context=0: eelmise lõigu tekst kaasa ei lähe – muidu võib mudel jääda minutiteks sama lauset kordama
    body = (f'--{b}\r\nContent-Disposition: form-data; name="response_format"\r\n\r\nverbose_json\r\n'
            f'--{b}\r\nContent-Disposition: form-data; name="max_context"\r\n\r\n0\r\n'
            f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\n'
            f"Content-Type: audio/wav\r\n\r\n").encode() + Path(path).read_bytes() + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
        data = json.loads(r.read().decode("utf-8", "replace"))
    if "segments" not in data:
        raise RuntimeError(f"whisper-server: {str(data)[:200]}")
    return data


def transcribe(url, mp3, ffmpeg="ffmpeg", **popen):
    with tempfile.TemporaryDirectory(prefix="raadio-tekst-") as tmp:
        subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(mp3), "-vn", "-ac", "1", "-ar", "16000",
                        "-c:a", "pcm_s16le", "-f", "segment", "-segment_time", str(CHUNK_S), str(Path(tmp) / "%04d.wav")],
                       check=True, stdin=subprocess.DEVNULL, **popen)
        out = []
        for i, wav in enumerate(sorted(Path(tmp).glob("*.wav"))):
            if wav.stat().st_size > 32000:  # alla sekundi jäänuk
                out += parse_segments(post_wav(url, wav), i * CHUNK_S)
        return out
