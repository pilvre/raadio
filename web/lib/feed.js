// Podcasti RSS (Apple/itunes nimeruum) salvestustest. Sama loogika: recorder/webserver.py
const x = (s) => String(s ?? "").replace(/[<>&'"]/g, (c) => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", "'": "&apos;", '"': "&quot;" }[c]));
const TZ = "Europe/Tallinn";
// vanad (enne mitut jaama) salvestused: show_id = 209 -> "kuku:209"
const normId = (id) => (id == null ? "muu" : String(id).includes(":") ? String(id) : `kuku:${id}`);
export const showSlug = (id) => normId(id).replace(/[^\w-]+/g, "-");

function hms(s) {
  s = Math.max(0, Math.round(s || 0));
  return [Math.floor(s / 3600), Math.floor((s % 3600) / 60), s % 60].map((n) => String(n).padStart(2, "0")).join(":");
}
function when(iso) {
  return new Date(iso).toLocaleString("et-EE", { timeZone: TZ, day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

// teemad -> [[täissekund, pealkiri]]; esimene peatükk algab nullist
export function chapters(topics) {
  const out = (topics || []).map(([t, title]) => [Math.floor(t), title]);
  return out[0]?.[0] > 0 ? [[0, "Algus"], ...out] : out;
}
const hash = (s) => [...s].reduce((h, c) => (Math.imul(h, 31) + c.codePointAt(0)) >>> 0, 7).toString(16);

// recs: rec/*.json metaandmed; topics: topics.json; slug: "koik" või saate slug
export function buildFeed(recs, { base, token, slug, name, topics }) {
  const all = slug === "koik";
  const items = recs
    .filter((r) => r.key?.startsWith("rec/") && (all || showSlug(r.show_id) === slug))
    .sort((a, b) => b.start.localeCompare(a.start));
  const first = items[0];
  const title = all ? "Raadiosalvesti" : `${first?.show || name || "Saade"} (Raadiosalvesti)`;
  const image = all ? null : items.find((r) => r.thumbnail)?.thumbnail;
  const self = `${base}/feed/${token}/${slug}.xml`;
  const body = items.map((r) => {
    const t = `${all ? r.show + " · " : ""}${when(r.start)}${r.parts > 1 ? ` · osa ${r.part}/${r.parts}` : ""}${r.incomplete ? " (katkestatud)" : ""}`;
    // ajakoodid ka kirjelduses (rakendused teevad need klõpsatavaks); v= muutub koos teemadega, sest rakendused puhverdavad
    const ch = chapters(topics?.[r.key]);
    const list = ch.length ? "\n\n" + ch.map(([a, b]) => `${hms(a)} ${b}`).join("\n") : "";
    const chUrl = `${base}/feed/${token}/chapters/${r.key.slice(0, -4)}.json?v=${hash(JSON.stringify(ch))}`;
    return `<item>
  <title>${x(t)}</title>
  <description>${x([r.title, r.station_name, r.description].filter(Boolean).join(" – ") + list)}</description>
  <guid isPermaLink="false">${x(r.key)}</guid>
  <pubDate>${new Date(r.start).toUTCString()}</pubDate>
  <enclosure url="${x(`${base}/feed/${token}/audio/${r.key}`)}" length="${r.size || 0}" type="audio/mpeg"/>
  <itunes:duration>${hms(r.duration)}</itunes:duration>${r.thumbnail ? `\n  <itunes:image href="${x(r.thumbnail)}"/>` : ""}${ch.length ? `\n  <podcast:chapters url="${x(chUrl)}" type="application/json+chapters"/>` : ""}
</item>`;
  }).join("\n");
  return `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:podcast="https://podcastindex.org/namespace/1.0">
<channel>
<title>${x(title)}</title>
<link>${x(base)}</link>
<atom:link href="${x(self)}" rel="self" type="application/rss+xml"/>
<description>Isiklikud raadiosalvestused – privaatne feed, ära jaga.</description>
<language>et</language>
<itunes:block>Yes</itunes:block>
<itunes:explicit>false</itunes:explicit>${image ? `\n<itunes:image href="${x(image)}"/>\n<image><url>${x(image)}</url><title>${x(title)}</title><link>${x(base)}</link></image>` : ""}
${body}
</channel>
</rss>`;
}
