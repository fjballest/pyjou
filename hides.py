#
# Times hidden on a data chart: a right click on it, Hide Portion, and a
# click left or right of there cut that part out of the drawing (the
# indicators still see all of it): what is right of it is drawn right
# after what is left of it, with a dashed line where it was. Its handle
# on the time axis hides it or shows it again (a click), or forgets it (a
# right click, or Del with the mouse on it). Each chart, in each time
# frame, has its own, kept like its drawings: in its drawing file, under
# "hides", not saved till the drawings are, each in the study shown when
# it was made (shown with it, or with all the drawings). A part of
# MainWindow, mainwin.py.
#
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QAction, QCursor
from PySide6.QtWidgets import QMenu

import numpy as np

import dataview
import mainwin as M
from util import gesture
from util.drawing import DRAWVERSION

MINPICK = 3	# pixels of the chart a part to hide takes at least

HIDESKEY = "hides"	# where a drawing keeps them: [{"from": UTC s, "to": UTC s, "hidden": bool, "study": label}]

def hidesof(drawing):
	"""the parts of a chart hidden, or that can be, kept in drawing (see
	HIDESKEY); "study" only when made in one"""
	return list((drawing or {}).get(HIDESKEY, []))

def withhides(drawing, hides):
	"""drawing with hides kept in it (none: without the key); None when it
	has nothing then"""
	d = {k: v for k, v in (drawing or {}).items() if k != HIDESKEY}
	if hides:
		d[HIDESKEY] = list(hides)
	if not d.get("shapes") and not hides:
		return None
	return {"version": DRAWVERSION, "shapes": [], **d}

def hiddentimes(hides, g):
	"""the times of chart g of hides (see HIDESKEY) that are hidden, as
	Geom.hides wants them: [(t0, t1)], sorted, apart"""
	got = []
	for a, b in sorted((g.tx(h["from"]), g.tx(h["to"])) for h in hides if h["hidden"]):
		if got and a <= got[-1][1]:
			got[-1] = (got[-1][0], max(got[-1][1], b))
		else:
			got.append((a, b))
	return got

def candlespan(g, ta, tb):
	"""times ta to tb of chart g out to the candles there: from the start of
	the one at ta to the end of the one at tb"""
	tt = (g.bars[0] - g.bars[5]) / g.unit
	if not len(tt):
		return ta, tb
	i = int(np.searchsorted(tt, ta, "right")) - 1
	j = int(np.searchsorted(tt, tb, "right")) - 1
	a = float(tt[i]) if i >= 0 and ta < tt[i] + g.cw else ta
	b = float(tt[j]) + g.cw if j >= 0 and tb < tt[j] + g.cw else tb
	return a, b

