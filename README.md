# Raadiosalvesti

Isiklik ajanihke-salvesti Eesti raadiojaamade **vabalt kättesaadavale otse-eetrile** – nagu vanasti kassettmakk raadio kõrval. Vali kavast saated või sea taimer, sinu arvuti (Mac, Windows või Linux) salvestab need mono-MP3-na – oma kettale või soovi korral Cloudflare R2-sse – ja hiljem kuulad neid telefonist.

Jaamad: Raadio Kuku, Vikerraadio, Raadio 2, Klassikaraadio, Raadio 4, Raadio Tallinn, Sky Plus, Retro FM, Rock FM, Äripäeva raadio ning telekanalid ETV, ETV2 ja ETV+ (ainult heli) (lisa uusi failis [`web/stations.json`](web/stations.json)).

> **⚠️ Ainult isiklikuks kasutamiseks.** See ei ole ühegi raadiojaama ametlik tööriist ega seotud nendega. Salvestused on autoriõigusega kaitstud: ära jaga neid, ära tee lehte avalikuks ega ehita sellest teenust teistele. Tööriist kasutab jaamade avalike veebipleierite voo- ja kava-aadresse, mis võivad igal ajal muutuda. Kasutad omal vastutusel.

## Mida see teeb

- **Kava** järgmiseks 7 päevaks; vali terve saade (iga kord) või üksik episood, soovi korral ka kordused
- **Taimerid** mis tahes jaamale: nädalapäevad + kellaaeg (nt Vikerraadio E–R 07:00–09:00)
- **Taimeriga salvestamine** otse-eetrist, 1 min varu alguses ja 2 min lõpus; katkemisel ühendab uuesti
- **Pikad saated täistundide kaupa** (nt hommikuraadio 06–07, 07–08, …), iga tund kuulatav kohe, kui valmis
- **Pooleli salvestust saab kuulata** – uueneb iga 2 min järel
- **Säilitus saadete kaupa:** hoia alles N viimast saatepäeva (vana kustub, kui uus on valmis) või vaikimisi 14 päeva
- **🔒 Lukusta:** salvestus (kogu saatepäev) jääb alles ka siis, kui säilitusaeg möödub – nt saade, mida tahad hiljem uuesti kuulata.
- **Pleier:** jätkab sealt, kus pooleli jäi; 15 s / 30 s kerimine, kiirus 1–2×, lukustuskuva juhtnupud, klaviatuuri otseteed
- **Otse-eeter:** ▶ Otse kuulab valitud jaama kohe
- **Salvesta kohe:** ⏺ Salvesta paneb valitud jaama kohe salvestama 30–180 minutiks (pikem salvestus jaguneb täistundide kaupa); „Lõpeta kohe“ peatab ja salvestatu jääb alles
- **Teemad:** sinu AI-agent jagab saate teemadeks – klõpsa ja hüppa otse huvitava jutu juurde, ka podcastirakenduses
- **Palu oma AI-assistendil saateid ja teemasid otsida või kohe ka ette mängida** (R2 režiim), telefonis ja arvutis: saad lingi, mis avab saate õigest kohast
- **Telefoni laadimine** kuulamiseks ilma võrguta või MP3 failina
- **Heli:** mono 64 kbps (vaikimisi, jutusaated) või stereo 128 kbps (muusika) – „Minu saated“ → Salvestuse heli
- Katkenud salvestus päästetakse sildiga „katkestatud“

## Ülesehitus

Kaks režiimi – veebileht ja salvesti on mõlemas samad:

```
Kohalik (vaikimisi):  Mac: salvesti + veebiserver + kaust ~/Music/Raadiosalvestaja  ◀── telefon (koduvõrk / Tailscale)
R2:                   Mac: salvesti ──▶ Cloudflare R2 ◀── Cloudflare Pages (web/)  ◀── telefon (kõikjal)
```

