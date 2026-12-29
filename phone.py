#
# Phone access: a small web server TradeBar runs when asked to (its
# menu ▸ Phone Access, off by default), for a page the phone shows on
# the home Wi-Fi (phone.html): RoadBook's P&L and trades, DayJournal's
# days, captures and charts, with the indicators on in DayJournal. It
# only reads the files the apps write.
#
# It listens on the Mac's address in the home network alone, never on
# every interface, and TradeBar runs it only while that address is a
# private one (10.x, 172.16-31.x, 192.168.x) and the network is the one
# remembered as home (its router's hardware address, router): a café's
# Wi-Fi is behind a NAT too. A phone is paired once, with the QR code
# TradeBar shows: a link with a random key, kept by the phone as a
# cookie; any request without it, or for another host name (a web page
# elsewhere pointing its own name at this address), is refused.
#
# Requests run in threads of their own; what Qt draws (a capture with
# its drawings, a chart) is drawn in the app's thread (ongui).
#
import hmac
import ipaddress
import json
import os
import re
import secrets
import subprocess
import sys
import threading
from datetime import date, timedelta
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

PORT = 8765		# where the server listens
COOKIE = "tradebar"	# the cookie the key is kept in by the phone
KEYLEN = 16		# bytes of a pairing key
COOKIEAGE = 10 * 365 * 86400	# seconds the phone keeps it: until paired again
PRIVATE = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]
GUIWAIT = 30		# seconds a request waits for something drawn
MAXW = 1600		# the widest image sent, pixels
CHARTW = 1200		# the narrowest chart, pixels
CHARTMAXW = 4000	# and the widest (dataview.MAXW)
CHARTH = 800		# the height of a chart, pixels (else it grows with its width)
CANDLEW = 8		# pixels a candle, between those: the page shows them at half that
KINDS = {"d": 1, "w": 5}	# a chart of a day or a week: the days it has
DAYS = 60		# days a page of a journal has
PAGE = "phone.html"	# the page, next to this file (and in the app)
SETUPPAGE = "phonesetup.html"	# the page setting the phone up for https
WORKER = "phonesw.js"	# the page's service worker: keeps what offline lists, for when the Mac is away
KEEPDAYS = 7		# days back from the newest the phone keeps (offline)
TLSPORT = PORT + 1	# where it listens with https; the plain one then sets the phone up for it
CADAYS = 3650		# days the certificate authority made for the phone lasts
CERTDAYS = 800		# days a server's certificate lasts (iOS takes 825 at most)
RENEW = 30		# days before it ends that one is made again
CAFILE, CAKEY, CERTFILE, CERTKEY, CERTNAMES = "ca.pem", "ca.key", "cert.pem", "cert.key", "cert.names"

def newkey():
	"""a random pairing key"""
	return secrets.token_urlsafe(KEYLEN)

# ---- the network, the part that depends on the system

def lanaddress():
	"""the IPv4 address the Mac has in the network its traffic goes out
	of, or None: a UDP socket connected sends nothing"""
	import socket
	s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
	try:
		s.connect(("192.0.2.1", 9))	# TEST-NET: any address out of the network
		return s.getsockname()[0]
	except OSError:
		return None
	finally:
		s.close()

def isprivate(ip):
	"""whether ip is a home network's: 10.x, 172.16-31.x, 192.168.x (not
	a carrier's NAT, 100.64.x, nor a public one)"""
	try:
		a = ipaddress.ip_address(ip)
	except ValueError:
		return False
	return any(a in n for n in PRIVATE)

def run(cmd, input=None):
	"""the output of command cmd, given input, "" if it fails"""
	try:
		return subprocess.run(cmd, input=input, capture_output=True, text=True, timeout=5).stdout
	except (OSError, subprocess.SubprocessError):
		return ""

MACRE = re.compile(r"\b([0-9a-f]{1,2}(?::[0-9a-f]{1,2}){5})\b", re.IGNORECASE)

