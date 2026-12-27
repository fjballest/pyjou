#
# The text boxes of the data charts: shown clear of the candles, and
# notes. A note is a text box, line or box for some drawings, swings
# and spans of candles (its targets, picked with Note for… in its
# context menu): on
# the charts of higher time frames it shows while all of them do (see
# shownote), not only up to dataview.TEXTREACH times its own. A part of
# MainWindow (mainwin.py).
#
import uuid

import numpy as np
from PySide6.QtGui import QUndoCommand

import dataview
from util.drawing import fromdict

CLEARPAD = 3	# pixels kept between a text box and the candles
CLEARREACH = 240	# pixels a text box is moved at most to be clear of them
NOTECANDLES = 3	# the candles a span of a note takes at least on a chart for the note to show there

def candleboxes(g):
	"""the candles of the chart of g in view, as arrays of their left
	and right x and the y of their highs and lows, in its pixels"""
	n = g.shownbars()
	wall, o, h, l, c, zero = g.bars
	tt = (wall[:n] - zero) / g.unit
	a = int(np.searchsorted(tt, g.t0 - g.cw, "left"))
	b = int(np.searchsorted(tt, g.t1, "right"))
	tt = tt[a:b]
	left = np.array([g.X(t) for t in tt])
	right = np.array([g.X(t + g.cw) for t in tt])
	top = np.array([g.Y(p) for p in h[a:b]])
	bot = np.array([g.Y(p) for p in l[a:b]])
	return left, right, top, bot

def clearat(r, boxes, plot):
	"""where text box rect r (x, y, w, h) goes to hide no candle of
	boxes (see candleboxes), inside rect plot (x, y, w, h): the place
	nearest to it, moved CLEARREACH at most, where nothing hides; (x, y)"""
	x, y, w, h = r
	left, right, top, bot = boxes
	px, py, pw, ph = plot
	def spanof(x0):
		on = (right > x0 - CLEARPAD) & (left < x0 + w + CLEARPAD)
		return top[on], bot[on]
	def free(x0, y0):
		t, b = spanof(x0)
		return not ((t < y0 + h + CLEARPAD) & (b > y0 - CLEARPAD)).any()
	if free(x, y):
		return x, y
	step = max(4.0, float(np.median(right - left)) if len(left) else 4.0)
	best = None
	for k in range(int(CLEARREACH / step) + 1):
		for dx in ((0,) if k == 0 else (-k * step, k * step)):
			x0 = x + dx
			if x0 < px or x0 + w > px + pw:
				continue
			t, b = spanof(x0)
			ys = [y] if free(x0, y) else []
			if len(t):
				ys += [float(t.min()) - CLEARPAD - h, float(b.max()) + CLEARPAD]
			for y0 in ys:
				if y0 < py or y0 + h > py + ph:
					continue
				d = dx * dx + (y0 - y) ** 2
				if d <= CLEARREACH ** 2 and (best is None or d < best[0]):
					best = (d, x0, y0)
		if best is not None and best[0] <= (k * step) ** 2:	# nothing further can be nearer
			break
	return (best[1], best[2]) if best is not None else (x, y)

def clearofcandles(data, g):
	"""drawing data on the chart of g (in its pixels) with its text boxes
	moved, if need be, to a place near where they are that hides no
	candle (see clearat): to be shown, not kept (see ChartDrawMixin.tocanon)"""
	shapes = (data or {}).get("shapes", [])
	if not any(sh.get("kind") == "text" for sh in shapes) or not g.ok:
		return data
	boxes = candleboxes(g)
	plot = (g.L, g.T, g.pw, g.ph)
	out = []
	for sh in shapes:
		if sh.get("kind") == "text":
			it = fromdict(sh)
			r = it.boundingRect()
			x, y = sh["pos"]
			x, y = clearat((x + r.left(), y + r.top(), r.width(), r.height()), boxes, plot)
			sh = {**sh, "pos": [round(x - r.left(), 1), round(y - r.top(), 1)]}
		out.append(sh)
	return {**data, "shapes": out}

isnote = dataview.isnote	# whether a shape is a note: a text box, line or box for something

def candlesin(g, u0, u1):
	"""how many candles of the chart of g start from UTC time u0 to u1"""
	wall, zero = g.bars[0], g.bars[5]
	tt = (wall[:g.shownbars()] - zero) / g.unit
	return int(np.searchsorted(tt, g.tx(u1), "right") - np.searchsorted(tt, g.tx(u0), "left"))

