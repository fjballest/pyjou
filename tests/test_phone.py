#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_phone.py
# Phone Access (phone.py, tradebar.py): which addresses are a home
# network's, RoadBook's trades and totals and DayJournal's days read
# from their files, the server refusing requests without the key or for
# another host and never serving a file a request names, the images
# drawn in the app's thread, and TradeBar running the server only in the
# home network.
#
import http.client
import os
import sys
import tempfile
import threading
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()

import numpy as np

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
import sandbox
import m15
import dataview
import phone
import tradebar
from PySide6.QtWidgets import QLabel, QPushButton

# ---- home networks
for ip, want in (("192.168.1.20", True), ("10.0.0.7", True), ("172.20.3.4", True), ("172.32.0.1", False),
		("100.64.1.1", False), ("8.8.8.8", False), ("127.0.0.1", False), ("", False), ("nonsense", False)):
	check(phone.isprivate(ip) == want, f"{ip or 'nothing'} is {'' if want else 'not '}a home network's")

# ---- the router, on macOS from scutil (arp answers "no entry" to some programs there)
SCUTIL = {"show State:/Network/Global/IPv4\n": "<dictionary> {\n  PrimaryInterface : en0\n"
	"  PrimaryService : 5D1C-AB\n  Router : 192.168.3.1\n}\n",
	"show State:/Network/Service/5D1C-AB/IPv4\n": "<dictionary> {\n  ARPResolvedHardwareAddress : "
	"d4:8f:a2:a1:2f:a8\n  ARPResolvedIPAddress : 192.168.3.1\n}\n"}
run, platform = phone.run, sys.platform
phone.run = lambda cmd, input=None: SCUTIL.get(input, "") if cmd == ["scutil"] else ""
sys.platform = "darwin"
check(phone.router() == "d4:8f:a2:a1:2f:a8", "the router's address from scutil, on macOS")
del SCUTIL["show State:/Network/Service/5D1C-AB/IPv4\n"]
check(phone.router() is None, "no address resolved: no router")
phone.run, sys.platform = run, platform

# ---- a roadbook
RB = tempfile.mkdtemp()
today = date(2026, 12, 17)	# a Thursday
monday = date(2026, 12, 14)
lastyear = date(2025, 12, 30)
os.makedirs(os.path.join(RB, "diarygraphs"))
img = QImage(40, 30, QImage.Format.Format_RGB32)
img.fill(Qt.GlobalColor.red)
img.save(os.path.join(RB, "diarygraphs", "trade1dax.png"))
with open(os.path.join(RB, "account.csv"), "w", encoding="utf-8") as f:
	f.write('ACCOUNT;NEUTRAL;FIXED;COPYGRAPHS;VERSION\n"10000";"10";"True";"True";"2.0"\n')
with open(os.path.join(RB, "trades.csv"), "w", encoding="utf-8") as f:
	f.write("TRADE;INSTRUMENT;SETUP;DATEIN;DIR;LOTS;TIMEIN;TIMEOUT;TP;STOP;OUT;EUROS;GRAF;NOTES;HAS;TYPE;TAGS\n")
	f.write(f'"1";"DAX";"FVG";"{today}";"Long";"2";"09:12";"09:40";"92";"18";"92";"184";'
		'"diarygraphs/trade1dax.png;diarygraphs/gone.png";"a note";"FVG;REHs";"R";"open"\n')
	f.write(f'"2";"DAX";"FVG";"{today}";"Short";"1";"11:00";"11:30";"40";"20";"-5";"-5";"";"";"";"R";""\n')
	f.write(f'"3";"NQ";"OB";"{monday}";"Long";"1";"10:00";"10:30";"40";"20";"-20";"-40";"";"";"";"D";""\n')
	f.write(f'"4";"NQ";"OB";"{lastyear}";"Long";"1";"10:00";"10:30";"40";"20";"30";"60";"";"";"";"D";""\n')
	f.write('"5";"NQ";"OB";"not a date";"Long";"1";"";"";"";"";"";"";"";"";"";"D";""\n')
ts = phone.trades(RB)
check([t["trade"] for t in ts] == [2, 1, 3, 4], "trades newest first, a row with no date left out")
check({t["trade"]: t["result"] for t in ts} == {1: "ok", 2: "neutral", 3: "ko", 4: "ok"},
	"neutral within the account's neutral result")
