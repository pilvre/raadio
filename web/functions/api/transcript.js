// Salvestuse transkript (text/<nimi>.json, kirjutab salvesti): GET ?key=rec/….mp3
export async function onRequestGet({ env, request }) {
  const m = /^rec\/([\w.-]+)\.mp3$/.exec(new URL(request.url).searchParams.get("key") || "");
  if (!m) return new Response("bad key", { status: 400 });
  const obj = await env.KUKU.get(`text/${m[1]}.json`);
  if (!obj) return new Response("not found", { status: 404 });
  return new Response(obj.body, { headers: { "content-type": "application/json", "cache-control": "no-store" } });
}
