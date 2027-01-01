#
# The list of captures and what picks them: search, groups, calendar,
# tags, week matching, notes, OCR (a part of MainWindow, mainwin.py).
#
import html
from datetime import date, timedelta
import os
from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import (
	QColor, QFont, QTextCharFormat
)
from PySide6.QtWidgets import QMessageBox, QTreeWidgetItem
from journal import setdrawing, groupkeys, weekno
from util.ocrworker import startocr
from search import Search
from weekprof import dayprofile, matches, partial
from weekedit import ProfileEditor
from shiboken6 import isValid
from util.upath import showpath
from util.viewer import movedrawing

import mainwin as M

class CaptureListMixin:
	"""the list of captures and what picks them: search, groups, calendar, tags, week matching, notes, OCR"""
	def updatetitle(self):
		if self.host is not None:
			return self.host.updatetitle()
		if self.journal is None:
			self.setWindowTitle("DayJournal")
			return
		n = len(self.journal.entries)
		unsaved = " (unsaved)" if self.pending else ""
		self.setWindowTitle(f"DayJournal — {os.path.basename(self.journal.dir)} ({n} images){unsaved}")
		self.saveact.setEnabled(bool(self.pending))
		self.list.viewport().update()	# their labels (see isunsaved)
		self.datapanel.tree.viewport().update()

	def isunsaved(self, name):
		"""whether capture name has drawings or notes not saved"""
		return name in self.pending or M.NOTESPFX + name in self.pending

	def isdataunsaved(self, kind, d):
		"""whether data row kind, d has drawings (in any time frame) or notes not saved"""
		k = f"{kind}:{d.isoformat()}"
		return M.NOTESPFX + "m15:" + k in self.pending or any(n.startswith(M.DRAWPFX + k + ":") for n in self.pending)

	# ---- search and list ----
	def searchchanged(self, text):
		if text.lstrip().startswith("?"):	# a query, run with Return
			self.searchtimer.stop()
			self.searchbox.setStyleSheet("")
			self.searchbox.setToolTip("<p>Return runs the query after the <b>?</b> in View ▸ Queries.</p>")
			return
		err = Search.error(text, self.aliases())
		self.searchbox.setStyleSheet("QLineEdit { color: #c62828; }" if err else "")
		self.searchbox.setToolTip(f"<p><b>{html.escape(err)}</b></p>{M.SEARCHTIP}" if err else M.SEARCHTIP)
		if err is None:
			self.searchtimer.start()
		else:
			self.searchtimer.stop()

	def aliases(self):
		return self.journal.aliases if self.journal is not None else {}

	def editaliases(self):
		"""Edit ▸ Aliases…: the aliases, as in Settings ▸ Advanced"""
		import settingswin
		settingswin.editaliases(self)

	def aliaseschanged(self):
		"""search again with the aliases as saved"""
		if self.journal is None:
			return
		self.journal.loadaliases()
		self.searchchanged(self.searchbox.text())
		self.applysearch()

	def searchenter(self):
		text = self.searchbox.text().strip()
		if text.startswith("?"):
			self.askquery(text[1:].strip())
		else:
			self.applysearch()

	def askquery(self, text):
		"""run query text in View ▸ Queries, with the search shown before"""
		if not text:
			return
		self.queries()
		w = getattr(self, "querywin", None)
		if w is None or not isValid(w) or not w.isVisible():
			return
		w.edit.setEditText(text)
		w.run()

	def applysearch(self, keep=True):
		if self.journal is None:
			return
		text = self.searchbox.text().strip()
		if text.startswith("?"):
			return	# a query, not a search: the last search stays
		try:
			self.search = Search(text, self.aliases())
		except ValueError:
			return	# keep the last good search
		days, weeks = self.daysbox.isChecked(), self.weeksbox.isChecked()
		self.shown = [e for e in self.journal.entries
			if (e.htf or (weeks if e.week else days)) and self.search.match(e)]
		if self.search.expr is not None:
			# show what was found
			for e in self.shown:
				self.expanded.update(k for k, _ in self.groupkeys(e))
		self.fillist()
		search = self.search
		self.datapanel.match = (lambda kind, d: search.match(self.dataentry(kind, d))) if search.expr is not None else None
		if self.data is not None:
			self.datapanel.refill()
			sw = getattr(self, "swingwin", None)
			if sw is not None and isValid(sw) and sw.isVisible():
				sw.compute()	# for the days the search leaves
		if keep and self.current is not None and self.current in self.shown:
			self.selectitem(self.current)
		elif keep and self.shown and self.current is not None:
			# the one shown went away: go to the nearest date
			self.show_(self.journal.nearest(self.current.day, self.shown))
		elif not self.shown:
			self.show_(None)
		self.markcalendar()

	def groupkeys(self, e):
		"""the year, month and week groups of entry e in the list"""
		return groupkeys(e, getattr(self.journal, "weekmonths", None))

	def fillist(self):
		"""the entries shown, in year, month and week groups"""
		self.list.blockSignals(True)
		self.list.clear()
		self.items = {}
		self.groups = {}
		bold = QFont(self.list.font())
		bold.setBold(True)
		weeks = self.journal.weeks() if self.journal else []
		rows = {}
		for e in self.shown:
			parent = None
			for key, label in self.groupkeys(e):
				g = self.groups.get(key)
				if g is None:
					if key[0] == "w":	# numbered: 5. Week 26 Oct
						label = f"{weekno(key[3], weeks[0])}. {label}"
					g = QTreeWidgetItem([label])
					g.setData(0, Qt.ItemDataRole.UserRole, None)
					g.setFont(0, bold)
					g.setData(0, Qt.ItemDataRole.UserRole + 1, label)
					g.setData(0, Qt.ItemDataRole.UserRole + 2, 0)
					if parent is None:
						self.list.addTopLevelItem(g)
					else:
						parent.addChild(g)
					self.groups[key] = g
				g.setData(0, Qt.ItemDataRole.UserRole + 2, g.data(0, Qt.ItemDataRole.UserRole + 2) + 1)
				parent = g
			rk = (id(parent),) + e.slot()
			it = rows.get(rk)
			if it is None:	# a row for the captures of the day (or the week profiles)
				it = QTreeWidgetItem([self.itemtext(e)])
				it.setData(0, Qt.ItemDataRole.UserRole, e.name)
				it.setData(0, M.NAMESROLE, [e.name])
				if e.week:
					it.setFont(0, bold)
				it.setToolTip(0, self.itemtip(e))
				parent.addChild(it)
				rows[rk] = it
			else:
				it.setData(0, M.NAMESROLE, it.data(0, M.NAMESROLE) + [e.name])
				it.setText(0, self.rowlabel(e))
				it.setToolTip(0, "")
			if self.editmark(e):
				it.setData(0, M.MARKSROLE, self.editmark(e))
			self.items[e.name] = it
		for key, g in self.groups.items():
			n = g.data(0, Qt.ItemDataRole.UserRole + 2)
			g.setText(0, f"{g.data(0, Qt.ItemDataRole.UserRole + 1)}   ({n})")
			g.setExpanded(key in self.expanded)
		self.list.blockSignals(False)
		self.markcut()
		self.updateallbtn()
		total = len(self.journal.entries) if self.journal else 0
		self.countlabel.setText(f"{len(self.shown)} of {total}, {len(weeks)} week{'s' if len(weeks) != 1 else ''}")
		self.countlabel.setToolTip("images shown of all the images, and the weeks with images")

	def rowlabel(self, e):
		"""the label of a row with several captures"""
		if e.htf:
			return e.title or e.stem or f"From {e.day:%d %b %Y}"
		return ("Week profile" if e.week else e.day.strftime("%a %d")) + self.marksof(e)

	def marksof(self, e):
		"""the news and holidays of the day (or week) of capture e, as the lists show them"""
		n = getattr(self.journal, "news", None) if self.journal else None
		if n is None or e.htf:
			return ""
		m = n.marks(e.weekmonday(), True) if e.week else n.marks(e.day)
		return f"  · {m}" if m else ""

	@staticmethod
	def editmark(e):
		"""✎ for a capture with notes or drawings, else nothing"""
		return "✎" if e.notes.strip() or e.drawn else ""

	@classmethod
	def chiplabel(cls, e):
		"""the compact name of a capture in its row: its letter (a for the
		first), marked when it has notes or drawings"""
		return (e.extra or "a") + cls.editmark(e)

	def itemtext(self, e):
		if e.htf:
			s = e.title or (e.stem or f"From {e.day:%d %b %Y}") + e.extra
		elif e.week:
			s = "Week profile"
		else:
			s = e.day.strftime("%a %d") + e.extra	# Tue 26, Tue 26b
		mark = self.editmark(e)
		return s + self.marksof(e) + (f"  {mark}" if mark else "")	# news, holidays, notes or drawings

	@staticmethod
	def itemtip(e):
		tip = " ".join(e.tags[:30])
		if e.htf:
			tip = e.label() + (f", from {e.day:%d %b %Y}" if e.title and not e.stem else "") \
				+ f"\n{e.name}" + ("\n\n" + tip if tip else "")
		if e.notes.strip():
			tip = e.notes.strip()[:300] + ("\n\n" + tip if tip else "")
		return tip

	def groupkey(self, g):
		for k, x in self.groups.items():
			if x is g:
				return k
		return None

	def groupexpanded(self, g, open):
		k = self.groupkey(g)
		if k is None:
			return
		if open:
			self.expanded.add(k)
		else:
			self.expanded.discard(k)
		self.updateallbtn()

	def groupclicked(self, item, _col):
		"""a click on a group: an open one closes; a closed one opens, and
		its first capture is shown, as if it had been open"""
		if item.data(0, Qt.ItemDataRole.UserRole) is not None:
			return
		if item.isExpanded():
			item.setExpanded(False)
			return
		item.setExpanded(True)
		first = item
		while first is not None and first.data(0, Qt.ItemDataRole.UserRole) is None:
			first = first.child(0) if first.childCount() else None
			if first is not None and first.data(0, Qt.ItemDataRole.UserRole) is None:
				first.setExpanded(True)
		if first is not None:
			self.list.setCurrentItem(first)	# shown by listchanged
			self.list.scrollToItem(first)

	def initialgroups(self):
		"""open only the last year, month and week, and the week before
		when the last one has less than two days"""
		self.expanded = set()
		days = [e for e in self.journal.entries if not e.week and not e.htf] if self.journal else []
		if not days:
			days = [e for e in self.journal.entries if not e.htf] if self.journal else []
		if not days:
			return
		weeks = []
		for e in reversed(days):
			k = self.groupkeys(e)[-1][0]
			if k not in weeks:
				weeks.append(k)
		last = [e for e in days if self.groupkeys(e)[-1][0] == weeks[0]]
		open = [last[-1]]
		if len(last) < 2 and len(weeks) > 1:
			open.append([e for e in days if self.groupkeys(e)[-1][0] == weeks[1]][-1])
		for e in open:
			for k, _ in self.groupkeys(e):
				self.expanded.add(k)
			if self.journal:
				w = self.journal.weekof(e)
				if w is not None:
					self.expanded.update(k for k, _ in self.groupkeys(w))

	def allcollapsed(self):
		return not any(g.isExpanded() for g in self.groups.values())

	def updateallbtn(self):
		c = self.allcollapsed()
		self.allbtn.setText("▸" if c else "▾")
		self.allbtn.setToolTip("expand all" if c else "collapse all")

	def toggleall(self):
		expand = self.allcollapsed()
		self.list.blockSignals(True)
		for k, g in self.groups.items():
			g.setExpanded(expand)
		self.list.blockSignals(False)
		self.expanded = set(self.groups) if expand else set()
		self.updateallbtn()
		if expand and self.current is not None:
			self.selectitem(self.current)

	def collapseto(self, level):
		"""collapse the list to months ("m") or weeks ("w"); the last month
		stays open with its last week, or the last week stays open"""
		keep = {k for k in self.groups if k[0] == "y" or (level == "w" and k[0] == "m")}
		if self.shown:
			keep.update(k for k, _ in self.groupkeys(self.shown[-1]))
		self.list.blockSignals(True)
		for k, g in self.groups.items():
			g.setExpanded(k in keep)
		self.list.blockSignals(False)
		self.expanded = keep
		self.updateallbtn()
		if self.current is not None and self.current.name in self.items:
			it = self.items[self.current.name]
			if it.parent() is not None and it.parent().isExpanded():
				self.list.scrollToItem(it)

	def selectitem(self, e):
		it = self.items.get(e.name) if e is not None else None
		self.list.blockSignals(True)
		if it is None:
			self.list.setCurrentItem(None)
			self.list.viewport().update()
		else:
			p = it.parent()
			while p is not None:	# open its groups
				p.setExpanded(True)
				k = self.groupkey(p)
				if k is not None:
					self.expanded.add(k)
				p = p.parent()
			self.list.setCurrentItem(it)
			self.list.scrollToItem(it)
			self.list.viewport().update()	# the chip of the one shown
		self.list.blockSignals(False)
		self.updateallbtn()

	def listchanged(self, item, _prev):
		if item is None or self.journal is None:
			return
		name = self.rowentry(item)
		if name is None:
			return	# a group
		e = self.journal.find(name)
		if e is not None:
			self.show_(e)

	HOLIDAYBG = QColor(255, 205, 205)	# the calendar's holidays

	NEWSBG = QColor(200, 240, 210)	# and news days

	def markcalendar(self):
		"""the days with captures (or data) in bold, and the holidays in red
		and the news days in green behind them"""
		self.calendar.setDateTextFormat(QDate(), QTextCharFormat())	# clear
		if self.journal is None:
			return
		fmts = {}
		if self.datamode:
			has = QTextCharFormat()
			has.setFontWeight(QFont.Weight.Bold)
			has.setForeground(QColor("#089981"))
			for d in (self.data.days() if self.data is not None else []):
				fmts[d] = has
		else:
			shown = {e.day for e in self.shown if not e.week and not e.htf}
			other = QTextCharFormat()
			other.setForeground(Qt.GlobalColor.gray)
			has = QTextCharFormat()
			has.setFontWeight(QFont.Weight.Bold)
			has.setForeground(Qt.GlobalColor.darkBlue)
			for d in self.journal.days():
				fmts[d] = has if d in shown else other
		n = getattr(self.journal, "news", None)
		if n is not None:
			for days, bg in ((n.days, self.NEWSBG), (n.hol, self.HOLIDAYBG)):	# a holiday's red over the green
				for d in days:
					f = QTextCharFormat(fmts.get(d, QTextCharFormat()))
					f.setBackground(bg)
					fmts[d] = f
		for d, f in fmts.items():
			self.calendar.setDateTextFormat(QDate(d.year, d.month, d.day), f)

	def calendarclicked(self, qd):
		if self.datamode:
			d = qd.toPython()
			keys = [k for k in self.datapanel.keys() if k[0] == "d"]
			if keys:
				self.pickdata(min(keys, key=lambda k: abs((k[1] - d).days)))
			return
		if self.journal is None or not self.shown:
			return
		d = qd.toPython()
		day = [e for e in self.shown if e.day == d and not e.week and not e.htf]
		self.show_(day[0] if day else self.journal.nearest(d, self.shown))

	def tagclicked(self, tag):
		t = self.searchbox.text().strip()
		self.searchbox.setText(f"{t} {tag}".strip() if t else tag)
		self.applysearch()

	# ---- showing ----
	def show_(self, e, force=False):
		if self.datamode:	# the captures come back where the data view leaves them
			self.capturekey = e.name if e is not None else None
			return
		if self.adjuster is not None and e is not self.current:
			self.adjuster.finish(False)	# leaving the capture drops the adjusting
		if e is self.current and not force:
			self.selectitem(e)
			return
		self.savenotes()
		self.view.commitedit()	# a text being written goes into the drawing
		self.current = e
		self.notes.blockSignals(True)
		if e is None:
			self.view.setimage(None)
			self.titlelabel.setText("No images" if self.journal else "No journal open")
			self.tagslabel.clear()
			self.notes.setPlainText("")
			self.notes.setEnabled(False)
		else:
			self.view.setimage(self.journal.path(e), self.drawingof(e))
			self.titlelabel.setText(e.label())
			self.titlelabel.setToolTip(showpath(self.journal.path(e)))
			self.showtags(e)
			self.notes.setPlainText(self.pending.get(M.NOTESPFX + e.name, e.notes))
			self.notes.setEnabled(True)
			self.selectitem(e)
			self.calendar.blockSignals(True)
			self.calendar.setSelectedDate(QDate(e.day.year, e.day.month, e.day.day))
			self.calendar.blockSignals(False)
		self.notes.blockSignals(False)
		self.updateactions()
		self.moved()

	def showtags(self, e):
		if e.tags:
			links = " ".join(f'<a href="{html.escape(t)}" style="text-decoration:none">{html.escape(t)}</a>'
				for t in e.tags)
			self.tagslabel.setText(f"<b>Tags:</b> {links}")
		elif self.journal.needsocr(e):
			self.tagslabel.setText("<i>Reading the tags…</i>")
		else:
			self.tagslabel.setText("<i>No tags found in the image</i>")

	def updateactions(self):
		if self.datamode:
			keys = self.datapanel.keys()
			i = keys.index(self.datakey) if self.datakey in keys else -1
			self.prevact.setEnabled(i > 0)
			self.nextact.setEnabled(0 <= i < len(keys) - 1)
			self.weekact.setEnabled(i >= 0)
			self.weekact.setText("Day" if i >= 0 and self.datakey[0] == "w" else "Week")
			for a in (self.retagact, self.osviewact):
				a.setEnabled(a is self.osviewact and i >= 0)
			return
		e = self.current
		i = self.shown.index(e) if e in self.shown else -1
		self.prevact.setEnabled(i > 0)
		self.nextact.setEnabled(0 <= i < len(self.shown) - 1)
		self.weekact.setEnabled(self.weektarget(e) is not None)
		self.weekact.setText("Day" if e is not None and e.week else "Week")
		for a in (self.retagact, self.osviewact):
			a.setEnabled(e is not None)

	def step(self, delta):
		if self.datamode:
			self.datastep(delta)
			return
		if not self.shown:
			return
		if self.current not in self.shown:
			self.show_(self.shown[0])
			return
		i = self.shown.index(self.current) + delta
		if 0 <= i < len(self.shown):
			self.show_(self.shown[i])

	def jump(self, last):
		if self.datamode:
			self.datastep(last=last)
			return
		if self.shown:
			self.show_(self.shown[-1] if last else self.shown[0])
		else:
			self.show_(None, force=True)	# the image of another journal goes too

	def weektarget(self, e):
		"""the week profile of day e, or the first day of week profile e"""
		if e is None or self.journal is None or e.htf:
			return None
		if e.week:
			days = self.journal.daysof(e)
			return days[0] if days else None
		return self.journal.weekof(e)

	def toggleweek(self):
		if self.datamode:
			self.datastep(week=True)
			return
		e = self.current
		if e is None:
			return
		to = self.weektarget(e)
		if to is None:
			self.statusBar().showMessage("No week profile for this day" if not e.week
				else "No days for this week", 3000)
			return
		self.showlisted(to)

	def showlisted(self, to):
		"""show capture to, making the list show it first"""
		if to not in self.shown and not to.htf:
			(self.daysbox if not to.week else self.weeksbox).setChecked(True)
		if to not in self.shown:
			self.searchbox.clear()
			self.applysearch()
		self.show_(to)

	def climb(self, up):
		"""left and right: up from a day to its week and on to the HTF, or
		back down the way it came, else to the first day of the week (and
		from the HTF of the data, to its last week)"""
		if self.datamode:
			k, keys = self.datakey, self.datapanel.keys()
			to = self.dataclimb(k, keys, up) if k is not None else None
			if to in keys:
				if up:
					self.cameup[to] = k
				self.pickdata(to)
			return
		e = self.current
		to = self.captureclimb(e, up) if e is not None and self.journal is not None else None
		if to is None:
			self.statusBar().showMessage("Nothing above this one" if up else "Nothing below this one", 3000)
			return
		if up:
			self.cameup[to.name] = e.name
		self.showlisted(to)

	def dataclimb(self, k, keys, up):
		"""the data row above (up) or below row k of keys"""
		if up and k[0] == "d":
			return ("w", k[1] - timedelta(days=k[1].weekday()))
		if up:
			return next((x for x in keys if x[0] == "h"), None) if k[0] == "w" else None
		back = self.cameup.get(k)
		if back in keys:
			return back
		if k[0] == "h":
			return next((x for x in reversed(keys) if x[0] == "w"), None)
		if k[0] == "w":
			return next((x for x in keys if x[0] == "d" and k[1] <= x[1] < k[1] + timedelta(days=7)), None)
		return None

	def captureclimb(self, e, up):
		"""the capture above (up) or below capture e: a day, its week
		profile, the HTF captures"""
		j = self.journal
		htf = next((x for x in self.shown if x.htf), None) or next((x for x in j.entries if x.htf), None)
		if up and e.htf:
			return None
		if up:
			return (j.weekof(e) if not e.week else None) or htf
		back = j.find(self.cameup.get(e.name) or "")
		if back is not None:
			return back
		return self.weektarget(e) if e.week else None

	def matchweek(self):
		"""list the weeks whose profiles look like the one shown so far: the
		week profiles of the captures and the weeks of the m15 data without
		one; in the data view, the weeks of the data, to the end of the day
		shown"""
		e = self.current
		k = self.datakey if self.datamode else (("d", e.day) if e is not None and not e.week and not e.htf else None)
		if self.journal is None:
			return
		if k is not None:	# a day: its week up to the end of it, from the data
			monday = k[1] - timedelta(days=k[1].weekday())
			pts = self.data.profile("w", monday, upto=k[1] if k[0] == "d" else None) if self.data else None
			src = M.DATAPFX + monday.isoformat()
		elif e is not None and e.week:
			pts = self.profiles.get(e.name)
			monday, src = e.weekmonday(), e.name
		else:
			QMessageBox.information(self, "Match Week", "Show a week profile, a day, or a week or day of the data first.")
			return
		if not pts:
			QMessageBox.information(self, "Match Week", "No week profile found for this week"
				+ ("" if self.data else ": import m15 data to match a day") + ".")
			return
		# the week profiles of the captures and the weeks of the data, but this one
		others = {x.name: self.profiles.get(x.name) for x in self.journal.entries
			if x.week and x.weekmonday() != monday}
		if self.data is not None:
			for w in self.data.weeks():
				if w != monday:
					others[M.DATAPFX + w.isoformat()] = self.data.profile("w", w)
		others = {n: p for n, p in others.items() if p and not partial(p)}
		self.profsave.start()
		if getattr(self, "matchdlg", None) is not None:
			self.matchdlg.close()	# clears the last match
		found = matches(pts, others)
		self.matchsrc, self.matchend = src, pts[-1][0]
		self.matchpts = pts
		self.matching = dict((n, s) for s, n in found)
		self.list.viewport().update()
		self.datapanel.tree.viewport().update()
		self.matchdlg = M.MatchDialog(self, src, found[:8])
		self.matchdlg.show()

	def matchday(self):
		"""list the days of the data like the one shown, up to a time"""
		cap = None	# the profile of the day so far in the capture shown
		if self.datamode and self.datakey is not None and self.datakey[0] == "d":
			d = self.datakey[1]
		elif not self.datamode and self.current is not None and not self.current.week and not self.current.htf:
			d = self.current.day
			try:
				cap = dayprofile(self.journal.path(self.current))
			except Exception:
				cap = None
		else:
			QMessageBox.information(self, "Match Day", "Show a day, a capture or a day of the data, first.")
			return
		if self.data is None or not len(self.data):
			QMessageBox.information(self, "Match Day", "Match Day compares a day with the days of the m15 data: "
				"File ▸ Import Data… adds it.")
			return
		if cap is None and d not in self.data.days():
			QMessageBox.information(self, "Match Day", f"No m15 data for {d:%a %d %b %Y}, and the day can't be "
				"read from this capture: it takes an m15 chart in New York time with the dotted lines at midnight "
				"(and the one before, or the dashed one of the week).")
			return
		if getattr(self, "matchdaydlg", None) is not None:
			self.matchdaydlg.close()
		self.matchdaydlg = M.MatchDayDialog(self, d, cap)
		self.matchdaydlg.show()

	def showday(self, d):
		"""show day d from Match Day: its capture in the captures, or its chart"""
		if not self.datamode:
			e = [x for x in self.shown if not x.week and not x.htf and x.day == d]
			if e:
				self.show_(e[0])
				return
			self.setdatamode(True)
		self.pickdata(("d", d))

	def matchmonday(self, name):
		"""the Monday of the week of a capture or a data week (DATAPFX)"""
		if name.startswith(M.DATAPFX):
			return date.fromisoformat(name[len(M.DATAPFX):])
		e = self.journal.find(name) if self.journal else None
		return e.weekmonday() if e else None

	def profileof(self, name):
		"""the week profile of a capture or a data week"""
		if name == self.matchsrc and getattr(self, "matchpts", None):
			return self.matchpts	# so far
		if name.startswith(M.DATAPFX):
			return self.data.profile("w", self.matchmonday(name)) if self.data else None
		return self.profiles.get(name) if self.profiles else None

	def showmatch(self, name):
		"""show a week of Match Week: its capture, or its chart from the data"""
		if name.startswith(M.DATAPFX):
			self.setdatamode(True)
			self.pickdata(("w", self.matchmonday(name)))
			return
		e = self.journal.find(name) if self.journal else None
		if e is not None:
			self.setdatamode(False)
			self.show_(e)
			self.selectitem(e)

	def resetprofile(self):
		k = self.datakey if self.datamode else None
		if k is None or self.data is None:
			QMessageBox.information(self, "Find the Data Profile Again", "Show a day or week of the data first.")
			return
		if self.adjuster is not None:
			self.adjuster.finish(False)
		self.data.adjust(*k, None)
		self.datapanel.tree.viewport().update()
		self.showdata(k, force=True)

	def adjustprofile(self):
		"""adjust the profile of the week shown on its capture, or of the
		day or week of the data shown on its chart"""
		if self.datamode:
			k = self.datakey
			if k is None or self.data is None or self.view.pixitem is None or self.adjuster is not None:
				return
			if self.datageom is None or self.datageom.periods:
				self.statusBar().showMessage("Profiles are adjusted on the charts of m15 and lower", 5000)
				return
			pts = self.data.profile(*k, prices=True)
			g = self.datageom
			px = g.topx(pts) if pts else [[g.X(g.t0 + 0.05), g.Y((g.top + g.bot) / 2)], [g.X(g.t1 - 0.05), g.Y((g.top + g.bot) / 2)]]
			self.statusBar().showMessage("Drag the profile's points, click a segment to add one, right click one to remove it; "
				"double click or Return when done, Esc to cancel")
			def done(px, k=k, g=g):
				self.adjuster = None
				self.statusBar().clearMessage()
				if px and self.data is not None:
					try:
						self.data.adjust(*k, g.frompx(px))
					except OSError as x:
						self.statusBar().showMessage(f"Can't keep the profile: {x}", 5000)
					self.datapanel.tree.viewport().update()
					if self.datamode and self.datakey == k:
						self.showdata(k, force=True)
			self.adjuster = ProfileEditor(self.view, px, done)
			self.view.setFocus()
			return
		e = self.current
		if e is None or not e.week or self.journal is None or self.view.pixitem is None:
			QMessageBox.information(self, "Adjust Week Profile", "Show a week profile first.")
			return
		if self.adjuster is not None:
			return
		g = self.profiles.geom(e.name)
		if g and g.get("px"):
			px = g["px"]
		else:	# none found: a flat line across the image, to shape
			r = self.view.sceneRect()
			px = [[r.left() + r.width() * .05, r.center().y()], [r.right() - r.width() * .05, r.center().y()]]
		self.statusBar().showMessage("Drag the profile's points, click a segment to add one, right click one to remove it; "
			"double click or Return when done, Esc to cancel")
		self.adjuster = ProfileEditor(self.view, px, lambda px, name=e.name: self.adjusted(name, px))
		self.view.setFocus()

	def adjusted(self, name, px):
		"""the adjusting ended, with the new points or None"""
		self.adjuster = None
		self.statusBar().clearMessage()
		if px:
			self.profiles.adjust(name, px)
		self.list.viewport().update()

	def clearmatch(self):
		"""the match window closed: no more red profiles"""
		self.matchsrc, self.matchend, self.matching = None, None, {}
		self.matchdlg = None
		self.list.viewport().update()

	def scalepanel(self):
		"""scale a chart of the capture shown (see ImageView.startscale)"""
		if self.current is not None:
			self.view.startscale(self.panelscaled)

	def panelscaled(self, img, f, side):
		"""the panel was scaled: replace the capture with img if the user says so"""
		e = self.current
		if e is None or self.journal is None:
			self.view.endscale(False)
			return
		what = {"left": "the left chart", "right": "the right chart"}.get(side, "the image")
		ok = self.askreplace("Scale Panel", f"Scale {what} ×{f:.3f} and replace {e.name} with the result?")
		drawing = self.capturedrawing(e, self.view.scaledrawing()) if ok else None	# its drawings follow the chart
		ok = ok and self.replacecapture(e, img, drawing, "Scale Panel")
		self.view.endscale(ok)
		if ok:
			self.showreplaced(e, drawing, "scaled")

	def croppanel(self):
		"""cut the capture shown to a rectangle (see ImageView.startcrop)"""
		if self.current is not None:
			self.view.startcrop(self.panelcropped)

	def panelcropped(self, r):
		"""the rectangle r to keep was picked: cut the capture to it if the user says so"""
		e = self.current
		if e is None or self.journal is None:
			self.view.endcrop()
			return
		ok = self.askreplace("Crop Panel", f"Keep {r.width()}×{r.height()} at {r.x()},{r.y()} and replace "
			f"{e.name} with it?")
		img = self.view.pixitem.pixmap().toImage().copy(r)
		drawing = self.view.drawingdata()
		if drawing:	# its drawings stay on the same candles
			drawing = movedrawing(drawing, -r.x(), -r.y())
		drawing = self.capturedrawing(e, drawing)
		ok = ok and self.replacecapture(e, img, drawing, "Crop Panel")
		self.view.endcrop()
		if ok:
			self.showreplaced(e, drawing, "cropped")

	def askreplace(self, title, question):
		"""whether the user says yes to replacing the capture"""
		return QMessageBox.question(self, title, question,
			QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
			QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes

	def replacecapture(self, e, img, drawing, title):
		"""write img over capture e's PNG and save its drawing; False when
		the image can't be written"""
		if not img.save(self.journal.path(e), "PNG"):
			QMessageBox.warning(self, title, f"Can't write {e.name}")
			return False
		if drawing:
			try:
				self.journal.savedrawing(e, drawing)
				self.pending.pop(e.name, None)
			except OSError as x:
				self.pending[e.name] = drawing
				self.statusBar().showMessage(f"Can't save the drawing of {e.name}: {x}", 5000)
			setdrawing(e, drawing)
		return True

	def showreplaced(self, e, drawing, how):
		"""show capture e again, as written by replacecapture"""
		self.view.setimage(self.journal.path(e), self.drawingof(e))
		self.refreshitem(e)
		self.updatetitle()
		self.statusBar().showMessage(f"{e.name} {how}", 3000)

	def osview(self):
		if self.current is not None or (self.datamode and self.view.hasimage()):
			self.view.osview()	# with its drawings

	# ---- notes ----
	def noteschanged(self):
		self.savenotes()

	def noteskey(self):
		"""the name in pending of the notes shown, or None"""
		if self.datamode:
			k = getattr(self, "datanoteskey", None)
			return None if k is None or self.data is None else f"{M.NOTESPFX}m15:{k[0]}:{k[1].isoformat()}"
		e = self.current
		return None if e is None or self.journal is None else M.NOTESPFX + e.name

	def savednotes(self, name):
		"""the notes of pending name as saved, or None if gone"""
		name = name[len(M.NOTESPFX):]
		if name.startswith("m15:"):
			if self.data is None:
				return None
			_, kind, d = name.split(":")
			return self.data.readnotes(kind, date.fromisoformat(d))
		e = self.journal.find(name) if self.journal else None
		return None if e is None else e.notes

	def savenotes(self):
		"""the notes shown, as typed, are pending until saved (File ▸ Save);
		while a trade of RoadBook is edited, they are its notes"""
		import tradeedit
		ed = tradeedit.editing(self)
		if ed is not None:
			ed.notes = self.notes.toPlainText()
			return
		name = self.noteskey()
		if name is None:
			return
		text = self.notes.toPlainText()
		was = name in self.pending
		if text == self.savednotes(name):
			self.pending.pop(name, None)
		else:
			self.pending[name] = text
		if was != (name in self.pending):
			self.updatetitle()

	def writenotes(self, name, text):
		"""write the notes pending as name; False if they could not be"""
		key = name[len(M.NOTESPFX):]
		try:
			if key.startswith("m15:"):
				_, kind, d = key.split(":")
				if self.data is not None:
					self.data.savenotes(kind, date.fromisoformat(d), text)
			else:
				e = self.journal.find(key) if self.journal else None
				if e is not None:
					self.journal.savenotes(e, text)
					self.refreshitem(e)
		except OSError as x:
			self.statusBar().showMessage(f"Can't save the notes of {key}: {x}", 5000)
			return False
		self.pending.pop(name, None)
		return True

	def refreshitem(self, e):
		"""show e's mark in the list as it is now"""
		it = self.items.get(e.name)
		if it is not None:
			names = it.data(0, M.NAMESROLE) or []
			row = [self.journal.find(n) for n in names]
			it.setData(0, M.MARKSROLE, max((self.editmark(x) for x in row if x is not None), default=""))
			if len(names) < 2:
				it.setText(0, self.itemtext(e))
				it.setToolTip(0, self.itemtip(e))
			self.list.viewport().update()

	# ---- tags ----
	def startocr(self, entries=None):
		if self.journal is None:
			return
		if entries is None:
			entries = [e for e in self.journal.entries if self.journal.needsocr(e)]
			entries.reverse()	# the newest first
		todo = [(e.name, self.journal.path(e)) for e in entries]
		if not todo:
			return
		if self.ocrworker is not None:
			self.ocrpending += [t for t in todo if t not in self.ocrpending]
			return
		self.ocrbar.setRange(0, len(todo))
		self.ocrbar.setValue(0)
		self.ocrbar.show()
		self.ocrlabel.setText("Starting the OCR…")
		self.ocrcount = 0
		self.ocrworker = startocr(self, self.journal.dir, todo,
			self.tagged, self.ocrprogress, self.ocrdone)

	def ocrprogress(self, done, total):
		self.ocrbar.setRange(0, total)
		self.ocrbar.setValue(done)
		self.ocrlabel.setText(f"Reading tags: {done} of {total} done…" if done < total else "")

	def tagged(self, dir, name, raw):
		j = self.journal
		if j is None or dir != j.dir:
			return	# another journal was opened meanwhile
		e = j.find(name)
		if e is None:
			return
		j.settext(e, raw)
		self.ocrcount += 1
		if self.ocrcount % 5 == 0:
			self.savecache()
		if e is self.current:
			self.showtags(e)
		if self.search.expr is not None:
			self.applysearch()
		else:
			it = self.items.get(e.name)
			if it is not None and len(it.data(0, M.NAMESROLE) or []) < 2:
				it.setToolTip(0, self.itemtip(e))

	def ocrdone(self):
		if self.ocrworker is not None:
			self.ocrworker.deleteLater()
		self.ocrworker = None
		self.ocrbar.hide()
		self.ocrlabel.setText("")
		self.savecache()
		if self.current is not None:
			self.showtags(self.current)
		if self.ocrpending:
			names = [n for n, _ in self.ocrpending]
			self.ocrpending = []
			if self.journal:
				self.startocr([e for e in self.journal.entries if e.name in names])

	def stopocr(self):
		self.ocrpending = []
		if self.ocrworker is not None:
			self.ocrworker.stop()
			self.ocrworker.deleteLater()
			self.savecache()
		self.ocrworker = None
		self.ocrbar.hide()
		self.ocrlabel.setText("")

	def savecache(self):
		if self.journal is None:
			return
		try:
			self.journal.savecache()
		except OSError as e:
			self.statusBar().showMessage(f"Can't save the tags: {e}", 5000)

	def retag(self):
		if self.current is None:
			return
		self.journal.forget(self.current)
		self.showtags(self.current)
		self.startocr([self.current])

	def retagall(self):
		if self.journal is None:
			return
		if QMessageBox.question(self, "Read All Tags Again",
				f"Read the text of all {len(self.journal.entries)} images again? It takes a while.") \
				!= QMessageBox.StandardButton.Yes:
			return
		for e in self.journal.entries:
			self.journal.forget(e)
		self.startocr()
