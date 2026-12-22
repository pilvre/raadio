"""`raadio eemalda`: eemaldab Raadiosalvesti sellest arvutist; salvestused ja seaded ainult siis, kui kasutaja eraldi kinnitab.

Kustutame ainult seda, mille salvesti ise tegi: salvestuste kaust võib olla näiteks ~/Music, kus on ka kasutaja muud failid.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path.home()
RECORDING = re.compile(r"\d{4}-\d\d-\d\d_\d{4}_.+\.(mp3|json)")
DATA_DIRS = {"rec": RECORDING, "live": RECORDING, "text": RECORDING, "topics": re.compile(r"\d{4}-\d\d\.json")}
DATA_FILES = ("config.json", "schedule.json", "err_schedule.json", "locked.json", "status.json", "transcribe.json", "topics.json")
JUNK = (".DS_Store", "Thumbs.db", "desktop.ini")  # süsteemi tekitatud, ei takista tühja kausta eemaldamist


# --- salvestused --------------------------------------------------------------
def data_files(root):
    """Salvesti enda failid salvestuste kaustas."""
    out = [root / n for n in DATA_FILES if (root / n).is_file()]
    for name, pattern in DATA_DIRS.items():
        d = root / name
        if d.is_dir() and not d.is_symlink():
            out += [p for p in sorted(d.iterdir()) if p.is_file() and (pattern.fullmatch(p.name) or p.name.startswith(".tmp-"))]
    return out


def remove_empty(d):
    """Eemaldab kausta ainult siis, kui seal pole enam midagi peale süsteemi peidetud failide."""
    if d.is_dir() and not d.is_symlink() and all(p.name in JUNK for p in d.iterdir()):
        shutil.rmtree(d, ignore_errors=True)


def delete_data(root):
    """-> failid, mida ei õnnestunud kustutada"""
    left = []
    for p in data_files(root):
        try:
            p.unlink()
        except OSError:
            left.append(p)
    for d in [*(root / n for n in DATA_DIRS), root]:
        remove_empty(d)
    return left


# --- mis kuulub sellele paigaldusele --------------------------------------------
def ours(path):
    """Kas teenuse või käsu fail viitab sellele koopiale (arvutis võib olla ka teine)."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return any(Path(m).resolve().parent == HERE for m in re.findall(r"""["'>]([^"'<>\n]*/(?:kuku_recorder|raadio)\.py)["'<]""", text))


def write_same(path, text):
    """Kirjutab ühe korraga üle; õigused ja sümbollink jäävad samaks."""
    path = path.resolve()
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(text.encode("utf-8", "surrogateescape"))
    shutil.copymode(path, tmp)
    os.replace(tmp, path)


def drop_alias(rc):
    """Installeri lisatud `raadio` alias ~/.zshrc-st; muud read jäävad puutumata."""
    if not rc.is_file():
        return
    lines = rc.read_bytes().decode("utf-8", "surrogateescape").splitlines(True)
    out = []
    for line in lines:
        if line.startswith("alias raadio=") and f"{HERE}/raadio" in line:
            if out and out[-1].strip() == "# Raadiosalvesti":
                out.pop()
                if out and not out[-1].strip():
                    out.pop()
            continue
        out.append(line)
    if out != lines:
        write_same(rc, "".join(out))


def drop_claude(folder):
    """-> True, kui Raadiosalvesti oli Claude'i rakenduses ja on nüüd eemaldatud"""
    f = folder / "claude_desktop_config.json"
    if not f.is_file():
        return False
    data = json.loads(f.read_text(encoding="utf-8-sig") or "{}")
    if str(HERE / "raadio.py") not in ((data.get("mcpServers") or {}).get("raadiosalvesti") or {}).get("args", []):
        return False
    del data["mcpServers"]["raadiosalvesti"]
    write_same(f, json.dumps(data, ensure_ascii=False, indent=2))
    return True


