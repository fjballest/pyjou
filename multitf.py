#
# The multi time frame view of the data: charts of the same moment, as a
# TradingView layout of panes. By default six: m15 and m1 take the middle,
# large, one over the other; h4 and h1 are stacked on the left and m5 and
# m3 on the right. The layout can be changed (its panes' menu, or View ▸
# Multi-TF Layout): columns (or rows) of charts added and removed, charts
# added to them in other time frames, removed or moved; it is kept as
# Layout says, and saved under a name (the default one is multiTF6) to be
# picked again from the Layouts menu. Each pane is a data chart of its own (a MainWindow embedded in
# the one with the list, see MainWindow.mkpanes), put to end at the same
# time (the "now" of the view: the exit of a trade shown, the cut of the
# indicators, or the last candle of the day) and to show as much before it
# as suits its time frame, with some room to the right. View ▸ Multi-TF
# View shows it, and RoadBook asks for it to make the captures of the
# trades it imports.
#
import copy
import json
import math

from datetime import timedelta

import numpy as np

import dataview
import m15
from dataview import Geom

# (time frame in minutes, hours shown before the end, trading days its
# continuous chart has each way), by column (left, middle, right), top to
# bottom
LAYOUT = [
	[(240, 240, 12), (60, 72, 4)],
	[(15, 30, 2), (1, 3.5, 1)],
	[(5, 7, 1), (3, 3.5, 1)],
]
COLS = (22, 56, 22)	# the widths of the columns, as parts of the whole
ROOM = 0.12			# of the times shown, the room right of the last candle

def tfs():
	"""the time frames of the layout, in its order"""
	return [tf for col in LAYOUT for tf, _, _ in col]

# The layout of the panes as it is changed: {"tree": node}, a node being a
# pane, [slot, tf], or a split, {"dir": "h" or "v", "kids": [nodes],
# "sizes": [part of the whole of each]}: "h" puts its kids side by side,
# left to right, "v" one over the other, top to bottom. The root is a split
# (its kids the columns, or the rows); a column can hold charts and rows of
# charts, and so on. The slot names the pane: the time frame of LAYOUT it
# has there by default, or NEW and up for those added; the pane of HOST is
# the window of the view itself (it can be moved, not removed). tf is the
# time frame it shows. A place next to a node (see insert) is a side of it:
# "left", "right", "above" or "below".
HOST = 15
NEW = 1000
SIDES = {"left": ("h", False), "right": ("h", True), "above": ("v", False), "below": ("v", True)}

def isleaf(n):
	return isinstance(n, list)

def default(picked=None):
	"""the layout of LAYOUT and COLS; picked, the time frames of its panes in
	the order of tfs(), when they were changed (as kept before 3.39)"""
	kids = [{"dir": "v", "kids": [[tf, tf] for tf, _, _ in col], "sizes": [1.0] * len(col)} for col in LAYOUT]
	l = {"tree": {"dir": "h", "kids": kids, "sizes": [float(c) for c in COLS]}}
	if picked and len(picked) == len(tfs()):
		for cell, tf in zip(leaves(l), picked):
			cell[1] = tf
	return l

def _node(n):
	"""node n (from the settings) checked, or ValueError"""
	if isinstance(n, (list, tuple)):
		s, t = n
		return [int(s), int(t)]
	d = n["dir"]
	if d not in ("h", "v"):
		raise ValueError(d)
	kids = [_node(k) for k in n["kids"]]
	sizes = [float(x) for x in n.get("sizes", [])]
	if len(sizes) != len(kids) or any(x <= 0 for x in sizes):
		sizes = [1.0] * len(kids)
	return {"dir": d, "kids": kids, "sizes": sizes}

