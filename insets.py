#
# Graph In Graph: charts of higher time frames inset on the data chart of
# a window, each in a rectangle of it, on top. A right click on the
# chart, Insert HTF Graph, a drag for its rectangle and the time frame
# picked put one there; it is a chart of its own (a MainWindow, as the
# panes of the multi-TF view are, see PanesMixin.mkhosted), put to end at
# the now of the chart and kept in sync with it as those panes are. Only
# its plot shows, its axes and title cut away (InsetFrame); a tag says its
# time frame (a click picks another). Its border moves it, its corner
# resizes it, its × removes it; inside, the mouse works on its chart as
# on any other. It is in the captures made of the chart. A part of
# MainWindow, mainwin.py.
#
from PySide6.QtCore import QEvent, QPoint, QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QCursor, QPainter
from PySide6.QtWidgets import QFrame, QMenu, QRubberBand, QToolButton, QWidget
from shiboken6 import isValid

from util import gesture, look
import dataview
import m15

INSETEDGE = 5	# pixels of the border of an inset: a drag on it moves it
INSETFRAME = f"QFrame#inset {{ border: {INSETEDGE}px solid {look.ACCENT}; background: white; }}"
INSETCORNER = 16	# pixels from its bottom right corner a drag resizes it
INSETTAG = ("QToolButton { background: rgba(255, 255, 255, 220); border: 1px solid #9aa3b0; border-radius: 3px;"
	" padding: 0px 4px; font-weight: bold; }")
# the plot of an inset takes at least what a chart less its axes and title
# is when it is as small as a chart can be (300 pixels each way, see Geom)
INSETMINW = 300 - dataview.PLOTMARGINS[0] - dataview.PLOTMARGINS[1] + 2 * INSETEDGE
INSETMINH = 300 - dataview.PLOTMARGINS[2] - dataview.PLOTMARGINS[3] + 2 * INSETEDGE
FITTRIES = 4	# times an inset puts its chart again, drawn at its new size, till its plot fills it
INSETCLICK = 8	# pixels a drag takes at least to be a rectangle, not a click

def fitrect(r, area, minw, minh):
	"""rectangle r (QRect) grown to minw by minh at least, keeping its
	corner where the drag started (its top left), and moved into area"""
	w, h = min(max(r.width(), minw), area.width()), min(max(r.height(), minh), area.height())
	x = min(max(r.x(), area.left()), area.left() + area.width() - w)
	y = min(max(r.y(), area.top()), area.top() + area.height() - h)
	return QRect(x, y, w, h)

