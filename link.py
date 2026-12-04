#
# Other programs ask DayJournal to show a time: RoadBook's DayJournal button
# sends a trade (its instrument, the names it goes by, its entry and exit
# times) to the local socket DayJournal listens on, or starts DayJournal
# with --goto and the same text when it is not running. DayJournal finds the
# journal with data of that instrument and shows the day, zoomed on the
# trade, with lines at its entry and exit.
#
import fnmatch
import glob
import json
import os

import numpy as np

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtNetwork import QLocalServer

import m15

SERVER = "DayJournal-goto"
GOTOFLAG = "--goto"

def symbolof(dir, conf=True):
	"""the symbol of the data in journal dir (MNQ), or, with conf and no
	data yet, the one set for it (File ▸ New Journal…); else None"""
	for p in sorted(glob.glob(os.path.join(glob.escape(dir), "*.m*.csv*"))):
		return m15.symbolin(os.path.basename(p))
	if conf:
		import jconf
		return jconf.read(dir).get("symbol")
	return None

def matches(sym, names):
	"""whether symbol sym is one of names: an instrument's name and the
	names it goes by, with * for any letters (NQ*, *nasdaq*)"""
	if not sym:
		return False
	s = sym.lower()
	for n in names:
		n = (n or "").strip().lower()
		if n and (fnmatch.fnmatchcase(s, n) or s == n):
			return True
	return False

def journalfor(names, dirs):
	"""the first of journal dirs with data of the instrument of names"""
	for d in dirs:
		if d and os.path.isdir(d) and matches(symbolof(d), names):
			return d
	return None

def parse(text):
	"""the request in text: {instrument, names, at, exitat, dir, trade},
	times in seconds since 1970, and optionally multitf (show it in the
	multi-TF view) and capture (save that view there, a PNG, and answer
	when it is saved: "ok" or "failed"); None if it is not one"""
	try:
		r = json.loads(text)
	except (TypeError, ValueError):
		return None
	if not isinstance(r, dict) or not isinstance(r.get("at"), (int, float)):
		return None
	names = [str(x) for x in r.get("names") or [] if x]
	if r.get("instrument"):
		names = [str(r["instrument"])] + names
	r["names"] = names
	return r

def serve(app, handle):
	"""listen for requests, calling handle(request) for each one; the
	server, or None if another DayJournal is listening"""
	from PySide6.QtNetwork import QLocalSocket
	probe = QLocalSocket()
	probe.connectToServer(SERVER)
	if probe.waitForConnected(200):
		probe.abort()
		return None	# another one answers
	QLocalServer.removeServer(SERVER)	# one left by a DayJournal that crashed
	srv = QLocalServer(app)
	if not srv.listen(SERVER):
		return None

	def accept():
		while srv.hasPendingConnections():
			s = srv.nextPendingConnection()
			buf = bytearray()

			def read(s=s, buf=buf):
				buf.extend(bytes(s.readAll()))
				if b"\n" in buf:
					line = bytes(buf).split(b"\n")[0].decode("utf-8", "replace")
					r = parse(line)
					if r is not None and r.get("capture"):	# answered when it is saved
						ok = False
						try:
							ok = bool(handle(r))
						finally:
							s.write(b"ok\n" if ok else b"failed\n")
							s.flush()
							s.disconnectFromServer()
						return
					s.write(b"ok\n")
					s.flush()
					s.disconnectFromServer()
					if r is not None:
						handle(r)
			s.readyRead.connect(read)
	srv.newConnection.connect(accept)
	return srv

# ---------------------------------------------------------------- to RoadBook

RBSERVER = "RoadBook-ops"	# where RoadBook takes the trades picked here (opswin.py) to add
RBAPP = "rb2"				# RoadBook's program, on macOS rb2.app
RBIMPORT = "--import"	# RoadBook started to add the trades in a JSON file
RBOPEN = "--roadbook"	# and with the roadbook to open, instead of its last one

def rbcommand():
	"""how to start RoadBook here: [program, args...], or None"""
	import shutil
	import sys
	if sys.platform == "darwin":
		if any(os.path.isdir(os.path.expanduser(f"{d}/{RBAPP}.app")) for d in ("/Applications", "~/Applications")):
			return ["open", "-a", RBAPP, "--args"]
		return None
	for name in (RBAPP, "rb"):
		p = shutil.which(name)
		if p:
			return [p]
	return None

