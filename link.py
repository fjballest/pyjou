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

def symbolof(dir):
	"""the symbol of the data in journal dir (MNQ), or None"""
	for p in sorted(glob.glob(os.path.join(glob.escape(dir), "*.m*.csv*"))):
		return m15.symbolin(os.path.basename(p))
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

RBSERVER = "RoadBook-ops"	# where RoadBook takes lists of trades to import
RBAPP = "rb2"				# RoadBook's program, on macOS rb2.app
RBFLAG = "--operations"

def ispositions(path):
	"""whether the CSV at path is a list of trades of TradingView (List of
	Trades ▸ Export: a row for the entry and one for the exit of each,
	under its number), not candles"""
	if not path.lower().endswith(".csv"):
		return False
	try:
		with open(path, encoding="utf-8-sig", errors="replace") as f:
			head = f.readline()
	except OSError:
		return False
	tr = str.maketrans("áéíóúñ", "aeioun")
	h = head.lower().translate(tr)
	return (("numero de operacion" in h or "trade #" in h or "trade number" in h)
		and ("tipo" in h or "type" in h) and ("precio" in h or "price" in h))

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

def toroadbook(path):
	"""have RoadBook open the list of trades at path in File ▸ Import
	Operations, starting it if it isn't running: None when done, or why not"""
	import subprocess
	from PySide6.QtNetwork import QLocalSocket
	path = os.path.abspath(path)
	s = QLocalSocket()
	s.connectToServer(RBSERVER)
	if s.waitForConnected(1000):
		s.write((json.dumps({"operations": path}) + "\n").encode("utf-8"))
		s.flush()
		s.waitForBytesWritten(1000)
		s.waitForReadyRead(2000)
		s.disconnectFromServer()
		return None
	cmd = rbcommand()
	if cmd is None:
		return "RoadBook is not running, and it is not installed where it can be started from here."
	try:
		subprocess.Popen(cmd + [RBFLAG, path], close_fds=True)
	except OSError as e:
		return f"Can't start RoadBook: {e}"
	return None

def candleat(data, s):
	"""the index of the candle of data that has UTC time s, or None"""
	if data is None or not len(data.t):
		return None
	k = int(np.searchsorted(data.t, s, "right")) - 1
	if k < 0 or s >= data.t[k] + data.tf * 60:
		return None
	return k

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
	of RoadBook, with a tag on each"""
	def fn(p, g):
		p.save()
		p.setRenderHint(QPainter.RenderHint.Antialiasing)
		f = QFont()
		f.setPixelSize(13)
		p.setFont(f)
		fm = QFontMetricsF(f)
		for at, text in ((info["at"], info.get("label") or "in"), (info.get("exitat"), "out")):
			if at is None:
				continue
			x = g.X(g.tx(at / 1000))
			if not (g.L - 1 <= x <= g.L + g.pw + 1):
				continue
			y0, y1 = g.T, g.T + g.ph
			p.setPen(QPen(BLUE, 1.4, Qt.PenStyle.DashLine))
			p.drawLine(QPointF(x, y0), QPointF(x, y1))
			w, h = fm.horizontalAdvance(text) + 10, fm.height() + 4
			r = QRectF(x - w / 2, y0 + 4, w, h)
			p.fillRect(r, BLUE)
			p.setPen(QColor("white"))
			p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)
		p.restore()
	return fn