def drop_codex(folder):
    f = folder / "config.toml"
    if not f.is_file():
        return False
    lines = f.read_bytes().decode("utf-8", "surrogateescape").splitlines(True)
    out, block, inside = [], [], False
    for line in lines:
        if re.match(r"\s*\[", line) and not re.match(r"\s*\[\s*[\"']", line):  # tabeli päis, mitte loendi rida
            inside = bool(re.match(r"""\s*\[\s*mcp_servers\s*\.\s*["']?raadiosalvesti["']?\s*[.\]]""", line))
        (block if inside else out).append(line)
    if json.dumps(str(HERE / "raadio.py"), ensure_ascii=False) not in "".join(block):
        return False
    write_same(f, "".join(out).rstrip() + "\n" if "".join(out).strip() else "")
    return True


# --- eemaldamine ----------------------------------------------------------------
def remove_service(r):
    if r.MAC:
        if ours(r.mac_plist()):
            r.mac_plist().unlink()
        drop_alias(HOME / ".zshrc")
    elif r.LINUX:
        unit = HOME / ".config/systemd/user" / f"{r.LINUX_UNIT}.service"
        if ours(unit):
            r.systemctl("disable", r.LINUX_UNIT)
            unit.unlink()
            r.systemctl("daemon-reload")
            r.systemctl("reset-failed", r.LINUX_UNIT)
        cmd = HOME / ".local/bin/raadio"
        if ours(cmd):
            cmd.unlink()
    elif r.WIN:
        r.ps(f"Unregister-ScheduledTask -TaskName '{r.WIN_TASK}' -Confirm:$false")


def other_copy(r):
    """Teise koopia taustateenus: seaded, salvestused ja kõnetuvastus on neil ühised."""
    f = r.mac_plist() if r.MAC else HOME / ".config/systemd/user" / f"{r.LINUX_UNIT}.service"
    return not r.WIN and f.exists() and not ours(f)  # Windowsis on paigalduse kaust alati sama


def remove_speech(r):
    import speech_lite
    import speech_setup
    if r.MAC:
        if speech_setup.plist_path().exists() or speech_setup.MODEL_DIR.exists():
            speech_setup.remove()
            speech_setup.LOG.unlink(missing_ok=True)
    elif speech_lite.DIR.exists():
        shutil.rmtree(speech_lite.DIR, ignore_errors=True)  # Pythoni pakett läheb koos rakenduse kaustaga
        remove_empty(speech_lite.DIR.parent)
        print("✓ Kõnetuvastus ja mudel on eemaldatud")


def remove_mcp(r):
    for name, folder, drop in (("Claude", r.claude_app_dir(), drop_claude), ("ChatGPT / Codex", r.codex_dir(), drop_codex)):
        try:
            if folder and drop(folder):
                print(f"✓ Raadiosalvesti ühendus on eemaldatud: {name}")
        except (ValueError, AttributeError, TypeError, OSError) as e:
            print(f"⚠ {name}: seadete faili ei õnnestunud muuta ({e}) – eemalda „raadiosalvesti“ rakenduse seadetest ise")


def remove_firewall(r):
    """Windowsi tulemüüri reegli lisas installer administraatorina – ka eemaldamine vajab seda."""
    find = f"Get-NetFirewallRule -DisplayName '{r.WIN_TASK}' -ErrorAction SilentlyContinue"
    if not r.ps(f"({find}).Name").stdout.strip():
        return
    print("Eemaldan tulemüüri reegli (Windows võib küsida administraatori kinnitust)…")
    drop = f"Remove-NetFirewallRule -DisplayName '{r.WIN_TASK}'"
    r.ps(f"try {{ {drop} -ErrorAction Stop }} catch {{ Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden "
         f"-ArgumentList '-NoProfile', '-Command', \"{drop}\" }}")
    if r.ps(f"({find}).Name").stdout.strip():
        print(f"⚠ Tulemüüri reegel „{r.WIN_TASK}“ jäi alles – selle saab eemaldada Windowsi tulemüüri seadetes")