def valid(l):
	"""layout l if it is one (from the settings), else None; those kept as
	groups (3.39, 3.40) made trees"""
	try:
		if "tree" in l:
			root = _node(l["tree"])
		else:
			orient = l.get("orient", "cols")
			groups = [[[int(s), int(t)] for s, t in g] for g in l["groups"]]
			flip = [bool(x) for x in l.get("flip", [])]
			if len(flip) != len(groups):
				flip = [False] * len(groups)
			sizes = [float(x) for x in l.get("sizes", [])]
			if len(sizes) != len(groups) or any(x <= 0 for x in sizes):
				sizes = [1.0] * len(groups)
			if orient not in ("cols", "rows"):
				return None
			kids = [{"dir": "v" if (orient == "cols") != f else "h", "kids": g, "sizes": [1.0] * len(g)}
				for g, f in zip(groups, flip)]
			root = {"dir": "h" if orient == "cols" else "v", "kids": kids, "sizes": sizes}
	except (TypeError, ValueError, KeyError, AttributeError):
		return None
	if isleaf(root):
		root = {"dir": "h", "kids": [root], "sizes": [1.0]}
	l = {"tree": _tidy(root, True)}
	slots = [s for s, _ in leaves(l)]
	if HOST not in slots or len(set(slots)) != len(slots) or any(t <= 0 for _, t in leaves(l)):
		return None
	return l

def _tidy(n, root=False):
	"""node n without the empty splits (and the None of panes taken out, their
	room to a neighbour), and splits of one kid made that kid (but the root,
	kept a split)"""
	if n is None or isleaf(n):
		return n
	kids, sizes, lost = [], [], 0.0
	for k, sz in zip(n["kids"], n["sizes"]):	# the room of a kid gone to the one before it (or after)
		k = _tidy(k)
		if k is None:
			if sizes:
				sizes[-1] += sz
			else:
				lost += sz
		else:
			kids.append(k)
			sizes.append(sz + lost)
			lost = 0.0
	if not kids:
		return {"dir": n["dir"], "kids": [], "sizes": []} if root else None
	if len(kids) == 1 and not root:
		return kids[0]
	if len(kids) == 1 and not isleaf(kids[0]):
		return kids[0]	# the root, its only split
	return {"dir": n["dir"], "kids": kids, "sizes": sizes}

def loads(text, picked=None):
	"""the layout kept as text (JSON), or the default one"""
	try:
		l = valid(json.loads(text)) if text else None
	except ValueError:
		l = None
	return l or default(picked)

def dumps(l):
	return json.dumps(l, separators=(",", ":"))

# Layouts saved under a name (named.py): the default one is DEFAULTNAME,
# always there; the others are text files, a comment and the JSON of it.
DEFAULTNAME = "multiTF6"
NAMEDHEAD = "# DayJournal multi-TF layout (JSON)"

def namedtext(l):
	"""layout l as saved under a name"""
	return NAMEDHEAD + "\n" + json.dumps(l, indent=1) + "\n"

def fromnamed(text):
	"""the layout saved as text (see namedtext), None if it is not one"""
	body = "\n".join(x for x in (text or "").splitlines() if not x.lstrip().startswith("#"))
	try:
		return valid(json.loads(body))
	except ValueError:
		return None

def shape(l):
	"""layout l without the sizes: what it has and where"""
	def walk(n):
		return list(n) if isleaf(n) else {"dir": n["dir"], "kids": [walk(k) for k in n["kids"]]}
	return walk(l["tree"])

def leaves(l):
	"""the panes ([slot, tf], the lists in l) in order"""
	out = []
	def walk(n):
		if isleaf(n):
			out.append(n)
		elif n is not None:
			for k in n["kids"]:
				walk(k)
	walk(l["tree"])
	return out

def tfset(l):
	"""the time frames of the panes of layout l (none for None)"""
	return {tf for _, tf in leaves(l)} if l else set()

def node(l, path):
	n = l["tree"]
	for i in path:
		n = n["kids"][i]
	return n

def where(l, slot):
	"""the path (indices from the root) of the pane of slot in layout l, or None"""
	def walk(n, p):
		if isleaf(n):
			return p if n[0] == slot else None
		if n is None:
			return None
		for i, k in enumerate(n["kids"]):
			r = walk(k, p + (i,))
			if r is not None:
				return r
		return None
	return walk(l["tree"], ())

