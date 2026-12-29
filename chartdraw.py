#
# The drawings of the data charts: kept in times and prices (see
# dataview.keptas), whatever the chart and its zoom, and shared by the
# charts of the same moment. What is drawn on
# a chart in a time frame shows on the charts of that time frame and of
# those below it (under a day's) of its day, its week, or the days of its
# week; m1 to m5 show each other's too (dataview.BOTHWAYS); fibs, lines,
# boxes and notes go higher still while their rules hold (dataview.goesup):
# big enough there, labels that fit, fibs on its swings, boxes on prices.
# In the multi-TF view, a drawing shows only on the pane of its time
# frame, or the nearest one. Show up to, in its form, takes it up to a
# time frame whatever the rules (an extended vertical line, on every pane
# up to it). Move Here and Drawn at make it one of another time frame.
# Changed there, it changes on its own chart. A
# chart can show one study only, the drawings with that label (see
# studies.py), and the others are kept as they were (a part of
# MainWindow, mainwin.py).
#
from datetime import date

import dataview
import m15
import studies
from dataview import NOSTUDY, fitted, instudy, keptas, mapdrawing, onchart, studylabels, studyof
from labels import clearofcandles
from PySide6.QtCore import QPointF
from PySide6.QtGui import QUndoCommand

from util.drawbar import savedshapes
from util.drawing import DRAWVERSION, LineShape, relook, relookfiles
from util.viewer import addrow, combo, namekey

import mainwin as M

def sameshape(a, b):
	"""whether shapes a and b (see viewer.drawingdata) are the same, but
	for the rounding of their points"""
	return M.samedrawing({"shapes": [a]}, {"shapes": [b]})

def unowned(sh):
	"""shape sh without its owner (see viewer.ownedshape)"""
	return {k: v for k, v in sh.items() if k != "owner"}

def drawnname(n):
	"""the chart and time frame of the name of a drawing in pending (see
	drawkey): ((kind, date), tf)"""
	kind, d, t = n[len(M.DRAWPFX):].split(":")
	return (kind, date.fromisoformat(d)), int(t)

class AttrCmd(QUndoCommand):
	"""what a window says of drawing it (see viewer.KEPTKEYS) changed to
	those of now, {name: value}, called text: its owner and study moved
	to another chart (see movecmd), the time frame it shows up to"""
	def __init__(self, it, now, text):
		super().__init__(text)
		self.it, self.now = it, dict(now)
		self.was = {k: getattr(it, k, None) for k in now}

	def redo(self):
		for k, v in self.now.items():
			setattr(self.it, k, v)

	def undo(self):
		for k, v in self.was.items():
			setattr(self.it, k, v)

def mergestudy(shapes, study, shown):
	"""shapes with those of study (a label, or a tuple of them) replaced by
	shown, in their places as far as they go, the rest at the end:
	unchanged ones stay as they were"""
	more = iter(shown)
	out = []
	for sh in shapes:
		if not instudy(sh, study):	# not shown (global ones are)
			out.append(sh)
			continue
		n = next(more, None)
		if n is not None:
			out.append(n)
	return out + list(more)

MARKLOOK = "t-mark"	# the saved look of a line that Mark Time and Mark Price draw with, when there is one
MARKPLAIN = {"color": "#2962ff", "width": 1.0, "dash": "dash"}	# else theirs

def marklook():
	"""the look of the lines of Mark Time and Mark Price: the line saved as
	MARKLOOK (case and punctuation ignored), else MARKPLAIN"""
	key = namekey(MARKLOOK)[0]
	return next((d for n, d in savedshapes("line").items() if namekey(n)[0] == key), MARKPLAIN)

