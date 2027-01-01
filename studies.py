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
import contextlib
import os
import shutil
import tempfile
import time
import zipfile
from datetime import date
import json

from PySide6.QtGui import QAction, QUndoCommand
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox

from util.busy import Busy, busy
from util.drawing import DRAWVERSION

from capture import weekname
from journal import capturename
import datamode
import dataview
import hides
import m15

import mainwin as M

STUDYMAX = 24	# the characters of a study's label, at most
RECENTKEY = "studies"	# the setting with the labels used last, most recent first
RECENTMAX = 12	# the labels kept there
TRADESTUDY = "trade"	# a trade's study: trade<its number>
CAPTURESTUDIES = "ldn, ny, pm"	# the studies of a day's captures, by their order (Captures to Studies)
CAPSTUDIESKEY = "capturestudies"	# the setting with those typed last
STUDYPAD = 0.15	# of the times of a study's drawings, shown before and after them
STUDYMIN = 6	# candles shown at least before and after them
CAPTURESTUDY = "capture"	# the study of a capture past those: capture<its place>
ANONSTUDY = "anon"	# the study started for a drawing with no study near it (anon2, anon3… when taken)

studykey = dataview.studykey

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

def isofrow(e, key):
	"""whether capture e is one of data row key: of its day, its week, or the HTF"""
	kind, d = key
	if kind == "h":
		return e.htf
	if kind == "w":
		return e.week and e.weekmonday() == d
	return not e.week and not e.htf and e.day == d

def rowname(key):
	"""the name of data row key in exports, as that of its captures:
	day261202, day261129weekprof (its week), htf261130"""
	kind, d = key
	week = kind == "w"
	return capturename(weekname(d) if week else d, week, htf=kind == "h")[:-len(".png")]

class StudyCmd(QUndoCommand):
	"""drawings put in a study (None: in none), with the owner each one
	gets: owners(it), as it goes in or out of the global study (see
	StudiesMixin.studyowner)"""
	def __init__(self, items, study, owners):
		super().__init__(f"Study {study}" if study else "No study")
		self.items = [(it, getattr(it, "study", None), getattr(it, "owner", None), owners(it)) for it in items]
		self.study = study

	def redo(self):
		for it, _, _, owner in self.items:
			it.study = self.study
			it.owner = owner

	def undo(self):
		for it, was, owner, _ in self.items:
			it.study = was
			it.owner = owner

def drawnas(drawing):
	"""what drawing (a capture's) draws, the same for two with the same
	shapes in any order: to tell a capture that copies another"""
	shapes = (drawing or {}).get("shapes", [])
	return tuple(sorted(json.dumps(sh, sort_keys=True) for sh in shapes))

