#
# Browsing the studies of the data charts (a part of MainWindow,
# mainwin.py): a form that stays on top listing the objects of a study
# (Browse Objects… on its chip), or all the studies, by month and week
# (View ▸ Studies…); a click shows a study or an object, the ✕ by one
# removes it (not saved until the drawings are).
#
import math
from datetime import datetime
from zoneinfo import ZoneInfo

from PySide6.QtCore import Qt
from shiboken6 import isValid
from PySide6.QtWidgets import QHeaderView, QLabel, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

import dataview
import m15
from journal import weekmonth
from util.drawbar import lookname

DELMARK = "✕"	# the column that removes the row's study or object, by a click
OBJPAD = 0.5	# of an object's times, shown before and after it when it is shown
OBJSPAN = 3600	# seconds shown after an object that goes on to the future
KINDNAMES = {"rect": "box", "circle": "ellipse"}	# kinds of shapes as the user knows them

def objectname(sh, tf, tp):
	"""what a row of the form says of shape sh drawn in tf (tp: kept in
	times and prices): its kind, its label or text, the look it was made
	with (in brackets, unless it is its label), its time frame and when it
	starts"""
	kind = sh.get("kind", "?")
	text = str(sh.get("label") or sh.get("text") or "").split("\n")[0][:40]
	got = KINDNAMES.get(kind, kind) + (f" “{text}”" if text else "")
	name = lookname(sh)
	if name and name != text:
		got += f" [{name}]"
	got += f" · {m15.tfname(tf)}"
	a = dataview.timespan(sh)[0] if tp else -math.inf
	if math.isfinite(a):
		got += datetime.fromtimestamp(a, ZoneInfo("America/New_York")).strftime(" · %a %d %b %H:%M")
	return got