t1 = next(t for t in ts if t["trade"] == 1)
check(t1["features"] == ["FVG", "REHs"] and t1["tags"] == ["open"] and t1["type"] == "R", "features, tags and type")
s = phone.summary(ts, today)
check(s["today"] == {"n": 2, "ok": 1, "ko": 0, "euros": 179.0}, "today's total")
check(s["week"]["n"] == 3 and s["week"]["euros"] == 139.0, "this week's total from its Monday")
check(s["year"]["n"] == 3, "this year's leaves last year's out")
check(phone.summary([], today)["month"] == {"n": 0, "ok": 0, "ko": 0, "euros": 0}, "no trades, all zero")

# ---- a journal
J = tempfile.mkdtemp()
D1, D2 = date(2026, 12, 9), date(2026, 12, 10)
os.makedirs(os.path.join(J, "2612"))
for name in ("day261209.png", "day261209b.png", "day261207weekprof.png", "notacapture.png"):
	img.save(os.path.join(J, "2612", name))
with open(os.path.join(J, "2612", "day261209.txt"), "w", encoding="utf-8") as f:
	f.write("title = Trend day\nwent up all day\n")
with open(os.path.join(J, "2612", "day261209.drw"), "w", encoding="utf-8") as f:
	f.write('{"shapes": [{"kind": "rect", "rect": [2, 2, 20, 10], "color": "#0000ff", "width": 2}]}')
rows = []
for n in (m15.Data.dayn(D1), m15.Data.dayn(D2)):
	for c in range(23 * 60):
		wall = n * 86400 + m15.DAYSTART * 3600 + c * 60
		t = wall - m15.nyoffset(wall + 5 * 3600)
		p = 1000 + 40 * np.sin(c / 300.0)
		rows.append([t, p, p + 1, p - 1, p + 0.25])
rows = np.array(rows, dtype=float)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 1)), rows)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 15)), m15.resample(rows, 15))
before = sorted(os.listdir(J))
page = phone.journalpage(J, data=phone.daydata(J))
check([d["date"] for d in page["days"]] == ["2026-12-10", "2026-12-09"], "days with captures or candles, newest first")
d9 = page["days"][1]
check(d9["chart"] and [c["name"] for c in d9["captures"]] == ["day261209.png", "day261209b.png"],
	"a day's captures in order, and its chart")
check(d9["captures"][0]["title"] == "Trend day" and d9["captures"][0]["notes"] == "went up all day",
	"a capture's title and notes")
check([c["name"] for c in page["others"]] == ["day261207weekprof.png"], "the week profiles apart")
check(not page["more"] and phone.journalpage(J, 1, phone.daydata(J))["more"], "more days told")
check(sorted(os.listdir(J)) == before, "reading a journal changes nothing in it")
check(phone.capturefile(J, "day261209.png") is not None, "a capture's file found")
for bad in ("../day261209.png", "2612/day261209.png", "notacapture.png", "day261231.png", "day261209.txt"):
	check(phone.capturefile(J, bad) is None, f"no file for {bad}")

# ---- the server
KEY = phone.newkey()
failures = []
srv = phone.Server("127.0.0.1", KEY, lambda: [J], lambda: RB, port=0, names=("mac.local",), failed=failures.append)
srv.start()
HOST = f"127.0.0.1:{srv.port}"

def fetch(path, key=None, cookie=None, host=HOST, port=None, tls=None):
	"""the answer to a GET of path (of srv, else at port, with https
	trusting tls, an ssl context), asked from a thread of its own while
	the app's thread runs (what is drawn is drawn there): status,
	headers, body"""
	got = {}
	def ask():
		try:
			if tls is not None:
				c = http.client.HTTPSConnection("127.0.0.1", port, timeout=20, context=tls)
			else:
				c = http.client.HTTPConnection("127.0.0.1", port or srv.port, timeout=20)
			h = {"Host": host}
			if cookie:
				h["Cookie"] = cookie
			c.request("GET", path + (("&" if "?" in path else "?") + "k=" + key if key else ""), headers=h)
			r = c.getresponse()
			got["v"] = (r.status, dict(r.getheaders()), r.read())
			c.close()
		except Exception as x:
			got["v"] = (0, {}, str(x).encode())
	th = threading.Thread(target=ask)
	th.start()
	while th.is_alive():
		app.processEvents()
		th.join(0.01)
	return got["v"]