def rbask(text, wait=30000):
	"""text to the RoadBook running, waiting wait ms for its answer (a line):
	the answer, or None when none is running or it didn't answer"""
	from PySide6.QtCore import QElapsedTimer
	from PySide6.QtNetwork import QLocalSocket
	s = QLocalSocket()
	s.connectToServer(RBSERVER)
	if not s.waitForConnected(1000):
		return None
	s.write((text + "\n").encode("utf-8"))
	s.flush()
	s.waitForBytesWritten(1000)
	got = bytearray()
	clock = QElapsedTimer()
	clock.start()
	while b"\n" not in got and clock.elapsed() < wait and s.state() == QLocalSocket.LocalSocketState.ConnectedState:
		if s.waitForReadyRead(200):
			got.extend(bytes(s.readAll()))
	got.extend(bytes(s.readAll()))
	s.abort()
	return bytes(got).decode("utf-8", "replace").strip() if got else None

def rbsettings():
	"""RoadBook's settings (the tests use their own)"""
	from PySide6.QtCore import QSettings
	return QSettings("pylg", "RoadBook")

def istemp(p):
	"""whether folder p is a temporary one (a test's), not a roadbook to use"""
	import tempfile
	real = os.path.realpath(p)
	tmps = {os.path.realpath(d) for d in (tempfile.gettempdir(), "/tmp", "/var/tmp", "/var/folders", "/private/var/folders")}
	return any(real == t or real.startswith(t + os.sep) for t in tmps)

def rbdefault():
	"""the roadbook RoadBook opens when started (the last one it used), or None"""
	v = rbsettings().value("recent", [])
	v = [v] if isinstance(v, str) else list(v or [])
	return next((p for p in v if p and os.path.isdir(p) and not istemp(p)), None)

def rbup():
	"""whether RoadBook is running (and answers)"""
	return rbask(json.dumps({"known": []}), 3000) is not None

def torb(items, setup=None, roadbook=None):
	"""send the trades of items (tvops.todict, times local, each with its
	capture at "graph") to RoadBook, which adds those it hasn't: its answer
	({"added", "known", "saved", "error"}, see opswin.importops there), or
	{"started": True} when RoadBook wasn't running and was started to add
	them (to roadbook, when given, else its last one), or {"error": why}"""
	import subprocess
	import tempfile
	req = {"import": items, "setup": setup, "roadbook": roadbook}	# RoadBook says so when it has another open
	got = rbask(json.dumps(req), 120000)
	if got is not None:
		try:
			return json.loads(got)
		except ValueError:
			return {"error": f"RoadBook answered {got!r}"}
	cmd = rbcommand()
	if cmd is None:
		return {"error": "RoadBook is not running, and it is not installed where it can be started from here."}
	fd, path = tempfile.mkstemp(prefix="dj-ops-", suffix=".json")
	with os.fdopen(fd, "w", encoding="utf-8") as f:
		json.dump(req, f)
	try:
		subprocess.Popen(cmd + ([RBOPEN, roadbook] if roadbook else []) + [RBIMPORT, path], close_fds=True)
	except OSError as e:
		return {"error": f"Can't start RoadBook: {e}"}
	return {"started": True}

def rbknown(items, open_=None):
	"""the numbers of the trades of RoadBook that are those of items (see
	torb), None for each it hasn't; None when RoadBook isn't running. The
	roadbook it has open goes in open_ (a list), when given"""
	got = rbask(json.dumps({"known": items}), 5000)
	try:
		got = json.loads(got) if got else None
		if got is not None and open_ is not None and got.get("roadbook"):
			open_.append(got["roadbook"])
		return got["known"] if got else None
	except (ValueError, KeyError, TypeError, AttributeError):
		return None

def candleat(data, s):
	"""the index of the candle of data that has UTC time s, or None"""
	if data is None or not len(data.t):
		return None
	k = int(np.searchsorted(data.t, s, "right")) - 1
	if k < 0 or s >= data.t[k] + data.tf * 60:
		return None
	return k

def defaultstops(data, at, exitat, d, price, exitprice):
	"""(stop, target) prices for a trade that has none, to be adjusted by
	hand: a stop a little past the worst price before its exit (at
	least two candles of data wide, as their mean range before the
	entry), or at the exit when it lost; the target at the exit when it
	won, else at twice the stop; (None, None) without its entry candle"""
	k = candleat(data, at)
	if k is None:
		return None, None
	j = candleat(data, exitat) if exitat else None
	j = k if j is None or j < k else j
	rng = data.h[max(0, k - 14):k + 1] - data.l[max(0, k - 14):k + 1]
	atr = float(rng.mean()) if len(rng) else 0.0
	worst = float(price - data.l[k:j + 1].min()) if d > 0 else float(data.h[k:j + 1].max() - price)
	won = exitprice is not None and d * (exitprice - price) > 0
	if exitprice is not None and not won:
		risk = max(abs(exitprice - price), atr)
	else:
		risk = max(max(worst, 0.0) + atr / 2, 2 * atr) or 1.0
	tick = 0.25
	risk = round(risk / tick) * tick or tick
	stop = price - d * risk
	target = exitprice if won else price + d * 2 * risk
	return stop, target

