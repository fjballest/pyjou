// TradeBar's service worker for the phone page (phone.html, with https):
// every answer from the Mac is kept, and given back when the Mac can't
// be reached (another network, the Mac asleep), marked X-Offline. The
// page sends it the addresses the Mac says to keep (/offline: the last
// week), which it reads ahead; what it keeps besides them goes after
// KEEPDAYS. The key is in its own address (sw.js?k=KEY), as in every
// request of the page.
"use strict";
const CACHE = "tradebar";
const KEY = new URL(self.location.href).searchParams.get("k") || "";
const WAIT = 10000;		// ms a page or its data waits for the Mac
const DRAWWAIT = 60000;		// and an image, drawn there (indicators and all)
const DOWNFOR = 30000;		// ms after the Mac failed that the kept ones are given at once
const KEEPDAYS = 7;		// days kept what was seen but isn't listed
let down = 0;			// when the Mac last failed

// the address a request is kept under: its arguments sorted, the key in
function keyof(u) {
	const url = new URL(u, self.location.origin);
	url.searchParams.set("k", KEY);
	url.searchParams.sort();
	return url.origin + url.pathname + "?" + url.searchParams.toString();
}

function isimage(url) {
	return new URL(url).pathname.endsWith(".png");
}

// the Mac's answer to url, kept, or an error when it can't be reached
async function fetchkept(url, cache) {
	const ctl = new AbortController();
	const t = setTimeout(() => ctl.abort(), isimage(url) ? DRAWWAIT : WAIT);
	try {
		const r = await fetch(url, {signal: ctl.signal, cache: "no-store"});
		if (r.ok)
			await cache.put(keyof(url), r.clone());
		down = 0;
		return r;
	} catch (x) {
		down = Date.now();
		throw x;
	} finally {
		clearTimeout(t);
	}
}

// what was kept for url, marked offline, or null
async function kept(cache, url) {
	const r = await cache.match(keyof(url));
	if (!r)
		return null;
	const h = new Headers(r.headers);
	h.set("X-Offline", r.headers.get("Date") || "");
	return new Response(await r.blob(), {status: r.status, headers: h});
}

async function answer(req) {
	const cache = await caches.open(CACHE);
	if (Date.now() - down < DOWNFOR) {
		const r = await kept(cache, req.url);
		if (r)
			return r;
	}
	try {
		return await fetchkept(req.url, cache);
	} catch (x) {
		const r = await kept(cache, req.url);
		if (r)
			return r;
		return new Response("TradeBar: the Mac can't be reached and this wasn't kept\n",
			{status: 503, headers: {"Content-Type": "text/plain; charset=utf-8", "X-Offline": ""}});
	}
}

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));

self.addEventListener("fetch", (e) => {
	const u = new URL(e.request.url);
	if (e.request.method !== "GET" || u.origin !== self.location.origin || u.pathname === "/sw.js")
		return;
	e.respondWith(answer(e.request));
});

// read ahead the addresses listed (without the key), and drop what is
// kept besides them, seen more than KEEPDAYS ago
async function keep(urls) {
	const cache = await caches.open(CACHE);
	const want = new Set(urls.map(keyof));
	for (const u of want) {
		try {
			await fetchkept(u, cache);
		} catch (x) {
			return;	// the Mac went away: next time
		}
	}
	for (const req of await cache.keys()) {
		if (want.has(req.url))
			continue;
		const r = await cache.match(req);
		const when = Date.parse(r && r.headers.get("Date") || "") || 0;
		if (Date.now() - when > KEEPDAYS * 86400000)
			await cache.delete(req);
	}
}

self.addEventListener("message", (e) => {
	if (e.data && e.data.keep)
		e.waitUntil(keep(e.data.keep));
});
