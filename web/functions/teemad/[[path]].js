// Teemade link AI-assistendile (nt Muse): /teemad/<võti>, /teemad/<võti>/2026-12, /teemad/<võti>/2026-12-08
// Ainult lugemine: saated, ajad, kirjeldused, teemad. Oma võti (config.json: topics_token), mis heli ei ava.
// Ainult R2 režiimis – kohaliku salvestini veebiassistent ei ulatu.
import { listJson } from "../../lib/audio.js";
import { tokenOk } from "../../lib/token.js";
import { topicsPage } from "../../lib/topics.js";

export async function onRequest({ env, request, params }) {
  if (!["GET", "HEAD"].includes(request.method)) return new Response(null, { status: 405 });
  const [token, page = "", ...rest] = [].concat(params.path || []);
  if (rest.length || !/^(\d{4}-\d\d(-\d\d)?)?$/.test(page) || !(await tokenOk(env, "topics_token", token))) return new Response("not found", { status: 404 });
  const json = async (key) => (await (await env.KUKU.get(key))?.json()) || {};
  const months = (await env.KUKU.list({ prefix: "topics/" })).objects.map((o) => o.key.slice(7, -5));
  const wanted = page ? [page.slice(0, 7)] : months.sort().slice(-2);
  const [recs, topics, status, ...logs] = await Promise.all([listJson(env, "rec/"), json("topics.json"), json("status.json"), ...wanted.map((m) => json(`topics/${m}.json`))]);
  const text = topicsPage({
    recs, topics, months, page, log: Object.assign({}, ...logs), planned: status.planned || status.next || [],
    base: `${new URL(request.url).origin}/teemad/${token}`,
  });
  return new Response(request.method === "HEAD" ? null : text, {
    headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex", "referrer-policy": "no-referrer" },
  });
}
