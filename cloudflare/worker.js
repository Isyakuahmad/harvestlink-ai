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
    // Pass through auth headers, method and request body. Do not cache API responses.
    return fetch(new Request(target.toString(), request), { cache: "no-store" });
  },
};
