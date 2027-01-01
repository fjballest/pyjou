#
# The global studies of the data charts (a part of MainWindow, mainwin.py):
# what is drawn on m15 and above, kept by week (or by month, its chip
# dragged there) and shown on every chart its times reach, whatever the
# study shown; their chips on the week and month rows of the data list.
#
from datetime import date

from PySide6.QtWidgets import QInputDialog

import dataview
import m15
from journal import weekmonth

class GlobalStudiesMixin:
	"""the global studies: labels of the drawings of a week or a month
	(dataview.GLOBALKINDS); one is drawn in (globaldest), some shown"""
	globaldest = dataview.GLOBALSTUDY	# the global study what is drawn on m15 and above goes in
	globalpick = ("except", frozenset())	# those shown: all but some, or only some, {(key, label)}
	combining = None	# (key, label) of the global study Combine With… puts into the one clicked next

	def globalmonth(self, d):
		"""the key of the global drawings of the month the week of day d is
		in in the data list: that of most of its days (see weekmonth)"""
		w = dataview.weekkey(d)[1]
		days = self.data.daysof(w) if self.data is not None else []
		y, m = weekmonth(days) or (w.year, w.month)
		return (dataview.GLOBALMONTH, date(y, m, 1))

	def globallabels(self, k):
		"""the global studies of the week or month of key k, sorted"""
		if self.data is None:
			return []
		got = set()
		pend = self.globalpending()
		for kk, t in self.globalkept():
			if kk == k:
				got |= m15.studiesof(pend[(kk, t)]) if (kk, t) in pend else self.data.digest(*kk, t, m15.studiesof)
		return sorted(got, key=dataview.studykey)

	def globalshows(self, k, label):
		"""whether the drawings of global study label of key k show"""
		mode, some = (self.host or self).globalpick
		return ((k, label) not in some) if mode == "except" else ((k, label) in some)

	def clickglobal(self, k, label, add):
		"""a click on the chip of global study label of key k: shows only
		it, or all again when it was the one shown; with add (shift),
		shows or hides it, the others as they were. It is drawn in from
		then on. In Combine With…, it is the one put into"""
		host = self.host or self
		if host.combining is not None:
			src, host.combining = host.combining, None
			if src != (k, label):
				host.combineglobal(*src, k, label)
			return
		mode, some = host.globalpick
		c = (k, label)
		if not add:
			host.globalpick = ("except", frozenset()) if (mode, some) == ("only", frozenset({c})) else ("only", frozenset({c}))
		else:
			some = some ^ {c}
			host.globalpick = ("except", frozenset()) if mode == "only" and not some else (mode, some)
		if host.globalshows(k, label):
			host.globaldest = label
		host.redrawglobals()

	def redrawglobals(self, names=()):
		"""the charts shown drawn again (in each pane), the title, and the
		list's chips; the other windows show the drawings of names again"""
		host = self.host or self
		host.otherschanged(list(names))
		for w in ([x for _, x in host.multiwins()] if host.multion() else [host]):
			if w.datamode and w.datakey is not None:
				w.showdata(w.datakey, force=True)
		host.updatetitle()
		host.datapanel.tree.viewport().update()

	def restudyglobal(self, k, label, fn):
		"""the drawings of global study label of key k, in every time frame,
		given to fn(shapes, t), which puts them where they go; taken from
		there, not saved yet; the names of the drawings changed"""
		changed = set()
		for kk, t in sorted(self.globalkept()):
			if kk != k:
				continue
			dr = self.globaldrawing(kk, t) or {}
			mine = [sh for sh in dr.get("shapes", []) if dataview.studyof(sh) == label]
			if not mine:
				continue
			self.pending[self.drawkey(kk, t)] = {**dr, "shapes": [sh for sh in dr["shapes"] if dataview.studyof(sh) != label]}
			changed.add(self.drawkey(kk, t))
			changed |= fn(mine, t) or set()
		return changed

	def renameglobal(self, k, label, new):
		"""global study label of key k called new (merged with it if there is one)"""
		host = self.host or self
		new = " ".join(str(new).split())
		if not new or new == label:
			return
		names = host.restudyglobal(k, label, lambda shapes, t: host.putchart(k, t, [{**sh, "study": new} for sh in shapes]))
		if host.globaldest == label:
			host.globaldest = new
		host.redrawglobals(names)

	def drawinglobal(self, label):
		"""Draw In It: what is drawn on m15 and above goes in global study label"""
		host = self.host or self
		host.globaldest = label
		host.datapanel.tree.viewport().update()

	def askglobalname(self, title, label):
		"""a name asked for a global study, starting with label: "" for none"""
		got, ok = QInputDialog.getText(self, title, "Name of the global study:", text=label)
		return " ".join(got.split()) if ok else ""

	def askrenameglobal(self, k, label):
		"""Rename…: global study label of key k called as the user says"""
		host = self.host or self
		host.renameglobal(k, label, host.askglobalname("Rename Global Study", label))

	def removeglobal(self, k, label):
		"""the drawings of global study label of key k removed, not saved yet"""
		host = self.host or self
		host.redrawglobals(host.restudyglobal(k, label, lambda shapes, t: None))
		host.statusBar().showMessage(f"Global study {label} removed: not saved yet (close without saving to keep it)", 8000)

	def combineglobal(self, k, label, into, intolabel):
		"""global study label of key k put into intolabel of key into"""
		host = self.host or self
		names = host.restudyglobal(k, label, lambda shapes, t: host.putchart(into, t, [{**sh, "study": intolabel} for sh in shapes]))
		host.redrawglobals(names)
		host.statusBar().showMessage(f"{label} put into {intolabel}", 6000)

	def startcombine(self, k, label):
		"""Combine With…: the next global chip clicked is the one it goes into"""
		host = self.host or self
		host.combining = (k, label)
		host.statusBar().showMessage(f"Click the global study to put {label} into (Esc: none)", 10000)

	def cancelcombine(self):
		host = self.host or self
		if host.combining is not None:
			host.combining = None
			host.statusBar().showMessage("Combine With: cancelled", 4000)

	def rescopeglobal(self, k, label, into):
		"""global study label of key k kept by the week or month into: to
		a month, all of it there; to a week (from a month), each drawing to
		the week of its first time"""
		host = self.host or self
		def put(shapes, t):
			if into[0] == dataview.GLOBALMONTH:
				return host.putchart(into, t, shapes)
			names = set()
			for sh in shapes:
				names |= host.putchart(dataview.weekkey(dataview.drawnday(sh, k[1])), t, [sh])
			return names
		host.redrawglobals(host.restudyglobal(k, label, put))

	def globaltoday(self, k, label, day):
		"""global study label of key k made a study of day day: its
		drawings drawn on that day go with that day's own, of their time
		frame, in a study of the same name, no longer shown with every
		study; those of other days stay. How many moved"""
		host = self.host or self
		ondays = [sh for kk, t in host.globalkept() if kk == k
			for sh in (host.globaldrawing(kk, t) or {}).get("shapes", [])
			if dataview.studyof(sh) == label and dataview.drawnday(sh, k[1]) == day]
		if not ondays:
			host.statusBar().showMessage(f"None of the drawings of {label} are on {day:%a %d %b}", 8000)
			return 0
		def put(shapes, t):
			mine = [sh for sh in shapes if dataview.drawnday(sh, k[1]) == day]
			rest = [sh for sh in shapes if dataview.drawnday(sh, k[1]) != day]
			names = host.putchart(k, t, rest) if rest else set()
			return names | (host.putchart(("d", day), t, mine) if mine else set())
		host.redrawglobals(host.restudyglobal(k, label, put))
		n = len(ondays)
		host.statusBar().showMessage(f"{n} drawing{'s' if n != 1 else ''} of {label} put in the study {label} "
			f"of {day:%a %d %b}, not saved yet", 8000)
		return n

	def putchart(self, k, t, shapes):
		"""shapes, in times and prices, put with the drawings of chart k
		(a day, a week, or a week's or month's global ones) in t, not
		saved yet; {its name}"""
		host = self.host or self
		n = host.drawkey(k, t)
		own = host.pending[n] if n in host.pending else host.data.readdrawing(*k, t)
		if own and not dataview.istimeprice(own):	# kept in pixels, before
			own = dataview.fitted(own, dataview.Geom(host.data, *k, t, host.getlow() if m15.needslow(t) else None), t)
		own = own or {"version": 1, "space": dataview.TIMEPRICE, "shapes": []}
		host.pending[n] = {**own, "shapes": own.get("shapes", []) + shapes}
		return {n}

	def newglobal(self):
		"""New Global Study…: a name asked, drawn in from then on (empty
		till something is drawn on m15 or above)"""
		host = self.host or self
		got = host.askglobalname("New Global Study", "")
		if got:
			host.globaldest = got
			host.datapanel.tree.viewport().update()
			host.statusBar().showMessage(f"What is drawn on m15 and above goes in {got}", 6000)

	def globalof(self, idx):
		"""the key of the global drawings of a row of the data list (a
		week's or a month's), or None"""
		key = idx.data(dataview.KEYROLE)
		if key and key[0] == "w":
			return (dataview.GLOBALWEEK, key[1])
		group = idx.data(dataview.GROUPROLE)
		if group and group[0] == "m":
			return (dataview.GLOBALMONTH, date(group[1], group[2], 1))
		return None
