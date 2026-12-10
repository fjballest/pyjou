#
# Other programs ask DayJournal to show a time: RoadBook's DayJournal button
# sends a trade (its instrument, the names it goes by, its entry and exit
# times) in a goto request to the local socket DayJournal listens on
# (util/applink.py), starting DayJournal first when it is not running. DayJournal finds the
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

import m15
from util import applink

SERVER = applink.DJ	# the local socket DayJournal listens on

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
	"""listen for goto requests (see util/applink.py), calling handle(request)
	for each one: with capture, answered when it is saved ("ok" or
	"failed"), else at once; the server, or None if another DayJournal is
	listening"""
	from PySide6.QtCore import QTimer

	def answer(verb, args):
		if verb in ("notes", "finish"):	# of a trade of RoadBook edited here (tradeedit.py)
			import tradeedit
			return tradeedit.request(verb, args or {})
		if verb == "files" and isinstance((args or {}).get("paths"), list):	# that went to the helper
			import mainwin
			paths = [str(x) for x in args["paths"]]
			QTimer.singleShot(0, lambda: mainwin.openedfiles(paths))
			return "ok"
		if verb in ("show", "data", "news"):	# from the helper in the menu bar (bgfeed.py)
			import mainwin
			QTimer.singleShot(0, lambda: mainwin.bgrequest(verb, args or {}))
			if verb == "show":	# its process, so the helper can make it the active app
				return {"pid": os.getpid()}
			return "ok"
		if verb != "goto":
			return "failed"
		r = parse(json.dumps(args))
		if r is None:
			return "failed"
		if r.get("capture"):
			return "ok" if handle(r) else "failed"
		QTimer.singleShot(0, lambda: handle(r))
		return "ok"
	return applink.serve(SERVER, app, answer)

# ---------------------------------------------------------------- to RoadBook

RBSERVER = applink.RB	# where RoadBook takes the trades picked here (opswin.py) to add
RBAPP = applink.RB		# RoadBook's program, on macOS rb3.app

def rbask(verb, args=None, wait=30000):
	"""a request to the RoadBook running: its answer, or None when none is
	running or it didn't answer"""
	return applink.ask(RBSERVER, verb, args, wait)

def rbsettings():
	"""RoadBook's settings (the tests use their own)"""
	from util import appconf
	return appconf.rbsettings()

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
	return applink.up(RBSERVER)

def rbcommand():
	"""how to start RoadBook here (the tests start a fake one)"""
	return applink.command(RBAPP)

def torb(items, setup=None, roadbook=None):
	"""send the trades of items (tvops.todict, times local, each with its
	capture at "graph") to RoadBook, which adds those it hasn't: its answer
	({"added", "known", "saved", "error"}, see opswin.importops there), or
	{"error": why}. A RoadBook not running is started first, with roadbook
	open when given (else its last one)"""
	args = {"items": items, "setup": setup, "roadbook": roadbook}	# RoadBook says so when it has another open
	if not rbup():
		cmd = rbcommand()
		if cmd is None:
			return {"error": "RoadBook is not running, and it is not installed where it can be started from here."}
		if not applink.start(RBSERVER, cmd):
			return {"error": "RoadBook did not start."}
		if roadbook:
			got = rbask("open", {"roadbook": roadbook}, 30000)
			if isinstance(got, dict) and got.get("error"):
				return got
	got = rbask("import", args, 120000)
	if got is None:
		return {"error": "RoadBook did not answer."}
	return got if isinstance(got, dict) else {"error": f"RoadBook answered {got!r}"}

def rbknown(items, open_=None):
	"""the numbers of the trades of RoadBook that are those of items (see
	torb), None for each it hasn't; None when RoadBook isn't running. The
	roadbook it has open goes in open_ (a list), when given"""
	got = rbask("known", {"items": items}, 5000)
	if not isinstance(got, dict) or not isinstance(got.get("known"), list):
		return None
	if open_ is not None and got.get("roadbook"):
		open_.append(got["roadbook"])
	return got["known"]

def candleat(data, s):
	"""the index of the candle of data that has UTC time s, or None"""
	if data is None or not len(data.t):
		return None
	k = int(np.searchsorted(data.t, s, "right")) - 1
	if k < 0 or s >= data.t[k] + data.tf * 60:
		return None
	return k

def defaultstops(data, at, exitat, d, price, exitprice, dist=None):
	"""(stop, target) prices for a trade that has none, to be adjusted by
	hand: dist points from the entry (tvops.defstop), unless the price went
	further against it before its exit, then a little past that worst
	price; without dist, a little past it but at least two candles of
	data wide (as their mean range before the entry). At the exit when it
	lost. The target at the exit when it won, else at twice the stop;
	(None, None) without its entry candle"""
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
		risk = abs(exitprice - price) if dist else max(abs(exitprice - price), atr)
	elif dist:
		risk = dist if worst < dist else worst + max(atr / 2, 0.25)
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
