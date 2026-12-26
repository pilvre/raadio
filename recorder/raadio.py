#!/usr/bin/env python3
"""Raadiosalvesti juhtkäsk (Mac, Windows, Linux).

    raadio            olek: kas töötab, mida salvestab, veebilehe aadress, viimased logiread
    raadio start|stop|restart
    raadio log        logi reaalajas (Ctrl+C väljub)
    raadio url        veebilehe aadress
    raadio test [sekundid] [jaam]   testsalvestus
    raadio update     uuenda uusimale versioonile (seaded ja salvestused jäävad alles)
    raadio parool     näita kasutajanime, sea uus parool või eemalda see (kohalik veebileht)
    raadio tekst      paigalda kõnetuvastus, et saated saaksid teksti (Apple Siliconiga Mac, Windows, Linux; eemalda: raadio tekst eemalda)
    raadio mcp        ühenda oma AI-agent (Claude, Cursor, Codex): transkriptid ja teemaplokid
    raadio mcp claude | chatgpt   lisa Raadiosalvesti Claude'i või ChatGPT rakendusse
    raadio eemalda    eemalda Raadiosalvesti sellest arvutist (salvestuste ja seadete kohta küsib eraldi)
"""

import os
import plistlib
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kuku_recorder as rec  # noqa: E402
from storage import make_storage  # noqa: E402

MAC = sys.platform == "darwin"
WIN = sys.platform == "win32"
DOCKER = bool(os.environ.get("RAADIO_DOCKER"))  # konteineris (NAS): teenust haldab Docker
LINUX = sys.platform.startswith("linux") and not DOCKER
LINUX_UNIT = "raadiosalvestaja"
MAC_LABELS = ["ee.raadiosalvestaja", "ee.kuku.salvestaja"]  # uus, vana
WIN_TASK = "Raadiosalvestaja"
NO_WINDOW = {"creationflags": 0x08000000} if WIN else {}


def sh(cmd, check=False):
    return subprocess.run(cmd, capture_output=True, text=True, check=check, **NO_WINDOW)


def ps(script):
    return sh(["powershell", "-NoProfile", "-NonInteractive", "-Command", script])


# --- teenus -------------------------------------------------------------------
def mac_label():
    for label in MAC_LABELS:
        if (Path.home() / "Library/LaunchAgents" / f"{label}.plist").exists():
            return label
    return MAC_LABELS[0]


def mac_plist():
    return Path.home() / "Library/LaunchAgents" / f"{mac_label()}.plist"


def systemctl(*args):
    os.environ.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    return sh(["systemctl", "--user", *args])


DOCKER_HELP = ("Konteineris haldab salvestit Docker (NAS-is nt Container Station):\n"
               "  taaskäivitus:  docker restart raadiosalvesti\n"
               "  logi:          docker logs -f raadiosalvesti\n"
               "  uuendus:       docker compose pull && docker compose up -d  (Container Stationis: Recreate)")


def running():
    if DOCKER:
        return True  # see käsk jookseb salvesti konteineri sees
    if LINUX:
        return systemctl("is-active", "--quiet", LINUX_UNIT).returncode == 0
    if MAC:
        return sh(["launchctl", "print", f"gui/{os.getuid()}/{mac_label()}"]).returncode == 0
    if WIN:
        return ps(f"(Get-ScheduledTask -TaskName '{WIN_TASK}' -ErrorAction SilentlyContinue).State").stdout.strip() == "Running"
    return False


def kill_windows_ffmpeg():
    # Windowsis ei sure lapsprotsessid koos vanemaga
    ps("Get-CimInstance Win32_Process -Filter \"Name='ffmpeg.exe'\" | "
       "Where-Object { $_.CommandLine -like '*write_xing*' } | Invoke-CimMethod -MethodName Terminate | Out-Null")