class ChartDrawMixin:
	"""the drawings of the data charts: as kept, and shared by the charts of the same moment"""
	def markat(self, q, what):
		"""a line across the chart at scene point q (where the magnet takes
		it), vertical for what "time", horizontal for "price", marked on the
		axis: one more drawing, that can be undone"""
		v = self.view
		g = self.datageom
		if g is None or not v.hasimage():
			return
		q = v.snap(QPointF(q))
		if what == "time":
			a, b = QPointF(q.x(), g.T + g.ph * 0.25), QPointF(q.x(), g.T + g.ph * 0.75)
		else:
			a, b = QPointF(g.L + g.pw * 0.25, q.y()), QPointF(g.L + g.pw * 0.75, q.y())
		d = dict(marklook())
		color, width = d.pop("color", MARKPLAIN["color"]), float(d.pop("width", MARKPLAIN["width"]))
		d.update(extend="across", mark=True)
		it = LineShape(a, b, color, width, **d)
		v.additem(it)
		v.pushadd(it)
	def tocanon(self, data):
		"""a data chart's drawing data as kept: as on the whole chart,
		whatever the zoom (see ImageView.canon). A shape as it was put
		there (see fromcanon) is kept as it was: one with points in times
		hidden (see hides) would be moved off them"""
		g = self.datageom
		if not self.datamode or g is None or not g.mapped() or not data:
			return data
		was = getattr(self, "canonof", [])
		shapes = []
		for sh in data.get("shapes", []):
			k = next((i for i, (shown, _) in enumerate(was) if sameshape(sh, shown)), None)
			shapes.append(was[k][1] if k is not None else mapdrawing({"shapes": [sh]}, g, g.unzoomed())["shapes"][0])
		return {**data, "shapes": shapes}

	def fromcanon(self, data):
		"""drawing data as kept moved onto the chart as zoomed (see tocanon)"""
		g = self.datageom
		self.canonof = []	# [(shape as shown, as kept)]
		if not self.datamode or g is None or not g.mapped() or not data:
			return data
		moved = clearofcandles(mapdrawing(data, g.unzoomed(), g), g)	# text boxes hide no candle
		self.canonof = list(zip(moved["shapes"], data["shapes"]))
		return moved

	def sharedcharts(self, kind, d, tf):
		"""the charts whose drawings show on that of day or week d in tf
		too: those of d, of the week of day d or of the days of week d, in
		tf and the time frames above it (and m1 to m5 each other's, see
		dataview.BOTHWAYS), under a day's, with something drawn, saved or not:
		[((kind, date), tf)] (see dataview.sharedcharts)"""
		if self.data is None:
			return []
		def tfsof(k):
			pfx = M.DRAWPFX + f"{k[0]}:{k[1].isoformat()}:"
			return set(self.data.drawntfs(*k)) | {int(n[len(pfx):]) for n in self.pending if n.startswith(pfx)}
		return dataview.sharedcharts(kind, d, tf, tfsof)

	def globalpending(self):
		"""the global drawings not saved yet: {(key, tf): drawing}"""
		pfx = M.DRAWPFX
		return {drawnname(n): v for n, v in self.pending.items()
			if n.startswith(pfx) and n[len(pfx):].split(":")[0] in dataview.GLOBALKINDS}

	def globalkept(self):
		"""the global drawings there are, of weeks and months, saved or
		not: {(key, tf)}"""
		if self.data is None:
			return set()
		kept = set(self.globalpending())
		for kind in dataview.GLOBALKINDS:
			kept |= set(self.data.drawnof(kind))
		return kept

	def globaldrawing(self, k, t):
		"""the global drawings of key k in t, as kept now (pending or saved)"""
		n = self.drawkey(k, t)
		return self.pending[n] if n in self.pending else self.data.readdrawing(*k, t)

	def globalcharts(self, gu):
		"""the global drawings (by week or month, dataview.GLOBALKINDS) that
		show on the chart of geometry gu: those whose times reach it, of any
		week or month and time frame (see dataview.goesup), saved or not:
		[(key, tf)]"""
		if self.data is None:
			return []
		pend = self.globalpending()
		def reachof(k, t):
			return dataview.reach(pend[(k, t)]) if (k, t) in pend else self.data.digest(*k, t, dataview.reach)
		return dataview.globalcharts(gu.utcof(gu.lim[0]), gu.utcof(gu.lim[1]), self.globalkept(), reachof)

	def globalowner(self, it, tf, label=None):
		"""the pending name of the global drawings drawing it (on the chart
		shown, in tf) goes in, in global study label (that drawn in, see
		globaldest): those of the month of the week of its first point (as
		in the data list) when the study is kept by month there, else of
		its week"""
		g = self.datageom
		x = dataview.firsttime(it.todict())	# its first point, not where an extended one starts
		if x is None:
			x = it.sceneBoundingRect().left()
		day = m15.dayof(g.utcof(g.t(x))) if g is not None and g.mapped() else self.datakey[1]
		label = label or (self.host or self).globaldest
		month = self.globalmonth(day)
		return self.drawkey(month if label in self.globallabels(month) else dataview.weekkey(day), tf)

	def chartdrawing(self, kind, d, tf, gu):
		"""the drawing of the chart of day or week d in tf, of geometry gu
		(the whole chart), as kept, with those of the charts it shares (see
		sharedcharts) moved onto it, each saying whose it is (owner). These
		go in datashared: name -> (key, tf, its geometry, its drawing, its
		shapes as moved here)"""
		name = self.drawkey((kind, d), tf)
		own = self.pending[name] if name in self.pending else self.data.readdrawing(kind, d, tf)
		own = onchart(fitted(own, gu, tf), gu)
		self.datashared = {}
		study = self.studiesshown()
		own = self.studypart(own)
		shapes = list((own or {}).get("shapes", []))
		panes = self.panetfs()
		starts = {}	# name -> where its shapes start in shapes
		for k, t in self.sharedcharts(kind, d, tf) + self.globalcharts(gu):
			keep = None
			if panes and dataview.nearesttf(t, panes) != tf:	# on the pane of its own time frame
				keep = dataview.allpanes	# but for those on all of them
			if dataview.isglobal(k):	# those of the global studies picked (see globalshows)
				keep = (lambda sh, k=k, keep=keep: (self.host or self).globalshows(k, dataview.studyof(sh))
					and (keep is None or keep(sh)))
			n = self.drawkey(k, t)
			src = self.pending[n] if n in self.pending else self.data.readdrawing(*k, t)
			got = dataview.sharedshapes(self.data, k, t, src, gu, study, self.getlow, keep)
			if got is None:
				continue
			mine, g, src, shown = got
			moved = [{**sh, "owner": n} for sh in mine]
			self.datashared[n] = (k, t, g, src, moved, shown)
			starts[n] = len(shapes)
			shapes += moved
		shows = self.notesshown(shapes, gu, tf)
		if not all(shows):	# notes of lower time frames whose targets don't show here
			for n, (k, t, g, src, moved, shown) in list(self.datashared.items()):
				keep = [i for i in range(len(moved)) if shows[starts[n] + i]]
				self.datashared[n] = (k, t, g, src, [moved[i] for i in keep], [shown[i] for i in keep])
			shapes = [sh for sh, on in zip(shapes, shows) if on]
		if not shapes:
			return own
		return {**(own or {"version": DRAWVERSION}), "shapes": shapes}

	def panetfs(self):
		"""the time frames of the panes of the multi-TF view this chart is
		in, where a drawing shows only on the pane of its time frame or the
		nearest one (see dataview.nearesttf); None out of one, where the
		charts that share it show it (see sharedcharts)"""
		import multitf
		host = self.host or self
		if not host.multion():
			return None
		return multitf.tfset(host.multilayout())

	def redrawpanes(self):
		"""the drawings of the panes of the multi-TF view shown again: its
		time frames changed (see panetfs)"""
		for _, w in self.multiwins():
			if w.datakey is not None and w.datageom is not None and w.view.hasimage():
				w.reloaddrawing()

	def studypart(self, own):
		"""the part of drawing own (the chart's own, as kept) the chart
		shows: that of the study shown (see studyshown), else all; all its
		shapes are kept in studyall for keepshared"""
		self.studyall = list((own or {}).get("shapes", []))
		study = self.studiesshown()
		if study is None:
			return own
		shapes = [sh for sh in self.studyall if instudy(sh, study)]
		return {**own, "shapes": shapes} if shapes else None

	def isshared(self, sh):
		"""whether shape sh shows on the charts that share its own: not the
		marks of a trade, drawn on each chart (see marktrade, addtradeshape)"""
		return dataview.isshared(sh)

	def keepshared(self, data):
		"""drawing data of the chart shown, as kept, without the shapes of
		the charts it shares (see chartdrawing): those changed here go back
		to their own charts, pending. Its own drawing, and the names of the
		charts changed. Shown with a study, its own new ones are of that study,
		and those of the others stay as they were"""
		shared = getattr(self, "datashared", {})
		shapes = (data or {}).get("shapes", [])
		for n in {sh.get("owner") for sh in shapes if sh.get("owner")} - set(shared):
			k, t = drawnname(n)	# a drawing not shown here yet: a week or month's first global one, or one moved there
			src = self.pending.get(n) or self.data.readdrawing(*k, t) or {"version": DRAWVERSION, "space": dataview.TIMEPRICE, "shapes": []}
			g = None
			if not dataview.isglobal(k):
				g = dataview.Geom(self.data, *k, t, self.getlow() if m15.needslow(t) else None)
				src = fitted(src, g, t)
			shared[n] = (k, t, g, src, [], [])
		self.datashared = shared
		own = [unowned(sh) for sh in shapes if sh.get("owner") not in shared]
		study = self.studiesshown()
		main = self.studyshown()	# what is drawn goes in it
		if study is not None:
			own = mergestudy(getattr(self, "studyall", []), study,
				[sh if sh.get("study") or NOSTUDY in studylabels(study) else {**sh, "study": main} for sh in own])
		changed = []
		gu = self.datageom.unzoomed() if shared else None
		for n, (k, t, g, src, moved, mine) in list(shared.items()):
			now = [sh for sh in shapes if sh.get("owner") == n]
			if M.samedrawing({"shapes": now}, {"shapes": moved}):
				continue
			back = []
			for sh in now:
				i = next((i for i, m in enumerate(moved) if sameshape(sh, m)), None)
				back.append(mine[i] if i is not None else keptas({"shapes": [unowned(sh)]}, gu)["shapes"][0])
			was = {id(sh) for sh in mine}	# those shown here; the rest stay as they were
			kept = {**src, "shapes": [sh for sh in src["shapes"] if id(sh) not in was] + back}
			saved = fitted(self.data.readdrawing(*k, t), g, t)
			if M.samekept(kept, saved, gu):
				self.pending.pop(n, None)
			else:
				self.pending[n] = kept
			shared[n] = (k, t, g, kept, now, back)
			changed.append(n)
		return ({**(data or {"version": DRAWVERSION}), "shapes": own} if own else None), changed

	def drawinginfo(self, it):
		"""what the context menu of drawing it says of it (the view's
		infofn): its study (none, or anon on a capture, which has no
		studies) and the time frame it was drawn on, or capture"""
		study = getattr(it, "study", None)
		if not self.datamode:
			return [f"Study: {study or studies.ANONSTUDY}", "Drawn on: capture"]
		owner = getattr(it, "owner", None)	# drawn on another chart, see sharedcharts
		tf = self.drawntf(it)
		where = m15.tfname(tf)
		if owner and owner.split(":")[1] == "w" and self.datakey[0] != "w":
			where += " (its week)"
		drawn = f"Drawn on: {where}"
		if tf != self.datashowntf and dataview.isshared({"kind": it.kind, "label": getattr(it, "label", "")}):
			drawn = (f"{drawn}, Move Here ({m15.tfname(self.datashowntf)})", lambda: self.movehere(it))
		return [f"Study: {study or dataview.NONECHIP}", drawn]

	def movehere(self, it):
		"""drawing it, of another time frame's chart, made one of the time
		frame shown, as if drawn here; one undo step"""
		self.view.undo.push(self.movecmd(it, self.datashowntf, "Move Here"))

	def movecmd(self, it, tf, text):
		"""the undo command, called text, that makes drawing it one of time
		frame tf, as if drawn there: global on m15 and above (GLOBALTF, see
		newdrawn), else of its chart (day or week; for a global one, that
		shown) in tf, in its study (a global one in the study drawn in)"""
		owner, study = getattr(it, "owner", None), getattr(it, "study", None)
		isglobal = dataview.isglobalname(owner)
		if tf >= dataview.GLOBALTF:
			if not isglobal:
				study = (self.host or self).globaldest
			owner = self.globalowner(it, tf, study)
		else:
			key = self.datakey
			if owner is not None and not isglobal:
				key = drawnname(owner)[0]
			owner = self.drawkey(key, tf)
			if isglobal:
				study = (self.host or self).drawstudy() or None
		if owner == self.drawkey(self.datakey, self.datashowntf):	# the chart's own
			owner = None
		return AttrCmd(it, {"owner": owner, "study": study}, text)

	def drawntf(self, it):
		"""the time frame drawing it was drawn on: its owner's, or that shown"""
		owner = getattr(it, "owner", None)	# drawn on another chart, see sharedcharts
		return drawnname(owner)[1] if owner else self.datashowntf

	def drawingform(self, dlg, it):
		"""the rows of the properties form dlg of drawing it on a data
		chart (the view's formfn): Show up to, the time frame it shows up to
		whatever the rules for when it hides (see dataview.shownupto), and
		Drawn at, the time frame it is one of (see movecmd); what to do
		with them when the form closes"""
		if not self.datamode or not dataview.isshared({"kind": it.kind, "label": getattr(it, "label", "")}):
			return None
		tfs = [t for t in m15.TFS if t < m15.DAILY]
		upto = getattr(it, "upto", None) or 0
		up = combo([("By the rules", 0)] + [(m15.tfname(t), t) for t in tfs], upto)
		up.setToolTip("the highest time frame it shows on, whatever the rules for when it hides there; "
			"an extended vertical line shows on every pane of the multi-TF view up to it")
		addrow(dlg, "Show up to:", up)
		drawn = self.drawntf(it)
		at = combo([(m15.tfname(t), t) for t in tfs], drawn)
		at.setToolTip("the time frame it is a drawing of, as if drawn there")
		addrow(dlg, "Drawn at:", at)
		dlg.uptobox, dlg.drawnbox = up, at	# for the tests
		def done(ok):
			if not ok:
				return []
			cmds = []
			if up.currentData() != upto:
				cmds.append(AttrCmd(it, {"upto": up.currentData() or None}, "Show up to"))
			if at.currentData() != drawn:
				cmds.append(self.movecmd(it, at.currentData(), "Drawn at"))
			return cmds
		return done

	def relookall(self, kind, old, new):
		"""Edit All of a saved look (see DrawBar.relookfn): the drawings
		of kind with look old in the journal's files (captures and data
		charts) get look new, saved, and so do those not saved yet; how
		many"""
		host = self.host or self
		if host.journal is None:
			return 0
		try:
			n = relookfiles(host.journal.dir, kind, old, new)
		except OSError as x:
			host.statusBar().showMessage(f"DayJournal: Edit All: can't write a drawing: {x}", 10000)
			return 0
		for w in [host] + list(host.panes.values()):
			for name, v in list(w.pending.items()):
				if isinstance(v, dict) and v.get("shapes"):
					w.pending[name], k = relook(v, kind, old, new)
					n += k
		host.updatetitle()
		host.statusBar().showMessage(f"Edit All: {n} drawing{'s' if n != 1 else ''} of the journal given the new look "
			"(those shown can be undone; the others are saved)", 10000)
		return n

	def sharedchanged(self, names):
		"""the drawings of the charts names were changed in this pane of
		the multi-TF view: the other panes showing them show them again"""
		host = self.host or self
		if not names or not host.multion():
			return
		for _, w in host.multiwins():
			if w is not self and w.showsdrawings(names):
				w.reloaddrawing()

	def otherschanged(self, names):
		"""the drawings of the charts names were changed or saved from this
		window: the other windows on its journal (and the panes of their
		multi-TF views), which share what is not saved (journalpending),
		show them again where they show them, and say what is not saved"""
		host = self.host or self
		for o in host.journalwindows():
			if names and o.datamode:
				for _, w in (o.multiwins() if o.multion() else [(None, o)]):
					if w.showsdrawings(names):
						w.reloaddrawing()
			o.updatetitle()

	def showsdrawings(self, names):
		"""whether the chart shown has the drawings of a chart of names on
		it: its own, or those of the charts it shares (see sharedcharts,
		globalcharts)"""
		if not names or self.datakey is None or self.datageom is None or not self.view.hasimage():
			return False
		tf = self.datashowntf
		others = self.sharedcharts(*self.datakey, tf) + self.globalcharts(self.datageom.unzoomed())
		mine = [self.drawkey(self.datakey, tf)] + [self.drawkey(k, t) for k, t in others]
		return bool(set(names) & set(mine))

	def reloaddrawing(self):
		"""show the drawing of the chart shown again, as kept now"""
		g = self.datageom
		data = self.chartdrawing(*self.datakey, self.datashowntf, g.unzoomed())
		v = self.view
		v.loading = True
		try:
			v.restoreshapes(data)
			v.undo.start(v.undo.key)
		finally:
			v.loading = False
