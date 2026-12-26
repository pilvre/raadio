// Salajane võti aadressis (config.json: feed_token, topics_token, mcp_token) asendab parooli ainult nende aadresside jaoks.
export async function tokenOk(env, field, token) {
  const real = (await (await env.KUKU.get("config.json"))?.json())?.[field];
  if (!real || !token || real.length !== token.length) return false;
  const enc = new TextEncoder();
  const [a, b] = await Promise.all([real, token].map((s) => crypto.subtle.digest("SHA-256", enc.encode(s))));
  return crypto.subtle.timingSafeEqual(a, b);
}
