#
# The multi time frame view of the data: charts of the same moment, as a
# TradingView layout of panes. By default six: m15 and m1 take the middle,
# large, one over the other; h4 and h1 are stacked on the left and m5 and
# m3 on the right. The layout can be changed (its panes' menu, or View ▸
# Multi-TF Layout): columns (or rows) of charts added and removed, charts
# added to them in other time frames, removed or moved; it is kept as
# Layout says. Each pane is a data chart of its own (a MainWindow embedded in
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

import numpy as np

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

# The layout of the panes as it is changed: {"orient": "cols" or "rows",
# "groups": [[[slot, tf], ...], ...], "sizes": [part of the whole of
# each group], "flip": [whether each group is arranged the other way]}: the
# groups are the columns (or rows) and in each the panes, top to bottom (or
# left to right; a column flipped has them side by side, in a row). The slot names the pane: the time
# frame of LAYOUT it has there by default, or NEW and up for those added;
# the pane of HOST is the window of the view itself (it can be moved, not
# removed). tf is the time frame it shows.
HOST = 15
NEW = 1000

def default(picked=None):
	"""the layout of LAYOUT and COLS; picked, the time frames of its panes in
	the order of tfs(), when they were changed (as kept before 3.39)"""
	l = {"orient": "cols", "groups": [[[tf, tf] for tf, _, _ in col] for col in LAYOUT], "sizes": list(COLS),
		"flip": [False] * len(LAYOUT)}
	if picked and len(picked) == len(tfs()):
		for cell, tf in zip([c for g in l["groups"] for c in g], picked):
			cell[1] = tf
	return l

def valid(l):
	"""layout l if it is one (from the settings), with sizes for its groups; else None"""
	try:
		groups = [[[int(s), int(t)] for s, t in g] for g in l["groups"]]
		orient = l.get("orient", "cols")
		sizes = [float(x) for x in l.get("sizes", [])]
		flip = [bool(x) for x in l.get("flip", [])]
	except (TypeError, ValueError, KeyError, AttributeError):
		return None
	if len(flip) != len(groups):
		flip = [False] * len(groups)
	keep = [k for k, g in enumerate(groups) if g]
	if len(sizes) == len(groups):
		sizes = [sizes[k] for k in keep]
	flip = [flip[k] for k in keep]
	groups = [groups[k] for k in keep]
	slots = [s for g in groups for s, _ in g]
	if orient not in ("cols", "rows") or HOST not in slots or len(set(slots)) != len(slots) or any(t <= 0 for g in groups for _, t in g):
		return None
	if len(sizes) != len(groups) or any(x <= 0 for x in sizes):
		sizes = [1.0] * len(groups)
	return {"orient": orient, "groups": groups, "sizes": sizes, "flip": flip}

def loads(text, picked=None):
	"""the layout kept as text (JSON), or the default one"""
	try:
		l = valid(json.loads(text)) if text else None
	except ValueError:
		l = None
	return l or default(picked)

def dumps(l):
	return json.dumps(l, separators=(",", ":"))

def where(l, slot):
	"""(group, index) of the pane of slot in layout l, or None"""
	for g, group in enumerate(l["groups"]):
		for i, (s, _) in enumerate(group):
			if s == slot:
				return g, i
	return None

def tfof(l, slot):
	w = where(l, slot)
	return l["groups"][w[0]][w[1]][1] if w else None

def newslot(l):
	return max([NEW - 1] + [s for g in l["groups"] for s, _ in g]) + 1

def _insgroup(l, k, cells, size=None, flip=False):
	"""(in place) a group of cells at index k"""
	l.setdefault("flip", [False] * len(l["groups"]))
	l["groups"].insert(k, cells)
	l["sizes"].insert(k, size if size is not None else (sum(l["sizes"]) / len(l["sizes"]) if l["sizes"] else 1.0))
	l["flip"].insert(k, flip)

def _delgroup(l, g):
	"""(in place) group g gone, with its size and arrangement"""
	l.setdefault("flip", [False] * len(l["groups"]))
	del l["groups"][g], l["sizes"][g], l["flip"][g]

def flipped(l, slot):
	"""whether the group of slot is arranged the other way (a column in a row)"""
	g = where(l, slot)[0]
	return bool(l.get("flip", [False] * len(l["groups"]))[g])

def stacks(l, g):
	"""whether the panes of group g go top to bottom (else side by side)"""
	f = bool(l.get("flip", [False] * len(l["groups"]))[g])
	return (l["orient"] == "cols") != f

def setflip(l, slot, on):
	"""the group of slot arranged the other way (on: a column's panes in a row) or back"""
	l = copy.deepcopy(l)
	l.setdefault("flip", [False] * len(l["groups"]))
	l["flip"][where(l, slot)[0]] = bool(on)
	return l

def moveto(l, slot, target, side):
	"""the pane of slot moved next to that of target: side "before" or
	"after" it in its group, or "groupbefore", "groupafter" for a new group
	with it alone before or after target's"""
	if slot == target or where(l, slot) is None or where(l, target) is None:
		return l
	l = copy.deepcopy(l)
	l.setdefault("flip", [False] * len(l["groups"]))
	g, i = where(l, slot)
	cell = l["groups"][g].pop(i)
	if not l["groups"][g]:
		_delgroup(l, g)
	tg, ti = where(l, target)
	if side in ("groupbefore", "groupafter"):
		_insgroup(l, tg + (side == "groupafter"), [cell])
	else:
		l["groups"][tg].insert(ti + (side == "after"), cell)
	return l

