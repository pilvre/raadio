"""Kiired kontrollid, mis peavad töötama ka vanal Pythonil (macOS-i vaikimisi 3.9)."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.argv = ["test"]
import kuku_recorder as k  # noqa: E402
import webserver as w  # noqa: E402


def test_parse_ts_browser_and_server_formats():
    for s in ["2026-10-05T02:30:00.000Z", "2026-10-11T12:57:10.822Z",
              "2026-10-06T10:00:00.000000+03:00", "2026-10-11T15:57:00+03:00"]:
        assert k.parse_ts(s) == w.parse_ts(s)
        assert k.parse_ts(s).tzinfo is not None


def test_split_hours_and_titles():
    a = datetime(2026, 10, 11, 14, 23).astimezone()
    ep = {"id": "now:r2:1", "title": "t", "title_prefix": "R2 otse", "start": a.isoformat(),
          "end": (a + timedelta(minutes=120)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
          "lineup": [{"start": a.isoformat(), "end": (a + timedelta(hours=3)).isoformat(), "name": "Saade"}]}
    parts = k.split_hours(ep)
    assert len(parts) == 3 and parts[0]["title"].startswith("R2 otse: Saade")


def test_timer_same_start_end_skipped():
    t = {"id": "timer:x", "station": "r", "name": "n", "days": list(range(7)), "start": "07:00", "end": "07:00"}
    assert k.expand_timers([t], datetime.now(timezone.utc)) == []


def test_prune_done():
    now = datetime.now(timezone.utc)
    keys = {"a@" + (now - timedelta(days=5)).isoformat(), "b@" + now.isoformat(), "junk"}
    assert {x.split("@")[0] for x in k.prune_done(keys)} == {"b"}


def test_normalize_config_drops_bad_timers():
    cfg = w.normalize_config({"timers": [{"id": "timer:a", "start": "25:00", "end": "08:00"},
                                         {"id": "timer:b", "station": "r", "days": [0, 9], "start": "07:00", "end": "08:00"}]})
    assert [t["id"] for t in cfg["timers"]] == ["timer:b"] and cfg["timers"][0]["days"] == [0]


def test_fetch_sky_weekly_template():
    data = {"data": [
        {"name": "Hommik", "days": [1, 2, 3, 4, 5], "start_time": "06:00", "end_time": "10:00",
         "show": {"title": "Sky Plus Hommik", "slug": "sky-plus-hommik"}, "cover_image_url": "x.webp"},
        {"name": "Öö", "days": [6], "start_time": "22:00", "end_time": "00:00", "show": None},
    ]}
    orig, k.http_json = k.http_json, lambda url: data
    try:
        now = datetime(2026, 10, 12, 12, tzinfo=timezone.utc)  # esmaspäev
        eps = k.fetch_sky({"id": "skyplus", "schedule": {"type": "sky", "channel": "1"}}, now)
    finally:
        k.http_json = orig
    morning = [e for e in eps if e["show"]["id"] == "skyplus:sky-plus-hommik"]
    assert len({e["id"] for e in eps}) == len(eps)
    assert all(k.parse_ts(e["start"]).astimezone().weekday() < 5 for e in morning)
    night = next(e for e in eps if e["show"]["id"] == "skyplus:oo")
    assert k.parse_ts(night["end"]) - k.parse_ts(night["start"]) == timedelta(hours=2)
    assert night["show"]["name"] == "Öö" and morning[0]["show"]["thumbnail"] == "x.webp"


def test_err_planned_weekly_from_old_import():
    # kava toodud kuu aega tagasi: Vikerhommik E–R 05:30–09:00 (Tallinna aeg)
    tz = k.tallinn_tz()
    base = datetime(2026, 9, 14, 5, 30, tzinfo=tz)  # esmaspäev
    eps = [{"id": f"vikerraadio:{i}", "station": "vikerraadio", "start": (base + timedelta(days=i)).isoformat(),
            "end": (base + timedelta(days=i, hours=3, minutes=30)).isoformat(), "rerun": False,
            "show": {"id": "vikerraadio:953", "name": "Vikerhommik", "thumbnail": None}} for i in range(5)]
    eps.append({"id": "vikerraadio:99", "station": "vikerraadio", "start": (base + timedelta(days=8)).isoformat(),
                "end": (base + timedelta(days=8, hours=1)).isoformat(), "rerun": True,
                "show": {"id": "vikerraadio:1", "name": "Kordus", "thumbnail": None}})
    stations = {"vikerraadio": {"id": "vikerraadio", "schedule": {"type": "err", "channel": "vikerraadio"}}}
    shows = [{"id": "vikerraadio:953", "name": "Vikerhommik", "station": "vikerraadio"},
             {"id": "vikerraadio:1", "name": "Kordus", "station": "vikerraadio"}]  # ainult kordused, reruns=False
    now = datetime(2026, 10, 21, 12, tzinfo=timezone.utc)  # kolmapäev
    out = k.err_planned({"episodes": eps}, shows, stations, now)
    days = sorted({e["id"].split("@")[1][:10] for e in out})
    assert days == ["2026-10-20", "2026-10-21", "2026-10-22", "2026-10-23"]  # T, K, N, R (eile..+2)
    assert all(k.parse_ts(e["start"]).astimezone(tz).strftime("%H:%M") == "05:30" for e in out)
    assert all(e["show"]["id"] == "vikerraadio:953" for e in out)
    assert k.err_planned({"episodes": eps}, [], stations, now) == []  # tellimuseta ei salvesta


def test_lowest_variant_for_tv():
    url = "https://x.ee/live/etv.m3u8"
    master = ("#EXTM3U\n#EXT-X-STREAM-INF:PROGRAM-ID=1,AVERAGE-BANDWIDTH=1,BANDWIDTH=800000\nhttps://y.ee/1.m3u8?id=5\n"
              "#EXT-X-STREAM-INF:PROGRAM-ID=1,BANDWIDTH=400000\nkval0/index.m3u8?id=5\n"
              "#EXT-X-STREAM-INF:PROGRAM-ID=1,BANDWIDTH=1500000\nhttps://y.ee/2.m3u8\n")
    assert k.lowest_variant(master, url) == "https://x.ee/live/kval0/index.m3u8?id=5"
    assert k.lowest_variant("#EXTM3U\n#EXTINF:10,\na.ts\n", url) == url  # juba üks kvaliteet


def test_err_import_keeps_radio_and_tv_apart():
    import webserver
    st = [{"id": "vikerraadio", "schedule": {"type": "err"}}, {"id": "etv", "tv": True, "schedule": {"type": "err"}},
          {"id": "kuku", "schedule": {"type": "kuku"}}]
    def ep(s, i):
        return {"id": f"{s}:{i}", "station": s, "start": "2026-12-21T16:30:00Z", "end": "2026-12-21T17:00:00Z",
                "title": "T", "show": {"id": f"{s}:a", "name": "A"}}
    radio, n = webserver.normalize_err_schedule({"episodes": [ep("vikerraadio", 1), ep("etv", 1), ep("kuku", 1)]}, st)
    assert n == 1 and radio["updated"] and not radio["updated_tv"]
    both, n = webserver.normalize_err_schedule({"kind": "tv", "episodes": [ep("etv", 2), ep("vikerraadio", 9)]}, st, radio)
    assert n == 1 and {e["id"] for e in both["episodes"]} == {"vikerraadio:1", "etv:2"}
    assert both["updated"] == radio["updated"] and both["updated_tv"]
    again, _ = webserver.normalize_err_schedule({"episodes": [ep("vikerraadio", 3)]}, st, both)
    assert {e["id"] for e in again["episodes"]} == {"etv:2", "vikerraadio:3"}


def test_parse_aripaev_next_payload():
    import json
    items = [{"start": "2026-10-22T06:45:00+03:00", "end": "2026-10-22T10:00:00+03:00", "series": "Hommikuprogramm",
              "seriesSlug": "hommikuprogramm", "title": "Tesla tulemused ", "host": "Lauri Leet", "description": "$73"},
             {"start": "2026-10-22T18:00:00+03:00", "end": "2026-10-22T19:00:00+03:00", "series": "Juhi jutud",
              "seriesSlug": "juhi-jutud", "title": "Halb juht *", "host": "Rivo Sarapik"},
             {"start": "2026-10-22T20:00:00+03:00", "end": "2026-10-23T06:45:00+03:00", "series": "Muusika"}]
    payload = '1:["$","div",null,{"days":' + json.dumps(items, ensure_ascii=False, separators=(",", ":")) + '}]'
    html = '<script>self.__next_f.push([1,%s])</script>' % json.dumps(payload, ensure_ascii=False)
    eps = k.parse_aripaev(html, {"id": "aripaev"})
    assert [e["show"]["id"] for e in eps] == ["aripaev:hommikuprogramm", "aripaev:juhi-jutud", "aripaev:muusika"]
    assert eps[0]["title"] == "Tesla tulemused" and eps[0]["description"] == "Saatejuht Lauri Leet" and not eps[0]["rerun"]
    assert eps[1]["rerun"] and eps[1]["title"] == "Halb juht"
    assert eps[2]["title"] == "Muusika 22.10.2026" and eps[0]["id"] == "aripaev:hommikuprogramm@2026-10-22T0645"


def test_description_updates_after_air():
    now = datetime(2026, 11, 6, 12, tzinfo=timezone.utc)
    start = (now - timedelta(days=1)).isoformat()
    old = (now - timedelta(days=8)).isoformat()
    show = {"id": "kuku:1", "description": "Üldine tutvustus"}
    metas = [{"key": "rec/a.mp3", "show_id": "kuku:1", "start": start, "episode_start": start, "description": "Üldine tutvustus"},
             {"key": "rec/b.mp3", "show_id": "kuku:1", "start": old, "description": ""},
             {"key": "rec/c.mp3", "show_id": "timer:x", "start": start, "description": ""}]
    eps = [{"start": start, "description": "Täna: Isamaa reitingud", "show": show},
           {"start": old, "description": "Liiga vana", "show": show}]
    assert [(m["key"], d) for m, d in k.description_updates(metas, eps, now)] == [("rec/a.mp3", "Täna: Isamaa reitingud")]
    metas[0]["description"] = "Täna: Isamaa reitingud"
    assert k.description_updates(metas, eps, now) == []  # juba olemas → ei kirjuta uuesti
    assert k.description_updates(metas, [{"start": start, "description": "Üldine tutvustus", "show": show}], now) == []


def test_strip_html_keeps_long_description():
    assert len(k.strip_html("<p>" + "a" * 1500 + "</p>")) == 1500


def test_transcript_segments():
    data = {"segments": [
        {"text": " Tere.", "start": 0.68, "end": 29.06, "words": [{"t_dtw": 2888}]},  # muusika järel: DTW aeg
        {"text": " Siin Kuku.", "start": 29.4, "end": 31, "words": [{"t_dtw": -1}]},
        {"text": " Siin Kuku.", "start": 31, "end": 33},                              # kordus
        {"text": " ", "start": 33, "end": 34}, {"text": ".", "start": 34, "end": 35},
        {"text": "fertil...", "start": 35, "end": 36, "avg_logprob": -6.3},           # muusika peale välja mõeldud
        {"text": '* *02:40 - 02:29:* "Kuule"', "start": 36, "end": 37, "avg_logprob": -0.1}]}
    assert k.transcribe.parse_segments(data, 600) == [[628.9, "Tere."], [629.4, "Siin Kuku."]]
    assert k.transcribe.text_key("rec/a_b.mp3") == "text/a_b.json"


def test_next_transcript_only_marked_shows():
    r = k.Recorder.__new__(k.Recorder)
    r.config = {"shows": [{"id": "kuku:1", "transcribe": True}, {"id": "kuku:2"}], "timers": []}
    r.text_fails = {"rec/c.mp3": 3}
    want = {"keys": []}
    r.get_json = lambda key, default: want
    r.meta_cache = {n: {"key": f"rec/{n}.mp3", "show_id": s, "start": f"2026-12-0{d}T10:00:00+02:00", **x} for n, s, d, x in
                    [("a", 1, 1, {}), ("b", "kuku:2", 5, {}), ("c", "kuku:1", 4, {}), ("d", "kuku:1", 3, {"transcript": True}), ("e", "kuku:1", 2, {})]}
    assert r.next_transcript()["key"] == "rec/e.mp3"
    r.meta_cache["f"] = {"key": "rec/f.mp3", "show_id": "kuku:9", "start": "2026-12-06T10:00:00+02:00", "transcribe": True}  # üksik episood kavast
    assert r.next_transcript()["key"] == "rec/f.mp3"
    want["keys"] = ["rec/b.mp3", "rec/c.mp3", "rec/d.mp3"]  # üksikult soovitud tuleb enne; valmis ja 3× ebaõnnestunud jäävad vahele
    assert r.next_transcript()["key"] == "rec/b.mp3"


def test_wanted_carries_episode_transcribe():
    r = k.Recorder.__new__(k.Recorder)
    ep = lambda i, s: {"id": i, "station": "kuku", "rerun": False, "show": {"id": s}}
    r.stations, r.err_sched = {"kuku": {}}, {}
    r.schedule = [ep("kuku:1", "kuku:10"), ep("kuku:2", "kuku:20"), ep("kuku:3", "kuku:30")]
    cfg = {"shows": [{"id": "kuku:10"}], "episodes": [{"id": "kuku:1", "transcribe": True}, {"id": "kuku:2", "transcribe": True}, {"id": "kuku:3"}]}
    assert [(e["id"], e.get("transcribe")) for e in r.wanted(cfg)] == [("kuku:1", True), ("kuku:2", True), ("kuku:3", None)]


def test_mcp_topics_roundtrip():
    import json
    import tempfile
    import mcp_server as mcp
    from storage import LocalStorage
    with tempfile.TemporaryDirectory() as tmp:
        st = LocalStorage(tmp)
        day = (datetime.now(timezone.utc) - timedelta(days=1)).replace(minute=0, second=0, microsecond=0)
        for n in (1, 2):
            a = (day + timedelta(hours=n)).isoformat()
            st.put_json(f"rec/s{n}.json", {"key": f"rec/s{n}.mp3", "show_id": 7, "show": "Käsi", "title": "t", "station_name": "Kuku",
                        "description": "Stuudios Mari\nMaasikas", "start": a, "end": (day + timedelta(hours=n + 1)).isoformat(), "episode_start": (day + timedelta(hours=1)).isoformat(),
                        "episode_end": (day + timedelta(hours=3)).isoformat(), "part": n, "parts": 2, "duration": 3600, "transcript": True})
            st.put_json(f"text/s{n}.json", {"segments": [[10.4, f"Õun {n}"], [1200.0, "pikk jutt " * 2000], [2400.0, "lõpp"]]})
        st.put_json("topics.json", {"rec/kustutatud.mp3": []})
        lib, s2 = mcp.Library(st), st.get_json("rec/s2.json")

        def call(name, **args):
            r = mcp.handle(lib, {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}})["result"]
            return r["content"][0]["text"], r["isError"]
        assert [e["id"] for e in json.loads(call("list_recordings", needs_topics=True, show="kasi")[0])] == ["s1"]
        text, start, pages = "", "0:00", 0
        while start:  # lehed katavad kõik read täpselt ühe korra
            page = call("get_transcript", id="s1", start=start)[0]
            text, pages = text + page, pages + 1
            start = page.rsplit('start="', 1)[1].rstrip('"') if "MORE:" in page else None
        assert pages > 1 and text.count("Programme description: Stuudios Mari Maasikas") == 1 and text.count("[1:00:10] Õun 2") == 1 and text.count("lõpp") == 2
        assert "[1:00:10]" in call("search_transcripts", query="oun 2")[0]
        assert call("save_topics", id="s1", topics=[{"time": "3:30:00", "title": "x"}])[1]  # väljamõeldud aeg
        assert not call("save_topics", id="s1", topics=[{"time": "1:00:12", "title": "Teine"}, {"time": "0:10", "title": "Esimene"}])[1]
        assert st.get_json("topics.json") == {"rec/s1.mp3": [[10.4, "Esimene", ""]], "rec/s2.mp3": [[10.4, "Teine", ""]]}
        st.delete(["rec/s2.json"])  # salvestus kustus, teemade ajalugu jääb
        call("save_topics", id="s1", topics=[{"time": "0:10", "title": "Esimene"}])
        assert list(st.get_json("topics.json")) == ["rec/s1.mp3"]
        log = {k: v for f, _ in st.list("topics/") for k, v in st.get_json(f).items()}
        assert log["rec/s2.mp3"]["topics"] == [[10.4, "Teine", ""]] and log["rec/s2.mp3"]["show"] == "Käsi"
        st.put_json("rec/s2.json", s2)
        call("save_topics", id="s1", topics=[{"time": "1:00:12", "title": "Teine"}, {"time": "0:10", "title": "Esimene"}])
        old = json.loads(call("get_topics", id="s1")[0])
        assert [(x["time"], x["title"]) for x in old] == [("0:00:10", "Esimene"), ("1:00:10", "Teine")]
        before = st.get_json("topics.json")
        call("save_topics", id="s1", topics=old)  # loetu tagasi salvestamine ei muuda midagi
        assert st.get_json("topics.json") == before
        assert call("list_recordings", needs_topics=True)[0] == "No matching recordings."
        assert call("get_play_link", id="s1")[1]  # veebilehe aadress pole veel teada
        st.put_json("config.json", {"site": "https://minu.example"})
        assert call("get_play_link", id="s1", time="1:00:10")[0] == "https://minu.example/#kuula=s2&t=0:00:10"
        lib.web = "http://kodu:8788"
        assert call("get_play_link", id="s1")[0] == "http://kodu:8788/#kuula=s1"
        assert mcp.handle(lib, {"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_mcp_add_claude_keeps_settings():
    import json
    import tempfile
    from pathlib import Path
    import raadio
    with tempfile.TemporaryDirectory() as tmp:
        f, srv = Path(tmp) / "claude_desktop_config.json", {"command": "py", "args": ["mcp"]}
        assert raadio.mcp_add_claude(Path(tmp), srv)  # faili veel pole
        f.write_text('{"preferences": {"a": "õ"}, "mcpServers": {"muu": {"command": "x"}}}', encoding="utf-8")
        assert raadio.mcp_add_claude(Path(tmp), srv) and not raadio.mcp_add_claude(Path(tmp), srv)
        assert json.loads(f.read_text(encoding="utf-8")) == {"preferences": {"a": "õ"}, "mcpServers": {"muu": {"command": "x"}, "raadiosalvesti": srv}}
        f.write_text("{katki", encoding="utf-8")
        try:
            raadio.mcp_add_claude(Path(tmp), srv)
            assert False
        except ValueError:
            assert f.read_text(encoding="utf-8") == "{katki"  # vigast faili ei puutu


def test_mcp_add_codex_appends():
    import tempfile
    from pathlib import Path
    import raadio
    with tempfile.TemporaryDirectory() as tmp:
        f, srv = Path(tmp) / "config.toml", {"command": "C:\\py õ.exe", "args": ["mcp"]}
        old = 'model = "x"\n[mcp_servers.muu]\ncommand = "y"\n'
        f.write_text(old, encoding="utf-8")
        assert raadio.mcp_add_codex(Path(tmp), srv) and not raadio.mcp_add_codex(Path(tmp), srv)
        text = f.read_text(encoding="utf-8")
        assert text == old + '\n[mcp_servers.raadiosalvesti]\ncommand = "C:\\\\py õ.exe"\nargs = ["mcp"]\n'


def test_feed_chapters():
    import xml.etree.ElementTree as ET
    import webserver as w
    rec = {"key": "rec/a.mp3", "show_id": 1, "show": "S", "title": "T", "start": "2026-12-05T12:00:00+02:00", "duration": 3600}
    feed = lambda tp: ET.fromstring(w.build_feed([rec], "http://x", "t", "koik", topics=tp))
    tag = "{https://podcastindex.org/namespace/1.0}chapters"
    assert feed({}).find(f".//item/{tag}") is None
    a, b = (feed({"rec/a.mp3": [[629.9, n, "kokkuvõte"]]}) for n in ("Piir & laht", "Muu"))
    assert a.find(".//item/description").text.endswith("\n\n00:00:00 Algus\n00:10:29 Piir & laht")
    urls = [f.find(f".//item/{tag}").get("url") for f in (a, b)]
    assert urls[0].startswith("http://x/feed/t/chapters/rec/a.json?v=") and urls[0] != urls[1]


def test_speech_lite_lines():
    from speech_lite import lines
    toks = [" Te", "re", "!", " Kuku", " kell", " 10", ".", "5", " on", ".", " Aga"]
    assert lines(toks, [1, 1.1, 1.2, 2, 3, 4, 4.1, 4.2, 5, 5.1, 9], 100.0) == [[101.0, "Tere!"], [102.0, "Kuku kell 10.5 on."], [109.0, "Aga"]]
    assert [t for t, _ in lines([" a", " b", " c"], [0, 20, 31])] == [0.0, 31.0]  # punktita jutt ei veni lõputuks
    assert lines([], []) == [] and lines(["."], [1]) == []


def test_update_only_when_newer():
    assert k.is_newer("b", "2026-10-12T20:00:00+03:00", "a", "2026-10-12T19:00:00+03:00")
    assert not k.is_newer("b", "2026-10-12T17:50:56+03:00", "a", "2026-10-12T20:10:00+03:00")  # leht veel vana
    assert k.is_newer("b", "2026-10-12T17:50:56+03:00", "a", None)  # vana paigaldus (aeg teadmata)
    assert not k.is_newer("a", "x", "a", None)


def test_cleanup_keeps_separately_chosen_rerun():
    import tempfile
    import threading
    from storage import LocalStorage
    with tempfile.TemporaryDirectory() as tmp:
        r = k.Recorder.__new__(k.Recorder)
        r.store, r.meta_cache, r.cleanup_lock = LocalStorage(tmp), {}, threading.Lock()
        r.by_station, r.err_sched = {}, {}
        r.config = {"shows": [{"id": "kuku:5", "keep": 1}], "timers": []}
        now = datetime.now(timezone.utc)
        for n, days, rerun in [("vana", 4, False), ("kordus", 2, True), ("uus", 1, False)]:
            a = (now - timedelta(days=days)).isoformat()
            r.store.put_json(f"rec/{n}.json", {"key": f"rec/{n}.mp3", "show_id": "kuku:5", "start": a, "end": a, "rerun": rerun})
        r.get_json, r.put_json = r.store.get_json, r.store.put_json
        r.cleanup()
        assert sorted(x for x, _ in r.store.list("rec/")) == ["rec/kordus.json", "rec/uus.json"]


def test_uninstall_touches_only_own_files():
    import json
    import tempfile
    import uninstall as u
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp).resolve()
        # salvestuste kaust on ühine kasutaja muude failidega
        own = ["rec/2026-12-01_1200_kuku_sihik.mp3", "rec/2026-12-01_1200_kuku_sihik.json", "rec/.tmp-ab", "live/2026-12-02_1200_kuku_x.mp3",
               "text/2026-12-01_1200_kuku_sihik.json", "topics/2026-12.json", "config.json", "locked.json"]
        other = ["laul.mp3", "rec/minu bänd.mp3", "topics/märkmed.txt", "muu/2026-12-01_1200_kuku_sihik.mp3"]
        for n in own + other:
            (tmp / "m" / n).parent.mkdir(parents=True, exist_ok=True)
            (tmp / "m" / n).write_text("{}")
        assert u.delete_data(tmp / "m") == []
        assert sorted(p.relative_to(tmp / "m").as_posix() for p in (tmp / "m").rglob("*") if p.is_file()) == sorted(other)
        assert not (tmp / "m/live").exists()
        (tmp / "puhas/rec").mkdir(parents=True)
        (tmp / "puhas/rec/2026-12-01_1200_kuku_sihik.mp3").write_text("")
        (tmp / "puhas/.DS_Store").write_text("")
        u.delete_data(tmp / "puhas")
        assert not (tmp / "puhas").exists()

        # teise koopia teenus, alias ja ühendused jäävad alles
        here, py = u.HERE.as_posix(), str(u.HERE / "raadio.py")
        (tmp / "a").write_text(f'<string>{here}/kuku_recorder.py</string>')
        (tmp / "b").write_text('exec "/teine/python" "/teine/recorder/raadio.py" "$@"')
        assert u.ours(tmp / "a") and not u.ours(tmp / "b") and not u.ours(tmp / "puudub")
        rc = tmp / ".zshrc"
        keep = b'export A="\xff"\n\nalias raadio="\\"/teine/recorder/raadio\\""\n'
        rc.write_bytes(keep + f'\n# Raadiosalvesti\nalias raadio="\\"{u.HERE}/raadio\\""\n'.encode() + b"tail=1\n")
        u.drop_alias(rc)
        assert rc.read_bytes() == keep + b"tail=1\n"

        f = tmp / "claude_desktop_config.json"
        f.write_text(json.dumps({"x": 1, "mcpServers": {"muu": {}, "raadiosalvesti": {"command": "py", "args": [py, "mcp"]}}}))
        assert u.drop_claude(tmp) and json.loads(f.read_text()) == {"x": 1, "mcpServers": {"muu": {}}} and not u.drop_claude(tmp)
        t, quoted = tmp / "config.toml", json.dumps(py, ensure_ascii=False)
        t.write_text(f'model = "x"\nl = [\n  ["a"],\n]\n\n[mcp_servers.raadiosalvesti]\ncommand = "py"\nargs = [{quoted}, "mcp"]\n'
                     '[mcp_servers.raadiosalvesti.env]\nA = "1"\n\n[mcp_servers.muu]\ncommand = "y"\n', encoding="utf-8")
        assert u.drop_codex(tmp)
        assert t.read_text(encoding="utf-8") == 'model = "x"\nl = [\n  ["a"],\n]\n\n[mcp_servers.muu]\ncommand = "y"\n'
        t.write_text('[mcp_servers.raadiosalvesti]\nargs = ["/teine/raadio.py", "mcp"]\n')
        assert not u.drop_codex(tmp)


def test_login_form_and_session():
    import http.client
    import json
    import tempfile
    import threading
    from http.server import ThreadingHTTPServer
    from storage import LocalStorage
    with tempfile.TemporaryDirectory() as tmp:
        srv = ThreadingHTTPServer(("127.0.0.1", 0), w.make_handler(LocalStorage(tmp), ("õie", "pärn")))
        threading.Thread(target=srv.serve_forever, daemon=True).start()

        def go(method, path, body=None, **headers):
            c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
            c.request(method, path, body, headers)
            r = c.getresponse()
            out = r.status, r.read().decode(), r.headers
            c.close()
            return out
        try:
            st, page, h = go("GET", "/", Accept="text/html")
            assert st == 401 and "<form" in page and h["WWW-Authenticate"]
            assert go("GET", "/api/config")[:2] == (401, "Sisselogimine vajalik")
            for bad in ("{", "[]", "{}", json.dumps({"user": "õie", "pass": "x"})):
                assert go("POST", "/api/login", bad.encode())[0] == 403
            st, _, h = go("POST", "/api/login", json.dumps({"user": "õie", "pass": "pärn"}).encode())
            cookie = h["Set-Cookie"].split(";")[0]
            assert st == 204 and go("GET", "/api/config", Cookie=cookie)[0] == 200
            assert go("GET", "/api/config", Cookie=cookie[:-1] + ("0" if cookie[-1] != "0" else "1"))[0] == 401
            assert not w.session_ok(("õie", "uus"), cookie) and not w.session_ok(("õie", "pärn"), cookie, now=9e9)
            assert w.session_cookie(("u", "p"), 0).startswith("raadio_session=15552000.839d386b")  # sama arvutus mis web/lib/session.js
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
