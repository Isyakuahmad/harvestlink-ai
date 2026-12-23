export default {
  async fetch(request, env) {
    if (!env.BACKEND_ORIGIN) {
      return new Response("HarvestLink backend origin is not configured.", { status: 503 });
    }

    let backend;
    try {
      backend = new URL(env.BACKEND_ORIGIN);
    } catch {
      return new Response("HarvestLink backend origin is invalid.", { status: 500 });
    }
    if (backend.protocol !== "https:") {
      return new Response("The HarvestLink backend origin must use HTTPS.", { status: 500 });
    }

    const incoming = new URL(request.url);
    const target = new URL(incoming.pathname + incoming.search, backend);
    // Pass through auth headers, method and request body; never cache authenticated data.
    const upstream = await fetch(new Request(target.toString(), request));
    const headers = new Headers(upstream.headers);
    headers.set("Cache-Control", "no-store");
    return new Response(upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers,
    });
  },
};
