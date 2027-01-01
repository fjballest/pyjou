#
# The multi-TF view: the panes of time frames, made, laid out, kept in
# sync, captured (a part of MainWindow, mainwin.py).
#
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import os
import time
from PySide6.QtCore import QPoint, QPointF, QRect, Qt, QTimer
from PySide6.QtGui import (
	QAction, QKeySequence
)
from PySide6.QtWidgets import (
	QApplication, QMenu, QMessageBox, QFrame, QSplitter, QToolBar, QVBoxLayout
)
from util import gesture, look, menufill
from util.drawbar import DrawBar
from util.upath import samepath
from shiboken6 import isValid
import m15
import chartview
import capture
import dataview
import datanav

import mainwin as M


def tradingday(hours):
	"""the trading day of time hours (see Geom.when): after the day's end, the next"""
	d = date.fromordinal(int(hours // 24))
	if hours - d.toordinal() * 24 > m15.DAYEND:
		d += timedelta(days=1)
	return d

# the frames of the panes: those joined to the one selected and the rest,
# all as wide (a margin makes up for a thinner border); the one selected is
# marked by the border of its chart (ImageView.inputframe), as it has the focus
PANEJOINED = f"QFrame#pane {{ border: 2px dashed {look.ACCENT}; }}"
PANEPLAIN = f"QFrame#pane {{ border: 1px solid {look.EDGE}; margin: 1px; }}"
FOLLOWEDGE = 0.1	# of the width, how far in from its edge a chart following another shows its time
FOLLOWROOM = 3	# and the candles it shows at least past that time, on the side it moves to

def followroom(span, cw):
	"""the room (in the times of a chart, t) a chart following another
	keeps between the time it follows and the edge it moves to, in a view
	span wide of candles cw wide: FOLLOWEDGE of it, FOLLOWROOM candles
	at least, half of it at most"""
	return min(max(FOLLOWEDGE * span, FOLLOWROOM * cw), span / 2)

class PanesMixin:
	"""the multi-TF view: the panes of time frames, made, laid out, kept in sync, captured"""
	# ---- the multi time frame view (multitf.py): six panes, each a data window ----
	def multion(self):
		"""whether the multi-TF view is shown in this window"""
		return self.host is None and getattr(self, "gridon", False)

	def multiwins(self):
		"""[(tf, window)] of the multi-TF view: this one (m15) and the panes"""
		return [(15, self)] + list(self.panes.items())

	def peers(self):
		"""the other windows of the multi-TF view this one is in"""
		if self.host is not None:
			return [self.host] + [p for p in self.host.panes.values() if p is not self]
		return list(self.panes.values()) if self.multion() else []

	def setmultitf(self, on):
		"""show the data view as one chart (off) or as the panes of the multi-TF layout (on)"""
		on = bool(on)
		self.multitfact.setChecked(on)
		self.multitf = on
		if not self.child:	# the first window's, for savedview: not a New Window's
			M.settings().setValue("datamultitf", on)
		menufill.changed()
		if on and self.datamode:
			self.showgrid(True)
		elif not on:
			self.showgrid(False)
		self.showlayoutname()

	def mkpane(self, slot):
		"""a pane of the multi-TF view for slot of the layout (multitf.Layout),
		showing the time frame it has there (see mkhosted); its draw bar
		goes in this one's"""
		p = self.mkhosted(self.slottf(slot), slot)
		self.drawstack.addWidget(p.drawbar)
		return p

	def mkhosted(self, tf, slot=None):
		"""a chart of tf in this window: a window of its own, on this one's
		journal, data and drawings not saved, without its bars and panels:
		a pane of the multi-TF view (for slot) or an inset (see insets.py)"""
		import multitf
		p = M.MainWindow(host=self)	# a widget, not a window (see its __init__)
		p.menuBar().hide()
		p.statusBar().hide()
		for tb in p.findChildren(QToolBar):
			if not isinstance(tb, DrawBar):
				tb.hide()
		for a in p.findChildren(QAction):	# this window's are the ones; the selected pane gets undo, redo and copy
			a.setShortcuts([])
		p.showpanel(p.left, p.listact, False, keep=False)
		p.showpanel(p.bottom, p.notespanelact, False, keep=False)
		p.drawstack.hide()
		p.titlelabel.hide()	# its chart has its title
		p.slot = slot
		p.datatf = tf
		p.contn = multitf.spec(p.datatf)[1]
		p.indon = list(self.indon)
		p.journal, p.data, p.lowdata = self.journal, self.data, self.getlow()
		p.pending = self.pending	# saved with this one's
		p.datapanel.fill(p.data)
		p.setdatamode(True)
		return p

	def mkpanes(self, keep=None):
		"""the panes of the multi-TF view, in its layout (multilayout), in
		self.grid; the panes of keep ({slot: pane}) are used again where
		their slots still are, and those left are given back"""
		import multitf
		keep = dict(keep or {})
		lay = self.multilayout()
		self.frames = {}
		self.panes = {}
		self.splitws = {}	# path of each split of the layout -> its QSplitter
		if getattr(self, "focusfilter", None) is None:
			self.focusfilter = M.PaneFocus(self)
		self.handles = {}
		self.fills = {}	# pane -> its PaneFill keys
		self.panefill = None	# (slot, how) of the pane made to fill (see fillpane)
		def build(n, path):
			if multitf.isleaf(n):
				slot, tf = n
				f = QFrame()
				f.setObjectName("pane")
				fl = QVBoxLayout(f)
				fl.setContentsMargins(2, 2, 2, 2)
				fl.setSpacing(0)
				if slot == multitf.HOST:
					self.m15cell = fl
					w = self
				else:
					w = keep.pop(slot, None) or self.mkpane(slot)
					self.panes[slot] = w
					fl.addWidget(w)
				f.installEventFilter(self.focusfilter)	# the menu of the layout, on the right button
				self.frames[w] = f
				self.handles[w] = M.PaneHandle(f, self, slot)
				self.fills[w] = M.PaneFill(f, self, slot)
				return f
			sp = QSplitter(Qt.Orientation.Horizontal if n["dir"] == "h" else Qt.Orientation.Vertical)
			sp.setChildrenCollapsible(False)
			self.splitws[path] = sp
			for k, kid in enumerate(n["kids"]):
				sp.addWidget(build(kid, path + (k,)))
			for k, c in enumerate(n["sizes"]):
				sp.setStretchFactor(k, max(1, int(round(c))))
			W = max(self.width() if n["dir"] == "h" else self.height(), 1000)
			tot = sum(n["sizes"]) or 1
			sp.setSizes([max(1, int(W * c / tot)) for c in n["sizes"]])
			sp.splitterMoved.connect(lambda *_: self.keepsizes())
			return sp
		self.grid = build(lay["tree"], ())
		self.raisehandles()
		return keep

	def raisehandles(self):
		"""the panes' handles and fill keys over their charts"""
		for h in getattr(self, "handles", {}).values():
			if isValid(h):
				h.move(4, 4)
				h.raise_()
				h.show()
		for h in getattr(self, "fills", {}).values():
			if isValid(h):
				h.place()
				h.show()

	def fillpane(self, slot, how):
		"""make the pane of slot fill the view, its row or its column (see
		multitf.filled), the others hidden; asked again, they come back"""
		import multitf
		if self.panefill is None:
			self.fillsizes = {path: sp.sizes() for path, sp in self.splitws.items()}
		self.panefill = None if self.panefill == (slot, how) else (slot, how)
		hide = set(multitf.filled(self.multilayout(), slot, how)) if self.panefill else set()
		for path, sp in self.splitws.items():
			for i in range(sp.count()):
				sp.widget(i).setVisible(path + (i,) not in hide)
		if self.panefill is None:	# as they were
			for path, sz in getattr(self, "fillsizes", {}).items():
				if path in self.splitws:
					self.splitws[path].setSizes(sz)
		for h in self.fills.values():
			h.update()

	def droptarget(self, slot, gpos):
		"""where the pane of slot dragged to gpos (global) would go:
		(target for multitf.moveto, the rectangle it would take, in global
		coordinates), or None. By the edges of the whole view, a column or
		row of its own there; on the line between two charts or columns, in
		between; on a chart, at its side by the quarter of it (left, right)
		or the half (top, bottom) it is on"""
		import multitf
		lay = self.multilayout()
		g = getattr(self, "grid", None)
		if g is None or multitf.where(lay, slot) is None:
			return None
		def grect(wd):
			return QRect(wd.mapToGlobal(QPoint(0, 0)), wd.size())
		G = grect(g)
		if not G.contains(gpos):
			return None
		E = 16
		x, y = gpos.x(), gpos.y()
		for side, near, r in (("left", x - G.left() < E, QRect(G.left(), G.top(), G.width() // 4, G.height())),
				("right", G.right() - x < E, QRect(G.right() - G.width() // 4, G.top(), G.width() // 4, G.height())),
				("above", y - G.top() < E, QRect(G.left(), G.top(), G.width(), G.height() // 4)),
				("below", G.bottom() - y < E, QRect(G.left(), G.bottom() - G.height() // 4, G.width(), G.height() // 4))):
			if near:
				return ("edge", side), r
		B = 10	# the lines between the kids of a split
		for path, sp in sorted(self.splitws.items(), key=lambda kv: -len(kv[0])):
			if not isValid(sp) or sp.count() < 2:
				continue
			S = grect(sp)
			h = sp.orientation() == Qt.Orientation.Horizontal
			if not S.contains(gpos):
				continue
			for k in range(1, sp.count()):
				a, b = grect(sp.widget(k - 1)), grect(sp.widget(k))
				at = (a.right() + b.left()) // 2 if h else (a.bottom() + b.top()) // 2
				if abs((x if h else y) - at) <= B:
					wd = (S.width() if h else S.height()) // (sp.count() + 1)
					r = QRect(at - wd // 2, S.top(), wd, S.height()) if h else QRect(S.left(), at - wd // 2, S.width(), wd)
					return ("gap", path, k), r
		for w, f in self.frames.items():
			if not isValid(f):
				continue
			F = grect(f)
			if not F.contains(gpos):
				continue
			target = getattr(w, "slot", multitf.HOST) if w is not self else multitf.HOST
			if target == slot:
				return None
			fx, fy = (x - F.left()) / max(1, F.width()), (y - F.top()) / max(1, F.height())
			if fx > 0.75:
				return ("chart", target, "right"), QRect(F.left() + F.width() // 2, F.top(), F.width() - F.width() // 2, F.height())
			if fx < 0.25:
				return ("chart", target, "left"), QRect(F.left(), F.top(), F.width() // 2, F.height())
			if fy < 0.5:
				return ("chart", target, "above"), QRect(F.left(), F.top(), F.width(), F.height() // 2)
			return ("chart", target, "below"), QRect(F.left(), F.top() + F.height() // 2, F.width(), F.height() - F.height() // 2)
		return None

	def panedrop(self, slot, target):
		"""the pane of slot dropped at target (droptarget)"""
		import multitf
		self.relayout(multitf.moveto(self.multilayout(), slot, target))

	def joinpanes(self):
		"""the charts selected (click one, shift-click others) joined into the first one"""
		import multitf
		sel = [w for w in getattr(self, "joinsel", []) if w in dict((x, 1) for _, x in self.multiwins())]
		slots = [getattr(w, "slot", multitf.HOST) if w is not self else multitf.HOST for w in sel]
		why = multitf.canjoin(self.multilayout(), slots)
		if why:
			QMessageBox.information(self, "Join Charts", why)
			return
		self.relayout(multitf.join(self.multilayout(), slots))

	def multilayout(self):
		"""the layout of the multi-TF view (multitf.py), as kept"""
		import multitf
		lay = getattr(self, "layout_", None)
		if lay is None:
			got = str(M.settings().value("multitfs", "") or "")	# the time frames of the panes before 3.39
			try:
				picked = [int(x) for x in got.split(",")] if got else None
			except ValueError:
				picked = None
			lay = self.layout_ = multitf.loads(str(M.settings().value("multilayout", "") or ""), picked)
		return lay

	def keepsizes(self):
		"""the sizes of the columns, rows and charts, as dragged, kept (not
		while a pane fills, the others hidden)"""
		import multitf
		if getattr(self, "panefill", None) is not None:
			return
		lay = self.multilayout()
		for path, sp in getattr(self, "splitws", {}).items():
			try:
				n = multitf.node(lay, path)
			except (IndexError, KeyError, TypeError):
				return
			if not isValid(sp) or multitf.isleaf(n) or sp.count() != len(n["kids"]):
				return
			sz = sp.sizes()
			if sum(sz) > 0:
				n["sizes"] = [max(1.0, round(100.0 * v / sum(sz), 1)) for v in sz]
		self.savelayout(lay)

	def savelayout(self, lay):
		import multitf
		was = getattr(self, "layout_", None)
		self.layout_ = lay
		M.settings().setValue("multilayout", multitf.dumps(lay))
		self.showlayoutname()
		if self.multion() and multitf.tfset(was) != multitf.tfset(lay):	# drawings show on the panes of other time frames now
			self.redrawpanes()

	# ---- layouts saved under a name (named.py, multitf.namedtext) ----
	def layoutdir(self):
		return os.path.join(M.libdir(), "layouts")

	def layoutname(self):
		"""the name of the last layout picked or saved"""
		import multitf
		return str(M.settings().value("multilayoutname", multitf.DEFAULTNAME) or multitf.DEFAULTNAME)

	def namedlayout(self, name):
		"""the layout saved as name, None if there is none"""
		import multitf
		import named
		if name == multitf.DEFAULTNAME:
			return multitf.default()
		return multitf.fromnamed(named.read(self.layoutdir(), name))

	def uselayout(self, name):
		"""the multi-TF view in the layout saved as name, turned on"""
		lay = self.namedlayout(name)
		if lay is None:
			QMessageBox.warning(self, "Layouts", f"DayJournal: can't read the layout {name}")
			return
		M.settings().setValue("multilayoutname", name)
		if not self.multitf:
			self.setmultitf(True)
		self.relayout(lay)	# once on: relayout changes only panes shown, and a grid made before stays
		self.showlayoutname()

	def savenamedlayout(self, name):
		"""the layout shown saved as name, replacing one of that name"""
		import multitf
		import named
		if name == multitf.DEFAULTNAME:
			QMessageBox.information(self, "Layouts", f"{name} is DayJournal's own layout: give this one another name")
			return
		try:
			name = named.write(self.layoutdir(), name, multitf.namedtext(self.multilayout()))
		except (OSError, ValueError) as e:
			QMessageBox.warning(self, "Layouts", f"DayJournal: can't save the layout {name}: {e}")
			return
		M.settings().setValue("multilayoutname", name)
		self.showlayoutname()

	def delnamedlayout(self, name):
		import named
		if QMessageBox.question(self, "Layouts", f"Delete the layout {name}?") != QMessageBox.StandardButton.Yes:
			return
		try:
			named.remove(self.layoutdir(), name)
		except OSError as e:
			QMessageBox.warning(self, "Layouts", f"DayJournal: can't delete the layout {name}: {e}")
		self.showlayoutname()

	def filllayouts(self, m, field=True):
		"""fill menu m with the layouts saved, to pick one, and a field to
		save the one shown under a name (without field, a Save As… item)"""
		import multitf
		import named
		name = self.layoutname()
		self.layoutedit = named.fillmenu(m, named.names(self.layoutdir()), self.uselayout, self.delnamedlayout,
			self.savenamedlayout, name, (multitf.DEFAULTNAME,), name, field=field)	# the field, for the tests

	def layoutlabel(self):
		"""the name of the layout shown, with a * when it was changed after it
		was picked or saved"""
		import multitf
		name = self.layoutname()
		saved = self.namedlayout(name)
		changed = saved is None or multitf.shape(saved) != multitf.shape(self.multilayout())
		return name + " *" if changed else name

	def showlayoutname(self):
		"""the Multi-TF button shown in the data view, named as the layout
		shown when it is on"""
		act = getattr(self, "layoutsact", None)
		if act is None or self.host is not None:
			return
		act.setVisible(bool(self.datamode))
		text = "Multi-TF"
		if self.datamode and self.multion():
			text = self.layoutlabel()
		self.multitfact.setIconText(text)

	def relayout(self, lay):
		"""the multi-TF view in layout lay, kept: the panes that stay are
		kept as they are, those gone go, the new ones are made"""
		import multitf
		self.savelayout(lay)
		menufill.changed()
		if not self.multion() or getattr(self, "grid", None) is None:
			return
		for _, w in self.multiwins():
			w.view.commitedit()
		sel = getattr(self, "selected", self)
		old = self.grid
		left = self.mkpanes(self.panes)
		for p in left.values():	# removed
			self.drawstack.removeWidget(p.drawbar)
			p.drawbar.setParent(p)
			p.setParent(None)
			p.deleteLater()
		self.vsplit.replaceWidget(0, self.grid)
		self.m15cell.addWidget(self.view, 1)
		self.grid.show()
		old.hide()
		old.setParent(None)
		old.deleteLater()
		for slot, w in self.panes.items():	# a time frame changed
			tf = multitf.tfof(lay, slot)
			if tf and w.datatf != tf:
				w.datatf = self.slottf(slot)
				w.contn = multitf.spec(w.datatf)[1]
		self.selectpane(sel if sel in [x for _, x in self.multiwins()] else self)
		self.raisehandles()
		key = self.datakey if self.datakey is not None and self.datakey[0] == "d" else self.dayrow()
		if key is not None:
			self.alignpanes(key, self.multiend or self.multiendof(key))

	def layoutmenu(self, m, w=None):
		"""fill menu m with the changes of the layout of the multi-TF view
		around pane w (the one selected by default)"""
		import multitf
		import named
		menufill.clear(m)
		if not self.multion():
			a = m.addAction("The layout is the multi-TF view's (View ▸ Multi-TF View)")
			a.setEnabled(False)
			return m
		w = w if w is not None else getattr(self, "selected", self)
		lay = self.multilayout()
		slot = getattr(w, "slot", multitf.HOST) if w is not self else multitf.HOST
		cols = lay["tree"]["dir"] == "h"	# the view in columns (else rows)
		group, other = ("Column", "Row") if cols else ("Row", "Column")
		gbefore, gafter = ("Left", "Right") if cols else ("Above", "Below")
		tfs = [t for t in m15.TFS if self.hasdatatf(t)]
		def othertf(fn):
			t = self.asktf()
			if t is not None:
				fn(t)
		def tfsub(text, fn):
			sub = m.addMenu(text)
			for t in tfs:
				sub.addAction(m15.tfname(t)).triggered.connect(lambda _=False, t=t: fn(t))
			sub.addSeparator()
			sub.addAction("Other…").triggered.connect(lambda _=False: named.later(othertf, fn))	# a dialog
			return sub
		cur = m.addMenu(f"Time Frame of This Chart ({m15.tfname(w.datatf)})")
		for t in sorted(set(tfs) | {w.datatf}):
			a = cur.addAction(m15.tfname(t))
			a.setCheckable(True)
			a.setChecked(t == w.datatf)
			a.triggered.connect(lambda _=False, t=t: self.setpanetf(w, t))
		cur.addSeparator()
		cur.addAction("Other…").triggered.connect(lambda _=False: othertf(lambda t: self.setpanetf(w, t)))
		m.addSeparator()
		for side in ("above", "below", "left", "right"):
			tfsub(f"Add Chart {side.title()}", lambda t, side=side: self.relayout(multitf.add(self.multilayout(), slot, t, side)[0]))
		a = m.addAction("Remove This Chart")
		a.setEnabled(slot != multitf.HOST)
		if slot == multitf.HOST:
			a.setToolTip("the chart of the window itself can be moved, not removed")
		a.triggered.connect(lambda: self.relayout(multitf.remove(self.multilayout(), slot)))
		m.addSeparator()
		for text, side in ((gbefore, gbefore.lower()), (gafter, gafter.lower())):
			tfsub(f"Add {group} {text}", lambda t, side=side: self.relayout(multitf.addgroup(self.multilayout(), slot, t, side)[0]))
		a = m.addAction(f"Remove This {group}")
		a.setEnabled(multitf.canremovegroup(lay, slot))
		a.triggered.connect(lambda: self.relayout(multitf.removegroup(self.multilayout(), slot)))
		m.addSeparator()
		fl = multitf.flipped(lay, slot)	# its charts side by side
		a = m.addAction("Arrange These Charts in a Column" if fl else "Arrange These Charts in a Row")
		a.setToolTip("the charts with this one, one over the other" if fl else "the charts with this one, side by side")
		a.triggered.connect(lambda: self.relayout(multitf.setflip(self.multilayout(), slot, not fl)))
		sel = [x for x in getattr(self, "joinsel", []) if x in dict((y, 1) for _, y in self.multiwins())]
		a = m.addAction(f"Join Selected Charts ({len(sel)})" if len(sel) > 1 else "Join Selected Charts")
		a.setToolTip("keeps the first chart selected, in the room of all of them (shift-click charts to select them)")
		a.setEnabled(len(sel) > 1)
		a.triggered.connect(self.joinpanes)
		m.addSeparator()
		sub = m.addMenu("Layouts")
		sub.setToolTip("the layouts saved under a name: pick one, or save this one")
		if m is getattr(self, "layoutmenu_", None):	# the menu bar's: filled with the rest (util/menufill), no field
			self.filllayouts(sub, False)
		else:
			sub.aboutToShow.connect(lambda: self.filllayouts(sub, True))
		a = m.addAction(f"Reset Layout ({multitf.DEFAULTNAME})")
		a.triggered.connect(lambda: self.uselayout(multitf.DEFAULTNAME))
		return m

	def panemenu(self, w, pos):
		"""the right button on pane w of the multi-TF view, off its drawings"""
		self.selectpane(w)
		m = self.layoutmenu(QMenu(self), w)
		w.addchartitems(m, w.view.viewport().mapFromGlobal(pos))
		self.panectx = m	# for the tests
		m.exec(pos)
		self.panectx = None
		m.deleteLater()

	def hasdatatf(self, tf):
		"""whether there is data to draw charts of tf"""
		return (tf > 0 and not m15.needslow(tf)) or (self.journal is not None and any(tf >= t and tf % t == 0 for t in m15.lowtfs(self.journal.dir)))

	def showgrid(self, on):
		"""put the panes of the multi-TF view in place of the chart (on), or
		the chart back"""
		import multitf
		if on == getattr(self, "gridon", False) or self.host is not None:
			return
		if on:
			if self.journal is None or self.data is None:
				return
			self.view.commitedit()
			self.dropinsets()	# the panes are the charts of other time frames
			self.singletf = self.datatf
			tf = self.slottf(15)
			self.contn = multitf.spec(tf)[1]
			if self.datatf != tf:
				self.datatf = tf
				self.settfs(None, tf)
			if getattr(self, "grid", None) is None:
				self.mkpanes()
			self.vsplit.replaceWidget(0, self.grid)
			self.m15cell.addWidget(self.view, 1)
			self.grid.show()
			self.gridon = True
			self.raisehandles()	# the window's own over its chart, put in after it
			self.selectpane(self)
			self.alignedkey = None
			key = self.datakey if self.datakey is not None and self.datakey[0] == "d" else self.dayrow()
			self.multiweek = self.datakey[1] if self.datakey is not None and self.datakey[0] == "w" else None
			if key is not None:
				self.alignpanes(key, self.multiendof(key), True)
		else:
			for _, w in self.multiwins():
				w.view.commitedit()
			self.gridon = False
			self.contn = None
			self.selectpane(self)
			self.vsplit.replaceWidget(0, self.view)
			self.grid.hide()
			self.grid.setParent(self)
			self.tfcomboact.setVisible(self.datamode)
			tf = getattr(self, "singletf", self.datatf)
			if tf != self.datatf:
				self.datatf = tf
				self.settfs(None, tf)
			if self.datamode and self.datakey is not None:
				self.showdata(self.datakey, force=True)
		self.showlayoutname()

	def droppanes(self):
		"""the multi-TF view gone, its panes too (another journal, new data)"""
		self.dropinsets()
		if getattr(self, "grid", None) is None:
			return
		self.showgrid(False)
		for p in self.panes.values():
			self.drawstack.removeWidget(p.drawbar)
			p.drawbar.setParent(p)
			p.deleteLater()
		self.grid.deleteLater()
		self.grid = None
		self.panes, self.frames = {}, {}

	def dayrow(self):
		"""the data row of the last day, for the multi-TF view on a week"""
		keys = self.datapanel.keys()
		if self.datakey is not None and self.datakey[0] == "w":
			days = [k for k in keys if k[0] == "d" and self.datakey[1] <= k[1] < self.datakey[1] + timedelta(days=7)]
			if days:
				return max(days)
		days = [k for k in keys if k[0] == "d"]
		return max(days) if days else None

	def ispane(self):
		"""whether this chart is a pane of a multi-TF view shown (its host's
		own chart too)"""
		host = self.host or self
		return host.multion() and any(w is self for _, w in host.multiwins())

	def panepress(self, ev):
		"""any press on this chart, first (see ImageView.pressfn): on a pane
		of the multi-TF view, it is the one selected; a shift-click may join
		it to others instead (see joingesture). A candle shaded on the lower
		time frames no longer is (see showlower)"""
		datanav.droplower()
		if not self.ispane():
			return
		host = self.host or self
		self.selectedbefore = getattr(host, "selected", None)
		if not ev.modifiers() & Qt.KeyboardModifier.ShiftModifier:
			host.joinsel = [self]
		host.selectpane(self)

	def panefocus(self):
		"""its chart took the focus (pointed at, clicked, see
		ImageView.focusfn): on a pane of the multi-TF view, it is the one
		selected, the current chart"""
		host = self.host or self
		if self.ispane() and getattr(host, "selected", None) is not self:
			host.selectpane(self)

	def joingesture(self, ev):
		"""a shift-click on a pane of the multi-TF view, not for its drawings
		(their gestures go first): it is added to the charts to join, or
		taken out of them"""
		shift = ev.modifiers() & Qt.KeyboardModifier.ShiftModifier
		if not shift or not self.ispane() or self.view.tool != "select" or not gesture.isfirst(ev):
			return False
		host = self.host or self
		sel = getattr(host, "joinsel", [])
		was = getattr(self, "selectedbefore", None)
		if not sel and was is not None:
			sel = [was]
		if self in sel and len(sel) > 1:
			sel = [x for x in sel if x is not self]
		elif self not in sel:
			sel = sel + [self]
		host.joinsel = sel
		host.selectpane(self)
		return (yield from self.view.holdon(ev))

	def selectpane(self, w):
		"""pane w (or this window) is the one the draw bar, Undo, Redo and
		Copy Image act on, and the title and tags tell of"""
		if w not in dict((x, 1) for _, x in self.multiwins()):
			w = self
		self.selected = w
		if self.multion() and isValid(w.view) and not w.view.hasFocus():
			w.view.setFocus(Qt.FocusReason.OtherFocusReason)	# the current chart: the keys go to it (see panefocus)
		menufill.changed()	# the Multi-TF Layout menu is of the pane selected
		self.drawstack.setCurrentWidget(w.drawbar)
		join = [x for x in getattr(self, "joinsel", []) if x is not w] if len(getattr(self, "joinsel", [])) > 1 else []
		for x, f in getattr(self, "frames", {}).items():
			if x in join and self.multion():
				f.setStyleSheet(PANEJOINED)
			else:
				f.setStyleSheet(PANEPLAIN)
		for _, x in self.multiwins():
			on = x is w
			x.undoact.setShortcut(QKeySequence.StandardKey.Undo if on else QKeySequence())
			x.redoact.setShortcut(QKeySequence.StandardKey.Redo if on else QKeySequence())
			x.copyimgact.setShortcut(QKeySequence("Ctrl+Shift+C") if on else QKeySequence())
		if self.multion():	# the time frame menu and box are the selected pane's
			self.settfs(None, w.datatf)
		self.multititles()

	def multititles(self):
		"""the title of the multi-TF view: its time, and the pane selected"""
		if not self.multion():
			return
		w = getattr(self, "selected", self)
		now = w.multinow() if isValid(w) else self.multiend	# the selected pane's, each has its own
		g = w.datageom if isValid(w) else None
		if g is not None and getattr(g, "upto", None):	# scrolled past it, where its candles go (followednow)
			now = g.upto
		ny = datetime.fromtimestamp(now, ZoneInfo("America/New_York")) if now else None
		at = f" up to {dataview.datetext(ny)} {ny:%H:%M} New York" if ny else ""
		h = getattr(self, "crossat", None)
		cur = ""
		if h is not None:
			d = date.fromordinal(int(h // 24))
			m = int(round((h - d.toordinal() * 24) * 60))
			cur = f" · cursor at {dataview.datetext(d)} {m // 60:02d}:{m % 60:02d}"
		self.titlelabel.setText(f"Multi-TF{at}{cur} · {m15.tfname(w.datashowntf)} selected")
		if w is not self:
			self.tagslabel.setText(w.tagslabel.text())

	def multinow(self):
		"""the UTC time (s) of the now of this pane of the multi-TF view,
		after which no candles are drawn: the one alignpanes set for it,
		or later when its grip was dragged past it (to the left the grip
		only stops the indicators, candleends); None out of it"""
		host = self.host or self
		if not (host.multion() and host.multiend):
			return None
		own = self.candleends.get(self.datakey) if self.datakey is not None else None
		return int(own) if own is not None else host.multiend

	def multiendof(self, key):
		"""the UTC time (s) the multi-TF view of data row key ends at: the cut
		set for it (with the grip at the top of a chart, or Earlier and
		Later), else a while after the exit of the trade shown, if it is on
		that day (see multitf.after), else the end of the day's (or week's)
		last candle; None without data"""
		import multitf
		kind, d = key
		cut = self.indcuts.get(key)
		if cut is not None:
			return int(cut)
		end = self.tradeend(key, min(multitf.tfs()))
		if end is not None:
			return end
		for k in (range(4, -1, -1) if kind == "w" else (0,)):
			end = multitf.dayend(self.data, d + timedelta(days=k))
			if end is not None:
				return end
		return None

	def tradeend(self, key, tf):
		"""the UTC time (s) the pane of tf ends at for the trade shown, when
		it is on the day of data row key: a while after its exit, as the
		candles there are (see multitf.after); else None"""
		import multitf
		kind, d = key
		tr = getattr(self, "tradeshown", None)
		if tr is None or kind != "d" or m15.dayof(tr["at"] / 1000) != d:
			return None
		at, ex = tr["at"] / 1000, (tr.get("exitat") or tr["at"]) / 1000
		end = int(ex) + 60	# its minute included
		last = multitf.dayend(self.data, d)
		if last is not None and last > end:	# and the candles after it, as many as there are
			end = min(last, end + multitf.after(at, ex, tf))
		return end

	def alignpanes(self, key, end, follow=False, spans=None):
		"""every pane of the multi-TF view to the chart of its time frame up
		to UTC time end, the day of key; its indicators run up to it. With
		follow, and a trade shown that day with no cut set, each pane
		goes on after its exit as long as fits its time frame (tradeend).
		spans, {pane: hours}, the hours some show (see alignpane)"""
		follow = follow and self.indcuts.get(key) is None
		if end is None or not self.multion():
			return
		self.multiend = end
		self.alignedkey = key
		tr = getattr(self, "tradeshown", None)
		low = self.getlow()
		week = getattr(self, "multiweek", None)
		for _, w in self.multiwins():
			e = (self.tradeend(key, w.datatf) if follow else None) or end
			self.alignpane(w, e, tr, low, week, (spans or {}).get(w))
		self.multititles()

	def alignpane(self, w, e, tr, low, week, hours=None):
		"""pane w of the multi-TF view to the chart of its time frame up to
		UTC time e (see alignpanes); hours, the times it shows, or as
		LAYOUT says, or as it was when a week is shown"""
		import multitf
		tf = w.datatf
		whole = week is not None and (tf in multitf.WEEKTFS or tf >= 240)
		g = w.datageom
		if hours is None and week is not None and not whole and g is not None and g.ok and g.kind == "d" and w.datashowntf == tf:
			hours = g.vt1 - g.t0	# at the scale it was
		w.contn = multitf.contn(tf, e, week if whole else None)
		v = multitf.view(self.data, low, tf, e, tr, hours, week if whole else None)
		if w is not self:
			w.tradeshown = tr
		if v is None:
			if w is not self:
				w.view.setimage(None)
				w.titlelabel.setText(f"{m15.tfname(tf)}: no data" + ("" if tf >= 15 else " (File ▸ Import Data… with m1 candles)"))
			return False
		k, zoom = v
		w.datazooms[(*k, tf)] = zoom
		w.scrolledpast = False	# put at its now (see followednow)
		w.indcuts[k] = e
		w.candleends[k] = e
		if w is self:
			self.alignedkey = k
		w.showdata(k, force=True)
		return True

	def paneto(self, w, hours):
		"""pane w of the multi-TF view grown, about its own now, to the
		trading day of time hours (see Geom.when), when its chart doesn't
		reach it (the m1 pane of a week shown, synced to its Monday): its
		candles and indicators still go on to its now; whether it reaches
		it now"""
		d = tradingday(hours)
		if w.datakey is None or w.datakey[0] != "d":
			return False
		import multitf
		a, b = sorted((d, w.datakey[1]))
		n = multitf.weekdays(a, b) + 1
		if n > self.MAXCONTN:
			return False
		if n > (w.contn or 0):	# else it has those days: drawn as it is
			w.contn = n
			w.showdata(w.datakey, force=True)
		return w.datageom is not None and w.datageom.ok and w.pendinggeom(w.datageom).tat(hours) is not None

	def syncdouble(self, ev):
		"""a double click on a chart of the multi-TF view, with nothing
		there (no drawing, no tool at work), syncs the others to it"""
		if (ev.button() != Qt.MouseButton.LeftButton or self.view.tool != "select" or self.view.drawing is not None
				or self.view.scaler is not None or self.adjuster is not None):
			return False
		at = ev.position().toPoint()
		if self.view.itemAt(at) not in (None, self.view.pixitem):
			return False
		return self.syncpanes(self.view.mapToScene(at))

	def syncpanes(self, q):
		"""the other charts moved to show the time and price at scene point
		q of this one, where it is in this one (as far across and down),
		keeping their scales: the other panes of the multi-TF view (or the
		insets of this window, or the chart this inset is on, see
		insets.py) and the data charts of the other windows on the same
		journal (Return, a double click); True when done"""
		host = self.host or self
		g = self.datageom
		if q is None or not self.datamode or g is None or not g.ok or g.inplot(q.x(), q.y()) != "c":
			return False
		targets = [(host, w) for _, w in host.multiwins() if w is not self] if host.multion() else []
		if not host.multion() and host.insetwins():
			targets += [(host, w) for w in [host] + host.insetwins() if w is not self]
		for o in self.otherwindows():
			targets += [(o, w) for _, w in o.multiwins()] if o.multion() else [(o, o)]
		if not targets:
			return False
		hours, price = g.when(q.x(), q.y())
		fx, fy = (q.x() - g.L) / g.pw, (q.y() - g.T) / g.ph
		moved = set()
		M.following = True	# those moved don't move the others, this one included
		try:
			for h, w in targets:
				if h.movechart(w, hours, price, fx, fy):
					moved.add(h)
		finally:
			M.following = False
		for h in moved:
			h.multititles()
		return True

	def synccharts(self):
		"""the other charts that move with this one: the panes of its
		multi-TF view (or the insets of this window, or the chart this inset
		is on), the synced windows (see syncgroup) and their panes"""
		host = self.host or self
		charts = [w for _, w in host.multiwins() if w is not self] if host.multion() else []
		if not host.multion() and host.insetwins():
			charts += [w for w in [host] + host.insetwins() if w is not self]
		for o in host.syncgroup():
			charts += [w for _, w in o.multiwins()] if o.multion() else [o]
		return charts

	FOLLOWMS = 150	# ms without moves by hand before the charts in sync with this one follow it

	def followtime(self):
		"""this chart moved by hand: every chart in sync with it (see
		synccharts) keeps the narrower of their views inside the wider,
		its scales kept (see showtime); once this one stops for FOLLOWMS:
		they are drawn in this process, so while it moves on it doesn't
		wait for them"""
		if M.following:
			return
		t = getattr(self, "followtimer", None)
		if t is None:
			t = self.followtimer = QTimer(self)
			t.setSingleShot(True)
			t.timeout.connect(self.follownow)
		t.start(self.FOLLOWMS)

	def follownow(self):
		"""the charts in sync moved to the view of this one now: not the
		one of when followtime was called, which a change of day since
		(not by hand) leaves behind"""
		if not isValid(self):
			return
		span = self.viewspan()
		if span is None or M.following:
			return
		M.following = True
		try:
			for w in self.synccharts():
				w.showtime(span)
				if getattr(w, "datamoving", False):	# moved with this one: its indicators run when this one stops too
					w.datamoved()
		finally:
			M.following = False

	def showtime(self, span):
		"""the times span (h0, h1, see Geom.when) another chart shows,
		followed by this continuous one, its scales kept: inside it when
		it has them (see keepinside); else its middle shown, a pane grown
		to its day, a window gone to the day or week of it (see carryview)"""
		g = self.datageom
		if not self.datamode or not self.continuous() or g is None or not g.ok or g.periods or self.datakey is None:
			return
		if self.keepinside(span):
			return
		at = (span[0] + span[1]) / 2
		if self.host is not None or (self.host or self).multion():
			host, cur = self.host or self, self.pendinggeom(g)
			first = at - (cur.vt1 - cur.t0) * FOLLOWEDGE	# its start, with at near the left (t of a day chart: hours)
			if cur.tat(first) is None and not host.paneto(self, first) and cur.tat(at) is None:
				return
			self.carryview(self.datakey, at)
			return
		d = tradingday(at)
		to = ("w", d - timedelta(days=d.weekday())) if self.datakey[0] == "w" else ("d", d)
		if to in self.datapanel.rows:
			self.carryview(to, at)

	def keepinside(self, span):
		"""the narrower of this chart's view and the times span (h0, h1)
		another one shows kept inside the wider, moved the least that
		does it (FOLLOWROOM past the other's edges when this one is the
		wider): it stays while it is, so a chart zoomed out or scrolled
		leaves those showing a part of it where they are, and they slide
		along only when its edge gets to them; its prices put on its
		candles as a scroll by hand does (see Geom.withcandles). False
		when it doesn't have those times in the days it shows"""
		cur = self.pendinggeom(self.datageom)
		own = self.viewspan()
		host = self.host or self
		if (self.host is not None or host.multion()) and cur.tof(span[0]) is None:
			host.paneto(self, span[0])	# a pane grown to the other's start
			cur = self.pendinggeom(self.datageom)
		v0, v1 = cur.t0, cur.vt1
		width = v1 - v0
		a0, a1 = cur.tof(span[0]), cur.tof(span[1])	# an edge in a closed hour: the edge of it
		if own is not None and span[0] <= own[0] and own[1] <= span[1]:	# all of it in the other: it stays
			t0 = v0
		elif a0 is None or a1 is None or a1 <= a0:
			return False
		elif a1 - a0 >= width:	# it shows a part of the other
			t0 = min(max(v0, a0), a1 - width)
		else:
			room = min(followroom(width, cur.cw), (width - (a1 - a0)) / 2)
			t0 = min(max(v0, a1 + room - width), a0 - room)
		w0, w1 = cur.lim
		t0 = min(max(t0, w0), max(w0, w1 - width))	# not past the days it has
		v = (*cur.withcandles(cur.top, cur.bot, t0, t0 + width), t0, t0 + width)
		if v != (cur.top, cur.bot, v0, v1):
			self.setdataview(v)
		return True

	def journalwindows(self):
		"""the other main windows open on this one's journal"""
		host = self.host or self
		return [w for w in QApplication.topLevelWidgets() if isinstance(w, M.MainWindow) and w is not host
			and w.host is None and w.isVisible() and w.journal is not None
			and host.journal is not None and samepath(w.journal.dir, host.journal.dir)]

	def otherwindows(self):
		"""the other main windows in the data view on this one's journal"""
		return [w for w in self.journalwindows() if w.datamode]

	def movechart(self, w, hours, price, fx, fy):
		"""chart w (a pane of this window's multi-TF view, or this window)
		moved to show time hours and price at fx across and fy down, keeping
		its scales; one not reaching that time grows to its day (a pane) or
		shows it (a window); whether a pane went to another day"""
		if not w.datamode or w.datageom is None or not w.datageom.ok or w.datakey is None:
			return False
		cur = w.pendinggeom(w.datageom)
		t = cur.tat(hours)
		grown = False
		if t is None and w is not self and self.paneto(w, hours):	# its chart, of another day
			grown = True
		elif t is None and w is self and not self.multion():	# a window: on to the day or week of hours
			d = tradingday(hours)
			to = ("w", d - timedelta(days=d.weekday())) if w.datakey[0] == "w" else ("d", d)
			if to in self.datapanel.rows and not self.carryview(to, hours) and to[0] == "d":
				self.pickdata(to)
		if t is None:
			if w.datageom is None or not w.datageom.ok:
				return grown
			cur = w.pendinggeom(w.datageom)
			t = cur.tat(hours)
		if t is None:
			return grown
		span, pspan = cur.vt1 - cur.t0, cur.top - cur.bot
		full = span + w.datageom.margin	# the times across the chart, its margin's too
		w0, w1 = cur.lim
		t0 = min(max(cur.startat(t, fx, full), w0), max(w0, w1 - span))
		top = price + fy * pspan
		w.setdataview((top, top - pspan, t0, t0 + span))
		if w.datageom is not None:
			p = w.datageom.where(hours, price)
			w.view.setcross(QPointF(*p) if p is not None else None)
		return grown

	def multistep(self, n):
		"""move the end of the multi-TF view n steps of five minutes"""
		if not self.multion() or self.multiend is None or self.datakey is None:
			return
		self.alignpanes(self.datakey, self.multiend + n * 300)

	def slottf(self, slot):
		"""the time frame of the pane of slot in the layout (View ▸ Time
		Frame with the pane selected), if there is data of it"""
		import multitf
		tf = multitf.tfof(self.multilayout(), slot) or slot
		if not self.hasdatatf(tf):
			return slot if slot < multitf.NEW and self.hasdatatf(slot) else 15
		return tf if tf > 0 else 15

	def setpanetf(self, w, tf, keep=None):
		"""show pane w (or this window, the middle one) of the multi-TF view
		in time frame tf, kept for its place in the layout; keep as
		setdatatf's: the others stay as they are, else all are aligned
		to the now again"""
		import multitf
		if tf == w.datatf:
			return
		slot = getattr(w, "slot", multitf.HOST) if w is not self else multitf.HOST
		self.savelayout(multitf.settf(self.multilayout(), slot, tf))
		if w.adjuster is not None:
			w.adjuster.finish(False)
		w.view.commitedit()
		at = w.tfanchor() if keep == "middle" else keep
		span = w.keptspan(tf)	# its candles as wide as now
		w.datatf = tf
		w.contn = multitf.spec(tf)[1]
		self.settfs(None, tf)
		key = self.datakey if self.datakey is not None and self.datakey[0] == "d" else self.dayrow()
		if key is None:
			return
		end = self.multiend or self.multiendof(key)
		if at is None:
			self.alignpanes(key, end, spans={w: span} if span else None)
			return
		self.alignpane(w, end, getattr(self, "tradeshown", None), self.getlow(), getattr(self, "multiweek", None), span)
		self.multititles()
		g = w.datageom
		if g is None or not g.ok or w.datakey is None:
			return
		cur = w.pendinggeom(g)
		if cur.tat(at[0]) is None and not self.paneto(w, at[0]):
			return
		cur = w.pendinggeom(w.datageom)
		v = chartview.anchoredview(cur, cur.vt1 - cur.t0, at)
		if v is not None:
			w.datazooms[(*w.datakey, w.datashowntf)] = v
			w.showdata(w.datakey, force=True)

	def savemulti(self, path, pane=None):
		"""save the multi-TF view as it is, the indicators run for it, at
		path (a PNG), or only its pane pane (a window of multiwins): whether
		it did"""
		if pane is not None and not self.multion():
			return self.savechart(path)
		if not self.multion():
			return False
		for _, w in self.multiwins():
			w.view.commitedit()
		QApplication.processEvents()
		wins = [w for _, w in self.multiwins() if w.datakey is not None and w.view.hasimage()]
		for w in wins:	# at the size of its pane now (drawn again only if it isn't)
			w.viewresized()
		clock = time.time()	# the runs of the indicators still to come, made (each pane drawn again when they are)
		while any(getattr(w, "datapending", False) for w in wins) and time.time() - clock < 60:
			QApplication.processEvents()
			time.sleep(0.01)
		for w in wins:	# those missing, made now; the others stay as shown, zoom, drawings and all
			if getattr(w, "datapending", False):
				w.redrawdata(wait=True)
		QApplication.processEvents()
		try:
			os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
		except OSError:
			return False
		if pane is not None:
			return capture.withfacts(pane.view.grab().toImage(), pane.chartfacts()).save(path, "PNG")
		return capture.withfacts(self.grid.grab().toImage(), self.multifacts(wins)).save(path, "PNG")

	def savechart(self, path):
		"""save the chart of the data view as it is, the indicators run for
		it, at path (a PNG), with the charts inset on it: whether it did"""
		self.view.commitedit()
		QApplication.processEvents()
		wins = [self] + self.insetwins()
		clock = time.time()
		while any(getattr(w, "datapending", False) for w in wins) and time.time() - clock < 60:
			QApplication.processEvents()
			time.sleep(0.01)
		for w in wins:
			if getattr(w, "datapending", False):
				w.redrawdata(wait=True)
		QApplication.processEvents()
		try:
			os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
		except OSError:
			return False
		return capture.withfacts(self.view.grab().toImage(), self.chartfacts()).save(path, "PNG")

	def chartfacts(self):
		"""what the data chart shown is about, kept in its images (see
		capture.withfacts): its symbol, chart (kind, day), time frame, the
		trades drawn on it (entry, stop, target, exit: [UTC s, price]) and
		its time marks (Mark Time); None off the data view"""
		g = self.datageom
		if not self.datamode or self.datakey is None or g is None or not g.ok or self.data is None:
			return None
		def at(it, p):
			q = it.mapToScene(p)
			return [int(round(g.utcof(g.t(q.x())))), round(float(g.price(q.y())), 2)]
		trades, marks = [], []
		for it in self.view.shapes():
			kind = getattr(it, "kind", None)
			if kind == "trade":
				pts = [at(it, p) for p in it.pts]
				trades.append({"long": it.dir() > 0, "entry": pts[0], "stop": pts[1], "target": pts[2],
					"exit": pts[3] if len(pts) > 3 else None, "label": it.label})
			elif kind == "line" and getattr(it, "mark", False) and it.mapToScene(it.p1).x() == it.mapToScene(it.p2).x():
				marks.append({"time": at(it, it.p1)[0], "label": getattr(it, "label", "")})
		kind, d = self.datakey
		return {"symbol": self.data.symbol, "kind": kind, "day": d.isoformat(), "tf": self.datashowntf,
			"trades": trades, "marks": sorted(marks, key=lambda m: m["time"])}

	def multifacts(self, wins):
		"""chartfacts of the multi-TF view of panes wins: those of its first
		pane, with the time frames of all (tfs), and the trades and marks
		of all of them, once each"""
		all_ = [f for f in (w.chartfacts() for w in wins) if f]
		if not all_:
			return None
		got = {**all_[0], "tf": None, "tfs": [f["tf"] for f in all_], "trades": [], "marks": []}
		for f in all_:
			for t in f["trades"]:
				if not any(t["entry"][0] == x["entry"][0] and t["long"] == x["long"] for x in got["trades"]):
					got["trades"].append(t)
			for m in f["marks"]:
				if all(m["time"] != x["time"] for x in got["marks"]):
					got["marks"].append(m)
		got["marks"].sort(key=lambda m: m["time"])
		return got

	def reanchor(self, v):
		"""in the continuous view, view v of the chart shown with its middle
		on a day or week around it: show that one instead, at the same
		place; True when it did"""
		g = self.datageom
		if self.host is not None or self.multion():	# the panes stay at the time they were put at
			return False
		if v is None or g is None or not g.segs or self.datakey is None:
			return False
		r0, r1 = dataview.trange(g.kind)
		per = g.per()
		k = round(((v[2] + v[3]) / 2 - (r0 + r1) / 2) / per)
		seg = next((sg for sg in g.segs if sg[0] == k), None)
		if k == 0 or seg is None:
			return False
		return self.carryview((g.kind, seg[1]))

	def carryview(self, to, at=None):
		"""in the continuous view, the chart of data row to (of the kind
		shown) shown at the times and prices shown now, its scales kept:
		the same place, named after another day or week. With at, a time
		(see Geom.when) not in that view, or with less than its room
		(followroom) to an edge, moved just past it, that room in from the
		edge it went out by (in the middle when the view isn't near), and
		its prices moved to its candles as a scroll by hand does (see
		Geom.withcandles), moved in time or not. The one way a continuous chart
		goes to another day or week as it moves (scrolled, following
		another window, synced); True when it did, False when it can't
		(not continuous, another kind, nowhere to put it)"""
		g = self.datageom
		if (not self.continuous() or g is None or not g.ok or g.periods or self.datakey is None
				or to[0] != self.datakey[0] or not g.segs):
			return False
		cur = self.pendinggeom(g)
		top, bot, t0now, t1now = cur.top, cur.bot, cur.t0, cur.vt1
		span = t1now - t0now
		seg = next((sg for sg in g.segs if sg[1] == to[1]), None)
		v, t, off = None, None, 0	# off: the t of to's day in cur's
		tf = self.datashowntf
		if seg is not None:	# around the one shown: the same t, less its days before
			off = seg[0] * g.per()
			v = (top, bot, t0now - off, t1now - off)
			t = cur.tat(at) if at is not None else None
			t = t - off if t is not None else None
		if t is None and (at is not None or v is None):	# out of the days it has: those of to
			width, height = self.datasize(to[0], tf)
			low = self.getlow() if m15.needslow(tf) else None
			ng = dataview.Geom(self.data, to[0], to[1], tf, low, None, 0, width, True, self.contn, height)
			t = ng.tat(at) if at is not None else None
			if t is None and v is None:
				return False
			cur, off = ng, 0
		room = followroom(span, cur.cw)
		if t is not None and (v is None or not v[2] + room <= t <= v[3] - room - cur.cw):
			if v is None:
				t0 = t - 0.5 * span
			elif t < v[2] + room:
				t0 = t - room
			else:
				t0 = t + cur.cw + room - span
			v = (top, bot, t0, t0 + span)
		if at is not None and v is not None:
			v = (*cur.withcandles(v[0], v[1], v[2] + off, v[3] + off), v[2], v[3])
		if to == self.datakey:
			if v != (top, bot, t0now, t1now):
				self.setdataview(v)
			return True
		self.datazooms.pop((*self.datakey, tf), None)
		self.datazooms[(*to, tf)] = v
		self.showdata(to)
		return True

	MAXCONTN = 120	# the trading days each way a continuous chart can grow to (see widen)

	def widen(self, v):
		"""view v of the continuous chart within half its width of the
		first or last day the chart has (the last one only in a window,
		as a pane ends at its now): twice as many days each way, the chart
		drawn again, so the candles go on; True when it did"""
		g = self.datageom
		if v is None or g is None or not g.segs or self.datakey is None or g.contn >= self.MAXCONTN:
			return False
		pane = self.host is not None or self.multion()
		half = (v[3] - v[2]) / 2
		ks = [k for k, _, _ in g.segs]
		early = v[2] < g.lim[0] + half and min(ks) <= -g.contn	# and there may be days before those it has
		late = not pane and v[3] > g.lim[1] - half and max(ks) >= g.contn
		if not early and not late:
			return False
		self.contn = min(self.MAXCONTN, g.contn * 2)
		self.showdata(self.datakey, force=True)
		return True

	EDGEPUSH = 150	# pixels of scrolling past the start or end of a chart that go to the one before or after

	def edgepush(self, dx, cur):
		"""a scroll of dx pixels (to the right: earlier times) that the chart
		cur can't follow: once EDGEPUSH of them add up, the day or week
		before or after, in the same time frame, with as much of its times
		and prices shown; True when it went"""
		now = time.monotonic()
		a = getattr(self, "edgeacc", None)
		if a is None or (a[0] > 0) != (dx > 0) or now - a[1] > 0.6:
			a = [0, now]
		a[0] += dx
		a[1] = now
		self.edgeacc = a
		if abs(a[0]) < self.EDGEPUSH:
			return False
		self.edgeacc = None
		if not self.toneighbour(-1 if dx > 0 else 1, cur):
			return False
		self.edgequiet = now + 0.5
		return True

	def toneighbour(self, step, cur):
		"""show the day or week step (-1, 1) from the one of geometry cur,
		as much of it shown as of cur, from where cur was left; True when
		there is one"""
		if cur.periods or self.datakey is None:
			return False
		kind = self.datakey[0]
		keys = [k for k in self.datapanel.keys() if k[0] == kind]
		if self.datakey not in keys:
			return False
		i = keys.index(self.datakey) + step
		if not 0 <= i < len(keys):
			return False
		to, tf = keys[i], self.datashowntf
		low = self.getlow() if m15.needslow(tf) else None
		v = dataview.edgeview(self.data, to[0], to[1], tf, low, cur.vt1 - cur.t0, cur.top - cur.bot, step < 0)
		key = (*to, tf)
		if v is None:
			self.datazooms.pop(key, None)
		else:
			self.datazooms[key] = v
		self.showdata(to)
		return True
