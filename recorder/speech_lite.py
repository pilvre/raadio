"""Kõnetuvastus ilma graafikakaardita (Windows, Linux): `raadio tekst` paigaldab sherpa-onnx-i ja TalTechi väikese eesti keele mudeli.

Eraldi serverit pole: salvesti käivitab selle faili iga salvestuse jaoks omaette madala prioriteediga protsessina –
mälu vabaneb kohe ja kokkujooksmine ei sega salvestamist. Heli arvutist ei lahku.
"""

import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from importlib.util import find_spec
from pathlib import Path

WIN = sys.platform == "win32"
DIR = (Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Raadiosalvestaja" if WIN
       else Path.home() / ".local/share/raadiosalvestaja") / "tekst"
PACKAGE = "sherpa-onnx==2.0.3"
# TalTechNLP/streaming-zipformer-large.et-en (MIT), kindel versioon
MODEL_URL = ("https://huggingface.co/TalTechNLP/streaming-zipformer-large.et-en/resolve/"
             "2812262bd4fd5d4327dc09ca0e6c19e8a32a03d6/")
MODEL = {
    "tokens.txt": "cbe23ea2ef76303d874ab45ef8471b570e565b9048ab0aeda1c7adf2c663ee97",
    "decoder.onnx": "594978fc6399a4ab2300d1a3aae91e226c94573ae10305a67a64293b4efa0511",
    "joiner.int8.onnx": "cfa4a072813c4ae140d3604eb16f875fd13f5bbcedb32a673815dc12fa17521b",
    "encoder.int8.onnx": "4249db3c9a9a66dc368b169cccb39088fe2f4d3f62d19907f110daea8a2d387f",
}
RATE = 16000
MAX_LINE_S = 30  # lause lõputa jutt: uus rida hiljemalt siis


def installed():
    return (DIR / "valmis").exists() and find_spec("sherpa_onnx") is not None


# --- tuvastus -------------------------------------------------------------------
def lines(tokens, times, offset=0.0):
    """Sõnaosad ja nende ajad -> [[algus sekundites, lause]]"""
    out, text, start = [], "", 0.0
    for tok, t in zip(tokens, times):
        word = tok[:1] in (" ", "▁")
        if text and word and (text[-1] in ".?!" or t - start > MAX_LINE_S):
            out.append([round(offset + start, 1), text])
            text = ""
        if not text:
            start = t
        text = (text + tok.replace("▁", " ")).lstrip()
    if text.strip(" .,?!-"):
        out.append([round(offset + start, 1), text.strip()])
    return out