# A pane can be made to fill (MainWindow.fillpane): the whole view ("all"), the
# row it is in ("row": the others side by side with it are hidden, so it
# goes across the window or across the column the row is in) or its column
# ("col": the others over or under it hidden).
FILLS = {"all": None, "row": "h", "col": "v"}

def filled(l, slot, how):
	"""the paths of the nodes of layout l to hide so the pane of slot fills
	as how (see FILLS) says; [] when it is not in l"""
	p = where(l, slot)
	if p is None:
		return []
	d = FILLS[how]
	out = []
	for k in range(len(p) - 1, -1, -1):	# from the pane up, the splits it is in
		up = p[:k]
		n = node(l, up)
		if d is None or n["dir"] == d:
			out += [up + (i,) for i in range(len(n["kids"])) if i != p[k]]
			if d is not None:
				break
	return out

def tfof(l, slot):
	p = where(l, slot)
	return node(l, p)[1] if p is not None else None

def newslot(l):
	return max([NEW - 1] + [s for s, _ in leaves(l)]) + 1

def settf(l, slot, tf):
	l = copy.deepcopy(l)
	node(l, where(l, slot))[1] = tf
	return l

def _insat(l, path, i, cell, size=None):
	"""(in place) cell as kid i of the split at path"""
	sp = node(l, path)
	sp["kids"].insert(i, cell)
	sp["sizes"].insert(i, size if size is not None else (sum(sp["sizes"]) / len(sp["sizes"]) if sp["sizes"] else 1.0))

def _insert(l, path, side, cell):
	"""(in place) cell next to the node at path, on side: in its split when it
	goes that way (sharing the node's room), else the node and cell made a
	split of their own in its place"""
	d, after = SIDES[side]
	if path and node(l, path[:-1])["dir"] == d:
		sp, i = node(l, path[:-1]), path[-1]
		half = sp["sizes"][i] / 2
		sp["sizes"][i] = half
		_insat(l, path[:-1], i + after, cell, half)
		return
	if not path and l["tree"]["dir"] == d:
		_insat(l, (), len(l["tree"]["kids"]) if after else 0, cell)
		return
	old = node(l, path)
	new = {"dir": d, "kids": [old, cell] if after else [cell, old], "sizes": [1.0, 1.0] if path else [3.0, 1.0] if after else [1.0, 3.0]}
	if path:
		node(l, path[:-1])["kids"][path[-1]] = new
	else:
		l["tree"] = new

def _take(l, slot):
	"""(in place) the pane of slot taken out, None left in its place (for
	the paths to stay as they were until _tidy); the [slot, tf] taken"""
	p = where(l, slot)
	sp = node(l, p[:-1])
	cell, sp["kids"][p[-1]] = sp["kids"][p[-1]], None
	return cell

def _done(l):
	l["tree"] = _tidy(l["tree"], True)
	return l

def add(l, slot, tf, side="below"):
	"""(layout, new slot): a pane of tf added next to slot's, on side"""
	l = copy.deepcopy(l)
	n = newslot(l)
	_insert(l, where(l, slot), side, [n, tf])
	return _done(l), n

def group(l, slot, d):
	"""the path of the column (d "h") or row ("v") of slot: the kid it is in of
	the highest split that goes that way, or None"""
	p = where(l, slot)
	for k in range(len(p)):
		if node(l, p[:k])["dir"] == d:
			return p[:k + 1]
	return None

def addgroup(l, slot, tf, side="right"):
	"""(layout, new slot): a column (side "left", "right") or row ("above",
	"below") with a pane of tf added beside slot's"""
	d, after = SIDES[side]
	l = copy.deepcopy(l)
	n = newslot(l)
	g = group(l, slot, d)
	if g is None:
		_insert(l, (), side, [n, tf])
	else:
		_insat(l, g[:-1], g[-1] + after, [n, tf])
	return _done(l), n

def remove(l, slot):
	"""the pane of slot gone (not HOST's)"""
	if slot == HOST or where(l, slot) is None:
		return l
	l = copy.deepcopy(l)
	_take(l, slot)
	return _done(l)

def canremovegroup(l, slot):
	g = group(l, slot, l["tree"]["dir"])
	return g is not None and len(l["tree"]["kids"]) > 1 and where({"tree": node(l, g)}, HOST) is None