def canjoin(l, slots):
	"""why the panes of slots (the first one kept) can't be joined, or None:
	they must be in one group, or each alone in groups side by side; the
	window's own pane (HOST) can only be the one kept"""
	if len(slots) < 2:
		return "Select two charts or more: click one, then shift-click the others."
	if HOST in slots[1:]:
		return "The window's own chart can't be joined into another: select it first."
	ws = [where(l, s) for s in slots]
	if any(w is None for w in ws):
		return "A chart selected is not in the layout."
	gs = {g for g, _ in ws}
	if len(gs) == 1:
		return None
	if all(len(l["groups"][g]) == 1 for g in gs) and max(gs) - min(gs) == len(gs) - 1:
		return None
	return ("Charts are joined when they are in one column (or a column arranged in a row), "
		"or each alone in columns side by side.")

def join(l, slots):
	"""the panes of slots joined into the first one: the others gone, their
	room its (see canjoin)"""
	if canjoin(l, slots) is not None:
		return l
	l = copy.deepcopy(l)
	l.setdefault("flip", [False] * len(l["groups"]))
	ws = [where(l, s) for s in slots]
	gs = sorted({g for g, _ in ws})
	if len(gs) == 1:
		g = gs[0]
		l["groups"][g] = [c for c in l["groups"][g] if c[0] == slots[0] or c[0] not in slots]
		return l
	keep = ws[0][0]
	l["sizes"][keep] = sum(l["sizes"][g] for g in gs)
	for g in reversed(gs):
		if g != keep:
			_delgroup(l, g)
	return l

def settf(l, slot, tf):
	l = copy.deepcopy(l)
	g, i = where(l, slot)
	l["groups"][g][i][1] = tf
	return l

def add(l, slot, tf, after=True):
	"""(layout, new slot): a pane of tf added in the group of slot, after it (or before)"""
	l = copy.deepcopy(l)
	g, i = where(l, slot)
	n = newslot(l)
	l["groups"][g].insert(i + 1 if after else i, [n, tf])
	return l, n

def addgroup(l, slot, tf, after=True):
	"""(layout, new slot): a group with a pane of tf added after the group of slot (or before)"""
	l = copy.deepcopy(l)
	g, _ = where(l, slot)
	n = newslot(l)
	_insgroup(l, g + 1 if after else g, [[n, tf]])
	return l, n

def remove(l, slot):
	"""the pane of slot gone (not HOST's), and its group if it was alone"""
	if slot == HOST:
		return l
	l = copy.deepcopy(l)
	g, i = where(l, slot)
	del l["groups"][g][i]
	if not l["groups"][g]:
		_delgroup(l, g)
	return l

def removegroup(l, slot):
	"""the group of slot gone, with its panes, unless HOST is in it"""
	g, _ = where(l, slot)
	if any(s == HOST for s, _ in l["groups"][g]):
		return l
	l = copy.deepcopy(l)
	_delgroup(l, g)
	return l

def canmove(l, slot, step):
	g, i = where(l, slot)
	return 0 <= i + step < len(l["groups"][g])

def move(l, slot, step):
	"""the pane of slot one place up (step -1) or down (1) in its group"""
	if not canmove(l, slot, step):
		return l
	l = copy.deepcopy(l)
	g, i = where(l, slot)
	grp = l["groups"][g]
	grp[i], grp[i + step] = grp[i + step], grp[i]
	return l

def canmovegroup(l, slot, step):
	g, _ = where(l, slot)
	return 0 <= g + step < len(l["groups"]) or len(l["groups"][g]) > 1

def movegroup(l, slot, step):
	"""the pane of slot to the group before (step -1) or after (1), at the
	same height as far as it goes; out of the first or last group, to a new
	one there"""
	if not canmovegroup(l, slot, step):
		return l
	l = copy.deepcopy(l)
	g, i = where(l, slot)
	cell = l["groups"][g].pop(i)
	k = g + step
	if 0 <= k < len(l["groups"]):
		l["groups"][k].insert(min(i, len(l["groups"][k])), cell)
	else:
		k = 0 if k < 0 else len(l["groups"])
		_insgroup(l, k, [cell])
		g += k == 0
	if not l["groups"][g]:
		_delgroup(l, g)
	return l

def setorient(l, orient):
	l = copy.deepcopy(l)
	l["orient"] = orient
	return l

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

def view(data, low, tf, end, trade=None):
	"""((kind, day), view) of the chart of tf that ends at UTC time end:
	the continuous day chart of the trading day of end, showing the hours
	of tf in LAYOUT before it and ROOM after, and the prices of the candles
	in it (and of trade, a trade shown ({at, exitat, price, exitprice, sl,
	tp}), when it is in view); None without candles"""
	if m15.needslow(tf) and (low is None or tf % low.tf):
		return None
	hours, days = spec(tf)
	d = m15.dayof(end - 1)
	g = Geom(data, "d", d, tf, low if m15.needslow(tf) else None, cont=True, contn=days)
	if not g.ok or g.utcs is None:
		return None
	tt = (g.bars[0] - g.bars[5]) / g.unit
	k = int(np.searchsorted(g.utcs, end - 1, "right")) - 1	# the candle of the end
	if k < 0:
		return None
	t1 = tt[k] + g.cw
	t0 = max(g.lim[0], t1 - hours)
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
	return ("d", d), (hi + pad, lo - pad, t0, t1 + ROOM * (t1 - t0))
