const API = process.env.API_URL || "http://127.0.0.1:8000";

export async function POST(request) {
  try {
    const res = await fetch(`${API}/research`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: await request.text(),
    });
    // Pass the stream through so steps appear live.
    return new Response(res.body, {
      status: res.status,
      headers: { "Content-Type": "application/x-ndjson", "Cache-Control": "no-cache, no-transform" },
    });
  } catch {
    return Response.json({ error: "Python server is not running" }, { status: 502 });
  }
}
