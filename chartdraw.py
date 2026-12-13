#
# The drawings of the data charts: kept as on the whole chart, whatever
# its zoom, and shared by the charts of the same moment. What is drawn on
# a chart in a time frame shows on the charts of that time frame and of
# those below it (under a day's) of its day, its week, or the days of its
# week; changed there, it changes on its own chart (a part of
# MainWindow, mainwin.py).
#
from datetime import timedelta

import m15
from dataview import Geom, mapdrawing, sharedrawing, widened
from PySide6.QtCore import QPointF

from util.drawbar import savedshapes
from util.drawing import DRAWVERSION, AddCmd, LineShape
from util.viewer import namekey

import mainwin as M

def sameshape(a, b):
	"""whether shapes a and b (see viewer.drawingdata) are the same, but
	for the rounding of their points"""
	return M.samedrawing({"shapes": [a]}, {"shapes": [b]})

def unowned(sh):
	"""shape sh without its owner (see viewer.ownedshape)"""
	return {k: v for k, v in sh.items() if k != "owner"}

MARKLOOK = "t-mark"	# the saved look of a line that Mark Time and Mark Price draw with, when there is one
MARKPLAIN = {"color": "#2962ff", "width": 1.0, "dash": "dash"}	# else theirs

def marklook():
	"""the look of the lines of Mark Time and Mark Price: the line saved as
	MARKLOOK (case and punctuation ignored), else MARKPLAIN"""
	key = namekey(MARKLOOK)[0]
	return next((d for n, d in savedshapes("line").items() if namekey(n)[0] == key), MARKPLAIN)

