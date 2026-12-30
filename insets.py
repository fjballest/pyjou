#
# Graph In Graph: charts of higher time frames inset on the data chart of
# a window, each in a rectangle of it, on top. A right click on the
# chart, Insert HTF Graph, a drag for its rectangle and the time frame
# picked put one there; it is a chart of its own (a MainWindow, as the
# panes of the multi-TF view are, see PanesMixin.mkhosted), put to end at
# the now of the chart and kept in sync with it as those panes are. It is
# in the captures made of the chart. Its right button changes its time
# frame, moves it or removes it. A part of MainWindow, mainwin.py.
#
from PySide6.QtCore import QEvent, QPoint, QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QPainter
from PySide6.QtWidgets import QFrame, QMenu, QRubberBand, QVBoxLayout
from shiboken6 import isValid

from util import look
import m15

INSETFRAME = f"QFrame#inset {{ border: 2px solid {look.ACCENT}; background: white; }}"
INSETEDGE = 2	# pixels of the frame around the chart of an inset
INSETMIN = 300 + 2 * INSETEDGE	# pixels each way an inset takes at least (a chart is never smaller, see Geom)
INSETCLICK = 8	# pixels a drag takes at least to be a rectangle, not a click
INSETMOUSE = (QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove, QEvent.Type.MouseButtonRelease,
	QEvent.Type.MouseButtonDblClick, QEvent.Type.ContextMenu)

def fitrect(r, area, least):
	"""rectangle r (QRect) grown to least each way, keeping its corner
	where the drag started (its top left), and moved into area"""
	w, h = max(r.width(), least), max(r.height(), least)
	w, h = min(w, area.width()), min(h, area.height())
	x = min(max(r.x(), area.left()), area.left() + area.width() - w)
	y = min(max(r.y(), area.top()), area.top() + area.height() - h)
	return QRect(x, y, w, h)