code, _, body = fetch("/")
check(code == 403 and b"not paired" in body, "no key: refused")
check(fetch("/", "wrong")[0] == 403, "a wrong key: refused")
code, hdr, body = fetch("/", KEY)
check(code == 200 and b"<html" in body, "the page, with the key")
check(hdr.get("Set-Cookie", "").startswith(f"{phone.COOKIE}={KEY};") and "HttpOnly" in hdr["Set-Cookie"],
	"the key kept as a cookie")
check(fetch("/rb", cookie=f"{phone.COOKIE}={KEY}")[0] == 200, "the cookie is enough")
check("Set-Cookie" not in fetch("/rb", KEY, cookie=f"{phone.COOKIE}={KEY}")[1], "the cookie not sent again")
check(fetch("/", KEY, host="evil.example:" + str(srv.port))[0] == 403, "another host name: refused")
check(fetch("/", KEY, host=f"mac.local:{srv.port}")[0] == 200, "the Mac's own name: served")
check(fetch("/nothing", KEY)[0] == 404, "an unknown address: not found")
import json
r = json.loads(fetch("/rb?type=R", KEY)[2])
check([t["trade"] for t in r["trades"]] == [2, 1], "the trades of one type")
check(r["types"] == ["D", "R"] and r["summary"]["year"]["n"] in (0, 2), "the types there are and their totals")
t = json.loads(fetch("/trade?id=1", KEY)[2])
check(t["graphs"] == 2 and t["notes"] == "a note", "a trade's details")
code, hdr, body = fetch("/trade.png?id=1&i=0", KEY)
check(code == 200 and body.startswith(b"\x89PNG"), "a trade's image")
check(fetch("/trade.png?id=1&i=1", KEY)[0] == 404, "a trade's image that is gone: not found")
check(fetch("/trade.png?id=1&i=5", KEY)[0] == 404, "an image the trade has not: not found")
check(fetch("/trade?id=99", KEY)[0] == 404, "no such trade: not found")
check(json.loads(fetch("/journals", KEY)[2]) == [{"j": 0, "name": os.path.basename(J)}], "the journals")
check(fetch("/journal?j=3", KEY)[0] == 404, "no such journal: not found")
code, _, body = fetch("/capture.png?j=0&name=day261209.png", KEY)
cap = QImage.fromData(body)
check(code == 200 and cap.width() == 40 and cap.pixelColor(2, 6) != cap.pixelColor(30, 25),
	"a capture with its drawing, drawn in the app's thread")
check(fetch("/capture.png?j=0&name=../../etc/passwd", KEY)[0] == 404, "a path in a capture's name: not found")
code, _, body = fetch("/chart.png?j=0&d=2026-12-09", KEY)
check(dataview.wickwidth(4, 2.8) == 1.0 and dataview.wickwidth(5.7, 4) < 2,
	"a thin candle's wick is thinner than its body (m1, m2 on the phone)")
check(dataview.wickwidth(10, 7) == dataview.WICK, "a wide candle's wick as ever")
img = QImage.fromData(body)
w = phone.chartwidth("d", phone.viewtf("d"))
check(code == 200 and img.width() == w, "a day's chart")
check(img.height() == phone.CHARTH, "a chart is CHARTH high, whatever its width")
from util import appconf
import indicators
d = appconf.libpath("dayjournal", "indicators")
os.makedirs(d, exist_ok=True)
with open(os.path.join(d, "Mark.txt"), "w", encoding="utf-8") as f:
	f.write('''//@version=6
indicator("Mark", overlay = true)
if barstate.islast
    box.new(bar_index - 30, high + 1000, bar_index, low - 1000, bgcolor = color.fuchsia)
''')
appconf.djsettings().setValue("indicators/on", ["Mark"])
code, _, body = fetch("/chart.png?j=0&d=2026-12-09", KEY)
marked = QImage.fromData(body)
check(code == 200 and marked != img, "the indicators on in DayJournal drawn on it")
appconf.djsettings().setValue("indicators/on", [])
check(QImage.fromData(fetch("/chart.png?j=0&d=2026-12-09", KEY)[2]) == img, "and not, when none is on")
check(fetch("/chart.png?j=0&d=2026-12-01", KEY)[0] == 404, "a day without candles: no chart")