class HidesMixin:
	"""times hidden on a data chart, cut out of its drawing"""
	def hideskey(self):
		return (*self.datakey, self.datashowntf)

	def charthides(self, kind, d, tf):
		"""the parts hidden, or that can be, of the chart of day or week d
		in tf, of every study: not saved yet, or as saved"""
		name = self.drawkey((kind, d), tf)
		return hidesof(self.pending[name] if name in self.pending else self.data.readdrawing(kind, d, tf))

	def shownhides(self, kind, d, tf):
		"""those of them the chart shows: of the study shown, or all"""
		study = self.studiesshown()
		return [h for h in self.charthides(kind, d, tf) if dataview.instudy(h, study)]

	def sethides(self, hides):
		"""the parts hidden of the chart shown are hides (of every study),
		not saved yet (or back as saved); it is drawn again"""
		key, tf = self.datakey, self.datashowntf
		name = self.drawkey(key, tf)
		saved = self.data.readdrawing(*key, tf)
		now = withhides(self.pending[name] if name in self.pending else saved, hides)
		if M.samedrawing(now, saved):
			self.pending.pop(name, None)
		else:
			self.pending[name] = now
		self.updatetitle()
		self.datapanel.tree.viewport().update()
		self.showdata(self.datakey, force=True)

	def chartcuts(self):
		"""the times of the chart shown hidden, or that can be: [(t0, t1, hidden)]"""
		g = self.datageom
		if g is None or self.datakey is None:
			return []
		return [(g.tx(h["from"]), g.tx(h["to"]), h["hidden"]) for h in self.shownhides(*self.hideskey())]

	def showcuts(self, pick=None):
		"""the handles of the times hidden, and the part being picked, on the chart"""
		it = self.view.pixitem
		if isinstance(it, dataview.ChartItem):
			it.cuts, it.pick = self.chartcuts(), pick
			it.update()

	def hideat(self, q):
		"""the index of the time hidden (or that can be) whose handle is at
		scene point q, or None"""
		g = self.datageom
		if g is None:
			return None
		for i, (a, _, _) in enumerate(self.chartcuts()):
			if dataview.hidehandle(g, g.X(a)).adjusted(-3, -3, 3, 3).contains(q):
				return i
		return None

	def hideunder(self):
		"""the index of the time hidden whose handle the mouse is on, or None"""
		vp = self.view.viewport()
		at = vp.mapFromGlobal(QCursor.pos())
		if not self.datamode or self.datakey is None or not vp.rect().contains(at):
			return None
		return self.hideat(self.view.mapToScene(at))

	def hidetoggle(self, i):
		"""hide time i of the chart shown, or show it again"""
		h = self.shownhides(*self.hideskey())[i]
		self.sethides([{**x, "hidden": not x["hidden"]} if x is h else x for x in self.charthides(*self.hideskey())])

	def hideend(self, i):
		"""forget time i of the chart shown: drawn as always again"""
		h = self.shownhides(*self.hideskey())[i]
		self.sethides([x for x in self.charthides(*self.hideskey()) if x is not h])

	def hidepicked(self, x):
		"""the part to hide picked, from where it started to x"""
		h, self.hiding = self.hiding, None
		g = self.datageom
		if g is None or h["key"] != self.hideskey() or abs(x - h["x"]) < MINPICK:
			self.showcuts()
			return
		x0, x1 = sorted((h["x"], x))
		x0, x1 = max(x0, g.L), min(x1, g.L + g.pw)
		a, b = candlespan(g, g.t(x0), g.t(x1))
		h = {"from": g.utcat(a), "to": g.utcat(b), "hidden": True}
		study = self.studyshown()
		if dataview.isstudy(study):
			h["study"] = study
		self.sethides(self.charthides(*self.hideskey()) + [h])

	def hidemenu(self, ev):
		"""the right button on the chart: Hide Portion, to pick a part to
		hide from there, Mark Time and Mark Price (in the menu of a pane of the multi-TF view, see
		panemenu), and those of the insets (see addinsetitems); on a handle, forget its time.
		True when taken"""
		v = self.view
		g = self.datageom
		if g is None or v.drawing is not None or v.tool != "select":
			return False
		i = self.hideat(v.mapToScene(ev.pos()))
		if i is not None:
			self.hideend(i)
			return True
		if (self.host or self).multion():
			return False
		m = QMenu(self)
		if not self.addchartitems(m, ev.pos()):
			m.deleteLater()
			return False
		(self.host or self).addinsetitems(m, self)
		self.hidectx = m	# for the tests
		m.exec(ev.globalPos())
		self.hidectx = None
		m.deleteLater()
		return True

	def addchartitems(self, m, at):
		"""put Hide Portion, Mark Time and Mark Price (see markat), and Show
		in Lower TFs on a candle (see showlower), first in menu m, when
		viewport point at is on the chart, off its drawings; whether it was"""
		v = self.view
		g = self.datageom
		q = v.mapToScene(at)
		if (g is None or self.datakey is None or v.drawing is not None or g.inplot(q.x(), q.y()) != "c"
				or v.itemAt(at) not in (None, v.pixitem)):
			return False
		first = m.actions()[0] if m.actions() else None
		for text, tip, fn in (
				("Hide Portion", "a click left or right of here picks the part of the chart to hide (a right click: none)",
					lambda: self.hidestart(q.x())),
				("Mark Time", "a vertical line here, across the chart, its time on the time axis",
					lambda: self.markat(q, "time")),
				("Mark Price", "a horizontal line here, across the chart, its price on the price axis",
					lambda: self.markat(q, "price")),
				("Show in Lower TFs", "the times of this candle shaded on the charts of lower time frames, "
					"till the next click", lambda: self.showlower(g.barat(q.x()), kept=True))):
			if text == "Show in Lower TFs" and g.barat(q.x()) is None:
				continue
			a = QAction(text, m)
			a.setToolTip(tip)
			a.triggered.connect(fn)
			m.insertAction(first, a)
		if first is not None:
			m.insertSeparator(first)
		return True

	def hidestart(self, x):
		"""pick the part to hide from scene x of the chart: the next click
		ends it, left or right of there (a right click or Esc: none)"""
		self.hiding = {"key": self.hideskey(), "x": x}
		self.showcuts((x, x))
		gesture.router().begin(self.view, self.hidepicking())

	def hidepicking(self):
		"""the gesture of hidestart: the part follows the mouse till a click"""
		ev = yield
		try:
			while self.hiding is not None:
				if gesture.iscancel(ev):
					return
				if ev is not None and ev.type() in gesture.MOUSE:
					x = self.view.mapToScene(gesture.at(ev)).x()
					if gesture.ispress(ev):
						self.hidepicked(x)
						return (yield from self.view.holdon(ev))
					self.showcuts((self.hiding["x"], x))
					ev = yield
				else:
					ev = yield gesture.PASS
			return gesture.AGAIN	# ended from elsewhere
		finally:
			if self.hiding is not None:
				self.hiding = None
				self.showcuts()

	def hidehandle(self, ev):
		"""a click on the handle of a part hidden, with the select tool,
		shows it again, or hides it again"""
		if not self.datamode or self.view.tool != "select" or not gesture.ispress(ev):
			return False
		i = self.hideat(self.view.mapToScene(gesture.at(ev)))
		if i is None:
			return False
		self.hidetoggle(i)
		return (yield from self.view.holdon(ev))

	def hidehover(self, ev):
		"""the mouse over the handle of a part hidden: the hand (after the
		view's own cursor, see charthover)"""
		if self.hideat(self.view.mapToScene(ev.position().toPoint())) is not None:
			self.view.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