def removegroup(l, slot):
	"""the column (or row) of slot gone, with its panes, unless HOST is in it"""
	if not canremovegroup(l, slot):
		return l
	l = copy.deepcopy(l)
	g = group(l, slot, l["tree"]["dir"])
	node(l, g[:-1])["kids"][g[-1]] = None
	return _done(l)

def flipped(l, slot):
	"""whether the charts of slot's split go side by side ("h")"""
	p = where(l, slot)
	return node(l, p[:-1])["dir"] == "h"

def setflip(l, slot, on):
	"""the charts of the split of slot side by side (on) or one over the other"""
	l = copy.deepcopy(l)
	node(l, where(l, slot)[:-1])["dir"] = "h" if on else "v"
	return l

def moveto(l, slot, target):
	"""the pane of slot moved to target: ("chart", slot2, side), next to
	slot2's; ("gap", path, i), kid i of the split at path; or ("edge",
	side), a column or row of its own at that side of the whole"""
	if where(l, slot) is None:
		return l
	l = copy.deepcopy(l)
	if target[0] == "chart":
		if target[1] == slot or where(l, target[1]) is None:
			return l
		cell = _take(l, slot)
		_insert(l, where(l, target[1]), target[2], cell)
	elif target[0] == "gap":
		cell = _take(l, slot)
		_insat(l, tuple(target[1]), target[2], cell)
	else:
		cell = _take(l, slot)
		_insert(l, (), target[1], cell)
	return _done(l)

def canjoin(l, slots):
	"""why the panes of slots (the first one kept) can't be joined, or None:
	they must be side by side in a row or one over the other in a column
	(kids of one split); the window's own pane (HOST) can only be the one kept"""
	if len(slots) < 2:
		return "Select two charts or more: click one, then shift-click the others."
	if HOST in slots[1:]:
		return "The window's own chart can't be joined into another: select it first."
	ps = [where(l, s) for s in slots]
	if any(p is None for p in ps):
		return "A chart selected is not in the layout."
	if len({p[:-1] for p in ps}) == 1:
		return None
	return "Charts are joined when they are in one row or one column (side by side, or one over the other)."

def join(l, slots):
	"""the panes of slots joined into the first one: the others gone, their
	room its (see canjoin)"""
	if canjoin(l, slots) is not None:
		return l
	l = copy.deepcopy(l)
	ps = [where(l, s) for s in slots]
	sp = node(l, ps[0][:-1])
	sp["sizes"][ps[0][-1]] = sum(sp["sizes"][p[-1]] for p in ps)
	for p in ps[1:]:
		sp["kids"][p[-1]] = None
	return _done(l)

def spec(tf):
	"""(hours, days) of tf: those of LAYOUT, or, for a time frame picked
	for a pane (View ▸ Time Frame), as many candles as the nearest one of
	LAYOUT shows, and the days they take"""
	for col in LAYOUT:
		for t, h, n in col:
			if t == tf:
				return h, n
	t, h, n = min((x for col in LAYOUT for x in col), key=lambda x: abs(math.log(x[0] / tf)))
	h = h * tf / t
	return h, max(1, math.ceil(h / 20))

AFTER = (15 * 60, 60 * 60)	# the least and most time shown after the exit of a trade

def after(at, ex, tf=1):
	"""the seconds shown after the exit (at UTC time ex) of a trade that
	entered at at, in the pane of tf: a tenth of the hours it shows (and
	at least three of its candles), and up to an hour in the lowest time
	frames; less when its entry would leave the pane, and at least a
	quarter of an hour"""
	hours = spec(tf)[0]
	room = hours * 3600 * 0.9 - (ex + 60 - at)
	want = max(AFTER[1], hours * 3600 * 0.1, 3 * tf * 60)
	return int(min(max(room, AFTER[0]), want))

def dayend(data, d):
	"""the UTC time (s) where the last candle of trading day d ends, or None"""
	g = Geom(data, "d", d, 15)
	return g.lastend() if g.ok else None