# ---- studies: the drawings of a data chart that go together
def utcat(d, hour):
	wall = m15.Data.dayn(d) * 86400 + hour * 3600
	return wall - m15.nyoffset(wall + 5 * 3600)
def box(d, h0, h1, study):
	t0, t1 = utcat(d, h0), utcat(d, h1)
	return {"kind": "rect", "rect": [t0, 1030, t1 - t0, -60], "color": "#ff0000", "width": 3, "study": study}
data = phone.daydata(J)
data.savedrawing("d", D1, {"version": 2, "space": dataview.TIMEPRICE,
	"shapes": [box(D1, 2, 4, "london"), box(D1, 10, 12, "nyam")]}, 15)
data.savedrawing("d", D1, {"version": 2, "space": dataview.TIMEPRICE, "shapes": [box(D1, 3, 4, "london")]}, 5)
check(phone.chartstudies(phone.daydata(J), "d", D1) == [{"label": "london", "tf": 5}, {"label": "nyam", "tf": 15}],
	"a day's studies, each in the lowest time frame drawn in")
page = json.loads(fetch("/journal?j=0", KEY)[2])
check(page["days"][1]["studies"][0]["label"] == "london" and page["days"][0]["studies"] == [],
	"the journal's days say their studies")
drawn = QImage.fromData(fetch("/chart.png?j=0&d=2026-12-09", KEY)[2])
ny = QImage.fromData(fetch("/chart.png?j=0&d=2026-12-09&study=nyam", KEY)[2])
ldn = QImage.fromData(fetch("/chart.png?j=0&d=2026-12-09&study=london", KEY)[2])
check(drawn != img and ny != drawn and ldn != drawn and ny != ldn and ny != img,
	"a chart with its drawings, those of its time frame above too; or those of a study only")
red = lambda im: sum(im.pixelColor(x, y).name() == "#ff0000" for x in range(0, im.width(), 2) for y in range(0, im.height(), 4))
check(red(ldn) > 0 and red(ny) > 0 and red(drawn) > max(red(ldn), red(ny)), "each study's boxes drawn")
check(red(QImage.fromData(fetch("/chart.png?j=0&d=2026-12-09&study=nyam&tf=60", KEY)[2])) == 0,
	"not on a chart of a time frame above theirs")
sp = json.loads(fetch("/span?j=0&d=2026-12-09&tf=15&study=nyam", KEY)[2])
sl = json.loads(fetch("/span?j=0&d=2026-12-09&tf=15&study=london", KEY)[2])
check(sp["w"] == phone.chartwidth("d", 15) and 0 < sl["x0"] < sl["x1"] < sp["x0"] < sp["x1"] < sp["w"],
	"where a study's drawings are on the chart: london before nyam")
check(json.loads(fetch("/span?j=0&d=2026-12-09&tf=15&study=pm", KEY)[2])["x0"] is None, "none for a study not there")
code, _, body = fetch("/chart.png?j=0&kind=w&d=2026-12-07&tf=60", KEY)
check(code == 200 and QImage.fromData(body).width() == phone.CHARTW, "a week's chart in h1")
code, _, body = fetch("/chart.png?j=0&d=2026-12-09&tf=1", KEY)
check(code == 200 and QImage.fromData(body).width() == phone.CHARTMAXW, "a day in m1: wider, at most CHARTMAXW")
check(fetch("/chart.png?j=0&kind=y&d=2026-12-07", KEY)[0] == 500, "no charts of other kinds")
page = json.loads(fetch("/journal?j=0", KEY)[2])
check(page["tfs"] == [1, 2, 3, 5, 15, 30, 60, 240] and page["tf"] == {"d": 5, "w": 15}, "the time frames of its charts")
check(phone.charttfs(tempfile.mkdtemp()) == [15, 30, 60, 240], "without m1 data, only m15 and up")
check(fetch("/chart.png?j=0&d=nonsense", KEY)[0] == 500, "a bad date: an error")
mw = sys.modules["mainwin"]
sys.modules["mainwin"] = None	# as in tradebar.app, built without it
check(phone.viewtf("d") == 5 and phone.viewtf("w") == 15, "the day's time frame read without mainwin")
code, _, body = fetch("/chart.png?j=0&d=2026-12-09", KEY)
check(code == 200, "and the chart drawn without it")
sys.modules["mainwin"] = mw
def broken(srv, q):
	raise RuntimeError("a bug")