def worker(ffmpeg, audio):
    """Eraldi protsess (töökaust = mudeli kaust): helifail -> JSON read standardväljundisse."""
    import array
    import sherpa_onnx
    # mudel suhtelise teega: täpitähtedega kasutajanimi (C:\Users\Jüri) ei jõuaks teegini õigesti
    r = sherpa_onnx.OnlineRecognizer.from_transducer(
        tokens="tokens.txt", encoder="encoder.int8.onnx", decoder="decoder.onnx", joiner="joiner.int8.onnx",
        num_threads=min(2, os.cpu_count() or 1), decoding_method="modified_beam_search",
        enable_endpoint_detection=True, rule2_min_trailing_silence=1.0, rule3_min_utterance_length=60)
    s, out = r.create_stream(), []

    def flush():
        x = r.get_result_all(s)
        out.extend(lines(x.tokens, x.timestamps, x.start_time))

    def decode():
        while r.is_ready(s):
            r.decode_stream(s)

    proc = subprocess.Popen([ffmpeg, "-hide_banner", "-loglevel", "error", "-i", audio, "-vn", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"],
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
    while True:
        block = proc.stdout.read(RATE)  # 0,5 s
        if not block:
            break
        s.accept_waveform(RATE, [v / 32768 for v in array.array("h", block[:len(block) // 2 * 2])])
        decode()
        if r.is_endpoint(s):
            flush()
            r.reset(s)
    if proc.wait():
        raise RuntimeError("ffmpeg ei saanud heli lugeda")
    s.accept_waveform(RATE, [0.0] * RATE)  # viimased sõnad välja
    s.input_finished()
    decode()
    flush()
    sys.stdout.write(json.dumps(out))  # ASCII


def transcribe(audio, ffmpeg="ffmpeg"):
    popen = {"creationflags": 0x08000000 | 0x00004000} if WIN else {}  # aknata, alla tavalise prioriteedi
    nice = [] if WIN else ["nice", "-n", "10"]
    # pythonw-l pole standardväljundit, sellepärast python.exe
    exe = Path(sys.executable).with_name("python.exe") if WIN else sys.executable
    r = subprocess.run([*nice, str(exe), str(Path(__file__).resolve()), ffmpeg, str(audio)], cwd=DIR, stdin=subprocess.DEVNULL,
                       capture_output=True, **popen)
    if r.returncode:
        raise RuntimeError("kõnetuvastus: " + r.stderr.decode("utf-8", "replace").strip()[-300:])
    return json.loads(r.stdout)


# --- paigaldus ------------------------------------------------------------------
def get_model():
    from speech_setup import SetupError, sha256
    import ssl
    import certifi
    DIR.mkdir(parents=True, exist_ok=True)
    for name, sha in MODEL.items():
        f, part = DIR / name, DIR / (name + ".part")
        if f.exists():
            continue
        try:
            with urllib.request.urlopen(MODEL_URL + name, timeout=60, context=ssl.create_default_context(cafile=certifi.where())) as r, \
                    open(part, "wb") as out:
                for block in iter(lambda: r.read(1 << 20), b""):
                    out.write(block)
        except OSError as e:
            raise SetupError(f"Laadimine katkes ({e}). Käivita `raadio tekst` uuesti.")
        if sha256(part) != sha:
            part.unlink()
            raise SetupError("Laaditud mudel on vigane. Käivita `raadio tekst` uuesti.")
        part.replace(f)


def install(ffmpeg, stream):
    from speech_setup import SetupError
    if installed():
        return print("✓ Kõnetuvastus on juba paigaldatud. Vali veebilehel saate või salvestuse juures „Transkribeeri“.")
    print("Paigaldan kõnetuvastuse…")
    if subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--only-binary=:all:", PACKAGE]).returncode:
        raise SetupError("Paigaldus ebaõnnestus (vt ülal). Vaja on 64-bitist süsteemi.")
    print("Laen eesti keele mudeli (160 MB)…")
    get_model()
    print("Teen kiirustesti (pool minutit otse-eetrit)…")
    with tempfile.TemporaryDirectory(prefix="raadio-tekst-") as tmp:
        wav = Path(tmp) / "a.wav"
        cut = ["-t", "30", "-ac", "1", "-ar", str(RATE), str(wav)]
        for src in (["-i", stream], ["-f", "lavfi", "-i", "anoisesrc=a=0.01"]):  # eeter ei vasta -> vaikne müra
            try:
                if subprocess.run([ffmpeg, "-loglevel", "error", "-y", *src, *cut], stdin=subprocess.DEVNULL, capture_output=True,
                                  timeout=90).returncode == 0:
                    break
            except subprocess.TimeoutExpired:
                pass
        t0 = time.time()
        try:
            transcribe(wav, ffmpeg)
        except (OSError, RuntimeError, ValueError) as e:
            raise SetupError(f"Test ebaõnnestus – {e}")
        minutes = max(1, round((time.time() - t0) * 2))  # pool minutit heli N sekundiga = tund heli 2N minutiga
    (DIR / "valmis").touch()
    print(f"✓ Valmis! Tunnine saade saab selles arvutis tekstiks kuni {minutes} minutiga.\n"
          "Umbes minuti pärast on veebilehel saadete ja salvestuste juures „Transkribeeri“.\nTeemad teeb sinu AI-assistent: raadio mcp")


def remove():
    import shutil
    (DIR / "valmis").unlink(missing_ok=True)
    shutil.rmtree(DIR, ignore_errors=True)
    subprocess.run([sys.executable, "-m", "pip", "uninstall", "-q", "-y", "sherpa-onnx", "sherpa-onnx-core"], capture_output=True)
    print("Kõnetuvastus ja mudel on eemaldatud. Valmis tekstid ja teemad jäävad alles.")


if __name__ == "__main__":
    worker(*sys.argv[1:3])
