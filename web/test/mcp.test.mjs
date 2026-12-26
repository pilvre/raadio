// Veebi-MCP, parool ja mängimislingid: node --test web/test/mcp.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import crypto from "node:crypto";
import { onRequest as mcp } from "../functions/mcp/[[path]].js";
import { onRequest as teemad } from "../functions/teemad/[[path]].js";
import { onRequest as gate } from "../functions/_middleware.js";
import { sessionCookie } from "../lib/session.js";
import { onRequestPut as putConfig } from "../functions/api/config.js";

// Workersi eripära, mida Node'is pole
globalThis.crypto.subtle.timingSafeEqual ??= (a, b) => crypto.timingSafeEqual(Buffer.from(a), Buffer.from(b));

const KEY = "k".repeat(36), SITE = "https://minu-raadio.pages.dev";
const at = (h) => new Date(Math.floor(Date.now() / 864e5) * 864e5 - 864e5 + h * 36e5).toISOString();

function bucket() {
  const data = new Map(), reads = [];
  const put = (k, v) => data.set(k, typeof v === "string" ? v : JSON.stringify(v));
  put("config.json", { mcp_token: KEY, topics_token: "t".repeat(36) });
  for (const n of [1, 2]) {
    put(`rec/s${n}.json`, { key: `rec/s${n}.mp3`, show_id: 7, show: "Käsi", title: "t", station_name: "Kuku", description: "Stuudios Mari", start: at(n), end: at(n + 1),
      episode_start: at(1), episode_end: at(3), part: n, parts: 2, duration: 3600, transcript: true });
    put(`text/s${n}.json`, { segments: [[10.4, `Õun ${n}`], [1200, "pikk jutt ".repeat(2000)], [2400, "lõpp"]] });
  }
  put("topics.json", { "rec/s2.mp3": [[600, "Elektri hind", "Miks kallis"]] });
  return { data, reads, env: { KUKU: {
    get: async (k) => { reads.push(k); return data.has(k) ? { json: async () => JSON.parse(data.get(k)) } : null; },
    put: async (k, v) => put(k, v),
    list: async ({ prefix }) => ({ objects: [...data.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }),
  } } };
}
const req = (env, path, init) => mcp({ env, request: new Request(`${SITE}/mcp/${path}`, init), params: { path: path.split("/") } });
const rpc = (env, body, key = KEY) => req(env, key, { method: "POST", body: JSON.stringify({ jsonrpc: "2.0", ...body }) });
const call = async (env, name, args = {}) => (await (await rpc(env, { id: 1, method: "tools/call", params: { name, arguments: args } })).json()).result;
const text = async (...a) => { const r = await call(...a); assert.equal(r.isError, false, r.content[0].text); return r.content[0].text; };

test("võti ja protokoll", async () => {
  const { env, data } = bucket();
  for (const bad of ["x".repeat(36), "t".repeat(36), "", `${KEY}/x`]) assert.equal((await req(env, bad, { method: "POST", body: "{}" })).status, 404);
  assert.equal((await req(env, KEY)).status, 405);
  assert.equal((await rpc(env, { method: "notifications/initialized" })).status, 202);
  assert.equal((await req(env, KEY, { method: "POST", body: "{" })).status, 400);
  const init = await (await rpc(env, { id: 0, method: "initialize", params: { protocolVersion: "2025-03-26" } })).json();
  assert.equal(init.id, 0);
  assert.equal(init.result.protocolVersion, "2025-03-26");
  const { tools } = (await (await rpc(env, { id: 2, method: "tools/list" })).json()).result;
  assert.ok(tools.length && tools.every((t) => t.annotations.readOnlyHint && !/save|delete|set/.test(t.name)));
  assert.ok((await (await rpc(env, { id: 3, method: "tools/call", params: { name: "constructor" } })).json()).error);
  data.set("config.json", "{}"); // välja lülitatud
  assert.equal((await rpc(env, { id: 1, method: "ping" })).status, 404);
});

test("nimekiri, teemad, otsing ja lingid kasutaja enda lehele", async () => {
  const { env } = bucket();
  const list = await text(env, "list_recordings", { show: "kasi" });
  assert.match(list, /id: s1\n/);
  assert.match(list, /Topics: Elektri hind/);
  assert.ok(list.includes(`Play: ${SITE}/#kuula=s1`));
  assert.ok((await text(env, "get_topics", { id: "s1" })).includes(`[1:10:00] Elektri hind – Miks kallis\n  Play: ${SITE}/#kuula=s2&t=0:10:00`));
  assert.ok((await text(env, "search", { query: "elektr" })).includes("&t=0:10:00"));
  assert.ok((await text(env, "search", { query: "oun 2" })).includes(`[1:00:10] Õun 2`));
  assert.match(await text(env, "search", { query: "olematu" }), /Nothing found/);
  assert.ok((await text(env, "get_play_link", { id: "s1", time: "1:20:00" })).endsWith(`${SITE}/#kuula=s2&t=0:20:00`));
  assert.equal((await call(env, "get_topics", { id: "../config" })).isError, true);
  assert.equal((await call(env, "get_transcript", { id: "s1", start: "homme" })).isError, true);
});

test("transkripti lehed katavad kõik read ühe korra", async () => {
  const { env } = bucket();
  let all = "", start = "0:00", pages = 0;
  while (start) {
    const page = await text(env, "get_transcript", { id: "s1", start });
    all += page; pages++;
    start = /start="([\d:]+)"/.exec(page)?.[1];
  }
  assert.ok(pages > 1);
  assert.equal(all.split("[1:00:10] Õun 2").length, 2);
  assert.equal(all.split("lõpp").length, 3);
});

test("otsing loeb korraga piiratud hulga tekste ja jätkub", async () => {
  const { env, data, reads } = bucket();
  for (let i = 0; i < 60; i++) {
    const start = new Date(Date.now() - (i + 30) * 36e5).toISOString();
    data.set(`rec/m${i}.json`, JSON.stringify({ key: `rec/m${i}.mp3`, show_id: 9, show: "Muu", start, end: start, duration: 60, transcript: true }));
    data.set(`text/m${i}.json`, JSON.stringify({ segments: [[1, i === 59 ? "peidus nõel" : "hein"]] }));
  }
  const first = await text(env, "search", { query: "noel" });
  assert.ok(reads.filter((k) => k.startsWith("text/")).length <= 40);
  const before = /before="([^"]+)"/.exec(first)[1];
  assert.match(await text(env, "search", { query: "noel", before }), /peidus nõel/);
});