class StudiesMixin:
	"""the studies of the data charts: drawings of a chart that go together, labelled"""
	def studyshown(self):
		"""the label of the study the chart shows, None for all its
		drawings: the window's (a pane's: of the window it is in), while it
		is on the same row of the data list"""
		host = self.host or self
		s = getattr(host, "datastudy", None)
		return s[1] if s is not None and s[0] == host.datakey else None

	def studiesshown(self):
		"""what the chart shows (see dataview.instudy): None for all its
		drawings, a label, or a tuple of them when shift-clicks added
		others to it (studyshown first: what is drawn goes there)"""
		host = self.host or self
		main = self.studyshown()
		more = getattr(host, "datamore", None)
		if main is None or not more or more[0] != host.datakey:
			return main
		return (main, *more[1])

	def severalshown(self):
		"""whether the chart shows more than one study: all its drawings,
		or a few (see clickstudy)"""
		shown = self.studiesshown()
		return shown is None or isinstance(shown, tuple)

	def drawstudy(self):
		"""the study what is drawn goes in (see newdrawn): the one shown;
		with several, the one picked for the row (datadest: by the drawings
		near the first one drawn, or those scrolled to), None till then"""
		host = self.host or self
		shown = host.studiesshown()
		if not host.severalshown():
			return shown
		d = getattr(host, "datadest", None)
		if d is None or d[0] != host.datakey or (shown is not None and d[1] not in shown):
			return None
		return d[1]

	def setdrawstudy(self, label):
		"""the study what is drawn goes in, with several shown: label, one
		of them (added to those shown, if it isn't)"""
		host = self.host or self
		key = host.datakey
		shown = host.studiesshown()
		host.datadest = (key, label)
		if isinstance(shown, tuple) and label not in shown:
			host.datamore = (key, tuple(shown[1:]) + (label,))
		if host.datamode:
			host.datapanel.tree.viewport().update()
			host.showstudybtn()

	def showstudybtn(self):
		"""the Study button says the study shown and the one drawn in"""
		host = self.host or self
		host.studybtn.setText(datamode.studybtntext(host.studiesshown(), host.drawstudy()))

	def newanon(self, key):
		"""the label of a new study of row key for drawings with none near
		them: anon, else anon2, anon3…"""
		have = set(self.chartstudies(*key))
		n = 1
		while (ANONSTUDY if n == 1 else f"{ANONSTUDY}{n}") in have:
			n += 1
		return ANONSTUDY if n == 1 else f"{ANONSTUDY}{n}"

	def neareststudy(self, p, inview=True):
		"""the study of the drawing of this window's chart nearest scene
		point p, of those of studies shown (not of none, nor global, nor
		those of other charts shown here), in view when inview; None
		without one"""
		host = self.host or self
		shown = host.studiesshown()
		v = self.view
		seen = v.mapToScene(v.viewport().rect()).boundingRect()
		best = None
		for it in v.shapes():
			label = getattr(it, "study", None)
			if not label or getattr(it, "owner", None) or not it.isVisible():
				continue
			if isinstance(shown, tuple) and label not in shown:
				continue
			r = it.sceneBoundingRect()
			if inview and not r.intersects(seen):
				continue
			dx = max(r.left() - p.x(), 0, p.x() - r.right())
			dy = max(r.top() - p.y(), 0, p.y() - r.bottom())
			d = dx * dx + dy * dy
			if best is None or d < best[0]:
				best = (d, label)
		return best[1] if best else None

	def newdrawn(self, it):
		"""drawing it, just made on this window's data chart (drawn, pasted
		or copied), goes on m15 and above (GLOBALTF) in the global study
		drawn in (globaldest), kept with the global drawings of its week
		(or month, see globalowner); else in the study shown; with several
		shown (all the drawings, or a few), in that of the drawings in view nearest it,
		else in the study drawn in (see drawstudy), else in a new one
		(newanon); that is the one drawn in from then on"""
		host = self.host or self
		if not host.datamode or self.datakey is None:
			return
		mark = not dataview.isshared({"kind": it.kind, "label": getattr(it, "label", "")})	# a trade's, of its chart
		if self.datashowntf >= dataview.GLOBALTF and not mark:	# m15 and above: global, shown with every study
			it.study = host.globaldest
			it.owner = self.globalowner(it, self.datashowntf)	# kept with its week's or month's (see keepshared)
			return
		label = host.drawstudy()
		if host.severalshown():
			label = self.neareststudy(it.sceneBoundingRect().center()) or label or host.newanon(host.datakey)
			host.setdrawstudy(label)
		it.study = label or None	# NOSTUDY: none

	def followstudy(self, w):
		"""window w (this one, or a pane) shows its chart where it is now:
		with several studies shown, the study drawn in becomes that of
		the drawings in view nearest its middle"""
		host = self.host or self
		if not host.datamode or host.datakey is None or not host.severalshown() or not w.view.hasimage():
			return
		v = w.view
		mid = v.mapToScene(v.viewport().rect().center())
		near = w.neareststudy(mid)
		if near is not None and near != host.drawstudy():
			host.setdrawstudy(near)

	def clickstudy(self, key, label, add):
		"""a click on the chip of study label of row key: shows it alone,
		or all the drawings again when it was the one shown; with add
		(shift), adds it to those shown, or takes it out of them (out of
		all the drawings: the others, and those of none)"""
		host = self.host or self
		cur = host.studiesshown() if key == host.datakey else None
		if not add:
			host.pickstudy(key, None if cur == label else label)
			return
		if cur is None:	# those of none too, if it has any
			shown = host.chartstudies(*key) + ([dataview.NOSTUDY] if host.hasnostudy(*key) else [])
		else:
			shown = list(dataview.studylabels(cur))
		if label in shown:
			shown.remove(label)
		else:
			shown.append(label)
		if len(shown) <= 1:
			host.pickstudy(key, shown[0] if shown else None)
			return
		host.datastudy = (key, shown[0])
		host.datamore = (key, tuple(shown[1:]))
		host.showstudies(key)

	def showstudies(self, key):
		"""row key drawn again with the studies shown, in each pane"""
		host = self.host or self
		host.pickdata(key, force=True)
		if host.multion():
			for _, w in host.multiwins():
				if w is not host and w.datakey is not None:
					w.showdata(w.datakey, force=True)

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

	def drawingstoglobal(self):
		"""Edit ▸ Drawings to Global…: the drawings of the charts of days,
		weeks and all the data on m15 and above (but a trade's marks)
		moved to the global study, kept by week (see newdrawn), once
		the user says so; the drawings are saved first and the drawings
		folder copied (DRAWDIR.bak-<time>). How many moved"""
		host = self.host or self
		data = host.data
		if data is None or not host.savedrawings():
			return 0
		charts = [(k, tf) for kind in ("d", "w", "h") for k, tf in data.drawnof(kind) if tf >= dataview.GLOBALTF]
		moved, kept = {}, {}	# (week key, tf) -> shapes; (key, tf) -> its drawing without them
		for k, tf in charts:
			dr = data.readdrawing(*k, tf)
			g = dataview.Geom(data, *k, tf, host.getlow() if m15.needslow(tf) else None)
			if not dr or not g.ok:
				continue
			dr = dataview.keptas(dataview.fitted(dr, g, tf), g.unzoomed())
			go = [sh for sh in dr.get("shapes", []) if dataview.isshared(sh)]
			if not go:
				continue
			for sh in go:
				a = dataview.firsttime(sh)	# where it is drawn, not where it extends from
				day = m15.dayof(a) if a is not None else k[1]
				moved.setdefault((dataview.weekkey(day), tf), []).append({**sh, "study": dataview.GLOBALSTUDY})
			kept[(k, tf)] = {**dr, "shapes": [sh for sh in dr["shapes"] if not dataview.isshared(sh)]}
		n = sum(len(v) for v in moved.values())
		if not n:
			host.statusBar().showMessage("Drawings to Global: no drawings on m15 or above to move", 8000)
			return 0
		dd = os.path.join(data.dir, m15.DRAWDIR)
		bak = dd + time.strftime(".bak-%y%m%d%H%M%S")
		if QMessageBox.question(self, "Drawings to Global",
				f"Move {n} drawing{'s' if n != 1 else ''} made on m15 and above (of {len(kept)} charts) to the global study, "
				f"kept by week and shown with every study? A copy of the drawings folder is kept in {os.path.basename(bak)}.") \
				!= QMessageBox.StandardButton.Yes:
			return 0
		try:
			shutil.copytree(dd, bak)
			for (k, tf), shapes in moved.items():
				dr = data.readdrawing(*k, tf) or {"version": DRAWVERSION, "space": dataview.TIMEPRICE, "shapes": []}
				data.savedrawing(*k, {**dr, "shapes": dr.get("shapes", []) + shapes}, tf)
			for (k, tf), dr in kept.items():
				data.savedrawing(*k, dr, tf)
		except OSError as x:
			QMessageBox.warning(self, "Drawings to Global", f"DayJournal: can't move the drawings to the global study: {x}. "
				f"The drawings as they were are in {bak}.")
			return 0
		if host.datakey is not None:
			host.showdata(host.datakey, force=True)
		host.statusBar().showMessage(f"Drawings to Global: {n} drawings moved (the folder as it was: {os.path.basename(bak)})", 10000)
		return n

	def hasnostudy(self, kind, d):
		"""whether the charts of day or week d have drawings of no study"""
		return any(not sh.get("study") for dr in self.chartdrawings(kind, d).values() for sh in dr.get("shapes", []))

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
			changed, now = 0, {}
			for part in ("shapes", "hides"):	# its drawings, and its parts hidden (hides.py)
				now[part] = []
				for sh in dr.get(part, []):
					new = fn(sh)
					changed += new != sh
					if new is not None:
						now[part].append(new)
			if changed:
				host.pending[host.drawkey(key, tf)] = hides.withhides({**dr, "shapes": now["shapes"]}, now["hides"])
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
		if getattr(host, "datadest", None) == (key, label):
			host.datadest = None
		if host.datastudy == (key, label):
			host.pickstudy(key, None)
		elif key == host.datakey and label in dataview.studylabels(host.studiesshown()):
			host.clickstudy(key, label, True)	# out of those shown
		host.statusBar().showMessage(f"Study {label} removed, {n} drawing{'s' if n != 1 else ''}: "
			"not saved yet (close without saving to keep it)", 8000)
		return n

	def studytoday(self, key, label, day):
		"""study label of row key (a week, or another day) made one of
		day day: its drawings (a week's, those drawn on that day) go with
		the day's own, of their time frame, in a study of the same name,
		not saved yet; a week's of other days stay. How many moved"""
		host = self.host or self
		n, names = 0, set()
		for tf, dr in host.chartdrawings(*key).items():
			if not dataview.istimeprice(dr):	# kept in pixels, before
				g = dataview.Geom(host.data, *key, tf, host.getlow() if m15.needslow(tf) else None)
				dr = dataview.fitted(dr, g, tf)
			def goes(sh):
				return dataview.studyof(sh) == label and (key[0] == "d" or dataview.drawnday(sh, key[1]) == day)
			mine = [sh for sh in dr.get("shapes", []) if goes(sh)]
			if not mine:
				continue
			name = host.drawkey(key, tf)
			host.pending[name] = {**dr, "shapes": [sh for sh in dr["shapes"] if not goes(sh)]}
			names |= {name} | host.putchart(("d", day), tf, mine)
			n += len(mine)
		if not n:
			host.statusBar().showMessage(f"None of the drawings of {label} are on {day:%a %d %b}", 8000)
			return 0
		host.redrawglobals(names)
		host.statusBar().showMessage(f"{n} drawing{'s' if n != 1 else ''} of {label} put in the study {label} "
			f"of {day:%a %d %b}, not saved yet", 8000)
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
		if getattr(host, "datadest", None) == (key, old):
			host.datadest = (key, new)
		more = getattr(host, "datamore", None)
		if more is not None and more[0] == key:
			host.datamore = (key, tuple(dict.fromkeys(new if x == old else x for x in more[1])))
		n = host.restudy(key, lambda sh: {**sh, "study": new} if sh.get("study") == old else sh)
		usedstudy(new)
		return n

	def mergestudy(self, key, label, into):
		"""study label of row key put into study into: its drawings are
		into's, it goes, and into is shown; not saved yet. How many moved"""
		host = self.host or self
		n = host.renamestudy(key, label, into)
		host.pickstudy(key, into)
		host.statusBar().showMessage(f"Study {label} put into {into}, {n} drawing{'s' if n != 1 else ''}: "
			"not saved yet", 8000)
		return n

	def intomenu(self, m, key, label):
		"""add to menu m Put label Into, the other studies of row key: see mergestudy"""
		host = self.host or self
		others = [x for x in host.chartstudies(*key) if x != label]
		into = m.addMenu(f"Put {label} Into")
		into.setToolTip("its drawings go to the study picked, shown then, and it goes")
		into.setEnabled(bool(others))
		for x in others:
			into.addAction(x, lambda x=x: host.mergestudy(key, label, x))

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
		again = key == host.datakey and study != host.studiesshown()
		host.datastudy = (key, study) if study is not None else None
		host.datamore = None
		if again:
			host.showstudies(key)
		else:
			host.pickdata(key)
		if study:
			host.studytf(key, study)
			host.studytimes(key, study)

	def tfofstudy(self, key, study):
		"""the time frame study of row key is seen whole in: the lowest it
		has drawings in (those above show there too), or None"""
		tfs = [tf for tf, dr in self.chartdrawings(*key).items()
			if any(sh.get("study") == study for sh in dr.get("shapes", []))]
		return min(tfs) if tfs else None

	def studytf(self, key, study):
		"""show study of row key in its time frame (see tfofstudy): the
		chart's, or, in the multi-TF view, the lowest pane's, unless a pane
		has it"""
		host = self.host or self
		host.showtf(key, host.tfofstudy(key, study))

	def showtf(self, key, tf):
		"""show row key in tf: the chart's, or, in the multi-TF view, the
		lowest pane's, unless a pane has it"""
		host = self.host or self
		if tf is None or key[0] == "h" or not host.hasdatatf(tf):
			return
		if host.multion():
			wins = [w for _, w in host.multiwins()]
			if all(w.datatf != tf for w in wins):
				host.setpanetf(min(wins, key=lambda w: w.datatf), tf)
		elif tf != host.datatf:
			host.setdatatf(tf)
			host.settfs(None, tf)

	def studyspan(self, study):
		"""(t0, t1), the times of this window's chart the drawings of study
		shown on it take, or None"""
		g = self.datageom
		data = self.view.drawingdata()
		if g is None or not g.ok or not data:
			return None
		xs = []
		mine = {**data, "shapes": [sh for sh in data["shapes"] if sh.get("study") == study]}
		dataview.movedrawing(mine, lambda q: (xs.append(q[0]), q)[1])
		if not xs:
			return None
		return g.t(min(xs)), g.t(max(xs))

	def studytimes(self, key, study):
		"""the times of the drawings of study of row key shown: on the
		chart, or, in the multi-TF view, on the pane of the study's time
		frame (the lowest of them), its now moved past them when they go
		on after it"""
		host = self.host or self
		w = host
		if host.multion():
			tf = host.tfofstudy(key, study)
			wins = sorted((x for _, x in host.multiwins()), key=lambda x: x.datatf)
			w = next((x for x in wins if x.datatf == tf), wins[0])
		span = w.studyspan(study)
		g = w.datageom
		if span is None or w.datakey is None:
			return
		t0, t1 = span
		pad = max((t1 - t0) * STUDYPAD, STUDYMIN * w.datatf / 60 * (1 if w.datakey[0] == "d" else 1 / 24))
		t0, t1 = t0 - pad, t1 + pad
		if host.multion() and key[0] == "d" and host.multiend is not None and g.utcat(t1) > host.multiend:	# no candles there yet
			host.alignpanes(key, int(g.utcat(t1)))
			g = w.datageom
			span = w.studyspan(study)
			if span is None:
				return
		lo, hi = g.lim
		t0, t1 = max(t0, lo), min(t1, hi)
		p = g.pricesin(t0, t1) if t1 > t0 else None
		if p is None:
			return
		w.datazooms[(*w.datakey, w.datashowntf)] = (*p, t0, t1)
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
		"""Select All Drawings: every drawing of the chart or capture shown
		that is in view (not those scrolled out of it)"""
		v = self.studypane().view
		if v.drawing is not None or not v.hasimage():
			return
		seen = v.mapToScene(v.viewport().rect()).boundingRect()
		for it in v.shapes():
			if hasattr(it, "todict"):
				it.setSelected(it.isVisible() and it.sceneBoundingRect().intersects(seen))

	def studyowner(self, it, label):
		"""the owner of drawing it of this window's chart put in study
		label: into a global study (GLOBALSTUDY or that drawn in), its
		week's or month's global drawings; out of it, this chart (none);
		else the one it has"""
		owner = getattr(it, "owner", None)
		isglobal = dataview.isglobalname(owner)
		if label in (dataview.GLOBALSTUDY, (self.host or self).globaldest):
			return owner if isglobal else self.globalowner(it, self.datashowntf, label)
		return None if isglobal else owner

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
		w = self.studypane()
		w.view.undo.push(StudyCmd(sel, label or None, lambda it: w.studyowner(it, label)))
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
		add(m, "None", lambda: host.pickstudy(key, dataview.NOSTUDY), shown == dataview.NOSTUDY)
		for x in own:
			add(m, x, lambda x=x: host.pickstudy(key, x), x == shown)
		add(m, "New Study…", lambda: host.newstudy(key))
		mine = shown if isinstance(shown, str) else host.drawstudy()	# with several, the one drawn in
		if isinstance(mine, str) and dataview.isstudy(mine):
			host.intomenu(m, key, mine)
		m.addSeparator()
		sel = self.selecteddrawings()
		put = m.addMenu(f"Put {len(sel)} Selected In" if sel else "Put Selected In")
		put.setEnabled(bool(sel))
		for x in host.studylabels(key):
			add(put, x, lambda x=x: host.putinstudy(x))
		add(put, "New Study…", host.putnewstudy)
		if not shown:
			add(put, "No Study", lambda: host.putinstudy(""))
		m.addSeparator()
		for a in (host.studycapact, host.allstudycapact, host.capstudiesact):
			m.addAction(a)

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

	def asktext(self, title, text, value):
		"""a line of text, asked; None if cancelled"""
		got, ok = QInputDialog.getText(self, title, text, text=value)
		return got if ok else None

	def askyes(self, title, text):
		"""whether the user says yes to text"""
		qm = QMessageBox
		return qm.question(self, title, text, qm.StandardButton.Yes | qm.StandardButton.Cancel) == qm.StandardButton.Yes

	def capturestudies(self):
		"""Edit ▸ Captures to Studies…: the drawings of the captures of the
		days shown in the list put on the data of their days, each as a
		study: its title, if it has one, else by its place in its day, the
		labels asked (CAPTURESTUDIES; capture<n> past them). A capture
		whose study the day has already is left out; one whose drawings
		are those of another of its day (a copy, or the start of another
		study) is brought only if the user says so. Each is read by the
		OCR, one after the other; not saved yet"""
		host = self.host or self
		if host.journal is None or host.data is None or not len(host.data):
			return
		host.view.commitedit()
		was = str(M.settings().value(CAPSTUDIESKEY, CAPTURESTUDIES) or CAPTURESTUDIES)
		text = host.asktext("Captures to Studies", "The studies of the 1st, 2nd, 3rd… capture of a day "
			"(one with a title goes to that study):", was)
		if text is None:
			return
		M.settings().setValue(CAPSTUDIESKEY, text)
		labels = [cleanlabel(x) for x in text.split(",") if cleanlabel(x)]
		days = set(host.data.days())
		byday = {}
		for e in host.shown:
			if not e.week and not e.htf and e.day in days and (host.drawingof(e) or {}).get("shapes"):
				byday.setdefault(e.day, []).append(e)
		jobs, copies = [], []
		for day, es in sorted(byday.items()):
			key = ("d", day)
			have = set(host.chartstudies(*key))
			seen = {}	# the drawings of the captures of the day before it: the first with them
			for i, e in enumerate(sorted(es, key=lambda e: e.name)):
				label = cleanlabel(e.title) or (labels[i] if i < len(labels) else f"{CAPTURESTUDY}{i + 1}")
				if label in have:
					continue
				drawn = drawnas(host.drawingof(e))
				if drawn in seen and not host.askyes("Captures to Studies", f"{e.name} has the same drawings as "
						f"{seen[drawn]}. Bring it too, as study {label}?"):
					copies.append(e.name)
					continue
				seen.setdefault(drawn, e.name)
				jobs.append((e, key, label))
				have.add(label)
		skipped = f"; {', '.join(copies)} left out, the same drawings as another capture of its day" if copies else ""
		if not jobs:
			host.statusBar().showMessage("No captures with drawings to bring (or their studies are there)" + skipped, 10000)
			return
		host.studyjobs(jobs, skipped)

	def studyjobs(self, jobs, skipped=""):
		"""put the drawings of the captures of jobs [(capture, data row, study)]
		on their charts, one after the other (see capturestudies); skipped
		ends what the status bar says when done"""
		host = self.host or self
		total, got, days = len(jobs), [0, 0], set()
		wait = Busy(host)
		def finish():
			wait.done()
			host.updatetitle()
			host.datapanel.tree.viewport().update()
			if host.datamode and host.datakey is not None:
				host.showdata(host.datakey, force=True)
			host.statusBar().showMessage(f"{got[0]} drawing{'s' if got[0] != 1 else ''} of {got[1]} capture"
				f"{'s' if got[1] != 1 else ''} put in studies of {len(days)} day{'s' if len(days) != 1 else ''}, "
				f"not saved yet" + (f"; {total - got[1]} couldn't be read" if got[1] < total else "") + skipped, 10000)
		def step():
			if not jobs:
				finish()
				return
			e, key, label = jobs.pop(0)
			host.statusBar().showMessage(f"Reading {e.name} for study {label} ({total - len(jobs)} of {total})…")
			def read(raw, boxes):
				def put(tf):
					_, _, _, n = host.capturemoves(e, key, host.drawingof(e), raw, boxes, tf, label, host.pending)
					if n:
						got[0] += n
						got[1] += 1
						days.add(key)
					QTimer.singleShot(0, step)
				try:
					host.captureheader(e, raw, boxes, contextlib.nullcontext(), put)
				except Exception:	# no more: not busy any more
					wait.done()
					raise
			host.ocrread(host.journal.file(e.name), read)
		step()

	def capturestudy(self, key, label):
		"""a capture of study label of data row key, as shown in its time
		frame (see studytf), titled label; its name, or None. Not when that
		day has a capture with that title already"""
		host = self.host or self
		host.pickstudy(key, label)
		host.journal.load()
		if any(e.title == label and isofrow(e, key) for e in host.journal.entries):
			return None
		name = host.takecapture()
		e = host.journal.find(name) if name else None
		if e is not None:
			host.journal.settitle(e, label)
			host.applysearch()
		return name

	def studytocapture(self):
		"""Study to Capture: a capture of the study shown"""
		host = self.host or self
		study = host.studyshown()
		if not host.datamode or not dataview.isstudy(study):
			host.statusBar().showMessage("Show a study first (a chip in the list, or the Study button)", 6000)
			return None
		name = host.capturestudy(host.datakey, study)
		if name is None:
			host.statusBar().showMessage(f"That day has a capture of {study} already", 6000)
		return name

	def studiestocaptures(self):
		"""All Studies to Captures: a capture of every study of the days,
		weeks and HTF shown in the list, but those with one already"""
		host = self.host or self
		if not host.datamode:
			return []
		todo = [(k, s) for k in host.datapanel.keys() if k[0] in ("d", "w", "h") for s in host.chartstudies(*k)]
		if not todo or not host.askyes("All Studies to Captures", f"Add a capture of each of the {len(todo)} "
				"studies of the list, but those with one already?"):
			return []
		back = host.datakey, host.studyshown()
		names = [n for n in (host.capturestudy(k, s) for k, s in todo) if n]
		if back[0] is not None:
			host.pickstudy(*back)
		host.statusBar().showMessage(f"Added {len(names)} capture{'s' if len(names) != 1 else ''} of studies", 8000)
		return names

	def exportstudies(self, every):
		"""File ▸ Export in the data view: a PNG of each study of the rows of
		the list (every) or of the row shown, as the chart shows it (out of
		the multi-TF view, for sharing), indicators run, in a zip file the
		user picks. The row shown with no studies: its chart as it is"""
		host = self.host or self
		keys = [k for k in host.datapanel.keys() if k[0] in ("d", "w", "h")]
		if not every:
			keys = [host.datakey] if host.datakey in keys else []
		todo = [(k, s) for k in keys for s in host.chartstudies(*k)]
		if not todo and not every and keys:
			todo = [(keys[0], None)]
		if not todo:
			what = "the days and weeks of the list have none; Export Selected exports the chart shown" if every \
				else "show a day or week of the data first"
			QMessageBox.information(host, "Export", f"No studies to export: {what}.")
			return []
		name = None if every else rowname(todo[0][0])
		path = host.askzip("Export Studies", name)
		if not path:
			return []
		back = host.datakey, host.studyshown()
		names = host.exportstudiesto(path, todo)
		if back[0] is not None:
			host.pickstudy(*back)
		host.statusBar().showMessage(f"{len(names)} stud{'ies' if len(names) != 1 else 'y'} exported to "
			f"{os.path.basename(path)}", 5000)
		return names

	def exportstudiesto(self, path, todo):
		"""write a PNG of each (row key, study) of todo, shown as picking it
		does, to the zip file path: the names written"""
		host = self.host or self
		tmp = tempfile.mkdtemp(prefix="dj-export-")
		png = os.path.join(tmp, "chart.png")
		names = []
		multi = host.multion()
		try:
			if multi:	# each as one chart, as out of the multi-TF view
				host.showgrid(False)
				QApplication.processEvents()	# laid out at its size before the first is drawn
			with busy(), zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
				for i, (k, s) in enumerate(todo):
					host.statusBar().showMessage(f"Exporting {i + 1} of {len(todo)}…")
					host.pickstudy(k, s)
					ok = host.savechart(png)
					if not ok:
						raise OSError(f"can't draw the chart of {rowname(k)}")
					arc = rowname(k) + (f"-{s}" if s else "") + ".png"
					z.write(png, arc)
					names.append(arc)
		finally:
			shutil.rmtree(tmp, ignore_errors=True)
			if multi:
				host.showgrid(True)
		return names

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