def view(data, low, tf, end, trade=None, hours=None, week=None):
	"""((kind, day), view) of the chart of tf that ends at UTC time end:
	the continuous day chart of the trading day of end, showing the hours
	of tf in LAYOUT before it (or hours, or since the Monday of week, a
	date, when given), and the prices of the candles in it (and of trade,
	a trade shown ({at, exitat, price, exitprice, sl, tp}), when it is in
	view); None without candles. The view ends at end: the room right of
	it is the chart's margin (see margin), the same share of every pane"""
	if tf in m15.PERIODS:
		return periodview(data, tf, end, hours)
	if m15.needslow(tf) and (low is None or tf % low.tf):
		return None
	hours = hours or spec(tf)[0]
	d = m15.dayof(end - 1)
	days = contn(tf, end, week)
	g = Geom(data, "d", d, tf, low if m15.needslow(tf) else None, cont=True, contn=days)
	if not g.ok or g.utcs is None:
		return None
	tt = (g.bars[0] - g.bars[5]) / g.unit
	k = int(np.searchsorted(g.utcs, end - 1, "right")) - 1	# the candle of the end
	if k < 0:
		return None
	t1 = min(tt[k] + g.cw, g.tx(end))
	t0 = max(g.lim[0], t1 - hours)
	if week is not None:
		first = int(np.searchsorted(m15.daynos(g.utcs), m15.Data.dayn(week), "left"))
		t0 = tt[min(first, k)]
	on = (tt + g.cw > t0) & (tt < t1)
	wall, o, h, l, c, zero = g.bars
	hi, lo = float(h[on].max()), float(l[on].min())
	if trade is not None:	# its prices, when it is in view
		ts = [trade.get("at"), trade.get("exitat")]
		if any(x is not None and t0 <= g.tx(x / 1000) <= t1 for x in ts):
			ps = [trade.get(x) for x in ("price", "exitprice", "sl", "tp")]
			ps = [p for p in ps if p is not None]
			hi, lo = max([hi] + ps), min([lo] + ps)
	pad = (hi - lo) * 0.06 or 1
	return ("d", d), (hi + pad, lo - pad, t0, t1)

PANEPERIODS = {m15.DAILY: 60, m15.WEEKLY: 52, m15.MONTHLY: 36}	# the candles a pane of days, weeks or months shows

def periodview(data, tf, end, n=None):
	"""((kind, day), view) of the chart of days, weeks or months (tf) of a
	pane ending at UTC time end: PANEPERIODS candles (or n) up to the one
	end is in (whole: that of the day of end has all of that day), at
	their prices; None without candles"""
	d = m15.dayof(end - 1)
	g = Geom(data, "d", d, tf, cont=True)
	if not g.ok:
		return None
	k = int(np.searchsorted(g.starts, end - 1, "right")) - 1	# the candle of the end
	if k < 0:
		return None
	t1 = k + 1.0
	t0 = max(g.lim[0], t1 - (n or PANEPERIODS[tf]))
	p = g.pricesin(t0, t1)
	if p is None:
		return None
	return ("d", d), (*p, t0, t1)

WEEKTFS = (15, 240)	# the time frames whose panes show the whole week, when one is picked; the others keep their scale

def contn(tf, end, week=None):
	"""the trading days each way the continuous chart of the pane of tf
	ending at UTC time end has: those of LAYOUT, or more to show the
	whole week of week (its Monday)"""
	days = spec(tf)[1]
	if week is not None:
		days = max(days, weekdays(week, m15.dayof(end - 1)))
	return days

def weekdays(monday, d):
	"""the trading days from monday to day d, d not counted"""
	return sum(1 for k in range((d - monday).days) if (monday + timedelta(days=k)).weekday() < 5)

def margin(share, span, reach=0.0):
	"""the room right of the now of a pane whose times up to its now take
	span (as drawn, see Geom.drawnspan): the share of its width set by
	hand (dataview.marginof), or else ROOM, or more for what the
	indicators draw there (reach, in t)"""
	if share is not None:
		return dataview.marginof(share, span)
	return max(ROOM * span, min(reach, dataview.MAXMARGIN * span))