def router():
	"""what tells the network the Mac is in: the hardware address of its
	router, lower case, or None when it can't be found. On macOS it is
	read from the system's network state (scutil): arp answers "no
	entry" to programs macOS keeps out of the local network"""
	if sys.platform == "darwin":
		m = re.search(r"PrimaryService\s*:\s*(\S+)", run(["scutil"], "show State:/Network/Global/IPv4\n"))
		out = run(["scutil"], f"show State:/Network/Service/{m.group(1)}/IPv4\n") if m else ""
		m = re.search(r"ARPResolvedHardwareAddress\s*:\s*(\S+)", out)
		out = m.group(1) if m else ""
	else:
		m = re.search(r"default via (\S+)", run(["ip", "route", "show", "default"]))
		out = run(["ip", "neigh", "show", m.group(1)]) if m else ""
	m = MACRE.search(out)
	return ":".join(f"{int(x, 16):02x}" for x in m.group(1).split(":")) if m else None

def hostname(ip):
	"""the name the phone reaches the Mac by: its Bonjour name
	(name.local), which stays when the address changes, else ip"""
	if sys.platform == "darwin":
		n = run(["scutil", "--get", "LocalHostName"]).strip()
		if n:
			return n + ".local"
	return ip

# ---- https: a certificate authority of this Mac's own, which the phone
# is told to trust once, and a certificate for the server's names signed
# by it, made again when the names change or it is about to end. Made
# with the system's openssl, kept in a folder of their own (keys 600)

def openssl(*args):
	"""run openssl with args; OSError saying why when it fails"""
	try:
		r = subprocess.run(["openssl", *args], capture_output=True, text=True, timeout=60)
	except (OSError, subprocess.SubprocessError) as x:
		raise OSError(f"openssl: {x}") from x
	if r.returncode != 0:
		raise OSError(f"openssl {args[0]}: {r.stderr.strip().splitlines()[-1] if r.stderr.strip() else r.returncode}")
	return r.stdout

def writeconf(path, text):
	with open(path, "w", encoding="utf-8") as f:
		f.write(text)

def endsoon(cert, days):
	"""whether certificate file cert ends within days (or can't be read)"""
	try:
		openssl("x509", "-in", cert, "-noout", "-checkend", str(days * 86400))
	except OSError:
		return True
	return False

def certs(d, names, who):
	"""(certificate, key, CA certificate) files for a server of host
	names (DNS names or IPv4 addresses) in folder d, made when missing,
	for other names or ending soon; who names the authority (the Mac)"""
	os.makedirs(d, exist_ok=True)
	ca, cakey = os.path.join(d, CAFILE), os.path.join(d, CAKEY)
	cert, key, kept = (os.path.join(d, n) for n in (CERTFILE, CERTKEY, CERTNAMES))
	cfg = os.path.join(d, "openssl.cnf")
	if not os.path.exists(ca) or not os.path.exists(cakey) or endsoon(ca, RENEW):
		writeconf(cfg, "[req]\ndistinguished_name = dn\n[dn]\n[ca]\n"
			"basicConstraints = critical, CA:TRUE\nkeyUsage = critical, keyCertSign, cRLSign\n"
			"subjectKeyIdentifier = hash\n")
		openssl("req", "-new", "-x509", "-config", cfg, "-extensions", "ca", "-newkey", "rsa:2048", "-nodes",
			"-sha256", "-days", str(CADAYS), "-subj", f"/CN=TradeBar {who}", "-keyout", cakey, "-out", ca)
		os.chmod(cakey, 0o600)
		if os.path.exists(kept):
			os.remove(kept)	# the server's, signed by the one before
	want = " ".join(names)
	try:
		with open(kept, encoding="utf-8") as f:
			have = f.read().strip()
	except OSError:
		have = None
	if have == want and os.path.exists(key) and not endsoon(cert, RENEW):
		return cert, key, ca
	alt = ", ".join(f"IP:{n}" if isaddress(n) else f"DNS:{n}" for n in names)
	writeconf(cfg, "[req]\ndistinguished_name = dn\n[dn]\n[server]\n"
		f"subjectAltName = {alt}\nbasicConstraints = CA:FALSE\n"
		"keyUsage = critical, digitalSignature, keyEncipherment\nextendedKeyUsage = serverAuth\n")
	csr = os.path.join(d, "cert.csr")
	openssl("req", "-new", "-config", cfg, "-newkey", "rsa:2048", "-nodes", "-sha256",
		"-subj", f"/CN={names[0]}", "-keyout", key, "-out", csr)
	os.chmod(key, 0o600)
	openssl("x509", "-req", "-in", csr, "-CA", ca, "-CAkey", cakey, "-set_serial", "0x" + secrets.token_hex(8),
		"-days", str(CERTDAYS), "-sha256", "-extfile", cfg, "-extensions", "server", "-out", cert)
	os.remove(csr)
	writeconf(kept, want + "\n")
	return cert, key, ca