class InsetsMixin:
	"""charts of higher time frames inset on the data chart (Graph In Graph)"""
	def insetwins(self):
		"""the charts inset on the data chart of this window (or of the one
		this inset is in)"""
		host = self.host or self
		return [w for w in getattr(host, "insets", []) if isValid(w)]

	def isinset(self):
		return self.host is not None and self in self.host.insetwins()

	def insettfs(self):
		"""the time frames an inset on the chart shown can take: those
		above its own with data"""
		import multitf
		tfs = set(getattr(self, "tftfs", None) or []) | set(multitf.tfs()) | set(m15.PERIODS)
		return sorted(t for t in tfs if t > self.datashowntf and self.hasdatatf(t))

	def caninset(self):
		"""whether a chart can be inset on the one shown: a day or week of a
		window of its own (not the multi-TF view)"""
		return (self.host is None and self.datamode and not self.multion() and self.datakey is not None
			and self.datakey[0] in ("d", "w") and bool(self.insettfs()))

	def addinsetitems(self, m, w):
		"""the items of the insets in menu m of a right click on chart w:
		Insert HTF Graph on the chart of this window, and on an inset its
		time frame, Move or Resize and Remove; whether there were any"""
		items = []
		if w is self and self.caninset():
			items.append(("Insert HTF Graph", "drag a rectangle on the chart for a chart of a higher time frame "
				"there, on top, kept in sync with it", lambda: self.insetstart()))
		if w in self.insetwins():
			items += [("Move or Resize HTF Graph", "drag the rectangle it goes to", lambda: self.insetstart(w)),
				("Remove HTF Graph", "take this chart away", lambda: self.dropinset(w))]
		if not items:
			return False
		if m.actions():
			m.addSeparator()
		if w in self.insetwins():
			sub = m.addMenu("HTF Graph Time Frame")
			for t in self.insettfs():
				a = sub.addAction(m15.tfname(t))
				a.setCheckable(True)
				a.setChecked(t == w.datatf)
				a.triggered.connect(lambda _=False, t=t: self.setinsettf(w, t))
		for text, tip, fn in items:
			a = QAction(text, m)
			a.setToolTip(tip)
			a.triggered.connect(fn)
			m.addAction(a)
		return True

	def insetstart(self, w=None):
		"""drag the rectangle of a new inset (or of inset w, moved or resized)"""
		self.insetpick = {"from": None, "inset": w, "band": QRubberBand(QRubberBand.Shape.Rectangle, self.view.viewport())}
		self.view.viewport().setCursor(Qt.CursorShape.CrossCursor)
		self.statusBar().showMessage("Drag the rectangle for the HTF graph (a right click cancels)")

	def insetend(self):
		pick, self.insetpick = self.insetpick, None
		if pick is not None:
			pick["band"].hide()
			pick["band"].deleteLater()
		self.view.viewport().unsetCursor()
		self.statusBar().clearMessage()

	def insetmouse(self, ev):
		"""the mouse on the chart while the rectangle of an inset is dragged
		(see insetstart): taken"""
		pick = self.insetpick
		t = ev.type()
		if t == QEvent.Type.ContextMenu:
			self.insetend()
			return True
		at = ev.position().toPoint()
		if t in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick):
			if ev.button() != Qt.MouseButton.LeftButton:
				self.insetend()
				self.eatmenu = ev.button() == Qt.MouseButton.RightButton	# its menu too (see hidemouse)
				return True
			pick["from"] = at
			pick["band"].setGeometry(QRect(at, QSize()))
			pick["band"].show()
			return True
		if pick["from"] is None:
			return True
		r = QRect(pick["from"], at).normalized()
		if t == QEvent.Type.MouseMove:
			pick["band"].setGeometry(r)
			return True
		w, gpos = pick["inset"], ev.globalPosition().toPoint()
		self.insetend()
		if r.width() < INSETCLICK or r.height() < INSETCLICK:
			return True
		r = fitrect(r, self.view.viewport().rect(), INSETMIN)
		QTimer.singleShot(0, lambda: self.insetpicked(r, w, gpos))	# after the release
		return True

	def insetpicked(self, r, w, gpos):
		"""rectangle r of the viewport picked for inset w (moved), or for a
		new one, its time frame picked now at global point gpos"""
		if w is not None:
			if isValid(w):
				self.placeinset(w, r)
			return
		tfs = self.insettfs()
		if not tfs:
			return
		m = QMenu(self)
		m.setToolTipsVisible(True)
		for t in tfs:
			a = m.addAction(m15.tfname(t))
			a.triggered.connect(lambda _=False, t=t: self.mkinset(r, t))
		self.insetmenu = m	# for the tests
		m.exec(gpos)
		self.insetmenu = None
		m.deleteLater()

	def mkinset(self, r, tf):
		"""a chart of tf inset in rectangle r of the viewport of the chart"""
		p = self.mkhosted(tf)
		f = QFrame(self.view)
		f.setObjectName("inset")
		f.setStyleSheet(INSETFRAME)
		fl = QVBoxLayout(f)
		fl.setContentsMargins(INSETEDGE, INSETEDGE, INSETEDGE, INSETEDGE)
		fl.addWidget(p)
		p.insetframe = f
		if not hasattr(self, "insets"):
			self.insets = []
		self.insets.append(p)
		self.placeinset(p, r)
		f.show()
		self.aligninset(p)
		return p

	def placeinset(self, w, r=None):
		"""inset w put in rectangle r of the viewport (kept as parts of it),
		or where it was, in the viewport as it is now"""
		vp = self.view.viewport()
		W, H = max(vp.width(), 1), max(vp.height(), 1)
		if r is not None:
			w.insetrect = (r.x() / W, r.y() / H, r.width() / W, r.height() / H)
		x, y, rw, rh = w.insetrect
		r = fitrect(QRect(round(x * W), round(y * H), round(rw * W), round(rh * H)), vp.rect(), INSETMIN)
		w.insetframe.setGeometry(r.translated(vp.pos()))
		w.insetframe.raise_()

	def placeinsets(self):
		for w in self.insetwins():
			self.placeinset(w)

	def setinsettf(self, w, tf):
		if tf != w.datatf:
			w.datatf = tf
			self.aligninset(w)

	def aligninset(self, w):
		"""inset w to its chart up to the now of the one shown (see
		multiendof), as a pane of the multi-TF view is; hidden on charts
		that are not of a day or week"""
		key = self.datakey
		if key is None or key[0] not in ("d", "w"):
			w.insetframe.hide()
			return
		w.insetframe.show()
		end = self.multiendof(key)
		if end is None:
			return
		week = key[1] if key[0] == "w" else None
		self.alignpane(w, end, getattr(self, "tradeshown", None), self.getlow(), week)
		w.titlelabel.hide()

	def aligninsets(self):
		for w in self.insetwins():
			self.aligninset(w)

	def dropinset(self, w):
		self.insets = [x for x in self.insetwins() if x is not w]
		if isValid(w):
			w.insetframe.hide()
			w.insetframe.deleteLater()

	def dropinsets(self):
		"""the insets gone (another journal, new data, the captures, the multi-TF view)"""
		for w in self.insetwins():
			self.dropinset(w)

	def insetsimage(self, img):
		"""image img of the chart (its pixels those of the scene) with the
		insets on this one (none on a pane or an inset) drawn on it where
		they are, as they are shown: for the captures and Copy Image"""
		wins = [w for w in self.insets if isValid(w) and w.insetframe.isVisible()]
		if not wins:
			return img
		img = img.copy()
		vp = self.view.viewport()
		with QPainter(img) as p:
			for w in wins:
				r = w.insetframe.geometry().translated(-vp.pos())
				a, b = self.view.mapToScene(r.topLeft()), self.view.mapToScene(r.bottomRight() + QPoint(1, 1))
				p.drawPixmap(QRectF(a, b), w.insetframe.grab(), QRectF())
		return img
