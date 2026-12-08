"""`raadio tekst`: kõnetuvastuse (whisper-server) paigaldus Apple Siliconiga Maci, et saated saaksid teksti.

Windows ja Linux: speech_lite.py.

Server kuulab ainult selles arvutis (127.0.0.1) – heli arvutist ei lahku.
"""

import hashlib
import os
import plistlib
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from transcribe import DEFAULT_URL

LABEL = "ee.raadiosalvestaja.whisper"
PORT = 8091
HOME = Path.home()
MODEL_DIR = HOME / "Library/Application Support/Raadiosalvesti"
LOG = HOME / "Library/Logs/whisper-server.log"
BREW = Path("/opt/homebrew/bin")
# TalTechi eestikeelne Whisper (MIT), kindel versioon
MODEL_URL = ("https://huggingface.co/TalTechNLP/whisper-large-v3-turbo-et-verbatim-2604/resolve/"
             "310c550922fc1d1bebf3fad41f9b33ede6652bdc/ggml/ggml-model.bin")
MODEL_SHA = "4e231f931f029850d7ca497efe4223f85c495a27d986d955f9a577ac1cd02edb"
MODEL_SIZE = 1624555275


class SetupError(Exception):
    pass


def plist_path():
    return HOME / "Library/LaunchAgents" / f"{LABEL}.plist"


def server_up():
    """True = whisper-server vastab; viga, kui pordil on mõni muu programm."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/", timeout=3) as r:
            page = r.read(2000).lower()
    except urllib.error.HTTPError:
        page = b""
    except Exception:
        return False
    if b"whisper" not in page:
        raise SetupError(f"Pordil {PORT} töötab mõni muu programm – sulge see ja proovi uuesti.")
    return True


def apple_silicon():
    return subprocess.run(["sysctl", "-n", "hw.optional.arm64"], capture_output=True, text=True).stdout.strip() == "1"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def get_model():
    """Laeb mudeli (katkenud laadimine jätkub) ja pakib 8-bitiseks: sama tekst, kolmandiku vähem mälu."""
    model = MODEL_DIR / "taltech-et-q8.bin"
    if model.exists():
        return model
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    part, tmp = MODEL_DIR / "ggml-model.part", MODEL_DIR / "q8.tmp"
    have = part.stat().st_size if part.exists() else 0
    if shutil.disk_usage(MODEL_DIR).free < MODEL_SIZE - have + 2 * 10**9:
        raise SetupError("Kettal on liiga vähe ruumi – paigalduse ajal on vaja umbes 4 GB.")
    if have < MODEL_SIZE:
        print("Laen eesti keele mudeli (1,6 GB)…")
        if subprocess.run(["curl", "-fL", "--progress-bar", "--retry", "3", "-C", "-", "-o", str(part), MODEL_URL]).returncode:
            raise SetupError("Laadimine katkes. Käivita `raadio tekst` uuesti – see jätkab poolelijäänud kohast.")
    print("Kontrollin ja pakin mudeli…")
    if sha256(part) != MODEL_SHA:
        part.unlink()
        raise SetupError("Laaditud mudel on vigane. Käivita `raadio tekst` uuesti.")
    r = subprocess.run([str(BREW / "whisper-quantize"), str(part), str(tmp), "q8_0"], capture_output=True, text=True)
    if r.returncode or not tmp.exists() or tmp.stat().st_size < MODEL_SIZE // 3:
        tmp.unlink(missing_ok=True)
        raise SetupError(f"Mudeli pakkimine ebaõnnestus: {r.stderr[-300:]}")
    tmp.replace(model)
    part.unlink()
    return model


def launchctl(*args):
    return subprocess.run(["launchctl", *args], capture_output=True, text=True)


def install():
    if not apple_silicon():
        raise SetupError("`raadio tekst` töötab praegu ainult Apple Siliconiga Macis (M1 või uuem).")
    if server_up():
        return print("✓ Kõnetuvastus juba töötab. Vali veebilehel saate või salvestuse juures „Transkribeeri“.")
    if not (BREW / "whisper-server").exists():
        if not (BREW / "brew").exists():
            raise SetupError("Vaja on Homebrew'd: https://brew.sh")
        print("Paigaldan whisper.cpp…")
        if subprocess.run([str(BREW / "brew"), "install", "whisper.cpp"]).returncode:
            raise SetupError("whisper.cpp paigaldus ebaõnnestus (vt ülal).")
    if not plist_path().exists():
        model = get_model()
        plist_path().parent.mkdir(parents=True, exist_ok=True)
        plist_path().write_bytes(plistlib.dumps({
            "Label": LABEL, "RunAtLoad": True, "KeepAlive": True, "ThrottleInterval": 30,
            "StandardOutPath": str(LOG), "StandardErrorPath": str(LOG),
            "ProgramArguments": [str(BREW / "whisper-server"), "-m", str(model), "--host", "127.0.0.1", "--port", str(PORT), "-l", "et",
                                 "--inference-path", "/v1/audio/transcriptions", "-dtw", "large.v3.turbo", "-nfa", "-sow",
                                 "-ml", "1000", "-t", "4"]}))
    print("Käivitan…")
    launchctl("bootstrap", f"gui/{os.getuid()}", str(plist_path()))
    for _ in range(90):
        if server_up():
            return print("✓ Valmis! Umbes minuti pärast on veebilehel saadete ja salvestuste juures „Transkribeeri“.\n"
                         "Teemad teeb sinu AI-agent: raadio mcp")
        time.sleep(1)
    raise SetupError(f"Kõnetuvastus ei käivitunud – vaata logi: {LOG}")


def remove():
    launchctl("bootout", f"gui/{os.getuid()}/{LABEL}")
    plist_path().unlink(missing_ok=True)
    shutil.rmtree(MODEL_DIR, ignore_errors=True)
    print("Kõnetuvastus ja mudel on eemaldatud. Valmis tekstid ja teemad jäävad alles.\n"
          "whisper.cpp eemaldab: brew uninstall whisper.cpp")


def main(action, env, stream):
    import speech_lite
    lite = sys.platform != "darwin"
    url = env.get("WHISPER_URL")
    try:
        if action in ("eemalda", "remove"):
            return speech_lite.remove() if lite else remove()
        if action:
            return print("raadio tekst           paigalda kõnetuvastus\nraadio tekst eemalda   eemalda see")
        if url and url != "0" and (lite or url != DEFAULT_URL):
            return print(f"Seadetes on juba oma server (WHISPER_URL={url}).")
        if lite:
            speech_lite.install(env.get("FFMPEG") or "ffmpeg", stream)
        else:
            install()
        if url == "0":
            print("NB: seadetes on WHISPER_URL=0 (väljas) – eemalda see rida ja käivita: raadio restart")
    except SetupError as e:
        print(e)
    except KeyboardInterrupt:
        print("\nKatkestatud. `raadio tekst` jätkab poolelijäänud kohast.")
