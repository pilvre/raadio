// Salvestusvalikud (config.json R2-s), loeb ja kirjutab ka Maci salvesti.
//   shows:    [{id, name, station, reruns, keep}]   – "salvesta kõik saated"
//   episodes: [{id, station, start, end, title, rerun, description, show, auto, transcribe}]
//             – konkreetsed ajad; auto = brauser koostas saate tellimuse põhjal (ERR)
//   timers:   [{id, station, name, days[0..6], start "HH:MM", end "HH:MM", keep, enabled}]
// keep = mitu viimast episoodi alles hoida (null = vaikimisi 14 päeva)
const str = (x, n = 300) => String(x ?? "").slice(0, n);
const keepOf = (k) => (k ? Math.max(1, Math.min(50, Math.round(+k))) : null);
const normId = (id) => (String(id).includes(":") ? String(id) : `kuku:${id}`);
const HHMM = /^([01]\d|2[0-3]):[0-5]\d$/;

export async function onRequestGet({ env }) {
  const obj = await env.KUKU.get("config.json");
  const config = obj ? await obj.json() : {};
  return Response.json({ shows: [], episodes: [], timers: [], ...config }, { headers: { "cache-control": "no-store" } });
}

export async function onRequestPut({ env, request }) {
  const body = await request.json();
  const now = Date.now();
  // teine seade muutis vahepeal → ära kirjuta üle (veebileht laeb värske seisu)
  const stored = (await (await env.KUKU.get("config.json"))?.json()) || {};
  if (body.base_updated && stored.updated && body.base_updated !== stored.updated) {
    return Response.json({ conflict: true, config: { shows: [], episodes: [], timers: [], ...stored } }, { status: 409 });
  }
  const config = {
    shows: (body.shows || []).map((s) => ({
      id: normId(s.id), name: str(s.name), station: str(s.station || normId(s.id).split(":")[0], 40),
      reruns: !!s.reruns, keep: keepOf(s.keep), transcribe: !!s.transcribe,
    })),
    // möödunud episoodid koristatakse ära
    episodes: (body.episodes || [])
      .filter((e) => Date.parse(e.end) > now)
      .map((e) => ({
        id: normId(e.id), station: str(e.station || "kuku", 40),
        start: str(e.start, 40), end: str(e.end, 40), title: str(e.title), rerun: !!e.rerun,
        description: str(e.description, 2000),
        show: e.show ? { id: normId(e.show.id), name: str(e.show.name), description: str(e.show.description, 300),
          thumbnail: e.show.thumbnail ? str(e.show.thumbnail, 500) : null } : undefined,
        auto: !!e.auto, transcribe: !!e.transcribe,
        ...(e.title_prefix ? { title_prefix: str(e.title_prefix, 120) } : {}),
        ...(Array.isArray(e.lineup) ? { lineup: e.lineup.slice(0, 24).map((x) => ({ start: str(x.start, 40), end: str(x.end, 40), name: str(x.name, 120) })) } : {}),
      })),
    timers: (body.timers || [])
      .filter((t) => /^timer:[\w-]{1,40}$/.test(t.id) && HHMM.test(t.start) && HHMM.test(t.end))
      .map((t) => ({
        id: t.id, station: str(t.station, 40), name: str(t.name || "Taimer", 80),
        days: [...new Set((t.days || []).map(Number).filter((d) => d >= 0 && d <= 6))].sort(),
        start: t.start, end: t.end, keep: keepOf(t.keep), enabled: t.enabled !== false, transcribe: !!t.transcribe,
      })),
    audio: { stereo: !!body.audio?.stereo },
    feed_token: /^[\w-]{20,64}$/.test(body.feed_token || "") ? body.feed_token : undefined,
    topics_token: /^[\w-]{20,64}$/.test(body.topics_token || "") ? body.topics_token : undefined,
    mcp_token: /^[\w-]{20,64}$/.test(body.mcp_token || "") ? body.mcp_token : undefined,
    site: new URL(request.url).origin, // kohalik MCP (recorder/mcp_server.py) teeb sellest mängimislingid
    synced: Object.fromEntries(Object.entries(body.synced || {}).map(([k, v]) => [str(k, 40), str(v, 40)])),
    updated: new Date().toISOString(),
  };
  await env.KUKU.put("config.json", JSON.stringify(config, null, 1), {
    httpMetadata: { contentType: "application/json" },
  });
  return Response.json(config);
}