def isaddress(name):
	try:
		ipaddress.ip_address(name)
	except ValueError:
		return False
	return True

def cader(ca):
	"""CA certificate file ca as DER bytes, what a phone installs"""
	import ssl
	with open(ca, encoding="ascii") as f:
		return ssl.PEM_cert_to_DER_cert(f.read())

# ---- the data, read from the apps' files

def num(s, default=0.0):
	try:
		return float(s)
	except (TypeError, ValueError):
		return default

def readcsv(path):
	"""the rows of RoadBook's file path, as {column in lower case: text}"""
	import csv
	with open(path, newline="", encoding="utf-8") as f:
		return [{k.lower(): (v or "").strip() for k, v in r.items() if k}
			for r in csv.DictReader(f, delimiter=";")]

def splitlist(s):
	"""a list kept in one cell of RoadBook's files: a;b;c"""
	return [x for x in s.split(";") if x]

def trades(rbdir):
	"""the trades of the roadbook at rbdir, newest first, as dicts for
	the page; and the result under which a trade is neutral"""
	acc = readcsv(os.path.join(rbdir, "account.csv"))
	neutral = num(acc[0].get("neutral"), 10) if acc else 10
	out = []
	for r in readcsv(os.path.join(rbdir, "trades.csv")):
		try:
			d = date.fromisoformat(r.get("datein") or r.get("date") or "")
		except ValueError:
			continue
		eu, pts = num(r.get("euros")), num(r.get("out"))
		v = eu if eu else pts
		res = "ok" if v > neutral else "ko" if v < -neutral else "neutral"
		out.append({"trade": int(num(r.get("trade"))), "date": d.isoformat(),
			"timein": r.get("timein", ""), "timeout": r.get("timeout", ""),
			"instrument": r.get("instrument", ""), "setup": r.get("setup", ""),
			"dir": r.get("dir", ""), "lots": num(r.get("lots"), 1), "tp": num(r.get("tp")),
			"stop": num(r.get("stop")), "out": pts, "euros": eu, "result": res,
			"type": r.get("type") or "D", "notes": r.get("notes", ""),
			"features": splitlist(r.get("has") or r.get("with") or ""),
			"tags": splitlist(r.get("tags", "")), "graphs": splitlist(r.get("graf", ""))})
	out.sort(key=lambda t: (t["date"], t["timein"], t["trade"]), reverse=True)
	return out

def total(ts):
	"""the sum of trades ts: count, won, lost, euros"""
	return {"n": len(ts), "ok": sum(t["result"] == "ok" for t in ts),
		"ko": sum(t["result"] == "ko" for t in ts), "euros": round(sum(t["euros"] for t in ts), 2)}

def summary(ts, today):
	"""the totals of trades ts today, this week, month and year"""
	monday = today - timedelta(days=today.weekday())
	starts = {"today": today, "week": monday, "month": today.replace(day=1),
		"year": today.replace(month=1, day=1)}
	return {k: total([t for t in ts if s.isoformat() <= t["date"] <= today.isoformat()])
		for k, s in starts.items()}

def graphpath(rbdir, g):
	"""the file of graph g of a trade, kept relative to the roadbook"""
	return os.path.normpath(os.path.join(rbdir, os.path.expanduser(g)))

def entries(jdir):
	"""the captures of the journal at jdir, newest first, with their
	titles and notes (as journal.Journal reads them, without the scan
	that tidies its folders: this only reads)"""
	import journal
	es = []
	for n in journal.capturenames(jdir):
		e = journal.parsename(n)
		if e is None:
			continue
		e.title, e.notes = journal.splittitle(journal.readnotes(journal.capturepath(jdir, e.notesname())))
		es.append(e)
	journal.splitletters(es)
	es.sort(key=lambda e: e.sortkey(), reverse=True)
	return es

def capturedict(e):
	"""a capture for the page: day is the one it is placed at (a week
	profile's Monday), none for HTF captures"""
	return {"name": e.name, "label": e.label(), "title": e.title, "notes": e.notes.strip(),
		"week": e.week, "day": "" if e.htf else e.groupday().isoformat()}