def remove_app_windows(app, log):
    """Töötav Python hoiab oma kausta lukus: kustutab eraldi protsess, kui see käsk on lõppenud."""
    script = ("$p = $env:RAADIO_RM -split '\\|'; Wait-Process -Id $env:RAADIO_PID -Timeout 60 -ErrorAction SilentlyContinue; "
              "for ($i = 0; $i -lt 60; $i++) { Start-Sleep 1; "
              "foreach ($x in $p) { Remove-Item -LiteralPath $x -Recurse -Force -ErrorAction SilentlyContinue }; "
              "if (-not ($p | Where-Object { Test-Path -LiteralPath $_ })) { break } }; "
              "$root = Split-Path $p[0]; if (-not (Get-ChildItem -LiteralPath $root -Force)) { Remove-Item -LiteralPath $root }")
    local = Path(os.environ["LOCALAPPDATA"])
    paths = [app, local / "Microsoft/WindowsApps/raadio.cmd", log]
    subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], cwd=str(HOME),
                     env=dict(os.environ, RAADIO_RM="|".join(str(p) for p in paths), RAADIO_PID=str(os.getpid())),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)


def inside(path, folder):
    return path == folder or folder in path.parents


def yes(question):
    return input(question + " [j/E] ").strip().lower() in ("j", "jah")


