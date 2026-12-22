#
# The studies of the data charts: drawings of a chart that go together,
# with a short label (london, nyam, trade12). A chart shows one study,
# and what is drawn there is of that study, or all its drawings; its row
# in the data list has a chip for each, to show it. Study… (Edit menu)
# puts the drawings selected in a study, or shows another one; Drawings
# to Data asks which study the capture's go to; a trade gone to from
# Import Operations is study trade<its number> (a part of MainWindow,
# mainwin.py).
#
import re

from PySide6.QtGui import QUndoCommand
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
		return sorted(got, key=studykey)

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

	def askstudy(self):
		"""Study…: with drawings selected on the chart, put them in a study
		(asked; none takes them out of theirs when all the drawings are
		shown); without, show a study of the chart (a new one is empty till
		something is drawn), or all its drawings"""
		host = self.host or self
		w = getattr(host, "selected", host) if host.multion() else host	# the pane last used
		if not host.datamode or host.datakey is None or not w.view.hasimage():
			return
		shown = host.studyshown()
		sel = [it for it in w.view.scene().selectedItems() if it is not w.view.pixitem and hasattr(it, "todict")]
		if sel:
			label = host.asklabel("Study", f"Study of the {len(sel)} drawing{'s' if len(sel) > 1 else ''} selected "
				"(empty: none):", [""] + host.studylabels(host.datakey), shown or "")
			if label is None:
				return
			if not label and shown:
				host.statusBar().showMessage(f"Shown as {shown}, a drawing is of a study: "
					"pick all the drawings (the row) to take them out of it", 6000)
				return
			usedstudy(label)
			w.view.undo.push(StudyCmd(sel, label or None))
			what = f"in study {label}" if label else "out of their study"
			host.statusBar().showMessage(f"{len(sel)} drawing{'s' if len(sel) > 1 else ''} put {what}"
				+ (", shown till the chart is shown again" if shown and label != shown else ""), 6000)
			return
		label = host.asklabel("Study", "Study to show (empty: all the drawings):",
			[""] + host.studylabels(host.datakey), shown or "")
		if label is None:
			return
		usedstudy(label)
		host.pickstudy(host.datakey, label or None)