class StudyBrowser(QWidget):
	"""a form that stays on top with a tree of studies and objects: nodes
	gives it [(text, what, [children])], what being what a click on the
	row does (see StudyBrowseMixin.browsed); the ✕ by a row removes it"""
	def __init__(self, win, title, nodes):
		super().__init__(win, Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
		self.win = win
		self.nodes = nodes
		self.setWindowTitle(title)
		self.info = QLabel("Click a study or an object to show it; ✕ removes it (not saved until the drawings are)")
		self.info.setWordWrap(True)
		self.tree = QTreeWidget()
		self.tree.setColumnCount(2)
		self.tree.setHeaderHidden(True)
		self.tree.header().setStretchLastSection(False)
		self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
		self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
		self.tree.itemClicked.connect(self.clicked)
		lay = QVBoxLayout(self)
		lay.addWidget(self.info)
		lay.addWidget(self.tree)
		self.resize(420, 520)
		self.fill()

	def fill(self):
		"""the tree again, from nodes, the rows open kept open"""
		was = {self.path(it) for it in self.items() if it.isExpanded()}
		first = not self.tree.topLevelItemCount()
		self.tree.clear()
		def add(parent, nodes):
			for text, what, kids in nodes:
				it = QTreeWidgetItem([text, DELMARK if what is not None and what[0] != "goto" else ""])
				it.setData(0, Qt.ItemDataRole.UserRole, what)
				it.setToolTip(1, "remove it")
				(parent.addChild if parent is not None else self.tree.addTopLevelItem)(it)
				add(it, kids)
		add(None, self.nodes())
		for it in self.items():
			it.setExpanded(self.path(it) in was or (first and it.childCount() and it.child(0).childCount() == 0))
		if not self.tree.topLevelItemCount():
			self.tree.addTopLevelItem(QTreeWidgetItem(["No objects"]))

	def items(self):
		got = []
		def walk(it):
			got.append(it)
			for i in range(it.childCount()):
				walk(it.child(i))
		for i in range(self.tree.topLevelItemCount()):
			walk(self.tree.topLevelItem(i))
		return got

	@staticmethod
	def path(it):
		"""the texts from the top to row it: what says it is the same row"""
		got = []
		while it is not None:
			got.append(it.text(0))
			it = it.parent()
		return tuple(reversed(got))

	def clicked(self, it, col):
		what = it.data(0, Qt.ItemDataRole.UserRole)
		if what is None:
			it.setExpanded(not it.isExpanded())
			return
		if col == 1 and what[0] != "goto":
			self.win.browseremove(what)
			self.fill()
		else:
			self.win.browsed(what)

class StudyBrowseMixin:
	"""Browse Objects… and View ▸ Studies…: the forms that list the
	studies and their objects (see StudyBrowser)"""
	def browseobjects(self, key, label):
		"""Browse Objects… of study label of row key (or a global study, key
		of a week's or a month's global drawings)"""
		host = self.host or self
		where = "global " if dataview.isglobal(key) else ""
		host.openbrowser(f"Objects of {where}study {label}", lambda: host.objectnodes(key, label))

	def viewstudies(self):
		"""View ▸ Studies…: every study with objects, by month and week"""
		host = self.host or self
		host.openbrowser("Studies", host.studynodes)

	def openbrowser(self, title, nodes):
		"""a form of title listing nodes, the one there is of that title
		brought up again (filled again) if open"""
		self.browsers = [b for b in getattr(self, "browsers", []) if isValid(b) and b.isVisible()]
		f = next((b for b in self.browsers if b.windowTitle() == title), None)
		if f is None:
			f = StudyBrowser(self, title, nodes)
			f.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)	# closed: gone, a new one the next time
			self.browsers.append(f)
		else:
			f.nodes = nodes
			f.fill()
		f.show()
		f.raise_()
		f.activateWindow()
		return f

	def refreshbrowsers(self):
		"""the forms open listing again what there is now"""
		for b in getattr(self.host or self, "browsers", []):
			if isValid(b) and b.isVisible():
				b.fill()

	def drawingsof(self, key):
		"""{tf: drawing} of a row's charts, or of a week's or a month's global drawings"""
		if not dataview.isglobal(key):
			return self.chartdrawings(*key)
		got = {t: self.globaldrawing(k, t) for k, t in self.globalkept() if k == key}
		return {t: v for t, v in got.items() if v}

	def objectnodes(self, key, label):
		"""the rows of the objects of study label of key, by time"""
		got = []
		for tf, dr in sorted(self.drawingsof(key).items()):
			tp = dataview.istimeprice(dr)
			for sh in dr.get("shapes", []):
				if dataview.studyof(sh) == label:
					a = dataview.timespan(sh)[0] if tp else -math.inf
					got.append((a, objectname(sh, tf, tp), ("object", key, tf, sh, label)))
		got.sort(key=lambda x: x[0])
		return [(text, what, []) for _, text, what in got]

	def studynodes(self):
		"""the rows of every study with objects: months, their weeks, the
		studies of a week (its global ones too) and of its days, and their
		objects; the HTF's first"""
		data = self.data
		if data is None:
			return []
		def studies(key, labels):
			return [(f"{label} ({len(objs)})", ("study", key, label), objs)
				for label in labels for objs in [self.objectnodes(key, label)] if objs]
		got = []
		h = ("h", data.first())
		if data.first():
			got += [("All the data (HTF)", None, studies(h, self.chartstudies(*h)))]
		months = {}
		for w in data.weeks():
			days = data.daysof(w)
			ym = weekmonth(days) or (w.year, w.month)
			rows = studies((dataview.GLOBALWEEK, w), self.globallabels((dataview.GLOBALWEEK, w)))
			rows += studies(("w", w), self.chartstudies("w", w))
			for d in days:
				kids = studies(("d", d), self.chartstudies("d", d))
				if kids:
					rows.append((f"{d:%a %d %b}", ("goto", ("d", d)), kids))
			if rows:
				months.setdefault(ym, []).append((f"Week {dataview.weektext(w)}", ("goto", ("w", w)), rows))
		for ym in sorted(months, reverse=True):
			mk = (dataview.GLOBALMONTH, datetime(*ym, 1).date())
			rows = studies(mk, self.globallabels(mk)) + months[ym][::-1]
			got.append((datetime(*ym, 1).strftime("%B %Y"), None, rows))
		return [n for n in got if n[2]]

	def browsed(self, what):
		"""a click on a row of a form: a study shown, or an object, or a day or week"""
		host = self.host or self
		if what[0] == "goto":
			host.pickstudy(what[1], None)
		elif what[0] == "study":
			_, key, label = what
			if dataview.isglobal(key):
				host.showglobal(key, label)
			else:
				host.pickstudy(key, label)
		elif what[0] == "object":
			host.showobject(*what[1:])

	def browseremove(self, what):
		"""the ✕ of a row: its study or object removed, not saved yet"""
		host = self.host or self
		if what[0] == "study":
			_, key, label = what
			(host.removeglobal if dataview.isglobal(key) else host.removestudy)(key, label)
		elif what[0] == "object":
			host.removeobject(*what[1:4])
		host.refreshbrowsers()

	def removeobject(self, key, tf, sh):
		"""shape sh of the drawing of key in tf removed, not saved yet"""
		host = self.host or self
		dr = host.drawingsof(key).get(tf)
		shapes = list((dr or {}).get("shapes", []))
		if sh not in shapes:
			host.statusBar().showMessage("That object is no longer there", 5000)
			return
		shapes.remove(sh)
		n = host.drawkey(key, tf)
		host.pending[n] = {**dr, "shapes": shapes}
		host.redrawglobals([n])

	def showglobal(self, key, label):
		"""global study label of key shown: the chart of its first object, with it"""
		objs = self.objectnodes(key, label)
		if objs:
			self.showobject(*objs[0][1][1:])

	def showobject(self, key, tf, sh, label):
		"""object sh (of study label, of the drawing of key in tf) shown:
		its chart (a global one's: the day it starts) in tf with its study,
		in view, selected"""
		host = self.host or self
		dr = host.drawingsof(key).get(tf) or {}
		a, b = dataview.timespan(sh)
		if dataview.isglobal(key):
			if not math.isfinite(a):
				return
			key, label = ("d", m15.dayof(a)), None
		host.pickstudy(key, label)
		host.showtf(key, tf)
		w = host
		if host.multion():
			w = next((x for _, x in host.multiwins() if x.datatf == tf), host)
		g = w.datageom
		if g is None or not g.ok:
			return
		sh = dataview.fitted({**dr, "shapes": [sh]}, g, tf)["shapes"][0]	# one kept in pixels, before: in times and prices
		a, b = dataview.timespan(sh)
		if not math.isfinite(a):
			return
		b = b if math.isfinite(b) else a + OBJSPAN
		t0, t1 = g.tx(a), g.tx(b)
		pad = max((t1 - t0) * OBJPAD, 10)
		lo, hi = g.lim
		t0, t1 = max(t0 - pad, lo), min(t1 + pad, hi)
		p = g.pricesin(t0, t1) if t1 > t0 else None
		if p is not None:
			w.datazooms[(*w.datakey, w.datashowntf)] = (*p, t0, t1)
			w.showdata(w.datakey, force=True)
		w.selectobject(sh)

	def selectobject(self, sh):
		"""the drawing shown that is shape sh selected, alone: of its kind
		and study, the one whose points are nearest its (not its edges:
		those of fibs and lines extended are the chart's)"""
		g, v = self.datageom, self.view
		pts = dataview.anchorpoints(sh)
		if g is None or not pts:
			return
		want = [(g.X(g.tx(t)), g.Y(p)) for t, p in pts]
		def far(it):
			got = dataview.anchorpoints(it.todict())
			return sum(min(abs(x - a) + abs(y - b) for a, b in got) for x, y in want) if got else math.inf
		near = [it for it in v.shapes() if hasattr(it, "todict") and it.todict().get("kind") == sh.get("kind")
			and (getattr(it, "study", None) or "") == (dataview.studyof(sh) or "")]
		v.scene().clearSelection()
		if near:
			min(near, key=far).setSelected(True)