def journalpage(jdir, n=DAYS, data=None):
	"""the n newest days of the journal at jdir, with captures or candles,
	each with its captures, news and notes of its data; and its week
	profiles and HTF captures"""
	import news
	es = entries(jdir)
	byday = {}
	for e in es:
		if not e.week and not e.htf:
			byday.setdefault(e.day, []).append(e)
	have = set(data.days()) if data is not None else set()
	days = sorted(set(byday) | have, reverse=True)
	nw = news.News(jdir)
	out = []
	for d in days[:n]:
		caps = sorted(byday.get(d, []), key=lambda e: e.sortkey())
		notes = data.readnotes("d", d).strip() if data is not None else ""
		out.append({"date": d.isoformat(), "label": f"{d:%a %d %b %Y}", "chart": d in have,
			"news": nw.names(d), "notes": notes, "captures": [capturedict(e) for e in caps],
			"studies": chartstudies(data, "d", d) if d in have else []})
	others = [capturedict(e) for e in es if e.week or e.htf]
	mondays = sorted({d - timedelta(days=d.weekday()) for d in days[:n] if d in have})
	weeks = {m.isoformat(): chartstudies(data, "w", m) for m in mondays}
	return {"name": os.path.basename(jdir.rstrip(os.sep)), "days": out, "more": len(days) > n,
		"others": others, "weeks": {m: s for m, s in weeks.items() if s}}

def chartstudies(data, kind, d):
	"""the studies drawn on the charts of day or week d (kind) of data,
	in the order DayJournal's list has them: [{"label", "tf"}], tf the
	lowest time frame each is drawn in (those above show there too)"""
	import dataview
	import m15
	tfs = {}
	for tf in data.drawntfs(kind, d):
		if tf < m15.DAILY:
			for s in data.studies(kind, d, tf):
				tfs[s] = min(tf, tfs.get(s, tf))
	order = [s for s in data.studyorder(kind, d) if s in tfs]
	labels = order + sorted(set(tfs) - set(order), key=dataview.studykey)
	return [{"label": s, "tf": tfs[s]} for s in labels]

def chartshapes(data, low, kind, d, tf, g, study=None):
	"""the shapes drawn on the chart of day or week d (kind) in time frame
	tf of geometry g, with those of the charts sharing it, as DayJournal
	shows them (see chartdraw.py), in g's pixels: those of study, or
	all with None. low gives the data of the lowest time frame"""
	import dataview
	own = dataview.onchart(dataview.fitted(data.readdrawing(kind, d, tf), g, tf), g)
	shapes = [sh for sh in (own or {}).get("shapes", []) if dataview.instudy(sh, study)]
	kept = [kt for kind in dataview.GLOBALKINDS for kt in data.drawnof(kind)]
	glob = dataview.globalcharts(g.utcof(g.lim[0]), g.utcof(g.lim[1]), kept,
		lambda k, t: data.digest(*k, t, dataview.reach))	# drawn on m15 and above, of any week or month
	for k, t in dataview.sharedcharts(kind, d, tf, lambda k: data.drawntfs(*k)) + glob:
		got = dataview.sharedshapes(data, k, t, data.readdrawing(*k, t), g, study, low)
		if got is not None:
			shapes += got[0]
	return shapes

def capturefile(jdir, name):
	"""the path of capture name in journal jdir, or None when name is no
	capture there (never a path the request makes up)"""
	import journal
	if os.path.basename(name) != name or journal.parsename(name) is None:
		return None
	p = journal.capturepath(jdir, name)
	return p if os.path.isfile(p) else None

def pngof(img, maxw=MAXW):
	"""QImage img as PNG bytes, made narrower than maxw"""
	from PySide6.QtCore import QBuffer, QIODevice, Qt
	if img.width() > maxw:
		img = img.scaledToWidth(maxw, Qt.TransformationMode.SmoothTransformation)
	buf = QBuffer()
	buf.open(QIODevice.OpenModeFlag.WriteOnly)
	img.save(buf, "PNG")
	return bytes(buf.data())

def capturepng(path):
	"""the capture at path with its drawing on it, as PNG bytes (in the
	app's thread)"""
	import journal
	from util import viewer
	drw = journal.readdrawing(os.path.splitext(path)[0] + journal.DRAWEXT)
	img = viewer.renderfile(path, drw)
	return pngof(img) if img is not None else None

def chartwidth(kind, tf):
	"""the width of the chart of a day or week (kind) in time frame tf:
	CANDLEW pixels a candle, within CHARTW and CHARTMAXW"""
	import m15
	n = KINDS[kind] * (m15.DAYEND - m15.DAYSTART) * 60 // tf
	return min(max(CHARTW, n * CANDLEW), CHARTMAXW)

