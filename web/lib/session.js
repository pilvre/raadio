// Sisselogimisvormi küpsis „<aegumine>.<HMAC>“, allkirja võti on kasutajanimi + parool: parooli vahetus lõpetab kõik seansid.
// Sama kuju: recorder/webserver.py
const DAYS = 180;
const enc = new TextEncoder();

export async function same(a, b) {
  const [x, y] = await Promise.all([a, b].map((s) => crypto.subtle.digest("SHA-256", enc.encode(s))));
  return crypto.subtle.timingSafeEqual(x, y);
}
async function sign(env, exp) {
  const key = await crypto.subtle.importKey("raw", enc.encode(`${env.AUTH_USER}\0${env.AUTH_PASS}`), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const mac = await crypto.subtle.sign("HMAC", key, enc.encode(`raadio-session:${exp}`));
  return [...new Uint8Array(mac)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
export async function sessionCookie(env, now = Date.now()) {
  const exp = Math.floor(now / 1000) + DAYS * 86400;
  return `raadio_session=${exp}.${await sign(env, exp)}; Path=/; Max-Age=${DAYS * 86400}; HttpOnly; Secure; SameSite=Lax`;
}
export async function sessionOk(env, request, now = Date.now()) {
  const m = /(?:^|;\s*)raadio_session=(\d{1,12})\.([0-9a-f]{64})(?:;|$)/.exec(request.headers.get("cookie") || "");
  return !!m && +m[1] * 1000 > now && (await same(m[2], await sign(env, m[1])));
}
