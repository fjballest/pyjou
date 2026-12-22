#
# The studies of the data charts: drawings of a chart that go together,
# with a short label (london, nyam, trade12). A chart shows one study,
# and what is drawn there is of that study, or all its drawings; its row
# in the data list has a chip for each, to show it. Study… (Edit menu)
# puts the drawings selected in a study, or shows another one; Drawings
# to Data asks which study the capture's go to; a trade gone to from
# Import Operations is study trade<its number>. On the list, Del removes
# the study shown, a chip dragged moves it among the others (the order is
# kept in the journal), and the mouse held on one renames it (a part of
# MainWindow, mainwin.py).
#
import re

from PySide6.QtGui import QAction, QUndoCommand
from PySide6.QtWidgets import QInputDialog

import m15

import mainwin as M

STUDYMAX = 24	# the characters of a study's label, at most
RECENTKEY = "studies"	# the setting with the labels used last, most recent first
RECENTMAX = 12	# the labels kept there
TRADESTUDY = "trade"	# a trade's study: trade<its number>

def studykey(label):
	"""to sort labels as people do: trade2 before trade10"""
	return [(0, int(p), "") if p.isdigit() else (1, 0, p.lower()) for p in re.split(r"(\d+)", label) if p]

def cleanlabel(text):
	"""a study's label from text: its words joined by -, STUDYMAX
	characters at most; "" for none"""
	return "-".join(str(text or "").split())[:STUDYMAX]

def recentstudies():
	"""the labels of the studies used last, most recent first"""
	v = M.settings().value(RECENTKEY, [])
	if isinstance(v, str):
		v = [v]
	return [cleanlabel(x) for x in v or [] if cleanlabel(x)]

def usedstudy(label):
	"""label was used: first of recentstudies"""
	if label:
		M.settings().setValue(RECENTKEY, ([label] + [x for x in recentstudies() if x != label])[:RECENTMAX])

def tradestudy(n):
	"""the study of trade number n"""
	return f"{TRADESTUDY}{n}"

class StudyCmd(QUndoCommand):
	"""drawings put in a study (None: in none)"""
	def __init__(self, items, study):
		super().__init__(f"Study {study}" if study else "No study")
		self.items = [(it, getattr(it, "study", None)) for it in items]
		self.study = study

	def redo(self):
		for it, _ in self.items:
			it.study = self.study

	def undo(self):
		for it, was in self.items:
			it.study = was