def chartindicators(data, low, kind, d, tf):
	"""(a function painting the indicators on in DayJournal over the chart
	of day or week (kind) d in time frame tf, with their inputs and text
	size, or None; the margin they want right of its last candle), run
	now: in the request's thread, as they may take some seconds"""
	import chartview
	import dataview
	import indicators
	import settingswin
	from pine import draw
	from util import appconf
	indicators.setup(appconf.libpath("dayjournal", "indicators"), appconf.djsettings)
	draw.NORMAL = settingswin.indtextsize(appconf.djsettings())
	g = dataview.Geom(data, kind, d, tf, low, None, 0, chartwidth(kind, tf), False, None, CHARTH)
	if not g.ok:
		return None, 0
	paint, _, _ = indicators.overlay(data, low, g, tf, wait=True)
	far = getattr(paint, "reach", None)
	return paint, chartview.marginfor(g, None, far / 1000 if far is not None else None)

def chartgeom(data, low, kind, d, tf, margin=0):
	"""the geometry of the chart of day or week (kind) d in time frame tf
	with margin after its last candle, as the phone is shown it"""
	import dataview
	g = dataview.Geom(data, kind, d, tf, low, None, margin, chartwidth(kind, tf), False, None, CHARTH)
	g.squeezenights()	# as the app shows it
	return g

def studyspan(data, low, kind, d, tf, margin, study):
	"""(x0, x1), the pixels of the chart of chartgeom the drawings of
	study take, or None"""
	import dataview
	g = chartgeom(data, low, kind, d, tf, margin)
	if not g.ok:
		return None
	xs = []
	dataview.movedrawing({"shapes": chartshapes(data, lambda: low, kind, d, tf, g, study)},
		lambda q: (xs.append(q[0]), q)[1])
	return (min(xs), max(xs)) if xs else None

def chartpng(data, low, kind, d, tf, overlay=None, margin=0, study=None):
	"""the chart of day or week (kind) d in time frame tf as PNG bytes,
	without its profile, with overlay (see chartindicators) and margin
	after its last candle, and the drawings of study (None: all of them),
	None without candles (in the app's thread)"""
	import dataview
	import news
	from PySide6.QtGui import QPixmap
	from util import viewer
	g = chartgeom(data, low, kind, d, tf, margin)
	w = g.W
	img = dataview.render(data, kind, d, tf=tf, low=low, profile=False, news=news.News(data.dir),
		overlay=overlay, margin=margin, width=w, height=CHARTH, geom=g)
	if img is None:
		return None
	shapes = chartshapes(data, lambda: low, kind, d, tf, g, study)
	if shapes:
		img = viewer.renderdrawing(QPixmap.fromImage(img), {"shapes": shapes})
	return pngof(img, w)

def daydata(jdir, tf=15):
	"""the candles of time frame tf of the journal at jdir, None if none"""
	import m15
	try:
		data = m15.Data(jdir, tf)
	except (OSError, ValueError):
		return None
	return data if len(data) else None

def viewtf(kind):
	"""the time frame DayJournal shows a day or week (kind) in (its
	settings, read without mainwin, which TradeBar is built without)"""
	import settingswin
	from util import appconf
	return settingswin.defaulttf(kind, appconf.djsettings())

# ---- the server

class Gui:
	"""runs functions in the app's thread for the server's threads"""
	def __init__(self):
		from PySide6.QtCore import QObject, Qt, Signal

		class Relay(QObject):
			call = Signal(object)
		self.relay = Relay()
		self.relay.call.connect(lambda job: job(), Qt.ConnectionType.QueuedConnection)

	def run(self, fn, *args):
		"""fn(*args) run in the app's thread: what it returns, or raises"""
		if threading.current_thread() is threading.main_thread():
			return fn(*args)
		box, done = {}, threading.Event()
		def job():
			try:
				box["v"] = fn(*args)
			except Exception as x:	# raised again in the request's thread
				box["x"] = x
			finally:
				done.set()
		self.relay.call.emit(job)
		if not done.wait(GUIWAIT):
			raise TimeoutError("TradeBar is busy")
		if "x" in box:
			raise box["x"]
		return box["v"]

class Listener(ThreadingHTTPServer):
	daemon_threads = True

	def handle_error(self, request, address):
		pass	# a phone gone, or not trusting the certificate yet: nothing to do here