def main(r, rec, version):
    """r = raadio.py, rec = kuku_recorder.py (väldib ringviidet)"""
    app = rec.APP_ROOT
    if r.DOCKER:
        return print("Konteineri eemaldab Docker (kaustas, kus on docker-compose.yml):\n  docker compose down\n"
                     "NAS-is: Container Station vms → raadiosalvesti → Stop, Remove.\n"
                     "Salvestused (/data) ja seaded (/config) jäävad NAS-i kaustadesse alles – kustuta need soovi korral ise.")
    if not (r.MAC or r.WIN or r.LINUX):
        return print("Toetatud on macOS, Windows ja Linux.")
    if (app / ".git").exists() or not version:
        return print("See on arenduskoopia (git) – seda `raadio eemalda` ei puuduta. Käsitsi eemaldamise juhis on failis AGENTS.md.")

    e = r.env()
    conf = Path(rec.CRED_FILE).expanduser().resolve()
    r2 = (e.get("STORAGE") or ("r2" if e.get("R2_SECRET_ACCESS_KEY") else "local")).lower() == "r2"
    data = None if r2 else Path(e.get("LOCAL_DIR") or "~/Music/Raadiosalvestaja").expanduser().resolve()
    log = r.log_file().expanduser().resolve()
    # rakenduse kaust kustub tervikuna, seega ei tohi seal olla midagi, mis peab alles jääma
    if inside(HOME.resolve(), app) or inside(conf, app) or (data and inside(data, app)):
        return print(f"Salvestused või seaded on rakenduse kaustas ({app}) – automaatselt ei eemalda. Tõsta need mujale ja proovi uuesti.")

    if other_copy(r):
        return print(f"Taustateenus kuulub teisele Raadiosalvesti koopiale, mis kasutab samu seadeid ja salvestusi – midagi ei eemaldatud.\n"
                     f"Kui see koopia on üleliigne, kustuta ise kaust {app}")

    print("Raadiosalvesti eemaldamine\n\nEemaldatakse:")
    print("  • taustateenus ja käsk `raadio`\n  • kõnetuvastus koos mudeliga ning ühendus Claude'i ja ChatGPT rakendusega (kui on)")
    print(f"  • rakenduse kaust: {app}")
    files = data_files(data) if data and data.is_dir() else []
    if r2:
        print("\nSalvestused on Cloudflare R2-s ja jäävad sinna alles.")
    elif files:
        recs = [p for p in files if p.parent.name == "rec" and p.suffix == ".mp3"]
        locked = {Path(k).name for k in read_locked(data)} & {p.name for p in recs}
        gb = sum(p.stat().st_size for p in recs) / 1e9
        print(f"\nSalvestusi: {len(recs)} ({gb:.1f} GB)".replace(".", ",") + (f", neist 🔒 {len(locked)}" if locked else "") + f"\n  {data}")
        print("Nende kohta küsin eraldi.")
    elif not data.is_dir():
        print(f"\nSalvestuste kausta ei leitud ({data}) – kui see on välisel kettal, jääb seal kõik alles.")
    st = r.read_status() if data and data.is_dir() else None
    if st and st.get("recording") and r.running():
        print("\n⚠ Praegu käib salvestus – see katkeb.")

    print()
    if not yes("Kas eemaldada Raadiosalvesti sellest arvutist?"):
        return print("Katkestatud – midagi ei muudetud.")
    wipe_data = bool(files) and input(
        "Kas kustutada ka kõik salvestused, tekstid, teemad ja saadete valikud? Tagasi neid ei saa.\n"
        "Kustutamiseks kirjuta „kustuta“ (Enter = jäävad alles): ").strip().strip("„“\"'").lower() == "kustuta"
    wipe_conf = conf.is_file() and yes("Kas kustutada ka seaded (parool" + (", R2 võtmed" if r2 else "") + ")?")
    print()

    if r.running():
        r.stop(ask=False, quiet=True)
        if r.running():
            sys.exit("Salvestit ei õnnestunud peatada – midagi ei eemaldatud. Proovi: raadio stop")
    remove_service(r)
    (rec.STATE_DIR / "done.json").unlink(missing_ok=True)
    remove_empty(rec.STATE_DIR)
    print("✓ Taustateenus on eemaldatud")
    remove_speech(r)
    remove_mcp(r)
    if r.WIN:
        remove_firewall(r)
    left = []
    if wipe_data:
        left += delete_data(data)
        if not left:
            print("✓ Salvestused on kustutatud" + (f" (kaustas {data} on ka muid faile, need jäid alles)" if data.exists() else ""))
    if wipe_conf:
        conf.unlink()
        remove_empty(conf.parent)
        print("✓ Seaded on kustutatud")
    try:
        log.unlink(missing_ok=True)
    except OSError:
        pass  # Windows: äsja peatatud salvesti hoiab logi veel lahti – kustub koos rakenduse kaustaga
    if r.LINUX and log.parent.name == "raadiosalvestaja":
        remove_empty(log.parent)
    os.chdir(HOME)  # Windows ei kustuta kausta, kus keegi parasjagu „sees“ on
    if r.WIN:
        remove_app_windows(app, log)
        print(f"✓ Rakenduse kaust kustub mõne sekundi pärast ({app})")
    else:
        shutil.rmtree(app, ignore_errors=True)
        left += [app] if app.exists() else []
        if not app.exists():
            print("✓ Rakenduse kaust on kustutatud")

    if left:
        print("\n⚠ Kustutada ei õnnestunud:\n" + "\n".join(f"  {p}" for p in left[:10]) + (f"\n  … ja veel {len(left) - 10}" if len(left) > 10 else ""))
    print("\nAlles jäi:")
    if files and not wipe_data:
        print(f"  • salvestused: {data}")
    if conf.is_file():
        print(f"  • seaded: {conf}")
    print("  • ffmpeg ja Python (neid võivad kasutada ka teised programmid)")
    if r.WIN:
        print("  • arvuti unerežiimi seade (muuda: Seaded → Süsteem → Toide)")
    if r.LINUX and Path("/etc/ufw/ufw.conf").exists():
        print(f"  • tulemüüri reegel, kui selle lubasid (eemalda: sudo ufw delete allow {e.get('WEB_PORT') or 8788}/tcp)")
    if r2:
        print("  • Cloudflare'is: R2 bucket salvestustega ja Pages projekt (veebileht) – kustuta need Cloudflare'i lehel")
        print("    ning tühista ka R2 API võti (R2 → Manage API Tokens)")
    if mentions(HOME / ".claude.json"):
        print("  • ühendus Claude Code'is (eemalda: claude mcp remove -s user raadiosalvesti)")
    if mentions(HOME / ".cursor/mcp.json"):
        print("  • ühendus Cursoris: ~/.cursor/mcp.json")
    print("\nTelefoni laaditud saated ja podcastirakenduse tellimused kustuta telefonis ise.")
    if left:
        sys.exit(1)


def read_locked(data):
    try:
        return json.loads((data / "locked.json").read_text(encoding="utf-8")).get("keys", [])
    except (OSError, ValueError, AttributeError):
        return []


def mentions(path):
    try:
        return '"raadiosalvesti"' in path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