phone.ROUTES["/broken"] = broken
code, _, body = fetch("/broken", KEY)
check(code == 500 and failures == ["Phone Access: /broken: RuntimeError: a bug"], "a bug answered and told")
del phone.ROUTES["/broken"]
code, _, body = fetch("/icon.png", KEY)
check(code == 200 and QImage.fromData(body).width() == 180, "the Home Screen icon")
check(fetch("/sw.js", KEY)[1].get("Content-Type", "").startswith("text/javascript"), "the service worker")
check(phone.keptdays([]) == [] and phone.keptdays([D1, D2, date(2026, 12, 4), date(2026, 12, 3)]) ==
	[D1, D2, date(2026, 12, 4)], "the days kept offline: a week back from the newest")
urls = json.loads(fetch("/offline", KEY)[2])
check(urls[:4] == ["/", "/icon.png", "/journals", "/rb?type="] and "/journal?j=0&n=100000" in urls,
	"kept offline: the page, its icon, the lists")
check("/chart.png?j=0&kind=d&d=2026-12-09&tf=5" in urls and "/chart.png?j=0&kind=w&d=2026-12-07&tf=15" in urls
	and "/capture.png?j=0&name=day261209.png" in urls and "/capture.png?j=0&name=day261207weekprof.png" in urls,
	"and the last week's charts and captures, as the page asks for them")
check(all(fetch(u, KEY)[0] == 200 for u in urls if "chart" not in u), f"all of them there ({urls})")
srv.stop()

# ---- https: a certificate of the Mac's own, trusted by the phone once
import ssl
CD = tempfile.mkdtemp()
tls = phone.certs(CD, ["mac.local", "127.0.0.1"], "mac")
check(all(os.path.isfile(f) for f in tls) and oct(os.stat(os.path.join(CD, phone.CERTKEY)).st_mode & 0o777) == "0o600",
	"a certificate and its authority made, the keys the user's alone")
when = os.stat(tls[0]).st_mtime_ns
check(phone.certs(CD, ["mac.local", "127.0.0.1"], "mac") == tls and os.stat(tls[0]).st_mtime_ns == when,
	"kept while the names are the same")
phone.certs(CD, ["mac.local", "192.168.1.9"], "mac")
check(os.stat(tls[0]).st_mtime_ns != when and not phone.endsoon(tls[0], phone.RENEW), "made again for other names")
tls = phone.certs(CD, ["mac.local", "127.0.0.1"], "mac")
srv = phone.Server("127.0.0.1", KEY, lambda: [J], lambda: RB, port=0, names=("mac.local",), tls=tls, tlsport=0)
srv.start()
trust = ssl.create_default_context(cafile=tls[2])
code, _, body = fetch("/", KEY, host=f"127.0.0.1:{srv.port}")
check(code == 200 and b"Get the certificate" in body and str(srv.tlsport).encode() in body,
	"the plain page sets the phone up, for the https port")
PLAIN = f"127.0.0.1:{srv.port}"
check(fetch("/rb", KEY, host=PLAIN)[0] == 404 and fetch("/", host=PLAIN)[0] == 403,
	"nothing else there, and nothing without the key")
code, hdr, body = fetch("/ca.crt", KEY, host=PLAIN)
check(code == 200 and hdr["Content-Type"] == "application/x-x509-ca-cert" and body == phone.cader(tls[2]),
	"the authority's certificate, to install")
code, _, body = fetch("/rb", KEY, host=f"127.0.0.1:{srv.tlsport}", port=srv.tlsport, tls=trust)
check(code == 200 and json.loads(body)["roadbook"], "with https, trusting it: the data")
code, _, body = fetch("/rb", KEY, host=f"mac.local:{srv.tlsport}", port=srv.tlsport, tls=ssl.create_default_context())
check(code == 0, "not trusting it: no connection")
check(fetch("/rb", KEY, host=f"127.0.0.1:{srv.tlsport}", port=srv.tlsport, tls=trust)[0] == 200,
	"and the server goes on after it")
