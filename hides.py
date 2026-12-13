#
# Times hidden on a data chart: a right click on it, Hide Portion, and a
# click left or right of there cut that part out of the drawing (the
# indicators still see all of it): what is right of it is drawn right
# after what is left of it, with a dashed line where it was. Its handle
# on the time axis hides it or shows it again (a click), or forgets it (a
# right click, or Del with the mouse on it). Each chart, in each time
# frame, has its own, for as long as the window is open (a part of
# MainWindow, mainwin.py).
#
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QAction, QCursor
from PySide6.QtWidgets import QMenu

import numpy as np

import dataview

MINPICK = 3	# pixels of the chart a part to hide takes at least

def hiddentimes(hides, g):
	"""the times of chart g of hides [[s0, s1, hidden]] (UTC seconds) that
	are hidden, as Geom.hides wants them: [(t0, t1)], sorted, apart"""
	got = []
	for a, b in sorted((g.tx(s0), g.tx(s1)) for s0, s1, on in hides if on):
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

	def chartcuts(self):
		"""the times of the chart shown hidden, or that can be: [(t0, t1, hidden)]"""
		g = self.datageom
		if g is None or self.datakey is None:
			return []
		return [(g.tx(s0), g.tx(s1), on) for s0, s1, on in self.datahides.get(self.hideskey(), [])]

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
		h = self.datahides[self.hideskey()][i]
		h[2] = not h[2]
		self.showdata(self.datakey, force=True)

	def hideend(self, i):
		"""forget time i of the chart shown: drawn as always again"""
		hs = self.datahides[self.hideskey()]
		del hs[i]
		if not hs:
			del self.datahides[self.hideskey()]
		self.showdata(self.datakey, force=True)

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
		self.datahides.setdefault(self.hideskey(), []).append([g.utcat(a), g.utcat(b), True])
		self.showdata(self.datakey, force=True)

	def hidemenu(self, ev):
		"""the right button on the chart: Hide Portion, to pick a part to
		hide from there, Mark Time and Mark Price (in the menu of a pane of the multi-TF view, see
		panemenu); on a handle, forget its time. True when taken"""
		v = self.view
		g = self.datageom
		if g is None or v.nomenu or v.drawing is not None or v.tool != "select":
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
		self.hidectx = m	# for the tests
		m.exec(ev.globalPos())
		self.hidectx = None
		m.deleteLater()
		return True

	def addchartitems(self, m, at):
		"""put Hide Portion, Mark Time and Mark Price (see markat) first in
		menu m, when viewport point at is on the chart, off its drawings;
		whether it was"""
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
					lambda: self.markat(q, "price"))):
			a = QAction(text, m)
			a.setToolTip(tip)
			a.triggered.connect(fn)
			m.insertAction(first, a)
		if first is not None:
			m.insertSeparator(first)
		return True

	def hidestart(self, x):
		"""pick the part to hide from scene x of the chart: the next click ends it"""
		self.hiding = {"key": self.hideskey(), "x": x}
		self.showcuts((x, x))

	def hidemouse(self, ev):
		"""the mouse on a data chart, for its hidden times: the second click
		of a part to hide, a click on a handle. True when taken"""
		t = ev.type()
		if t == QEvent.Type.ContextMenu:
			if getattr(self, "eatmenu", False):
				self.eatmenu = False
				return True
			if self.hiding is not None:	# a right click: no part hidden
				self.hiding = None
				self.showcuts()
				return True
			return self.hidemenu(ev)
		q = self.view.mapToScene(ev.position().toPoint())
		if self.hiding is not None:
			if t == QEvent.Type.MouseMove:
				self.showcuts((self.hiding["x"], q.x()))
				return False
			if t in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick):
				if ev.button() == Qt.MouseButton.LeftButton:
					self.hidepicked(q.x())
				else:
					self.hiding = None
					self.eatmenu = ev.button() == Qt.MouseButton.RightButton
					self.showcuts()
				self.hideheld = True
				return True
		if getattr(self, "hideheld", False):	# the click taken: its moves and release too
			if t == QEvent.Type.MouseButtonRelease:
				self.hideheld = False
			return True
		if t in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick) and ev.button() == Qt.MouseButton.LeftButton:
			i = self.hideat(q)
			if i is not None and self.view.tool == "select":
				self.hideheld = True
				self.hidetoggle(i)
				return True
		if t == QEvent.Type.MouseMove and not ev.buttons():
			over = self.hideat(q) is not None
			if over != getattr(self, "hidecursor", False):
				self.hidecursor = over
				if over:
					self.view.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
				else:
					self.view.viewport().unsetCursor()
		return False