- **Kohalik:** pilve pole vaja. Arvuti jagab lehte ise (Macis `http://<mac>.local:8788`, mujal `http://<arvuti-IP>:8788`). Kodust väljas ligipääsuks vt [Tailscale](#kodust-väljas-tailscale).
- **R2:** salvestused Cloudflare R2-s, leht Cloudflare Pages'is parooli taga, kuulamine kõikjal.

**Kava allikad.** Kuku kava laeb salvesti (`schedule.json`). ERR-i kava-API on robotikaitse taga, seetõttu laeb ERR-i kava veebileht sinu brauseris (nagu ERR-i enda leht) ja kirjutab valitud saated konkreetsete kellaaegadena `config.json`-i. „Salvesta kõik saated“ ERR-i jaamades uueneb seega iga kord, kui lehe avad – ava see vähemalt kord nädalas. Taimerid töötavad ilma kavata.

**Telefoni laadimine.** Salvestuse menüüst (⋯):
- **⬇ Laadi telefoni** – salvestus jääb brauserisse, leht ja pleier töötavad ka ilma võrguta (📱). Vajab **https**-i: R2/Pages režiimis alati olemas, kohalikus režiimis Tailscale'iga. iPhone'is lisa leht avaekraanile (Jaga → Lisa avaekraanile), muidu võib Safari andmed mõne nädala pärast kustutada.
- **Salvesta failina** – MP3 telefoni Failid-äppi, töötab alati.

**ERR-i kava.** ERR muutis oma saiti ega luba kava enam teistel lehtedel laadida. Kava tood ise: Kava → mõni ERR-i jaam → lohista nupp **„📻 ERR → Raadiosalvesti“** brauseri järjehoidjaribale (kui riba pole näha, Chrome'is: Seaded → Välimus → Järjehoidjariba → Kuva alati), ava [eestiraadio.err.ee](https://eestiraadio.err.ee) ja klõpsa järjehoidjat. Tellitud ERR-i saated salvestatakse nagu varem ja jätkuvad nädalamustri järgi ka pärast seda, kui toodud kava (~9 päeva) lõpeb – uuenda kava siis, kui ERR saatekava muudab.

**Telekanalid (ainult heli).** ETV, ETV2 ja ETV+ jutusaateid saab salvestada ja kuulata nagu raadiot; pilti ei salvestata. Telekava laeb veebileht ise, järjehoidjat pole vaja. Tellitud saated jätkuvad nädalamustri järgi; kui ERR kava muudab, uueneb see lehe avamisel. Ostetud filme ja sarju kavas ei ole. Võõrkeelne jutt, mis telepildis on subtiitritega, jääb tõlketa.

**Autos (Android Auto, CarPlay).** „Minu saated“ → **Podcast** → lülita sisse ja lisa aadress podcastirakendusse: **AntennaPod** (Android) või **Apple Podcasts** (iPhone). Rakendus laeb salvestused telefoni, autos kuulad neid nagu podcaste. Feedi aadressis on salajane võti (`config.json` → `feed_token`), mis avab ainult salvestused; võtit saab vahetada. Ära kasuta Pocket Castsi ega Overcasti – need loevad feede oma serverite kaudu.

<details><summary><b>AntennaPod lühidalt</b> (Android, Android Auto)</summary>

1. Paigalda [AntennaPod](https://antennapod.org) (Google Play või F-Droid).
2. Raadiosalvesti lehel: **Minu saated → Podcast → Kopeeri** (kõik salvestused või üks saade).
3. AntennaPodis: **＋ (Lisa podcast) → „Lisa podcast RSS-aadressiga“** → kleebi aadress → **Telli**.
4. **Seaded → Allalaadimised:**
   - **Automaatne allalaadimine** sees, **ainult Wi-Fi-s** (soovi korral Wi-Fi filtriga ainult koduvõrk)
   - **Uuendamise intervall** nt iga tund – tunniosad jõuavad telefoni peaaegu kohe
   - **Episoodide kustutamine** „pärast kuulamist“, et telefon täis ei saaks
5. Autos: Android Auto → AntennaPod – allalaaditud salvestused mängivad ka ilma võrguta.

Kohalikus režiimis uuendab AntennaPod ainult siis, kui telefon arvuti aadressini ulatub (koduvõrk või Tailscale); mujal kuulad juba allalaaditut.
</details>

## Paigaldus

Vaja: macOS, Windows 10/11 või Linuxi (systemd; nt Ubuntu, Debian, Raspberry Pi OS, Fedora) arvuti, mis on pidevalt sees.

### Kohalik režiim (soovitatav)

**macOS** (Terminal):
```bash
curl -fsSL https://raadio.mastering.ee/install | zsh
```

**Linux** (terminal; sobib hästi ka Raspberry Pi):
```bash
curl -fsSL https://raadio.mastering.ee/linux | bash
```

**NAS / Docker** (QNAP Container Station, Synology Container Manager, Unraid, TrueNAS või `docker compose`): kopeeri [`docker-compose.yml`](docker-compose.yml), muuda parool (`RAADIO_PASS`), NAS-i aadress (`RAADIO_HOST`) ja kaustad (salvestuste kaust olemasoleva ühiskausta alla – loo see enne File Stationis, muidu võib Docker selle teha süsteemikettale), käivita. NAS laeb alla valmis konteineri `ghcr.io/pilvre/raadio` (amd64, arm64, armv7; ehitatakse GitHubis igal avaldamisel, `Dockerfile`); salvestused on `/data`, seaded `/config` all. Uuendus: konteinerirakenduses *Recreate* või `docker compose pull && docker compose up -d`. Olek: `docker exec raadiosalvesti raadio`, logi: `docker logs -f raadiosalvesti`.

**Windows 10/11** (PowerShell):
```powershell
irm https://raadio.mastering.ee/install.ps1 | iex
```

Installer paigaldab vajadusel ffmpeg-i ja Pythoni (macOS: Homebrew, Windows: winget, Linux: apt/dnf/pacman – võib küsida arvuti parooli), laeb tööriista alla ja küsib, kas hoida salvestused arvutis või Cloudflare R2-s. Käsitsi: `git clone https://github.com/pilvre/raadio.git && cd raadio/recorder && ./install.sh` (Windowsis `install.ps1`, Linuxis `install-linux.sh`).

Installer näitab lõpus kaks aadressi: samas arvutis `http://localhost:8788`, telefonis (samas Wi-Fi võrgus) nt `http://minu-mac.local:8788` või `http://<arvuti-IP>:8788`. Kehtivat aadressi näitab alati käsk `raadio`. Logi sisse kasutajanime ja parooliga, mille installerile andsid (vaikimisi kasutajanimi `raadio`; ununes? `raadio parool` näitab kasutajanime ja laseb parooli lähtestada). Salvestused on kaustas `~/Music/Raadiosalvestaja`, seaded failis `~/.config/raadiosalvestaja/config.env`.

Windowsis: luba installeril lisada tulemüüri reegel (muidu telefon lehte ei näe) ja hoia arvuti ärkvel.

Kui projekt on välisel kettal ja macOS küsib Pythonile ligipääsu („Removable Volumes“), luba see.

### Kodust väljas: Tailscale

[Tailscale](https://tailscale.com) (tasuta) teeb Maci telefonile kättesaadavaks ka kodust väljas – ilma ruuteri seadistamise ja avaliku aadressita:

1. Paigalda Tailscale Macile ja telefonile, logi mõlemas sama kontoga sisse
2. Macis: `tailscale serve --bg 8788`
3. Ava telefonis `https://<mac-nimi>.<tailnet>.ts.net` – https-iga töötab ka **⬇ Laadi telefoni**

### R2 režiim (Cloudflare)

Vaja lisaks: Node.js, Cloudflare konto.

1. **R2:** Cloudflare (vajadusel tee esmalt tasuta konto) → **Storage & Databases → R2 Object Storage → Create bucket** (nt `raadio`). **Manage API tokens → Create API token**: *Object Read & Write*, ainult see bucket.
2. **Salvesti:** installer → vali 2) Cloudflare R2, täida avanevas failis konto ID ja võtmed, käivita installer uuesti.
3. **Veebileht:** tee GitHubis (tasuta konto) repost koopia (fork) → Cloudflare **Compute → Workers & Pages → Create → Pages → Connect to Git** → sinu fork
   - Build command: *(tühi)*, Build output: `public`, Root directory: `web`
   - NB: vali **Pages**, mitte Worker (Cloudflare pakub vaikimisi Workerit), ja sea *Root directory (advanced)*. Kui see jääb tühjaks, näitab sinu aadress hoopis tutvustuslehte – paranda: Settings → Build → Root directory `web` → uus deploy.
   - Kui bucketi nimi pole `raadio`, muuda `web/wrangler.toml` (binding `KUKU`)
   - **Settings → Variables and Secrets** (tüüp *Secret*): `AUTH_USER` (kasutajanimi) ja `AUTH_PASS` (parool), seejärel **Retry deployment**

Ilma `AUTH_USER`/`AUTH_PASS` saladusteta ei lase leht kedagi sisse.

## Teemad: hüppa otse huvitava jutu juurde

Sinu enda AI-agent loeb saate teksti läbi ja jagab saate teemadeks. Teemad on klõpsatavad salvestuse all ja pleieris ning peatükkidena podcastirakenduses (AntennaPod; Apple Podcasts alates iOS 26.2).

**Vaja on:** saate teksti – selle teeb sinu arvuti ise – ja AI-agenti samas arvutis.

**1. Kõnetuvastus (üks kord):** käivita `raadio tekst`. Apple Siliconiga Macis (M1 või uuem) laeb see täpsema mudeli: 1,6 GB, pärast jääb kettale 0,9 GB ja server hoiab mälus umbes 1,2 GB. Windowsis ja Linuxis (64-bitine) laeb väikese mudeli (umbes 180 MB), mis töötab tavalise protsessoriga; lõpus ütleb käsk, kui kaua tunnine saade sinu arvutis aega võtab. Heli arvutist ei lahku. Eemaldamine: `raadio tekst eemalda`. Mujal saab kasutada oma whisper-serverit (`WHISPER_URL`, vt [AGENTS.md](AGENTS.md)).

**2. Agent (üks kord):**

| Agent | |
|---|---|
| Claude'i rakendus (Mac, Windows) | käivita `raadio mcp claude`, sulge Claude täielikult ja ava uuesti |
| ChatGPT rakendus (Mac, Windows), Codex | käivita `raadio mcp chatgpt`, sulge ChatGPT täielikult ja ava uuesti. Küsi **Codexi** vestluses selles arvutis – tavaline Chat, pilv, veeb ja telefon kohalikku ühendust ei näe |
| Claude Code, Cursor jt | `raadio mcp` näitab sinu arvuti jaoks valmis käsku |

**Edaspidi:**

1. Vali saatel „Transkribeeri“ – kavas, „Minu saadetes“ või üksiku salvestuse all. Tekst tekib pärast salvestust ise.
2. Palu agendil teemad teha. Räägi vabas vormis nagu ikka AI-assistendiga, nt „tee uutele saadetele teemad“. Võib ka ajastada, nt Claude’is „tee iga päev kell 10.20 uutele hommikuraadio saadetele teemad“ (jäta pärast saate lõppu umbes 20 minutit; arvuti ja assistendi rakendus peavad töötama).
3. Värskenda lehte või podcasti-feedi.

Kindlaid käske pole. Küsida võid ka muud: „Mis saates räägiti Rail Balticust?“, „Tee tänasest Digitunnist lühikokkuvõte“, „Paranda Sihiku teemades külalise nimi“.

Agent näeb ainult salvestuste nimekirja, tekste ja teemasid; kustutada ega seadeid muuta ta Raadiosalvesti kaudu ei saa. Loetud tekst läheb sinu valitud AI-teenusesse ja kulutab selle limiiti (tund juttu ≈ 50 000 tähemärki). Tekstid ja teemad on isiklikuks kasutuseks nagu salvestusedki.

**Küsi teemade kohta ka veebiassistendilt (R2 režiim).** „Minu saated“ → **Teemad AI-assistendile** → „Loo teemade link“ → „Kopeeri juhis“ ja kleebi see assistendi (nt Muse) vestlusesse. Assistent peab oskama veebiaadresse avada. Ta saab lugeda, mis saated on salvestatud, millal ja mis teemadel, aga mitte heli, täistekste ega seadeid. Teemade ajalugu jääb alles ka siis, kui salvestus kustub. Link on salajane: ära jaga seda; võtit saab igal ajal vahetada.

**Palu oma AI-assistendil saateid ja teemasid otsida või kohe ka ette mängida – telefonis ja arvutis (R2 režiim).** „Minu saated“ → **AI-assistent telefonis (MCP)** → „Loo MCP aadress“ → „Kopeeri“. Claude: ava arvutis claude.ai → Settings → Connectors → Add custom connector, kleebi aadress. **Sisselogimist pole vaja**, sest võti on juba aadressis: kui küsitakse autentimist, ära vali OAuthi, vaid ilma sisselogimiseta (*No authentication*). Seejärel töötab ühendus nii arvutis kui ka telefonis. Teistes assistentides sõltub kohandatud MCP-ühenduse lisamine paketist. Küsi nt „millest täna hommikul räägiti?“ või „kus oli juttu elektri hinnast, anna link“ – link avab sinu salvesti lehe õigest kohast (vahel tuleb ise ▶ vajutada). Assistent saab lugeda saadete nimekirja, teemasid ja täistekste, aga mitte midagi muuta. Aadress on salajane ja kuulub ainult sinu lehele: ära jaga seda; võtit saab igal ajal vahetada.

**Muse:** kõige lihtsam on paluda link, nt „anna link kohta, kus räägiti elektri hinnast“, vajutada sellele ja siis ▶. Muse võib lehe avada ka ise oma brauseris. Siis kuuled heli alles pärast brauseri ülevõtmist, seepärast palu tal saade õiges kohas pausile jätta, muidu mängib see vaikuses edasi. Kui leht küsib parooli, sisesta see ise lehel, mitte vestluses.

## Taustateenuse juhtimine

| Käsk | |
|---|---|
| `raadio` | olek, mida salvestab, järgmised salvestused, veebilehe aadress, viimased logiread |
| `raadio stop` / `start` / `restart` | |
| `raadio log` | logi reaalajas (Ctrl+C väljub) |
| `raadio url` | veebilehe aadress |
| `raadio test [sek] [jaam]` | testsalvestus, nt `raadio test 30 vikerraadio` |
| `raadio update` | uuenda uusimale versioonile (seaded ja salvestused jäävad alles) |
| `raadio tekst` | paigalda kõnetuvastus, et saated saaksid teksti (Apple Siliconiga Mac, Windows, Linux) |
| `raadio mcp` | ühenda oma AI-agent, mis teeb saadetele teemad (vt [Teemad](#teemad-hüppa-otse-huvitava-jutu-juurde)) |
| `raadio parool` | näita kasutajanime, sea uus parool või eemalda see (ununenud parool) |
| `raadio eemalda` | eemalda Raadiosalvesti sellest arvutist; salvestuste ja seadete kustutamise kohta küsib eraldi |

**Eemaldamine.** `raadio eemalda` näitab enne, mida ta eemaldab: taustateenuse, kõnetuvastuse, ühenduse Claude'i ja ChatGPT rakendusega ning rakenduse kausta. **Salvestused jäävad alles**, kui sa ei kirjuta küsimisel sõna `kustuta`; ka siis kustuvad ainult salvesti enda failid, mitte muu samas kaustas olev. Cloudflare'i (R2) variandis kustuta bucket ja Pages projekt Cloudflare'i lehel ise. Dockeris: `docker compose down`.

**Uuendused.** Salvesti kontrollib kord 12 tunni jooksul faili `https://raadio.mastering.ee/version.json` (muid andmeid ei saadeta). Kui on uuem versioon, näitavad seda veebileht („⬆ Uuendus saadaval“) ja `raadio`. Uuenda käsuga `raadio update` – see hoiatab, kui salvestus parasjagu käib. Kontrolli saab välja lülitada: `UPDATE_CHECK=0` seadete failis. **Cloudflare'i (R2) variandis** tuleb veebileht sinu GitHubi koopiast – uuenda seda GitHubis: oma koopia → **Sync fork → Update branch** (leht näitab „⬆ Uuenda veebilehte“, kui salvesti on uuem).

**Statistika.** raadio.mastering.ee loendab ainult päevaseid arve (lehe avamised, paigaldused, uuendused ja uuenduste kontrollid) – IP-aadresse ega muid isikuandmeid ei salvestata (`site/functions/`).

Taustateenus: macOS-is launchd (`~/Library/LaunchAgents/ee.raadiosalvestaja.plist`), Windowsis Task Scheduler (`Raadiosalvestaja`), Linuxis systemd kasutajateenus (`~/.config/systemd/user/raadiosalvestaja.service`, linger – käivitub ka ilma sisselogimiseta).
Logi: macOS `~/Library/Logs/raadiosalvestaja.log`, Windows `%LOCALAPPDATA%\Raadiosalvestaja\salvestaja.log`, Linux `~/.local/state/raadiosalvestaja/salvesti.log`.

## Arendus

```bash
cd web && npm install
printf 'AUTH_USER=test\nAUTH_PASS=test\nDEV_NO_AUTH=1\n' > .dev.vars
npm run dev    # http://localhost:8788, lokaalne R2 simulatsioon
```

Voo aadressid on failis `web/stations.json`. Kuku omad saab üle kirjutada ka failis `config.env` (`KUKU_STREAM_URL`, `KUKU_SCHEDULE_URL`).

Lokaalselt parooli vältimiseks lisa `.dev.vars` faili `DEV_NO_AUTH=1` (töötab ainult `localhost`-is).

## Litsents

MIT – vt [LICENSE](LICENSE). Litsents puudutab ainult koodi, mitte salvestatavat sisu.
