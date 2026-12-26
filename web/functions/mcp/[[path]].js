// Veebi-MCP: POST /mcp/<võti> (Streamable HTTP, olekuta, vastus JSON-ina). Oma võti (config.json: mcp_token), vaikimisi väljas.
// Ainult lugemine: ära lisa siia kustutamist, seadete muutmist, salvestamise tellimist ega heli.
import { handle } from "../../lib/mcp.js";
import { tokenOk } from "../../lib/token.js";

const MAX_BODY = 100_000;
const headers = { "cache-control": "no-store", "x-robots-tag": "noindex", "referrer-policy": "no-referrer" };
const rpcError = (code, message) => Response.json({ jsonrpc: "2.0", id: null, error: { code, message } }, { status: 400, headers });

export async function onRequest({ env, request, params }) {
  const [token, ...rest] = [].concat(params.path || []);
  if (rest.length || !(await tokenOk(env, "mcp_token", token))) return new Response("not found", { status: 404, headers });
  if (request.method !== "POST") return new Response(null, { status: 405, headers: { ...headers, allow: "POST" } });
  const body = await request.text();
  if (body.length > MAX_BODY) return new Response("too large", { status: 413, headers });
  let msg;
  try { msg = JSON.parse(body); } catch { return rpcError(-32700, "parse error"); }
  if (Array.isArray(msg)) return rpcError(-32600, "batches are not supported");
  const res = await handle(env, new URL(request.url).origin, msg);
  return res ? Response.json(res, { headers }) : new Response(null, { status: 202, headers });
}