class ChartDrawMixin:
	"""the drawings of the data charts: as kept, and shared by the charts of the same moment"""
	def markat(self, q, what):
		"""a line across the chart at scene point q (where the magnet takes
		it), vertical for what "time", horizontal for "price", marked on the
		axis: one more drawing, that can be undone"""
		v = self.view
		g = self.datageom
		if g is None or not v.hasimage():
			return
		q = v.snap(QPointF(q))
		if what == "time":
			a, b = QPointF(q.x(), g.T + g.ph * 0.25), QPointF(q.x(), g.T + g.ph * 0.75)
		else:
			a, b = QPointF(g.L + g.pw * 0.25, q.y()), QPointF(g.L + g.pw * 0.75, q.y())
		d = dict(marklook())
		color, width = d.pop("color", MARKPLAIN["color"]), float(d.pop("width", MARKPLAIN["width"]))
		d.update(extend=True, mark=True)
		it = LineShape(a, b, color, width, **d)
		v.additem(it)
		v.undo.push(AddCmd(v.scene(), it))
	def tocanon(self, data):
		"""a data chart's drawing data as kept: as on the whole chart,
		whatever the zoom (see ImageView.canon). A shape as it was put
		there (see fromcanon) is kept as it was: one with points in times
		hidden (see hides) would be moved off them"""
		g = self.datageom
		if not self.datamode or g is None or not g.mapped() or not data:
			return data
		was = getattr(self, "canonof", [])
		shapes = []
		for sh in data.get("shapes", []):
			k = next((i for i, (shown, _) in enumerate(was) if sameshape(sh, shown)), None)
			shapes.append(was[k][1] if k is not None else mapdrawing({"shapes": [sh]}, g, g.unzoomed())["shapes"][0])
		return {**data, "shapes": shapes}

	def fromcanon(self, data):
		"""drawing data as kept moved onto the chart as zoomed (see tocanon)"""
		g = self.datageom
		self.canonof = []	# [(shape as shown, as kept)]
		if not self.datamode or g is None or not g.mapped() or not data:
			return data
		moved = mapdrawing(data, g.unzoomed(), g)
		self.canonof = list(zip(moved["shapes"], data["shapes"]))
		return moved

	def sharedcharts(self, kind, d, tf):
		"""the charts whose drawings show on that of day or week d in tf
		too: those of d, of the week of day d or of the days of week d, in
		tf and the time frames above it, under a day's, with something
		drawn: [((kind, date), tf)]"""
		if kind not in ("d", "w") or tf >= m15.DAILY or self.data is None:
			return []
		if kind == "d":
			keys = [("d", d), ("w", d - timedelta(days=d.weekday()))]
		else:
			keys = [("w", d)] + [("d", d + timedelta(days=k)) for k in range(5)]
		got = []
		for k in keys:
			pfx = M.DRAWPFX + f"{k[0]}:{k[1].isoformat()}:"
			tfs = set(self.data.drawntfs(*k)) | {int(n[len(pfx):]) for n in self.pending if n.startswith(pfx)}
			got += [(k, t) for t in sorted(tfs) if tf <= t < m15.DAILY and (k, t) != ((kind, d), tf)]
		return got

	def chartdrawing(self, kind, d, tf, gu):
		"""the drawing of the chart of day or week d in tf, of geometry gu
		(the whole chart), as kept, with those of the charts it shares (see
		sharedcharts) moved onto it, each saying whose it is (owner). These
		go in datashared: name -> (key, tf, its geometry, its drawing, its
		shapes as moved here)"""
		name = self.drawkey((kind, d), tf)
		own = self.pending[name] if name in self.pending else self.data.readdrawing(kind, d, tf)
		own = widened(own, gu, tf)
		self.datashared = {}
		shapes = list((own or {}).get("shapes", []))
		for k, t in self.sharedcharts(kind, d, tf):
			n = self.drawkey(k, t)
			src = self.pending[n] if n in self.pending else self.data.readdrawing(*k, t)
			if not src or not src.get("shapes"):
				continue
			g = Geom(self.data, *k, t, self.getlow() if m15.needslow(t) else None)
			if not g.ok:
				continue
			src = widened(src, g, t)
			mine = [sh for sh in src["shapes"] if self.isshared(sh)]
			if not mine:
				continue
			moved = [{**sh, "owner": n} for sh in sharedrawing({"shapes": mine}, g, gu)["shapes"]]
			self.datashared[n] = (k, t, g, src, moved)
			shapes += moved
		if not shapes:
			return own
		return {**(own or {"version": DRAWVERSION}), "shapes": shapes}

	def isshared(self, sh):
		"""whether shape sh shows on the charts that share its own: not the
		marks of a trade, drawn on each chart (see marktrade, addtradeshape)"""
		return sh.get("kind") != "trade" and not (sh.get("kind") == "line" and sh.get("label") in self.TRADELINES)

	def keepshared(self, data):
		"""drawing data of the chart shown, as kept, without the shapes of
		the charts it shares (see chartdrawing): those changed here go back
		to their own charts, pending. Its own drawing, and the names of the
		charts changed"""
		shared = getattr(self, "datashared", {})
		shapes = (data or {}).get("shapes", [])
		own = [unowned(sh) for sh in shapes if sh.get("owner") not in shared]
		changed = []
		gu = self.datageom.unzoomed() if shared else None
		for n, (k, t, g, src, moved) in list(shared.items()):
			now = [sh for sh in shapes if sh.get("owner") == n]
			if M.samedrawing({"shapes": now}, {"shapes": moved}):
				continue
			mine = [sh for sh in src["shapes"] if self.isshared(sh)]
			back = []
			for sh in now:
				i = next((i for i, m in enumerate(moved) if sameshape(sh, m)), None)
				back.append(mine[i] if i is not None else sharedrawing({"shapes": [unowned(sh)]}, gu, g)["shapes"][0])
			kept = {**src, "shapes": [sh for sh in src["shapes"] if not self.isshared(sh)] + back, "width": g.W0}
			saved = self.data.readdrawing(*k, t)
			if saved:
				saved = {**widened(saved, g, t), "width": g.W0}
			if M.samedrawing(kept, saved):
				self.pending.pop(n, None)
			else:
				self.pending[n] = kept
			shared[n] = (k, t, g, kept, now)
			changed.append(n)
		return ({**data, "shapes": own} if own else None), changed

	def sharedchanged(self, names):
		"""the drawings of the charts names were changed in this pane of
		the multi-TF view: the other panes showing them show them again"""
		host = self.host or self
		if not names or not host.multion():
			return
		for _, w in host.multiwins():
			if w is self or w.datakey is None or w.datageom is None or not w.view.hasimage():
				continue
			tf = w.datashowntf
			mine = [w.drawkey(w.datakey, tf)] + [w.drawkey(k, t) for k, t in w.sharedcharts(*w.datakey, tf)]
			if set(names) & set(mine):
				w.reloaddrawing()

	def reloaddrawing(self):
		"""show the drawing of the chart shown again, as kept now"""
		g = self.datageom
		data = self.chartdrawing(*self.datakey, self.datashowntf, g.unzoomed())
		v = self.view
		v.loading = True
		try:
			v.restoreshapes(data)
			v.undo.start(v.undo.key)
		finally:
			v.loading = False