class InsetFrame(QFrame):
	"""the frame of an inset on chart host: its border moves it, its
	bottom right corner resizes it, its × removes it, its tag says its
	time frame; inside it, in clip, only the plot of chart (a MainWindow)
	shows, the rest of it (axes, title) out of clip"""
	def __init__(self, host, chart):
		super().__init__(host.view)
		self.host, self.chart = host, chart
		self.setObjectName("inset")
		self.setStyleSheet(INSETFRAME)
		self.setMouseTracking(True)
		self.clip = QWidget(self)
		chart.setParent(self.clip)
		self.tag = QToolButton(self)
		self.tag.setStyleSheet(INSETTAG)
		self.tag.setToolTip("the time frame of this HTF graph: click for another")
		self.tag.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
		self.tag.setMenu(QMenu(self.tag))
		self.tag.menu().aboutToShow.connect(self.filltfs)
		self.xbtn = QToolButton(self)
		self.xbtn.setText("×")
		self.xbtn.setStyleSheet(INSETTAG)
		self.xbtn.setToolTip("remove this HTF graph")
		self.xbtn.clicked.connect(lambda: host.dropinset(chart))
		self.drag = None	# (what, press at, geometry then) while moved or resized

	def filltfs(self):
		m = self.tag.menu()
		m.clear()
		for t in self.host.insettfs():
			a = m.addAction(m15.tfname(t))
			a.setCheckable(True)
			a.setChecked(t == self.chart.datatf)
			a.triggered.connect(lambda _=False, t=t: self.host.setinsettf(self.chart, t))

	def showtf(self):
		self.tag.setText(m15.tfname(self.chart.datashowntf or self.chart.datatf))
		self.tag.adjustSize()

	def fitchart(self, tries=FITTRIES):
		"""the chart sized and put so that only its plot shows in clip, its
		margins (axes, title, see Geom) out of it: again, while the
		widgets around its view are still being laid out, a few times;
		it is drawn again at its size once it stops changing (resizetimer)"""
		e = INSETEDGE
		inner = self.rect().adjusted(e, e, -e, -e)
		self.clip.setGeometry(inner)
		self.tag.move(e + 3, e + 3)
		self.xbtn.adjustSize()
		self.xbtn.move(self.width() - e - 3 - self.xbtn.width(), e + 3)
		self.tag.raise_()
		self.xbtn.raise_()
		c = self.chart
		L, R, T, B = dataview.PLOTMARGINS
		vp = c.view.viewport()
		vw = c.view.maximumViewportSize()	# what its chart is drawn to fill (see datasize)
		chrome = c.size() - vw	# its own edges and bars around it
		want = QSize(inner.width() + L + R, inner.height() + T + B) + chrome
		at = vp.mapTo(c, QPoint(0, 0))
		c.setGeometry(QRect(QPoint(-(at.x() + L), -(at.y() + T)), want))
		if tries > 0:
			QTimer.singleShot(0, lambda: isValid(self) and self.fitchart(tries - 1))

	def resizeEvent(self, ev):
		super().resizeEvent(ev)
		self.fitchart()

	def zone(self, p):
		"""what a press at p does: "size" by the corner, "move" on the border"""
		r = self.rect()
		if r.right() - p.x() < INSETCORNER and r.bottom() - p.y() < INSETCORNER:
			return "size"
		return "move"

	def mousePressEvent(self, ev):
		if ev.button() != Qt.MouseButton.LeftButton:
			return super().mousePressEvent(ev)
		self.drag = (self.zone(ev.position().toPoint()), ev.globalPosition().toPoint(), self.geometry())
		ev.accept()

	def mouseMoveEvent(self, ev):
		if self.drag is None:
			shape = Qt.CursorShape.SizeFDiagCursor if self.zone(ev.position().toPoint()) == "size" else Qt.CursorShape.SizeAllCursor
			self.setCursor(shape)
			return
		what, at, r0 = self.drag
		d = ev.globalPosition().toPoint() - at
		vp = self.host.view.viewport()
		area = vp.geometry()
		if what == "move":
			r = QRect(r0.topLeft() + d, r0.size())
		else:
			r = QRect(r0.topLeft(), r0.size() + QSize(d.x(), d.y()))
		self.setGeometry(fitrect(r, area, INSETMINW, INSETMINH))
		ev.accept()

	def mouseReleaseEvent(self, ev):
		if self.drag is not None:
			self.drag = None
			self.host.keepinsetrect(self.chart)
		ev.accept()

	def wheelEvent(self, ev):
		ev.accept()	# what its chart doesn't take stays here: the chart under it doesn't move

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
		time frame and Remove; whether there were any"""
		items = []
		if w is self and self.caninset():
			items.append(("Insert HTF Graph", "drag a rectangle on the chart for a chart of a higher time frame "
				"there, on top, kept in sync with it", lambda: self.insetstart()))
		if w in self.insetwins():
			items.append(("Remove HTF Graph", "take this chart away (or its ×)", lambda: self.dropinset(w)))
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

	def insetstart(self):
		"""drag the rectangle of a new inset (a right click or Esc cancels)"""
		self.insetpick = QRubberBand(QRubberBand.Shape.Rectangle, self.view.viewport())
		self.view.viewport().setCursor(Qt.CursorShape.CrossCursor)
		self.statusBar().showMessage("Drag the rectangle for the HTF graph (a right click cancels)")
		gesture.router().begin(self.view, self.insetdrag())

	def insetend(self):
		band, self.insetpick = self.insetpick, None
		if band is not None:
			band.hide()
			band.deleteLater()
		self.view.viewport().unsetCursor()
		self.statusBar().clearMessage()

	def insetdrag(self):
		"""the gesture of insetstart: a drag for the rectangle, then its time
		frame picked"""
		band = self.insetpick
		try:
			ev = yield
			while not gesture.ispress(ev):
				if gesture.iscancel(ev) or self.insetpick is not band:
					return
				ev = yield (None if ev is not None and ev.type() in gesture.MOUSE else gesture.PASS)
			start = gesture.at(ev)
			band.setGeometry(QRect(start, QSize()))
			band.show()
			r = QRect(start, start)
			while not gesture.letgo(ev):
				ev = yield
				if gesture.iscancel(ev):
					return
				if ev is not None and ev.type() in gesture.MOUSE:
					r = QRect(start, gesture.at(ev)).normalized()
					band.setGeometry(r)
			gpos = ev.globalPosition().toPoint() if ev is not None and ev.type() in gesture.MOUSE else QCursor.pos()
		finally:
			if self.insetpick is band:
				self.insetend()
		if r.width() < INSETCLICK or r.height() < INSETCLICK:
			return
		r = fitrect(r, self.view.viewport().rect(), INSETMINW, INSETMINH)
		QTimer.singleShot(0, lambda: self.insetpicked(r, gpos))	# after the release

	def insetpicked(self, r, gpos):
		"""rectangle r of the viewport picked for a new inset, its time
		frame picked now at global point gpos"""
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
		f = p.insetframe = InsetFrame(self, p)
		p.resizetimer.timeout.connect(lambda: isValid(f) and f.fitchart())	# drawn at its size: put again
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
		r = fitrect(QRect(round(x * W), round(y * H), round(rw * W), round(rh * H)), vp.rect(), INSETMINW, INSETMINH)
		w.insetframe.setGeometry(r.translated(vp.pos()))
		w.insetframe.raise_()

	def keepinsetrect(self, w):
		"""the rectangle inset w was moved or resized to, kept"""
		vp = self.view.viewport()
		self.placeinset(w, w.insetframe.geometry().translated(-vp.pos()))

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
		w.insetframe.showtf()
		w.insetframe.fitchart()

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
				f = w.insetframe
				f.xbtn.hide()	# not in the image
				p.drawPixmap(QRectF(a, b), f.grab(), QRectF())
				f.xbtn.show()
		return img
