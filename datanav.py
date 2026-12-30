#
# Moving about a data chart: its view, axes, the margin and cut grips,
# panning, stepping (a part of MainWindow, mainwin.py).
#
import copy
from datetime import timedelta
import time
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
	QApplication, QToolTip
)
from shiboken6 import isValid
import indicators
import dataview

import mainwin as M

# the cursor over each grip that isn't dragged sideways
GRIPCURSORS = {name: Qt.CursorShape.PointingHandCursor for name in dataview.BUTTONS}
GRIPCURSORS["ind"] = Qt.CursorShape.OpenHandCursor

class DataNavMixin:
	"""moving about a data chart: its view, axes, the margin and cut grips, panning, stepping"""
	def pendinggeom(self, g):
		"""g with the view the chart is to show (scrolls not drawn yet included)"""
		cur = copy.copy(g)
		v = self.datazooms.get((*self.datakey, self.datashowntf))
		cur.top, cur.bot, cur.t0, cur.vt1 = v or g.whole
		cur.t1 = cur.vt1
		return cur

	def viewhours(self):
		"""the time (see Geom.when) in the middle of the data chart's view,
		None out of the data view"""
		g = self.datageom
		if not self.datamode or g is None or not g.ok or self.datakey is None:
			return None
		cur = self.pendinggeom(g)
		return cur.when(cur.X((cur.t0 + cur.vt1) / 2), cur.T)[0]

	QUIET = 1000	# ms without scrolls or drags before the indicators are run on where the chart went

	def datamoved(self):
		"""the chart is being scrolled, scaled or dragged: its indicators are
		drawn as they were, runs going on are stopped, and they are run
		again once it is quiet for QUIET ms"""
		self.datamoving = True
		indicators.cancel(self.data)	# this window's: those of the others go on (they were drawn again and again)
		t = getattr(self, "quiettimer", None)
		if t is None:
			t = self.quiettimer = QTimer(self)
			t.setSingleShot(True)
			t.timeout.connect(self.dataquiet)
		t.start(self.QUIET)

	def dataquiet(self):
		self.datamoving = False
		if self.datamode and self.datakey is not None and self.shownind():
			self.redrawdata()

	def setdataview(self, v):
		"""show view v (see Geom) of the data chart, soon: a burst of
		scrolls or pinches is drawn once"""
		key = (*self.datakey, self.datashowntf)
		if v == (self.datazooms.get(key)):	# held at the end of the days it has: more of them, if there are
			self.widen(v)
			return
		self.scrolledpast = True	# by hand: past its now, a pane's candles go on (see followednow)
		self.datamoved()
		if v is None:
			self.datazooms.pop(key, None)
		else:
			self.datazooms[key] = v
		self.followtime()
		if self.reanchor(v) or self.widen(v):
			return
		if getattr(self, "dataviewsoon", False):	# drawn when the last one is a moment old
			self.dataviewdirty = True
			return
		self.dataviewsoon, self.dataviewdirty = True, False
		self.showdata(self.datakey, force=True)
		QTimer.singleShot(15, self.dataviewnow)

	def dataviewnow(self):
		if not isValid(self):
			return
		self.dataviewsoon = False
		if self.dataviewdirty and self.datamode and self.datakey is not None:
			self.dataviewdirty = False
			self.showdata(self.datakey, force=True)

	def dataaxis(self, ev):
		"""a scroll on the price or time axis of a data chart, or by its
		edges, scales it there; elsewhere (its center too) it scrolls the
		chart, and with shift it zooms; a double click on an axis shows all of it
		again; True when taken"""
		g = self.datageom
		if not self.datamode or g is None or self.datakey is None or self.adjuster is not None or not self.view.hasimage():
			return False
		q = self.view.mapToScene(ev.position().toPoint())
		if ev.type() == QEvent.Type.Wheel:
			if self.view.scaler is not None:
				return False
			axis = self.wheelzone(g, q)
			if axis is None:
				return False
			if self.view.mode != "fit":	# the axes stay in the window
				self.view.fit()
				q = self.view.mapToScene(ev.position().toPoint())
			ad, pd = ev.angleDelta(), ev.pixelDelta()
			if ev.modifiers() & Qt.KeyboardModifier.ShiftModifier:	# zoom on both, around the mouse, anywhere
				axis = "z"
			if axis == "s":
				s = self.view.transform().m11() or 1
				dx, dy = (pd.x(), pd.y()) if not pd.isNull() else (ad.x() / 3, ad.y() / 3)
				if not dx and not dy:
					return True
				cur = self.pendinggeom(g)
				dt = cur.drawnby(-dx / s / g.pw * cur.drawnspan())
				dp = dy / s / g.ph * (cur.top - cur.bot)
				if dx and time.monotonic() < getattr(self, "edgequiet", 0):
					return True	# the rest of the scroll that went to another chart
				if dx and not cur.segs and cur.atedge(dt) and abs(dx) >= abs(dy) and self.edgepush(dx, cur):
					return True
				self.setdataview(cur.panned(dt, dp))
				return True
			dy = ad.y() or ad.x()
			if not dy:
				return True
			f = 0.85 ** (dy / 120)
			at, price = g.t(min(q.x(), g.X(g.vt1))), g.price(q.y())	# where the mouse is, as drawn
			cur = self.pendinggeom(g)
			if axis == "z":
				self.setdataview(cur.zoomedat(at, price, f))
			else:
				self.setdataview(cur.zoomed(axis, price if axis == "p" else at, f))
			return True
		else:	# the whole of that axis again
			axis = g.inplot(q.x(), q.y())
			if axis not in ("p", "t"):
				return False
			v = g.view()
			if v is None:
				return True
			w = g.whole
			v = (w[0], w[1], v[2], v[3]) if axis == "p" else (v[0], v[1], w[2], w[3])
			if v == w:
				v = None
		if v == g.view():
			return True
		key = (*self.datakey, self.datashowntf)
		if v is None:
			self.datazooms.pop(key, None)
		else:
			self.datazooms[key] = v
		self.showdata(self.datakey, force=True)
		return True

	def marginshare(self):
		"""the share of a data chart's width kept right of the last candle,
		as set by dragging its grip, or None to keep what indicators need"""
		v = M.settings().value("datamargin", None)
		try:
			return None if v in (None, "", "auto") else float(v)
		except (TypeError, ValueError):
			return None

	def setmarginshare(self, share):
		"""set it (None: as the indicators need) and draw the data charts again"""
		if share is None:
			M.settings().remove("datamargin")
		else:
			M.settings().setValue("datamargin", round(min(max(float(share), 0.0), dataview.MAXSHARE), 4))

	def ongrip(self, ev):
		"""whether the mouse of ev is on the margin's grip of the data chart"""
		g = self.datageom
		if not self.datamode or g is None or not self.view.hasimage():
			return False
		q = self.view.mapToScene(ev.position().toPoint())
		y0 = g.T + g.ph
		return abs(q.x() - dataview.gripx(g)) <= dataview.GRIP + 3 and y0 - 2 <= q.y() <= y0 + dataview.GRIP * 1.4 + 6

	def buttonunder(self, ev):
		"""the button of the data chart under the mouse of ev (see
		dataview.BUTTONS), or None"""
		g = self.datageom
		if not self.datamode or g is None or not self.view.hasimage():
			return None
		q = self.view.mapToScene(ev.position().toPoint())
		for name in dataview.BUTTONS:
			if dataview.buttonrect(g, name).adjusted(-1, -1, 1, 1).contains(q):
				return name
		return None

	def pressbutton(self, name):
		"""move or scale the chart as button name does (see
		dataview.BUTTONS): to its last candles, up or down to those shown, its
		prices scaled to them, or its times to a week, two sessions or one"""
		g = self.datageom
		if g is None or self.datakey is None:
			return
		v = getattr(g, dataview.BUTTONS[name])()
		if v is None:
			return
		self.datazooms[(*self.datakey, self.datashowntf)] = v
		self.datamoved()
		self.showdata(self.datakey, force=True)

	def onkey(self, ev, rectof):
		"""whether the mouse of ev is on a key in the title of the data
		chart, rectof(its Geom) (see dataview.paintitle)"""
		g = self.datageom
		if not self.datamode or g is None or not self.view.hasimage():
			return False
		r = rectof(g)
		return r is not None and r.adjusted(-1, -1, 1, 1).contains(self.view.mapToScene(ev.position().toPoint()))

	def onindkey(self, ev):
		"""whether the mouse of ev is on the key of the indicators in the
		title of the data chart (see dataview.paintindkey)"""
		return self.onkey(ev, dataview.indkeyrect)

	def tfkeyclick(self, ev):
		"""the key of the time frame in the title: a click shows the time
		frames under it, to pick another (see tfaction). True when taken"""
		t = ev.type()
		if t not in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick, QEvent.Type.MouseButtonRelease):
			return False
		if not self.onkey(ev, dataview.tfkeyrect):
			return False
		if t == QEvent.Type.MouseButtonPress and ev.button() == Qt.MouseButton.LeftButton:
			a = self.tfaction(self.view)
			if a is not None:
				r = dataview.tfkeyrect(self.datageom)
				self.popup(a.menu(), self.view.viewport().mapToGlobal(self.view.mapFromScene(r.bottomLeft())))
		return True

	def popup(self, m, at):
		"""menu m shown at global point at, till something is picked (the tests put their own)"""
		m.exec(at)

	def indkeydrag(self, ev):
		"""the key of the indicators in the title: a click shows their menu
		under it, a drag takes them, with their settings, to another chart
		(see dragindicators). True when taken"""
		t = ev.type()
		if t in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick) and self.onindkey(ev):
			if ev.button() == Qt.MouseButton.LeftButton:
				self.indpress = ev.position().toPoint()
			return True
		at = getattr(self, "indpress", None)
		if at is None:
			return False
		if t == QEvent.Type.MouseMove:
			if (ev.position().toPoint() - at).manhattanLength() >= QApplication.startDragDistance():
				self.indpress = None
				self.showhot(None)
				self.dragindicators()
			return True
		if t == QEvent.Type.MouseButtonRelease:
			self.indpress = None
			r = dataview.indkeyrect(self.datageom)
			if r is not None:
				self.indkeypopup(self.view.viewport().mapToGlobal(self.view.mapFromScene(r.bottomLeft())))
		return True

	def gripunder(self, ev):
		"""the grip of the data chart under the mouse of ev (see
		dataview.GRIPLOOKS), None when none is"""
		if self.onindkey(ev):
			return "ind"
		if self.onkey(ev, dataview.tfkeyrect):
			return "tf"
		if self.oncut(ev):
			return "cut"
		if self.ongrip(ev):
			return "margin"
		return self.buttonunder(ev)

	def showhot(self, name):
		"""grip name shown under the mouse, a cursor to drag it, or none"""
		it = self.view.pixitem
		if isinstance(it, dataview.ChartItem):
			if name != it.hot:
				vp = self.view.viewport()
				if name is None:
					QToolTip.hideText()
				else:
					QToolTip.showText(QCursor.pos(), dataview.GRIPTIPS[name], vp)
			it.sethot(name)
		over = name is not None
		if over != getattr(self, "gripcursor", False):
			self.gripcursor = over
			if over:
				shape = GRIPCURSORS.get(name, Qt.CursorShape.SizeHorCursor)
				self.view.viewport().setCursor(shape)
			else:
				self.view.viewport().unsetCursor()

	def oncut(self, ev):
		"""whether the mouse of ev is on the grip at the top of the data
		chart that sets the indicators' last candle"""
		g = self.datageom
		if not self.datamode or g is None or not self.view.hasimage():
			return False
		q = self.view.mapToScene(ev.position().toPoint())
		x = g.cutx()
		return x is not None and abs(q.x() - x) <= dataview.GRIP + 3 and g.T - dataview.GRIP * 1.4 - 6 <= q.y() <= g.T + 2

	def cutdrag(self, ev):
		"""dragging the grip at the top of the chart sets the last candle the
		indicators run on (they draw as they were then); a double click puts
		it back at the last candle. True when taken"""
		t = ev.type()
		c = getattr(self, "cutting", None)
		if t == QEvent.Type.MouseButtonDblClick and self.oncut(ev):
			self.cutting = None
			host = self.host or self
			if host.multion():	# the indicators back at this pane's last candle
				self.indcuts[self.datakey] = self.multinow()
				self.showdata(self.datakey, force=True)
				host.multititles()
				return True
			self.indcuts.pop(self.datakey, None)
			self.showdata(self.datakey, force=True)
			return True
		if t == QEvent.Type.MouseButtonPress:
			if ev.button() == Qt.MouseButton.LeftButton and self.view.tool == "select" and self.oncut(ev):
				self.cutting = {"g": self.datageom, "key": self.datakey, "timer": False}
				return True
			return False
		if c is None:
			return False
		if t == QEvent.Type.MouseMove:
			g = c["g"]
			x = self.view.mapToScene(ev.position().toPoint()).x()
			if (self.host or self).multion() and x > g.X(g.vt1) and self.pullcandles(c, g, x):
				return True
			cut = g.cutat(x)
			if cut is None and (self.host or self).multion() and g.lastend():	# a pane's now: up to its last candle
				cut = int(g.lastend())
			if cut is None:
				self.indcuts.pop(c["key"], None)
			else:
				self.indcuts[c["key"]] = cut
				if (self.host or self).multion() and cut > (self.candleends.get(c["key"]) or 0):	# past the now: more candles
					self.candleends[c["key"]] = cut
			if not c["timer"]:
				c["timer"] = True
				QTimer.singleShot(30, self.cutapply)
			return True
		if t == QEvent.Type.MouseButtonRelease:
			self.cutting = None
			host = self.host or self
			if host.multion():	# this pane's indicators (and its now, if dragged past it): the others stay where they are
				if self.indcuts.get(c["key"]) is None:
					self.indcuts[c["key"]] = int(c["g"].lastend() or host.multiend)
				if self.datakey == c["key"]:
					self.showdata(self.datakey, force=True)
				host.multititles()
				return True
			if self.datakey == c["key"]:
				self.showdata(self.datakey, force=True)
			return True
		return False

	def pullcandles(self, c, g, x):
		"""the cut grip of a pane of the multi-TF view dragged into its
		margin, to x of geometry g (the pane's when the drag started): the
		candles up to there are drawn, the view stretched to end at them
		(its now at the grip again); True when there were more"""
		import numpy as np
		if g.utcs is None or not len(g.utcs):
			return False
		tt = (g.bars[0] - g.bars[5]) / g.unit
		k = int(np.searchsorted(tt, g.t(x), "right")) - 1
		if k < 0:
			return False
		end = int(g.utcs[k]) + g.tf * 60
		was = self.multinow() or 0
		if end <= was and self.candleends.get(c["key"]) == end:
			return True
		end = max(end, int(g.lastend() or end))
		self.candleends[c["key"]] = end
		self.indcuts[c["key"]] = end
		key = (*c["key"], self.datashowntf)
		self.datazooms[key] = (g.top, g.bot, g.t0, max(g.vt1, g.tx(end)))
		if not c["timer"]:
			c["timer"] = True
			QTimer.singleShot(30, self.cutapply)
		return True

	def cutapply(self):
		c = getattr(self, "cutting", None)
		if c is None:
			return
		c["timer"] = False
		if self.datakey == c["key"]:
			self.datamoved()	# the indicators run again once it stops
			self.showdata(self.datakey, force=True)

	def margindrag(self, ev):
		"""dragging the grip on the time axis sets the room right of the last
		candle, as a share of the chart's width; a double click on it gives
		it back to the indicators. True when taken"""
		if self.cutdrag(ev) or self.indkeydrag(ev) or self.tfkeyclick(ev):
			return True
		t = ev.type()
		m = getattr(self, "gripping", None)
		if t == QEvent.Type.MouseButtonDblClick and self.ongrip(ev):
			self.gripping = None
			self.setmarginshare(None)
			self.redrawall()
			return True
		b = self.buttonunder(ev) if t in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick) else None
		if b is not None:
			if ev.button() == Qt.MouseButton.LeftButton:
				self.buttonheld = True
				self.pressbutton(b)
			return True
		if getattr(self, "buttonheld", False):	# the click taken: its moves and release too
			if t == QEvent.Type.MouseButtonRelease:
				self.buttonheld = False
			return True
		if t == QEvent.Type.MouseButtonPress:
			if ev.button() == Qt.MouseButton.LeftButton and self.view.tool == "select" and self.ongrip(ev):
				self.gripping = {"g": self.datageom, "share": None, "timer": False}
				return True
			return False
		if t == QEvent.Type.MouseMove:
			if m is None:
				self.showhot(self.gripunder(ev) if not ev.buttons() else None)
				return False
			g = m["g"]
			x = self.view.mapToScene(ev.position().toPoint()).x()
			m["share"] = min(max((g.L + g.pw - x) / g.pw, 0.0), dataview.MAXSHARE)
			if not m["timer"]:
				m["timer"] = True
				QTimer.singleShot(30, self.gripapply)
			return True
		if t == QEvent.Type.MouseButtonRelease and m is not None:
			self.gripping = None
			if m["share"] is not None:
				self.setmarginshare(m["share"])
				self.redrawall()
			return True
		return False

	def gripapply(self):
		m = getattr(self, "gripping", None)
		if m is None:
			return
		m["timer"] = False
		if m["share"] is not None:
			self.setmarginshare(m["share"])
			self.datamoved()
			self.showdata(self.datakey, force=True)

	def redrawall(self):
		"""draw the data charts of every window again, and of their panes"""
		for w in QApplication.topLevelWidgets():
			if isinstance(w, M.MainWindow) and w.datamode and w.datakey is not None:
				w.showdata(w.datakey, force=True)
				for p in (list(w.panes.values()) if w.multion() else []) + w.insetwins():
					if p.datakey is not None:
						p.showdata(p.datakey, force=True)

	HOLD = 450	# ms the mouse is held down still on a candle for its popup

	def candlehold(self, ev):
		"""holding the mouse down still on a candle of a data chart shows a
		popup with its prices and its ranges (see dataview.candletext),
		until it is let go"""
		t = ev.type()
		h = getattr(self, "holding", None)
		if t == QEvent.Type.MouseButtonPress:
			self.holding = None
			g = self.datageom
			if (not self.datamode or g is None or not g.ok or ev.button() != Qt.MouseButton.LeftButton
					or self.view.tool != "select" or self.adjuster is not None or not self.view.hasimage()):
				return
			at = ev.position().toPoint()
			q = self.view.mapToScene(at)
			if (g.inplot(q.x(), q.y()) != "c" or self.view.itemAt(at) not in (None, self.view.pixitem)
					or self.view.handleat(at, grab=True) is not None):	# a drawing's point: it is reshaped
				return
			h = self.holding = {"at": QPointF(ev.position()), "g": g, "x": q.x(), "shown": False}
			timer = QTimer(self)
			timer.setSingleShot(True)
			timer.timeout.connect(lambda h=h: self.candlepopup(h))
			timer.start(self.HOLD)
			h["timer"] = timer
			return
		if h is None:
			return
		if t == QEvent.Type.MouseMove and (ev.position() - h["at"]).manhattanLength() <= 4:
			return
		h["timer"].stop()
		h["timer"].deleteLater()
		self.holding = None
		if h["shown"]:
			QToolTip.hideText()
			self.candletip = None

	def candlepopup(self, h):
		"""the popup of the candle held down on (see candlehold)"""
		if getattr(self, "holding", None) is not h or not isValid(self):
			return
		g = h["g"]
		k = g.barat(h["x"])
		if k is None or g is not self.datageom:
			return
		import dataview
		h["shown"] = True
		self.candletip = dataview.candletext(g, k)	# for the tests
		vp = self.view.viewport()
		QToolTip.showText(vp.mapToGlobal(h["at"].toPoint()) + QPoint(14, -10), self.candletip, vp)

	SCROLLSLACK = 8	# pixels the image may scroll and still be taken as fitting the view

	def datapan(self, ev):
		"""dragging a data chart scaled on its axes moves it over its data,
		in the directions the image itself can't be scrolled; True when taken"""
		t = ev.type()
		if self.datamode and self.margindrag(ev):
			return True
		if t == QEvent.Type.MouseButtonPress:
			self.panning = None
			g = self.datageom
			if (not self.datamode or g is None or (g.view() is None and not g.segs) or ev.button() != Qt.MouseButton.LeftButton
					or self.view.tool != "select" or self.adjuster is not None):
				return False
			at = ev.position().toPoint()
			q = self.view.mapToScene(at)
			if (g.inplot(q.x(), q.y()) != "c" or self.view.itemAt(at) not in (None, self.view.pixitem)
					or self.view.handleat(at, grab=True) is not None):	# a drawing's point: the drag reshapes it till let go
				return False
			self.panning = {"at": QPointF(at), "g": g, "key": (*self.datakey, self.datashowntf), "on": False, "view": None}
			return False	# the view sees the press, and the release
		p = self.panning
		if p is None:
			return False
		if t == QEvent.Type.MouseButtonRelease:
			self.panning = None
			return False
		if not ev.buttons() & Qt.MouseButton.LeftButton:
			self.panning = None
			return False
		p["last"] = QPointF(ev.position())
		d = ev.position() - p["at"]
		if not p["on"]:
			if abs(d.x()) + abs(d.y()) < 4:
				return False
			p["on"] = True
		inc = ev.position() - p.get("prev", p["at"])
		p["prev"] = QPointF(ev.position())
		g, s = p["g"], self.view.transform().m11() or 1
		h, v = self.view.horizontalScrollBar(), self.view.verticalScrollBar()
		def stuck(bar, step):
			"""the image can't scroll that way (or only by a few pixels): the data moves"""
			return (bar.maximum() - bar.minimum() <= self.SCROLLSLACK or (step > 0 and bar.value() <= bar.minimum())
				or (step < 0 and bar.value() >= bar.maximum()))
		acc = p.get("acc", QPointF(0, 0)) + QPointF(inc.x() if stuck(h, inc.x()) else 0, inc.y() if stuck(v, inc.y()) else 0)
		p["acc"] = acc
		dx, dy = acc.x() / s, acc.y() / s
		if not dx and not dy:
			return False
		if (inc.x() and not stuck(h, inc.x())) or (inc.y() and not stuck(v, inc.y())):
			return False	# the image scrolls first, as far as it goes
		dt = g.drawnby(-dx / g.slot() * g.cw)
		dp = dy / g.ph * (g.top - g.bot)
		w0, w1 = g.whole[2], g.whole[3]
		past = max(w0 - (g.t0 + dt), (g.vt1 + dt) - w1, 0) / (g.t1 - g.t0) * g.pw * s	# pixels dragged past its start or end
		if not g.segs and past >= self.EDGEPUSH and abs(d.x()) >= abs(d.y()) and self.toneighbour(-1 if dt < 0 else 1, self.pendinggeom(g)):
			self.panning = None
			return True
		p["view"] = g.panned(dt, dp)
		if not p.get("timer"):
			p["timer"] = True
			QTimer.singleShot(30, self.panapply)
		return True

	def panapply(self):
		"""show the chart where the drag took it"""
		p = self.panning
		if p is None:
			return
		p["timer"] = False
		v, key = p["view"], p["key"]
		if key != (*self.datakey, self.datashowntf) if self.datakey else True:
			return
		self.datamoved()
		if v is None:
			self.datazooms.pop(key, None)
		else:
			self.datazooms[key] = v
		self.followtime()
		if self.reanchor(v) or self.widen(v):	# on into the day or week around, or more days: the drag goes on from there
			p.update(g=self.datageom, key=(*self.datakey, self.datashowntf), at=p.get("last", p["at"]), view=None,
				prev=p.get("last", p["at"]), acc=QPointF(0, 0))
			return
		self.showdata(self.datakey, force=True)

	def datastep(self, delta=None, last=None, week=False):
		"""move in the data view: delta rows, to the first or last, or
		between a day and its week"""
		keys = self.datapanel.keys()
		if not keys:
			return
		k = self.datakey
		if last is not None:
			to = keys[-1] if last else keys[0]
		elif week:
			if k is None:
				return
			if k[0] == "d":
				to = ("w", k[1] - timedelta(days=k[1].weekday()))
			else:
				days = [x for x in keys if x[0] == "d" and k[1] <= x[1] < k[1] + timedelta(days=7)]
				to = days[0] if days else None
		else:
			i = keys.index(k) + delta if k in keys else 0
			to = keys[i] if 0 <= i < len(keys) else None
		if to in keys:
			self.pickdata(to)

	def navigate(self, what):
		{"prev": lambda: self.step(-1), "next": lambda: self.step(1),
			"first": lambda: self.jump(False), "last": lambda: self.jump(True),
			"week": self.toggleweek, "up": lambda: self.climb(True), "down": lambda: self.climb(False),
			"indicators": lambda: self.setindshown(not self.isindshown())}[what]()