def show_access():
    """Veebilehe aadress (+ kasutajanimi), kui arvuti ise lehte jagab."""
    u = url()
    if not u:
        return
    e = env()
    if DOCKER:
        print(f"  🌐 {u}")
        print(f"  Kasutajanimi: {e.get('WEB_USER') or 'raadio'}" if e.get("WEB_PASS")
              else "  Parool puudub – lisa docker-compose.yml-i RAADIO_PASS")
        return
    print(f"  🌐 selles arvutis: http://localhost:{u.rsplit(':', 1)[1]}")
    print(f"  📱 telefonis (samas Wi-Fi-s): {u}")
    if e.get("WEB_PASS"):
        print(f"  Kasutajanimi: {e.get('WEB_USER') or 'raadio'}   (parool ununes? raadio parool)")
    else:
        print("  Parool puudub – lehele pääseb igaüks samas võrgus (lisa: raadio parool)")


def start():
    if running():
        print("juba töötab")
        return show_access()
    if MAC:
        for _ in range(5):
            if sh(["launchctl", "bootstrap", f"gui/{os.getuid()}", str(mac_plist())]).returncode == 0 or running():
                break
            time.sleep(2)
    elif WIN:
        ps(f"Start-ScheduledTask -TaskName '{WIN_TASK}'")
    elif LINUX:
        systemctl("start", LINUX_UNIT)
    time.sleep(2)
    if running():
        print("käivitatud")
        show_access()
    else:
        print("käivitamine ebaõnnestus – vaata: raadio log")


def stop(ask=True, quiet=False):
    st = read_status()
    if ask and st and st.get("recording") and sys.stdin.isatty():
        if input("Praegu käib salvestus – see katkeb. Peatada ikkagi? [j/E] ").strip().lower() != "j":
            return
    if not running():
        return print("juba peatatud")
    if MAC:
        sh(["launchctl", "bootout", f"gui/{os.getuid()}/{mac_label()}"])
        for _ in range(20):  # bootout on asünkroonne – oota, kuni teenus on päriselt kinni
            if not running():
                break
            time.sleep(0.5)
    elif WIN:
        ps(f"Stop-ScheduledTask -TaskName '{WIN_TASK}'")
        kill_windows_ffmpeg()
    elif LINUX:
        systemctl("stop", LINUX_UNIT)
    if quiet:
        return
    print("peatatud (käivitub uuesti 'raadio start' või arvuti taaskäivitusega)")


def restart():
    if LINUX:
        systemctl("restart", LINUX_UNIT)
    elif MAC and running():
        sh(["launchctl", "kickstart", "-k", f"gui/{os.getuid()}/{mac_label()}"])
    else:
        stop(ask=False)
        start()
        return
    print("taaskäivitatud")
    show_access()


# --- olek ---------------------------------------------------------------------
def env():
    return rec.load_env(rec.CRED_FILE)


def log_file():
    e = env()
    if e.get("LOG_FILE"):
        return Path(e["LOG_FILE"]).expanduser()
    if MAC and mac_plist().exists():
        return Path(plistlib.loads(mac_plist().read_bytes()).get("StandardOutPath", ""))
    return Path.home() / "Library/Logs/raadiosalvestaja.log"


def read_status():
    try:
        return make_storage(env()).get_json("status.json", None)
    except Exception:
        return None


def url():
    e = env()
    st = make_storage(e)
    if st.kind != "local" and e.get("WEB") != "1":
        return None
    return f"http://{rec.lan_address()}:{e.get('WEB_PORT') or 8788}"


def fmt_time(iso):
    return rec.parse_ts(iso).astimezone().strftime("%d.%m %H:%M")


def status():
    on = running()
    print("● töötab" if on else "○ peatatud")
    st = read_status()
    if st:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(st["updated"])).total_seconds() / 60
        if on and age > 3:
            print(f"  ⚠ salvesti pole {round(age)} min ühendust võtnud")
        for r in st.get("recording") or []:
            print(f"  ⏺ salvestab: {r['title']} ({round((r.get('bytes') or 0) / 1048576)} MB)")
        for n in (st.get("next") or [])[:3]:
            print(f"  ⏭ {fmt_time(n['start'])}  {n['title']}")
        if st.get("last_error"):
            print(f"  ⚠ {st['last_error']}")
        up = st.get("update")
        if up:
            print(f"  ⬆ uuendus saadaval: {st.get('version')} → {up['latest']}" + (f" – {up['notes']}" if up.get("notes") else ""))
            print("    uuenda: raadio update")
    show_access()
    lf = log_file()
    if lf.exists():
        print("\nViimased logiread:")
        print("".join(lf.read_text(encoding="utf-8", errors="replace").splitlines(True)[-5:]), end="")