def shownote(sh, g, nids):
	"""whether note sh, of a chart of a lower time frame, shows on that
	of g: all its targets do there, its drawings (their nid in nids, those
	shown), its swings still swings and its spans NOTECANDLES candles at least"""
	for t in sh.get("note", []):
		if "nid" in t and t["nid"] not in nids:
			return False
		if "swing" in t and not dataview.isswing(g, *t["swing"][:3]):
			return False
		if "span" in t and candlesin(g, *t["span"]) < NOTECANDLES:
			return False
	return True

def notetext(note):
	"""what note (its targets) is for, in words: 2 drawings, 1 swing"""
	n = {k: sum(k in t for t in note) for k in ("nid", "swing", "span")}
	words = (("nid", "drawing"), ("swing", "swing"), ("span", "span"))
	return ", ".join(f"{n[k]} {w}{'s' if n[k] != 1 else ''}" for k, w in words if n[k])

class NoteCmd(QUndoCommand):
	"""text box, line or box it made a note for targets (none: not a note), its
	drawings given the ids they are known by (nids: [(item, nid)])"""
	def __init__(self, it, note, nids):
		super().__init__("Note for" if note else "Not a note")
		self.it, self.note, self.was = it, note, getattr(it, "note", None)
		self.nids = [(d, nid, getattr(d, "nid", None)) for d, nid in nids]

	def redo(self):
		self.it.note = self.note
		for d, nid, _ in self.nids:
			d.nid = nid

	def undo(self):
		self.it.note = self.was
		for d, _, was in self.nids:
			d.nid = was

class LabelsMixin:
	"""the text boxes of the data charts: clear of the candles, and notes"""
	def notemenu(self, m, it):
		"""add Note for… to menu m, the context menu of drawing it, on a
		data chart's text box, line or box (dataview.NOTEKINDS)"""
		if not self.datamode or self.datageom is None or getattr(it, "kind", "") not in dataview.NOTEKINDS:
			return
		m.addSeparator()
		note = getattr(it, "note", None)
		x = m.addAction(f"Note for… ({notetext(note)})" if note else "Note for…")
		x.setToolTip("pick the drawings, swings (click a high or low) and candles (drag across them) it is for: "
			"it shows on higher time frames while they do there")
		x.triggered.connect(lambda _=False: self.picknote(it))
		if note:
			x = m.addAction("Not a Note")
			x.triggered.connect(lambda _=False: self.view.undo.push(NoteCmd(it, None, [])))

	def picknote(self, it):
		"""pick what text box, line or box it is a note for (see ImageView.startpick)"""
		self.view.startpick(lambda items, points, spans: self.setnote(it, items, points, spans),
			"Note for: click drawings or swings, drag across candles; double click or Return ends, Esc drops")

	def setnote(self, it, items, points, spans):
		"""text box, line or box it made a note for drawings items, the swings at points
		(the high or low of the candle there nearest each) and the candles
		across spans (x0, x1), of the chart shown: one undo step"""
		g = self.datageom
		if g is None or not g.mapped() or it.scene() is not self.view.scene():
			return
		note, nids = [], []
		for d in items:
			if d is it:
				continue
			nid = getattr(d, "nid", None) or uuid.uuid4().hex[:8]
			nids.append((d, nid))
			note.append({"nid": nid})
		for q in points:
			sw = self.swingat(g, q.x(), q.y())
			if sw is not None:
				note.append({"swing": sw})
		for a, b in spans:
			u0, u1 = int(g.utcof(g.t(a))), int(g.utcof(g.t(b)))
			if candlesin(g, u0, u1) > 0:
				note.append({"span": [u0, u1]})
		if note:
			self.view.undo.push(NoteCmd(it, note, nids))

	def swingat(self, g, x, y):
		"""the swing picked at x, y of the chart of g: the high or low
		nearest to y of the candle at x, [UTC time, price, side, time frame]"""
		k = g.barat(x)
		if k is None:
			return None
		o, h, l, c = g.ohlc(k)
		side = "high" if abs(g.Y(h) - y) <= abs(g.Y(l) - y) else "low"
		return [g.barutc(k), h if side == "high" else l, side, self.datashowntf]

	def notesshown(self, shapes, gu, tf):
		"""of shapes, those of other charts (their owner) that show on the
		chart of gu in tf: the notes of lower time frames only while their
		targets show (see shownote), unless shown up to a time frame by
		hand (see dataview.shownupto); whether each one shows"""
		nids = {sh["nid"] for sh in shapes if sh.get("nid")}
		def shows(sh):
			owner = sh.get("owner")
			if not owner or not isnote(sh) or dataview.shownupto(sh) or int(owner.rsplit(":", 1)[1]) >= tf:
				return True
			return shownote(sh, gu, nids)
		return [shows(sh) for sh in shapes]