class Server:
	"""the web server for the phone, at addr:port, for the requests that
	carry key; journals and roadbook are functions giving the journals'
	folders and the roadbook's (None when there is none); failed is
	told the errors of requests. With tls, (certificate, key, CA
	certificate) files (see certs), the page is served with https at
	tlsport, and the plain one only sets the phone up for it"""
	def __init__(self, addr, key, journals, roadbook, port=PORT, names=(), failed=None, tls=None, tlsport=TLSPORT):
		self.key = key
		self.failed = failed or (lambda text: None)	# told what failed, from the request's thread
		self.journals = journals
		self.roadbook = roadbook
		self.gui = Gui()
		self.icon = None	# the icon of the page, PNG bytes
		self.tls = tls
		server = self

		class Plain(Request):
			srv = server
			routes = SETUPROUTES if tls else ROUTES

		class Secure(Request):
			srv = server
			routes = ROUTES
		self.httpds = [Listener((addr, port), Plain)]
		self.addr, self.port = self.httpds[0].server_address[:2]
		self.tlsport = None
		if tls:
			import ssl
			ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
			ctx.load_cert_chain(tls[0], tls[1])
			s = Listener((addr, tlsport), Secure)
			s.socket = ctx.wrap_socket(s.socket, server_side=True, do_handshake_on_connect=False)	# in the request's thread
			self.httpds.append(s)
			self.tlsport = s.server_address[1]
		ports = [p for p in (self.port, self.tlsport) if p]
		self.hosts = {f"{h}:{p}".lower() for h in (self.addr, *names) for p in ports}
		self.threads = []

	def start(self):
		self.threads = [threading.Thread(target=s.serve_forever, daemon=True) for s in self.httpds]
		for t in self.threads:
			t.start()

	def stop(self):
		for s in self.httpds:
			s.shutdown()
			s.server_close()

	def url(self, host=None):
		"""the link that pairs a phone: the page, with the key (with https,
		the plain page setting the phone up for it)"""
		return f"http://{host or self.addr}:{self.port}/?k={self.key}"

	def tlsurl(self, host=None):
		"""the page with https, or None without it"""
		return f"https://{host or self.addr}:{self.tlsport}/?k={self.key}" if self.tlsport else None

	def journal(self, q):
		"""the folder of journal number j of the request, or None"""
		js = self.journals()
		j = int(num(q.get("j"), -1))
		return js[j] if 0 <= j < len(js) else None

class Request(BaseHTTPRequestHandler):
	"""one request of the phone: the routes are in routes (ROUTES, or
	SETUPROUTES)"""
	srv = None
	routes = {}
	server_version = "TradeBar"

	def log_message(self, fmt, *args):
		pass	# no log: a menu-bar app has no console

	def do_GET(self):
		u = urlsplit(self.path)
		q = {k: v[-1] for k, v in parse_qs(u.query).items()}
		host = (self.headers.get("Host") or "").lower()
		if host not in self.srv.hosts:
			return self.send(403, "text/plain", b"TradeBar: unknown host\n")
		given = q.get("k", "")
		c = SimpleCookie(self.headers.get("Cookie") or "")
		kept = c[COOKIE].value if COOKIE in c else ""
		if not any(hmac.compare_digest(x, self.srv.key) for x in (given, kept) if x):
			return self.send(403, "text/html", NOTPAIRED)
		self.newcookie = given if given and given != kept else None
		fn = self.routes.get(u.path)
		if fn is None:
			return self.send(404, "text/plain", b"TradeBar: not found\n")
		try:
			got = fn(self.srv, q)
		except (OSError, ValueError, TimeoutError) as x:	# a file, a date asked
			return self.send(500, "text/plain", f"TradeBar: {x}\n".encode())
		except Exception as x:	# a bug: told, the phone answered all the same
			self.srv.failed(f"Phone Access: {u.path}: {type(x).__name__}: {x}")
			return self.send(500, "text/plain", f"TradeBar: {type(x).__name__}: {x}\n".encode())
		if got is None:
			return self.send(404, "text/plain", b"TradeBar: not there\n")
		ctype, body = got
		self.send(200, ctype, body)

	def send(self, code, ctype, body):
		self.send_response(code)
		self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text") else ""))
		self.send_header("Content-Length", str(len(body)))
		self.send_header("Cache-Control", "no-store")
		if code == 200 and getattr(self, "newcookie", None):
			self.send_header("Set-Cookie", f"{COOKIE}={self.newcookie}; Max-Age={COOKIEAGE}; "
				"Path=/; HttpOnly; SameSite=Strict")
		self.end_headers()
		self.wfile.write(body)