check(srv.tlsurl("mac.local") == f"https://mac.local:{srv.tlsport}/?k={KEY}", "the https page's link")
srv.stop()

# ---- TradeBar runs it at home only
net = {"ip": "127.0.0.1", "router": "aa:bb:cc:dd:ee:01"}
phone.lanaddress = lambda: net["ip"]
phone.router = lambda: net["router"]
phone.hostname = lambda ip: "mac.local"
phone.isprivate = lambda ip: ip == "127.0.0.1"	# the tests' server, on the loopback
phone.PORT = phone.TLSPORT = 0
asked = []
h = tradebar.Helper(app, lambda verb, args: None, app.quit, tray=False)
h.ask = lambda text: asked.append(text) or True
shown = []
h.showqr = lambda: shown.append(1)
names = [a.text() for a in h.menu.actions()]
check("Phone Access" in names and "Phone QR Code…" in names, "Phone Access in the menu")
h.phonecheck()
check(h.server is None and h.phoneline.text() == "Phone: off", "off by default")
h.phoneact.setChecked(True)
s = tradebar.barsettings()
check(h.server is not None and h.phoneline.text().startswith("Phone: on, https://mac.local:"), "on: the server runs, with https")
check(h.server.tls and h.server.tls[0].startswith(sandbox.DIR), "its certificates in ~/lib")
check(s.value(tradebar.PHONEHOME) == net["router"] and s.value(tradebar.PHONEKEY), "the home network and a key kept")
check(oct(os.stat(s.fileName()).st_mode & 0o777) == "0o600", "its settings readable by the user alone")
check(s.fileName().startswith(sandbox.DIR), "in ~/lib/tradebar")
check(shown, "the QR code shown when turned on")
d = tradebar.Helper.showqr(h)
check(d is not None and d.isVisible() and d.findChildren(QLabel) and
	"New Code" in [b.text() for b in d.findChildren(QPushButton)], "its window, with New Code")
d.close()
key = s.value(tradebar.PHONEKEY)
check(h.server.url("mac.local").endswith("/?k=" + key), "the link of the QR code has the key")
check(not tradebar.qrimage(h.server.url("mac.local")).isNull(), "the QR code drawn")
net["router"] = "aa:bb:cc:dd:ee:02"
h.phonecheck()
check(h.server is None and "not in the home network" in h.phoneline.text(), "another network: stopped")
net["router"] = "aa:bb:cc:dd:ee:01"
net["ip"] = "100.64.0.1"
h.phonecheck()
check(h.server is None and "not in a home network" in h.phoneline.text(), "not a private address: stopped")
net["ip"] = "127.0.0.1"
h.phonecheck()
check(h.server is not None, "back home: running again")
h.newphonekey()
check(tradebar.barsettings().value(tradebar.PHONEKEY) != key and h.server.key != key, "a new code: a new key")
h.phoneact.setChecked(False)
check(h.server is None and h.phoneline.text() == "Phone: off", "off: stopped")
net["router"] = "aa:bb:cc:dd:ee:03"
h.ask = lambda text: False
h.phoneact.setChecked(True)
check(h.server is None and not h.phoneact.isChecked(), "on in another network, not made home: stays off")
net["router"] = None
h.tray = object()	# as in the app: notify shows its box
h.phoneact.setChecked(True)
check(h.server is None and not h.phoneact.isChecked(), "a network that can't be told: stays off")
boxes = [w for w in app.topLevelWidgets() if w.isVisible() and "Can't tell which network" in getattr(w, "text", lambda: "")()]
check(len(boxes) == 1, "and it says why, in a box that stays shown")
boxes[0].close()
app.processEvents()
check(not h.boxes, "a box closed is let go")
check(h.errorsact.isEnabled() and "Can't tell which network" in h.errors[-1], "the error kept for Show Errors…")
h.showerrors()
boxes = [w for w in app.topLevelWidgets() if w.isVisible() and "Other errors:" in getattr(w, "text", lambda: "")()]
check(len(boxes) == 1 and "Can't tell which network" in boxes[0].text(), "Show Errors… shows it")
boxes[0].close()
h.tray = None
h.close()
print("ALL OK")