def follow_log(n=30):
    lf = log_file()
    if not lf.exists():
        return print(f"logi pole veel: {lf}")
    with open(lf, encoding="utf-8", errors="replace") as f:
        print("".join(f.readlines()[-n:]), end="")
        try:
            while True:
                line = f.readline()
                if line:
                    print(line, end="", flush=True)
                else:
                    time.sleep(0.5)
        except KeyboardInterrupt:
            pass


def update():
    """Laeb uusima versiooni (sama installer mis esmasel paigaldusel, ilma küsimusteta)."""
    if (rec.APP_ROOT / ".git").exists() or not rec.local_version():
        return print("See on arenduskoopia (git) – uuenda käsuga: git pull. Automaatne uuendus on paigaldatud koopiale.")
    st = read_status()
    if st and st.get("recording") and sys.stdin.isatty():
        names = ", ".join(r["title"] for r in st["recording"])
        if input(f"Praegu salvestatakse ({names}) – uuendus katkestab selle. Jätkata? [j/E] ").strip().lower() != "j":
            return
    print(f"Praegune versioon: {rec.local_version()}")
    env_ = dict(os.environ, RAADIO_NONINTERACTIVE="1", RAADIO_DIR=str(rec.APP_ROOT))
    if MAC:
        os.execvpe("zsh", ["zsh", "-c", "curl -fsSL 'https://raadio.mastering.ee/install?update=1' | zsh"], env_)
    elif LINUX:
        os.execvpe("bash", ["bash", "-c", "curl -fsSL 'https://raadio.mastering.ee/linux?update=1' | bash"], env_)
    elif WIN:
        # eraldi aknas ja viivitusega: see protsess (venv-i python) peab enne lõppema, muidu on failid lukus
        cmd = ("Start-Sleep 2; $env:RAADIO_NONINTERACTIVE='1'; "
               "irm 'https://raadio.mastering.ee/install.ps1?update=1' | iex; Read-Host 'Valmis – vajuta Enter'")
        subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                         creationflags=0x00000010, env=env_)  # CREATE_NEW_CONSOLE
        print("Uuendus käivitus eraldi aknas.")
    else:
        print("Toetatud on macOS, Windows ja Linux.")


def set_conf(key, value):
    """Muuda/lisa/eemalda rida seadete failis (value=None eemaldab väärtuse)."""
    import re
    path = rec.CRED_FILE
    text = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    line = f"{key}={value if value is not None else ''}"
    if re.search(rf"(?m)^{key}=.*$", text):
        text = re.sub(rf"(?m)^{key}=.*$", lambda m: line, text)
    else:
        text = text.rstrip("\n") + "\n" + line + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def password():
    """Kohaliku veebilehe kasutajanimi ja parool (ununenud parooli lähtestamine)."""
    import getpass
    e = env()
    if make_storage(e).kind != "local":
        return print("R2 režiimis on kasutajanimi ja parool Cloudflare Pages'i seadetes (AUTH_USER, AUTH_PASS).")
    user = e.get("WEB_USER") or "raadio"
    print(f"Kasutajanimi: {user}")
    print("Parool: " + ("seatud" if e.get("WEB_PASS") else "puudub"))
    if not sys.stdin.isatty():
        return
    new_user = input(f"Uus kasutajanimi [{user}]: ").strip() or user
    p1 = getpass.getpass("Uus parool (tühi = ilma paroolita): ")
    if p1:
        if getpass.getpass("Korda parooli: ") != p1:
            return print("Paroolid ei klapi – midagi ei muudetud.")
    elif input("Ilma paroolita pääseb lehele igaüks samas võrgus. Kindel? [j/E] ").strip().lower() != "j":
        return print("Midagi ei muudetud.")
    set_conf("WEB_USER", new_user)
    set_conf("WEB_PASS", p1 or None)
    print("Salvestatud.")
    restart()