NOTPAIRED = b"""<!DOCTYPE html><meta name="viewport" content="width=device-width">
<title>TradeBar</title><p style="font:17px -apple-system,sans-serif;margin:2em">
This phone is not paired. On the Mac, open TradeBar's menu, Phone QR Code,
and scan it with the phone's camera.</p>
"""

def jsonof(v):
	return "application/json", json.dumps(v).encode()

def pagefile(name=PAGE):
	"""the path of page name: next to this file, or in the app built"""
	for base in (getattr(sys, "_MEIPASS", None), os.path.dirname(os.path.abspath(__file__))):
		if base and os.path.isfile(os.path.join(base, name)):
			return os.path.join(base, name)
	raise OSError(f"no {name}")

def getpage(srv, q):
	with open(pagefile(), "rb") as f:
		return "text/html", f.read()

def getsetup(srv, q):
	"""the page setting the phone up for https (on the plain server), with
	the port of the https one"""
	with open(pagefile(SETUPPAGE), encoding="utf-8") as f:
		return "text/html", f.read().replace("TLSPORT", str(srv.tlsport)).encode()

def getca(srv, q):
	"""the certificate of the authority to trust, as the phone installs it"""
	return "application/x-x509-ca-cert", cader(srv.tls[2])

def geticon(srv, q):
	"""the icon of the page on the Home Screen: TradeBar's"""
	if srv.icon is None:
		import tradebar
		srv.icon = srv.gui.run(lambda: pngof(tradebar.appimage(180)))
	return "image/png", srv.icon

def getrb(srv, q):
	"""the roadbook's totals and its trades, of type q["type"] when given"""
	d = srv.roadbook()
	if d is None:
		return jsonof({"roadbook": None})
	ts = trades(d)
	types = sorted({t["type"] for t in ts})
	if q.get("type"):
		ts = [t for t in ts if t["type"] == q["type"]]
	return jsonof({"roadbook": os.path.basename(d.rstrip(os.sep)), "types": types,
		"summary": summary(ts, date.today()), "trades": [dict(t, graphs=len(t["graphs"])) for t in ts]})

def findtrade(srv, q):
	d = srv.roadbook()
	n = int(num(q.get("id"), -1))
	t = next((t for t in trades(d) if t["trade"] == n), None) if d else None
	return d, t

def gettrade(srv, q):
	_, t = findtrade(srv, q)
	return jsonof(dict(t, graphs=len(t["graphs"]))) if t else None

def gettradeimg(srv, q):
	"""image number q["i"] of trade q["id"]: only a file the trade names"""
	d, t = findtrade(srv, q)
	i = int(num(q.get("i"), -1))
	if t is None or not 0 <= i < len(t["graphs"]):
		return None
	p = graphpath(d, t["graphs"][i])
	if not os.path.isfile(p):
		return None
	return "image/png", srv.gui.run(capturepng, p)

def getworker(srv, q):
	with open(pagefile(WORKER), "rb") as f:
		return "text/javascript", f.read()

def keptdays(days, n=KEEPDAYS):
	"""the days of days (dates) within n days of the newest"""
	return [d for d in days if days and (max(days) - d).days < n]

def getoffline(srv, q):
	"""what the phone keeps for when it can't reach the Mac: the
	addresses (without the key) of the page, the trades and the days of
	the last KEEPDAYS, with their captures and charts, as the page asks
	for them; ["/"...]"""
	from urllib.parse import urlencode
	urls = ["/", "/icon.png", "/journals", "/rb?type="]
	d = srv.roadbook()
	ts = trades(d) if d else []
	recent = set(keptdays([date.fromisoformat(t["date"]) for t in ts]))
	for t in ts:
		if date.fromisoformat(t["date"]) in recent:
			urls.append(f"/trade?id={t['trade']}")
			urls += [f"/trade.png?id={t['trade']}&i={i}" for i, g in enumerate(t["graphs"])
				if os.path.isfile(graphpath(d, g))]
	tfs = {k: viewtf(k) for k in KINDS}
	for j, jdir in enumerate(srv.journals()):
		urls.append(f"/journal?j={j}&n=100000")
		page = journalpage(jdir, DAYS, daydata(jdir))
		days = {date.fromisoformat(x["date"]): x for x in page["days"]}
		kept = keptdays(list(days))
		for day in kept:
			x = days[day]
			if x["chart"]:
				urls.append("/chart.png?" + urlencode({"j": j, "kind": "d", "d": day.isoformat(), "tf": tfs["d"]}))
			urls += ["/capture.png?" + urlencode({"j": j, "name": c["name"]}) for c in x["captures"]]
		mondays = {day - timedelta(days=day.weekday()) for day in kept}
		for m in sorted(mondays):
			if any(days[day]["chart"] for day in kept if day >= m and (day - m).days < 7):
				urls.append("/chart.png?" + urlencode({"j": j, "kind": "w", "d": m.isoformat(), "tf": tfs["w"]}))
		urls += ["/capture.png?" + urlencode({"j": j, "name": c["name"]}) for c in page["others"]
			if c["week"] and c["day"] and date.fromisoformat(c["day"]) in mondays]
	return jsonof(urls)

