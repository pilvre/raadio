// Kogu leht (sh /api ja /audio) parooli taha. Kasutaja ja parool tulevad
// Pages saladustest AUTH_USER ja AUTH_PASS; kui need puuduvad, ei lasta kedagi sisse.
// Brauserid küsivad parooli ise (Basic); rakendusesisesed brauserid näevad 401 sisuna sisselogimisvormi (public/login.html).
import { same, sessionCookie, sessionOk } from "../lib/session.js";

export async function onRequest({ request, env, next }) {
  // ainult lokaalseks arenduseks (.dev.vars), mitte kunagi Pages seadetes
  if (env.DEV_NO_AUTH === "1" && new URL(request.url).hostname === "localhost") return next();
  // podcasti-feed, teemade link ja veebi-MCP kontrollivad ise salajast võtit (functions/feed, functions/teemad, functions/mcp)
  const { pathname } = new URL(request.url);
  if (/^\/(feed|teemad|mcp)\//.test(pathname)) return next();
  // MCP-kliendid otsivad siit OAuthi seadeid; 401 jätaks mulje, et vaja on sisselogimist
  if (pathname.startsWith("/.well-known/")) return new Response("not found", { status: 404 });
  if (!env.AUTH_USER || !env.AUTH_PASS) {
    return new Response("AUTH_USER / AUTH_PASS pole seadistatud", { status: 503 });
  }
  if (pathname === "/api/login") {
    if (request.method !== "POST") return new Response(null, { status: 405 });
    const { user, pass } = (await request.json().catch(() => null)) || {};
    const ok = (await same(String(user ?? ""), env.AUTH_USER)) & (await same(String(pass ?? ""), env.AUTH_PASS));
    // 403, mitte 401: brauser ei tohi siin oma parooliakent avada
    return ok ? new Response(null, { status: 204, headers: { "set-cookie": await sessionCookie(env) } }) : new Response("vale parool", { status: 403 });
  }
  if (await sessionOk(env, request)) return next();
  const header = request.headers.get("authorization") || "";
  if (header.startsWith("Basic ")) {
    let decoded = "";
    // atob annab baitide stringi – dekodeeri UTF-8-na, muidu täpitähtedega parool ei klapi kunagi
    try { decoded = new TextDecoder().decode(Uint8Array.from(atob(header.slice(6)), (c) => c.charCodeAt(0))); } catch {}
    const i = decoded.indexOf(":");
    if (i > 0 && (await same(decoded.slice(0, i), env.AUTH_USER)) && (await same(decoded.slice(i + 1), env.AUTH_PASS))) {
      return next();
    }
  }
  const form = request.method === "GET" && (request.headers.get("accept") || "").includes("text/html")
    && (await env.ASSETS.fetch(new URL("/login", request.url)).catch(() => null));
  return new Response(form?.ok ? form.body : "Sisselogimine vajalik", {
    status: 401,
    headers: { "content-type": `text/${form?.ok ? "html" : "plain"}; charset=utf-8`, "cache-control": "no-store", "www-authenticate": 'Basic realm="Raadiosalvesti", charset="UTF-8"' },
  });
}