class StudiesMixin:
	"""the studies of the data charts: drawings of a chart that go together, labelled"""
	def studyshown(self):
		"""the label of the study the chart shows, None for all its
		drawings: the window's (a pane's: of the window it is in), while it
		is on the same row of the data list"""
		host = self.host or self
		s = getattr(host, "datastudy", None)
		return s[1] if s is not None and s[0] == host.datakey else None

	def chartstudies(self, kind, d):
		"""the labels of the studies of the charts of day or week d (or all
		the data, kind h), in any time frame, saved or not, sorted"""
		if self.data is None:
			return []
		pfx = M.DRAWPFX + f"{kind}:{d.isoformat()}:"
		pend = {int(n[len(pfx):]): v for n, v in self.pending.items() if n.startswith(pfx)}
		got = set()
		for tf in set(self.data.drawntfs(kind, d)) | set(pend):
			got |= m15.studiesof(pend[tf]) if tf in pend else self.data.studies(kind, d, tf)
		order = [x for x in self.data.studyorder(kind, d) if x in got]	# as put by hand, the new ones after
		return order + sorted(got - set(order), key=studykey)

	def chartdrawings(self, kind, d):
		"""{tf: drawing} of the charts of day or week d (or the HTF), not
		saved or as saved"""
		pfx = M.DRAWPFX + f"{kind}:{d.isoformat()}:"
		got = {int(n[len(pfx):]): v for n, v in self.pending.items() if n.startswith(pfx)}
		for tf in self.data.drawntfs(kind, d):
			if tf not in got:
				got[tf] = self.data.readdrawing(kind, d, tf)
		return {tf: v for tf, v in got.items() if v}

	def restudy(self, key, fn):
		"""the shapes of the charts of row key in every time frame made
		fn(shape) (None: gone), not saved yet; how many changed. The charts
		shown are shown again"""
		host = self.host or self
		n = 0
		for tf, dr in host.chartdrawings(*key).items():
			shapes, changed = [], 0
			for sh in dr.get("shapes", []):
				new = fn(sh)
				changed += new != sh
				if new is not None:
					shapes.append(new)
			if changed:
				host.pending[host.drawkey(key, tf)] = {**dr, "shapes": shapes}
				n += changed
		if n and host.datakey == key:
			for w in ([x for _, x in host.multiwins()] if host.multion() else [host]):
				if w.datakey is not None:
					w.showdata(w.datakey, force=True)
		host.updatetitle()
		host.datapanel.tree.viewport().update()
		return n

	def removestudy(self, key, label):
		"""remove study label of row key: its drawings, in every time frame, not saved yet"""
		host = self.host or self
		n = host.restudy(key, lambda sh: None if sh.get("study") == label else sh)
		if host.datastudy == (key, label):
			host.pickstudy(key, None)
		host.statusBar().showMessage(f"Study {label} removed, {n} drawing{'s' if n != 1 else ''}: "
			"not saved yet (close without saving to keep it)", 8000)
		return n

	def renamestudy(self, key, old, new):
		"""study old of row key called new (joined to it, if there is one), not saved yet"""
		host = self.host or self
		new = cleanlabel(new)
		if not new or new == old:
			return 0
		order = host.data.studyorder(*key)
		if old in order:
			order = [new if x == old else x for x in order]
			host.data.savestudyorder(*key, list(dict.fromkeys(order)))
		if host.datastudy == (key, old):
			host.datastudy = (key, new)
		n = host.restudy(key, lambda sh: {**sh, "study": new} if sh.get("study") == old else sh)
		usedstudy(new)
		return n

	def movestudy(self, key, label, at):
		"""study label of row key moved to place at among the others in the list"""
		host = self.host or self
		order = [x for x in host.chartstudies(*key) if x != label]
		order.insert(max(0, min(at, len(order))), label)
		host.data.savestudyorder(*key, order)
		host.datapanel.tree.viewport().update()

	def pickstudy(self, key, study):
		"""data row key picked by hand, to show study (None: all its drawings)"""
		host = self.host or self
		again = key == host.datakey and study != host.studyshown()
		host.datastudy = (key, study) if study else None
		host.pickdata(key, force=again)
		if again and host.multion():
			for _, w in host.multiwins():
				if w is not host and w.datakey is not None:
					w.showdata(w.datakey, force=True)

	def asklabel(self, title, text, labels, first=""):
		"""a study's label, asked (labels offered, first shown); None if cancelled"""
		got, ok = QInputDialog.getItem(self, title, text, labels, labels.index(first) if first in labels else 0, True)
		return cleanlabel(got) if ok else None

	def studylabels(self, key, first=""):
		"""the labels to offer for chart key: first, its own, the recent ones"""
		got = [first] if first else []
		for x in self.chartstudies(*key) + recentstudies():
			if x not in got:
				got.append(x)
		return got

	def studypane(self):
		"""the window whose drawings Study… and Select All work on: the
		pane last used in the multi-TF view, else this one"""
		host = self.host or self
		return getattr(host, "selected", host) if host.multion() else host

	def selecteddrawings(self):
		w = self.studypane()
		return [it for it in w.view.scene().selectedItems() if it is not w.view.pixitem and hasattr(it, "todict")]

	def selectalldrawings(self):
		"""Select All Drawings: every drawing of the chart or capture shown"""
		v = self.studypane().view
		if v.drawing is not None or not v.hasimage():
			return
		for it in v.shapes():
			if hasattr(it, "todict"):
				it.setSelected(True)

	def putinstudy(self, label):
		"""put the drawings selected in study label ("" none), as one undo step"""
		host = self.host or self
		sel = self.selecteddrawings()
		shown = host.studyshown()
		if not sel:
			return
		if not label and shown:
			host.statusBar().showMessage(f"Shown as {shown}, a drawing is of a study: "
				"pick all the drawings to take them out of it", 6000)
			return
		usedstudy(label)
		self.studypane().view.undo.push(StudyCmd(sel, label or None))
		what = f"in study {label}" if label else "out of their study"
		host.statusBar().showMessage(f"{len(sel)} drawing{'s' if len(sel) > 1 else ''} put {what}"
			+ (", shown till the chart is shown again" if shown and label != shown else ""), 6000)

	def fillstudies(self, m):
		"""the menu of the Study button: all the drawings, the chart's
		studies (the one shown checked), a new one, and where to put the
		drawings selected"""
		host = self.host or self
		m.clear()
		if not host.datamode or host.datakey is None:
			return
		key = host.datakey
		shown = host.studyshown()
		own = host.chartstudies(*key)
		if shown and shown not in own:
			own.append(shown)
		def add(menu, text, fn, checked=None):
			a = QAction(text, menu)
			if checked is not None:
				a.setCheckable(True)
				a.setChecked(checked)
			a.triggered.connect(lambda _=False: fn())
			menu.addAction(a)
			return a
		add(m, "All Drawings", lambda: host.pickstudy(key, None), shown is None)
		for x in own:
			add(m, x, lambda x=x: host.pickstudy(key, x), x == shown)
		add(m, "New Study…", lambda: host.newstudy(key))
		m.addSeparator()
		sel = self.selecteddrawings()
		put = m.addMenu(f"Put {len(sel)} Selected In" if sel else "Put Selected In")
		put.setEnabled(bool(sel))
		for x in host.studylabels(key):
			add(put, x, lambda x=x: host.putinstudy(x))
		add(put, "New Study…", host.putnewstudy)
		if not shown:
			add(put, "No Study", lambda: host.putinstudy(""))

	def putnewstudy(self):
		"""put the drawings selected in a new study, its label asked"""
		label = self.asklabel("New Study", "Label of the study of the drawings selected:", [""])
		if label:
			self.putinstudy(label)

	def newstudy(self, key):
		"""show a new study of chart key, its label asked: empty till something is drawn"""
		label = self.asklabel("New Study", "Label of the study (london, nyam, trade12…):", [""])
		if label:
			usedstudy(label)
			self.pickstudy(key, label)

	def askstudy(self):
		"""Study…: with drawings selected on the chart, put them in a study
		(asked; none takes them out of theirs when all the drawings are
		shown); without, show a study of the chart (a new one is empty till
		something is drawn), or all its drawings"""
		host = self.host or self
		if not host.datamode or host.datakey is None or not self.studypane().view.hasimage():
			return
		shown = host.studyshown()
		sel = self.selecteddrawings()
		if sel:
			label = host.asklabel("Study", f"Study of the {len(sel)} drawing{'s' if len(sel) > 1 else ''} selected "
				"(empty: none):", [""] + host.studylabels(host.datakey), shown or "")
			if label is not None:
				host.putinstudy(label)
			return
		label = host.asklabel("Study", "Study to show (empty: all the drawings):",
			[""] + host.studylabels(host.datakey), shown or "")
		if label is None:
			return
		usedstudy(label)
		host.pickstudy(host.datakey, label or None)