def given(r):
	"""the prices request r brings, as infer gives them, or None without
	its entry price"""
	def num(x):
		return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and x == x else None
	price = num(r.get("price"))
	if price is None:
		return None
	return {"price": price, "exitprice": num(r.get("exitprice")), "sl": num(r.get("sl")), "tp": num(r.get("tpprice"))}

def infer(data, r):
	"""the prices of trade request r (see parse) from the candles of data:
	{price, exitprice, sl, tp}, or None without its entry candle. The
	entry is in the candle of its time and, its points out from it, the
	exit in the candle of the exit; of what that leaves, the part where
	the candles between them don't touch the stop or the target (when they
	can't have), and its middle"""
	at, ex = r["at"], r.get("exitat")
	k = candleat(data, at)
	if k is None:
		return None
	d = 1 if r.get("dir", 1) > 0 else -1
	out, stop, tp = (r.get(x) for x in ("out", "stop", "tp"))
	stop = abs(stop) if stop else None
	tp = abs(tp) if tp else None
	lo, hi = float(data.l[k]), float(data.h[k])

	def within(a, b):
		"""[lo, hi] cut to [a, b], when that leaves some of it"""
		nonlocal lo, hi
		a, b = max(lo, a), min(hi, b)
		if a <= b:
			lo, hi = a, b

	j = candleat(data, ex) if ex else None
	if j is not None and out is not None and j >= k:
		# the exit, entry + d * out, in the exit candle
		a, b = float(data.l[j]) - d * out, float(data.h[j]) - d * out
		if max(lo, a) <= min(hi, b):
			within(a, b)
		else:	# the candles don't agree with the points: as near as they can be
			e = min(max((a + b) / 2, lo), hi)
			lo = hi = e
		if j > k + 1:
			hs, ls = float(data.h[k + 1:j].max()), float(data.l[k + 1:j].min())
			if d > 0:
				if stop:
					within(lo, ls + stop)	# not stopped before: entry - stop < lowest
				if tp:
					within(hs - tp, hi)	# no target before: entry + tp > highest
			else:
				if stop:
					within(hs - stop, hi)	# entry + stop > highest
				if tp:
					within(lo, ls + tp)	# entry - tp < lowest
	price = round((lo + hi) / 2, 2)
	return {"price": price,
		"exitprice": round(price + d * out, 2) if j is not None and out is not None else None,
		"sl": round(price - d * stop, 2) if stop else None,
		"tp": round(price + d * tp, 2) if tp else None}

BLUE = QColor(37, 125, 224)

def markpainter(info):
	"""fn(painter, geom) drawing lines at the entry and the exit of a trade
	of RoadBook, with a tag on each, and, with its prices, a line across at
	each of them (as the other panes of the multi-TF view mark the trade
	whose position is in its lowest time frame)"""
	def fn(p, g):
		p.save()
		p.setRenderHint(QPainter.RenderHint.Antialiasing)
		f = QFont()
		f.setPixelSize(13)
		p.setFont(f)
		fm = QFontMetricsF(f)
		for k, (at, text) in enumerate(((info["at"], info.get("label") or "in"), (info.get("exitat"), "out"))):
			if at is None:
				continue
			x = g.X(g.tx(at / 1000))
			if not (g.L - 1 <= x <= g.L + g.pw + 1):
				continue
			y0, y1 = g.T, g.T + g.ph
			p.setPen(QPen(BLUE, 1.4, Qt.PenStyle.DashLine))
			p.drawLine(QPointF(x, y0), QPointF(x, y1))
			w, h = fm.horizontalAdvance(text) + 10, fm.height() + 4
			r = QRectF(x - w / 2, y0 + 4 + k * (h + 3), w, h)	# the exit's under the entry's, both seen
			p.fillRect(r, BLUE)
			p.setPen(QColor("white"))
			p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)
		for price in (info.get("price"), info.get("exitprice")):
			if price is None:
				continue
			y = g.Y(price)
			if g.T - 1 <= y <= g.T + g.ph + 1:
				p.setPen(QPen(BLUE, 1, Qt.PenStyle.DotLine))
				p.drawLine(QPointF(g.L, y), QPointF(g.L + g.pw, y))
		p.restore()
	return fn