def claude_app_dir():
    """Claude'i töölauarakenduse seadete kaust (None = rakendust pole)."""
    if MAC:
        dirs = [Path.home() / "Library/Application Support/Claude"]
    elif WIN:  # Microsoft Store'i pakett hoiab seadeid oma kaustas
        dirs = [*Path(os.environ.get("LOCALAPPDATA", "")).glob("Packages/Claude_*/LocalCache/Roaming/Claude"),
                Path(os.environ.get("APPDATA", "")) / "Claude"]
    else:
        dirs = [Path.home() / ".config/Claude"]
    return next((d for d in dirs if d.is_dir()), None)


def mcp_add_claude(folder, server):
    """Lisab Raadiosalvesti Claude'i rakenduse seadetesse; muud seaded jäävad samaks, vanast failist jääb koopia."""
    import json
    f = folder / "claude_desktop_config.json"
    old = f.read_text(encoding="utf-8-sig") if f.exists() else ""
    data = json.loads(old) if old.strip() else {}
    if (data.get("mcpServers") or {}).get("raadiosalvesti") == server:
        return False
    data["mcpServers"] = {**(data.get("mcpServers") or {}), "raadiosalvesti": server}
    if old:
        f.with_name(f.name + ".enne-raadiosalvesti").write_text(old, encoding="utf-8")
    tmp = f.with_name(f.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    if old:
        tmp.chmod(f.stat().st_mode)
    tmp.replace(f)
    return True


def codex_dir():
    """ChatGPT rakendus, Codex CLI ja IDE laiendus loevad sama faili: ~/.codex/config.toml (None = pole paigaldatud)."""
    d = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    return d if d.is_dir() else None


def mcp_add_codex(folder, server):
    """Lisab Raadiosalvesti faili lõppu; olemasolevaid ridu ei muudeta, vanast failist jääb koopia."""
    import json
    import re
    f = folder / "config.toml"
    old = f.read_text(encoding="utf-8-sig") if f.exists() else ""
    if re.search(r"""(?m)^\s*\[\s*mcp_servers\s*\.\s*["']?raadiosalvesti["']?\s*\]""", old):
        return False
    if re.search(r"(?m)^\s*mcp_servers\s*[=.]", old):
        raise ValueError("mcp_servers on failis teises kujus")
    # JSON-i tekst ja loend on ka korrektne TOML
    block = (f"[mcp_servers.raadiosalvesti]\ncommand = {json.dumps(server['command'], ensure_ascii=False)}\n"
             f"args = {json.dumps(server['args'], ensure_ascii=False)}\n")
    if old:
        f.with_name(f.name + ".enne-raadiosalvesti").write_text(old, encoding="utf-8")
    tmp = f.with_name(f.name + ".tmp")
    tmp.write_text((old.rstrip() + "\n\n" if old.strip() else "") + block, encoding="utf-8")
    if old:
        tmp.chmod(f.stat().st_mode)
    tmp.replace(f)
    return True


def mcp(target=None):
    """Agent käivitab selle ise (stdio); terminalis näitame, kuidas ühendada. `raadio mcp claude|chatgpt` = lisa rakendusse."""
    import json
    import shutil
    if not target and not sys.stdin.isatty():
        import mcp_server
        return mcp_server.serve(make_storage(env()), url())
    if DOCKER:
        cmd, args = "docker", ["exec", "-i", "raadiosalvesti", "raadio", "mcp"]
    else:
        cmd, args = sys.executable, [str(HERE / "raadio.py"), "mcp"]
    server = {"command": cmd, "args": args}
    if target in ("claude", "chatgpt", "codex") and not DOCKER:
        app, site, firm, folder, add = (("Claude", "https://claude.ai/download", "Anthropicu", claude_app_dir(), mcp_add_claude) if target == "claude"
                                        else ("ChatGPT", "https://chatgpt.com/download", "OpenAI", codex_dir(), mcp_add_codex))
        if not folder:
            return print(f"{app} rakendust ei leitud. Paigalda see ({site}), ava korra ja proovi uuesti.")
        try:
            added = add(folder, server)
        except (ValueError, AttributeError, TypeError, OSError) as e:
            return print(f"{app} seadete faili ei õnnestunud muuta ({e}).\nLisa käsitsi – juhise näitab: raadio mcp")
        print(f"✓ Raadiosalvesti on lisatud: {app}." if added else f"Raadiosalvesti on juba lisatud: {app}.")
        print(f"Sulge {app} täielikult (" + ("Cmd+Q" if MAC else "ikoon tegumiribal → Quit") + "), ava uuesti"
              + ("." if target == "claude" else
                 ",\nvali Codex (mitte Chat), ja alusta uut vestlust selles arvutis (mitte pilves)."))
        print("Siis küsi vabas vormis, nt „tee uutele saadetele teemad“ või „millest tänases Sihikus räägiti?“")
        return print(f"NB: {app} saadab loetud tekstid {firm} serverisse.")
    quoted = " ".join(f'"{a}"' if " " in a else a for a in [cmd, *args])
    # Claude Code'i paigaldaja kaust pole alati PATH-is
    cli = Path.home() / ".local/bin" / ("claude.exe" if WIN else "claude")
    claude = f'"{cli}"' if not shutil.which("claude") and cli.exists() else "claude"
    if WIN and claude != "claude":
        claude = "& " + claude
    print("Ühenda oma AI-agent Raadiosalvestiga. Agent peab töötama samas arvutis.\n")
    if not DOCKER:
        print("Claude'i rakendus:\n  raadio mcp claude\n\nChatGPT rakendus (Codexi vestlus):\n  raadio mcp chatgpt\n")
    print(f"Claude Code:\n  {claude} mcp add -s user raadiosalvesti -- {quoted}\n")
    if DOCKER:
        print(f"Codex:\n  codex mcp add raadiosalvesti -- {quoted}\n")
    print("Cursor (~/.cursor/mcp.json) ja teised:")
    print(json.dumps({"mcpServers": {"raadiosalvesti": server}}, ensure_ascii=False, indent=2))
    print("\nSiis küsi vabas vormis, nt „tee uutele saadetele teemad“ või „millest tänases Sihikus räägiti?“ (saatel peab olema tekst – „Transkribeeri“)")
    print("NB: agent saadab loetud tekstid oma AI-teenusesse. Teemad on isiklikuks kasutuseks nagu salvestusedki.")


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "status"
    if DOCKER and cmd in ("start", "stop", "restart", "update", "log"):
        return print(DOCKER_HELP)
    if DOCKER and cmd in ("parool", "password"):
        return print("Konteineris on kasutajanimi ja parool docker-compose.yml-is (RAADIO_USER, RAADIO_PASS) –\n"
                     "muuda seal ja taaskäivita konteiner (Container Stationis: Recreate).")
    if cmd in ("status", "olek"):
        status()
    elif cmd == "start":
        start()
    elif cmd == "stop":
        stop()
    elif cmd == "restart":
        restart()
    elif cmd == "log":
        follow_log(int(argv[2]) if len(argv) > 2 else 30)
    elif cmd == "url":
        print(url() or "veebileht on Cloudflare Pages'is (R2 režiim)")
    elif cmd in ("parool", "password"):
        try:
            password()
        except (KeyboardInterrupt, EOFError):
            print("\nKatkestatud – midagi ei muudetud.")
    elif cmd == "mcp":
        mcp(argv[2] if len(argv) > 2 else None)
    elif cmd == "tekst":
        if DOCKER:
            return print("`raadio tekst` konteineris veel ei tööta. Sea oma whisper-serveri aadress (WHISPER_URL, vt AGENTS.md).")
        import json
        import speech_setup
        streams = {s["id"]: s["stream"] for s in json.loads(rec.STATIONS_FILE.read_text(encoding="utf-8"))}
        speech_setup.main(argv[2] if len(argv) > 2 else None, env(), streams["vikerraadio"])
    elif cmd == "update":
        update()
    elif cmd in ("eemalda", "uninstall"):
        if len(argv) > 2:
            return print("raadio eemalda         eemalda Raadiosalvesti\nraadio tekst eemalda   eemalda ainult kõnetuvastus")
        import uninstall
        try:
            uninstall.main(sys.modules[__name__], rec, rec.local_version())
        except (KeyboardInterrupt, EOFError):
            print("\nKatkestatud.")
    elif cmd == "test":
        subprocess.run([sys.executable, str(HERE / "kuku_recorder.py"), "--test", *argv[2:]])
    else:
        print(__doc__)


if __name__ == "__main__":
    if WIN:
        sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv)
