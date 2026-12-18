// Server-side proxy helper: the browser only talks to Next.js; tokens/URLs stay on the server.
const BACKEND = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export async function proxy(path, req) {
  const init = { method: req.method, cache: "no-store", headers: { "Content-Type": "application/json" } };
  if (process.env.ROOTLY_API_KEY) init.headers["x-api-key"] = process.env.ROOTLY_API_KEY;
  if (req.method !== "GET") init.body = await req.text();
  try {
    const res = await fetch(`${BACKEND}${path}`, init);
    return new Response(await res.text(), { status: res.status, headers: { "Content-Type": "application/json" } });
  } catch {
    return Response.json({ detail: "Cannot reach the Rootly backend. Is it running?" }, { status: 502 });
  }
}