test("parool: lahti on ainult võtmega aadressid", async () => {
  const env = { AUTH_USER: "u", AUTH_PASS: "p" }, status = async (p) => (await gate({ env, request: new Request(SITE + p), next: () => new Response("sees") })).status;
  assert.equal(await status(`/mcp/${KEY}`), 200); // võtit kontrollib functions/mcp
  assert.equal(await status("/.well-known/oauth-protected-resource"), 404);
  for (const p of ["/", "/api/config", "/audio/rec/s1.mp3", "/mcp", "/mcpx/"]) assert.equal(await status(p), 401);
});

test("sisselogimisvorm ja küpsis", async () => {
  const env = { AUTH_USER: "õie", AUTH_PASS: "pärn", ASSETS: { fetch: async () => new Response("<form>") } };
  const go = (path, init, e = env) => gate({ env: e, request: new Request(SITE + path, init), next: () => new Response("sees") });
  const login = (body) => go("/api/login", { method: "POST", body });
  const page = await go("/", { headers: { accept: "text/html" } });
  assert.deepEqual([page.status, await page.text(), page.headers.has("www-authenticate")], [401, "<form>", true]);
  assert.equal(await (await go("/api/config")).text(), "Sisselogimine vajalik");
  for (const bad of ["{", "null", "{}", JSON.stringify({ user: "õie", pass: "x" })]) assert.equal((await login(bad)).status, 403);
  const ok = await login(JSON.stringify({ user: "õie", pass: "pärn" })), set = ok.headers.get("set-cookie");
  assert.equal(ok.status, 204);
  assert.match(set, /HttpOnly; Secure; SameSite=Lax/);
  const cookie = set.split(";")[0], [exp, sig] = cookie.split("=")[1].split(".");
  assert.equal((await go("/api/config", { headers: { cookie } })).status, 200);
  assert.equal((await go("/", { headers: { cookie } }, { ...env, AUTH_PASS: "uus" })).status, 401); // parool vahetati
  assert.equal((await go("/", { headers: { cookie: `raadio_session=${+exp + 1}.${sig}` } })).status, 401);
  const old = (await sessionCookie(env, Date.now() - 181 * 864e5)).split(";")[0];
  assert.equal((await go("/", { headers: { cookie: old } })).status, 401);
});

test("teemade link ja seaded", async () => {
  const { env, data } = bucket(), t = "t".repeat(36);
  const page = await (await teemad({ env, request: new Request(`${SITE}/teemad/${t}`), params: { path: [t] } })).text();
  assert.ok(page.includes(`Kuula: ${SITE}/#kuula=s2\n`) && !page.includes(KEY) && !page.includes("Õun"));
  await putConfig({ env, request: new Request(`${SITE}/api/config`, { method: "PUT", body: JSON.stringify({ mcp_token: KEY }) }) });
  const cfg = JSON.parse(data.get("config.json"));
  assert.deepEqual([cfg.mcp_token, cfg.site], [KEY, SITE]);
});