def getjournals(srv, q):
	return jsonof([{"j": j, "name": os.path.basename(d.rstrip(os.sep))} for j, d in enumerate(srv.journals())])

def getjournal(srv, q):
	"""a page of journal q["j"] (journalpage), with the time frames its
	charts can be drawn in and those days and weeks are first shown in"""
	d = srv.journal(q)
	if d is None:
		return None
	page = journalpage(d, int(num(q.get("n"), DAYS)), daydata(d))
	page["tfs"] = charttfs(d)
	page["tf"] = {k: viewtf(k) for k in KINDS}
	return jsonof(page)

def charttfs(jdir):
	"""the time frames the charts of journal jdir can be drawn in: those
	under m15 only with data of a lower one"""
	import m15
	import settingswin
	low = bool(m15.lowtfs(jdir))
	return [t for t in settingswin.viewtfs() if low or not m15.needslow(t)]

def getcapture(srv, q):
	d = srv.journal(q)
	p = capturefile(d, q.get("name", "")) if d else None
	if p is None:
		return None
	return "image/png", srv.gui.run(capturepng, p)

def chartof(srv, q):
	"""(data, low, kind, day, tf) of the chart of day q["d"] of journal
	q["j"], or of the week from that Monday with q["kind"] "w", in time
	frame q["tf"], else the one DayJournal shows days or weeks in; None
	without candles"""
	import m15
	d = srv.journal(q)
	day = date.fromisoformat(q.get("d", ""))
	kind = q.get("kind", "d")
	if kind not in KINDS:
		raise ValueError(f"no charts of {kind}")
	data = daydata(d) if d else None
	if data is None:
		return None
	tf = int(num(q.get("tf"), 0))
	if tf not in charttfs(d):
		tf = viewtf(kind)
	low = None
	if m15.needslow(tf):
		lows = m15.lowtfs(d)
		low = daydata(d, lows[0]) if lows else None
		if low is None:
			tf = 15
	return data, low, kind, day, tf

def getchart(srv, q):
	"""the chart of chartof(q), with the drawings of study q["study"], else all"""
	c = chartof(srv, q)
	if c is None:
		return None
	overlay, margin = chartindicators(*c)
	study = q.get("study")	# a label: only the shapes with it are drawn
	png = srv.gui.run(chartpng, *c, overlay, margin, study)
	return ("image/png", png) if png else None

def getspan(srv, q):
	"""where on the chart of chartof(q) the drawings of study q["study"]
	are: {"x0", "x1", "w"} in its pixels, x0 None without them"""
	c = chartof(srv, q)
	if c is None:
		return None
	_, margin = chartindicators(*c)
	span = srv.gui.run(studyspan, *c, margin, q.get("study"))
	x0, x1 = span if span is not None else (None, None)
	return jsonof({"x0": x0, "x1": x1, "w": chartwidth(c[2], c[4])})

ROUTES = {
	"/": getpage,
	"/icon.png": geticon,
	"/rb": getrb,
	"/trade": gettrade,
	"/trade.png": gettradeimg,
	"/journals": getjournals,
	"/journal": getjournal,
	"/capture.png": getcapture,
	"/chart.png": getchart,
	"/span": getspan,
	"/sw.js": getworker,
	"/offline": getoffline,
}

SETUPROUTES = {	# those of the plain server, with https
	"/": getsetup,
	"/ca.crt": getca,
	"/icon.png": geticon,
}
