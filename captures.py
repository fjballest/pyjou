#
# The captures of a journal: their drawings, dragging, adding, cut and
# paste, export, delete, rename (a part of MainWindow, mainwin.py).
#
from datetime import date
import json
import os
import zipfile
from PySide6.QtCore import QDate, QMimeData, Qt, QTimer, QUrl
from PySide6.QtGui import (
	QBrush, QColor, QCursor
)
from PySide6.QtWidgets import (
	QApplication, QCheckBox, QDialog, QFileDialog, QMenu, QMessageBox
)
from capture import IMAGEEXTS, CaptureDialog, injournal, isimage, safecopy, savecapture, totrash, weekname
from journal import Journal, setdrawing
from util.busy import busy
from util.viewer import renderfile
from util.upath import samepath
from dataview import fitted, keptas
import hides

import mainwin as M

class CapturesMixin:
	"""the captures of a journal: their drawings, dragging, adding, cut and paste, export, delete, rename"""
	def drawchanged(self):
		"""the drawing of the image shown changed: it is pending until saved"""
		if self.datamode:
			k = self.datakey
			if self.view.loading or k is None or self.data is None or not self.view.hasimage():
				return
			tf = getattr(self, "datashowntf", self.datatf)
			name = self.drawkey(k, tf)
			g = self.datageom
			data, changed = self.keepshared(self.tocanon(self.view.drawingdata()))	# kept as on the whole chart
			saved = self.data.readdrawing(*k, tf)
			data = hides.withhides(data, self.charthides(*k, tf))	# its parts hidden, kept with it
			same = M.samedrawing
			if g is not None:	# kept in times and prices, so it shows the same on any chart (see keptas)
				data = keptas(data, g.unzoomed())
				saved = fitted(saved, g, tf)
				same = lambda a, b: M.samekept(a, b, g)
			if same(data, saved):
				if self.pending.pop(name, None) is not None:
					changed.append(name)
			elif not same(data, self.pending.get(name, saved)):
				self.pending[name] = data
				changed.append(name)
			self.sharedchanged(changed)
			self.otherschanged(changed)
			self.updatetitle()
			if getattr(self.host or self, "tradeedit", None):
				self.positionmoved(self)
			return
		e = self.current
		if self.view.loading or e is None or self.journal is None or not self.view.hasimage():
			return
		data = self.capturedrawing(e)
		if data == self.journal.readdrawing(e):
			self.pending.pop(e.name, None)	# back as saved
		else:
			self.pending[e.name] = data
		setdrawing(e, data)
		self.refreshitem(e)
		self.updatetitle()

	def capturedrawing(self, e, data=None):
		"""the drawing of capture e as the view has it (or data, one made
		from it), with the parts hidden of the chart it was taken from,
		kept in its file (see hides.py, addchart)"""
		if data is None:
			data = self.view.drawingdata()
		return hides.withhides(data, hides.hidesof(self.drawingof(e)))

	def drawingof(self, e):
		"""the drawing of e: the one not saved yet, or the one in its file"""
		if e.name in self.pending:
			return self.pending[e.name]
		return self.journal.readdrawing(e)

	def savedrawings(self):
		"""write the drawings not saved yet; False if one could not be"""
		self.view.commitedit()
		ok = True
		self.savenotes()
		saved = []	# the data charts whose drawings were written
		for name, data in list(self.pending.items()):
			if name.startswith(M.NOTESPFX):
				if not self.writenotes(name, data):
					ok = False
				continue
			if name.startswith(M.DRAWPFX):	# a chart of the data view
				kind, d, tf = (name[len(M.DRAWPFX):].split(":") + ["15"])[:3]
				try:
					if self.data is not None:
						self.data.savedrawing(kind, date.fromisoformat(d), data, int(tf))
					self.pending.pop(name)
					saved.append(name)
				except OSError as x:
					ok = False
					self.statusBar().showMessage(f"Can't save the drawing of {d}: {x}", 5000)
				continue
			e = self.journal.find(name) if self.journal else None
			if e is None:
				self.pending.pop(name)
				continue
			try:
				self.journal.savedrawing(e, data)
				self.pending.pop(name)
			except OSError as x:
				ok = False
				self.statusBar().showMessage(f"Can't save the drawing of {name}: {x}", 5000)
		if self.data is not None:
			self.datapanel.mark()
		self.otherschanged(saved)	# the other windows show them as saved
		if ok:
			self.statusBar().showMessage("Saved", 1500)
		self.updatetitle()
		return ok

	def keepdrawings(self, why):
		"""ask what to do with the drawings not saved, before why.
		False if the user cancels"""
		self.view.commitedit()
		self.savenotes()
		if not self.pending or (why == "quitting" and self.journalwindows()):	# the others keep them
			return True
		n = len({k[len(M.NOTESPFX):] if k.startswith(M.NOTESPFX) else k.replace(M.DRAWPFX, "m15:", 1).rsplit(":", 1)[0] if k.startswith(M.DRAWPFX) else k
			for k in self.pending})
		what = "drawings and notes" if any(k.startswith(M.NOTESPFX) for k in self.pending) else "drawings"
		if all(k.startswith(M.NOTESPFX) for k in self.pending):
			what = "notes"
		qm = QMessageBox
		r = M.asksave(self, f"Unsaved {what}",
			f"The {what} of {n} image{'s' if n > 1 else ''} are not saved. Save them before {why}?", M.verbof(why))
		if r == qm.StandardButton.Cancel:
			return False
		if r == qm.StandardButton.Save:
			return self.savedrawings()
		self.pending.clear()
		self.updatetitle()
		return True

	# ---- adding captures ----
	def droppedimages(self, ev):
		md = ev.mimeData()
		if not md.hasUrls():
			return []
		return [u.toLocalFile() for u in md.urls() if u.isLocalFile() and isimage(u.toLocalFile())]

	def owndrag(self, md):
		"""the capture of this journal dragged from a list, or None"""
		if self.journal is None or not md.hasFormat(M.DRAGMIME):
			return None
		try:
			c = json.loads(bytes(md.data(M.DRAGMIME)).decode())
		except ValueError:
			return None
		if os.path.realpath(c.get("dir", "")) != os.path.realpath(self.journal.dir):
			return None
		return self.journal.find(c.get("name", ""))

	def dragdata(self, what):
		"""what dragging a capture from the list carries: what is its name,
		or a row of the list, for the capture of it shown"""
		name = what if isinstance(what, str) or what is None else self.rowentry(what)
		e = self.journal.find(name) if name and self.journal else None
		if e is None:
			return None
		self.savenotes()
		md = QMimeData()
		md.setData(M.DRAGMIME, json.dumps({"dir": self.journal.dir, "name": e.name}).encode())
		md.setUrls([QUrl.fromLocalFile(self.journal.path(e))])	# to other programs and journals
		return md

	def showcalendarday(self):
		e = self.current
		if e is not None:
			self.calendar.blockSignals(True)
			self.calendar.setSelectedDate(QDate(e.day.year, e.day.month, e.day.day))
			self.calendar.blockSignals(False)

	def movetodate(self, e, d, week=None):
		"""move capture e to day d: a day goes to that day, a week profile to
		the week of d (named on the Sunday before it); with week False, a
		week profile becomes a capture of day d"""
		self.savenotes()
		self.journal.load()
		e = self.journal.find(e.name)
		if e is None:
			return
		week = e.week if week is None else week
		if week:
			d = weekname(d)
		if (d, week) == (e.day, e.week):
			self.showcalendarday()
			return
		name = self.journal.newname(d, week, e, e.htf, e.stem)
		if name is None:
			QMessageBox.warning(self, "Move", f"No names left for {d:%d %b %Y}")
			self.showcalendarday()
			return
		self.renamecapture(e, name, "Move")

	def reorder(self, names, moved=None):
		"""rename the captures of a day so they go in the order of names,
		showing the one moved"""
		self.savenotes()
		self.view.commitedit()
		self.journal.load()
		try:
			new = self.journal.reorder(names)
		except OSError as x:
			QMessageBox.warning(self, "Reorder", f"Can't reorder: {x}")
			self.reload()
			return
		for pfx in ("", M.NOTESPFX):
			pend = {a: self.pending.pop(pfx + a) for a in new if pfx + a in self.pending}
			for a, v in pend.items():
				self.pending[pfx + new[a]] = v
		c = self.clipped()
		if c and c["name"] in new and new[c["name"]] != c["name"] \
				and os.path.realpath(c["dir"]) == os.path.realpath(self.journal.dir):
			QApplication.clipboard().clear()	# it names one that has another name now
		self.statusBar().showMessage("Reordered " + ", ".join(f"{a} → {b}" for a, b in new.items() if a != b), 4000)
		show = new.get(moved or names[0])
		self.current = None	# its notes were saved; don't save the ones shown into it
		self.applysearch()
		self.reveal(self.journal.find(show), force=True)

	def droppeddata(self, ev):
		"""the m15 CSV files (or zips) dropped"""
		md = ev.mimeData()
		if not md.hasUrls():
			return []
		return [u.toLocalFile() for u in md.urls() if u.isLocalFile()
			and u.toLocalFile().lower().endswith((".csv", ".zip"))]

	def choosecaptures(self):
		if self.journal is None:
			return
		exts = " ".join("*" + x for x in IMAGEEXTS)
		paths, _ = QFileDialog.getOpenFileNames(self, "Add Capture", os.path.expanduser("~/Desktop"),
			f"Images ({exts})")
		self.addcaptures(paths)

	def addcaptures(self, paths, trash=False):
		"""add the images at paths to the journal, asking the date of each;
		with trash (dragged in, and Move Dropped Captures to Trash on), each
		one added is moved to the Trash once its copy is safe on disk"""
		if self.journal is None:
			return
		added = None
		trashed, kept = 0, []
		for p in paths:
			if injournal(self.journal, p):
				QMessageBox.information(self, "Add Capture", f"{os.path.basename(p)} is already in the journal.")
				continue
			self.journal.load()	# the names in use now
			dlg = CaptureDialog(self.journal, p, self)
			if dlg.exec() != QDialog.DialogCode.Accepted:
				continue
			name = dlg.name()
			gone = dlg.replaced()
			try:
				savecapture(self.journal, p, name, gone, dlg.title())
				for x in gone:
					self.forget(x.name)
					if self.current is not None and self.current.name == x.name:
						self.current = None
			except OSError as x:
				QMessageBox.warning(self, "Add Capture", f"Can't add {os.path.basename(p)}: {x}")
				continue
			self.journal.load()
			e = self.journal.find(name)
			if e is not None and dlg.raw is not None:
				self.journal.settext(e, dlg.raw)	# no need to read it again
				self.savecache()
			added = name
			self.statusBar().showMessage(f"Added {name}", 3000)
			if trash:
				if safecopy(p, self.journal.file(name)) and totrash(p):
					trashed += 1
				else:
					kept.append(os.path.basename(p))
		if trashed:
			self.statusBar().showMessage(f"Added {added}; {trashed} dropped file{'s' if trashed > 1 else ''} "
				"moved to the Trash", 5000)
		if kept:
			QMessageBox.warning(self, "Add Capture", "Added, but not moved to the Trash (the copy couldn't be "
				"checked, or the file couldn't be moved): " + ", ".join(kept))
		if added is not None:
			self.reload()
			self.reveal(self.journal.find(added))

	def reveal(self, e, force=False):
		"""show entry e, making sure the list shows it"""
		if e is None:
			return
		if e not in self.shown:
			(self.daysbox if not e.week else self.weeksbox).setChecked(True)
			if e not in self.shown:
				self.searchbox.clear()
				self.applysearch()
		self.show_(e, force=force)

	# ---- cut, copy and paste ----
	def listmenu(self, pos):
		n = self.list.captureat(pos)
		if n is not None:	# the capture the menu is for
			self.show_(self.journal.find(n))
		self.updateclipacts()
		m = QMenu(self)
		for a in (self.cutact, self.copyact, self.pasteact):
			m.addAction(a)
		m.addAction(self.copyimgact)
		m.addSeparator()
		m.addAction(self.delcapact)
		m.exec(self.list.viewport().mapToGlobal(pos))

	def listentry(self):
		"""the capture selected in the list, or None"""
		name = self.rowentry(self.list.currentItem())
		return self.journal.find(name) if name and self.journal else None

	def rowentry(self, it):
		"""the name of the capture of row it: the one shown when it is
		there, else its first; None for a group"""
		names = it.data(0, M.NAMESROLE) if it is not None else None
		if not names:
			return None
		if self.list.pick in names:
			return self.list.pick
		if self.current is not None and self.current.name in names:
			return self.current.name
		return names[0]

	def clipped(self):
		"""the capture cut or copied, as {"dir", "name", "cut"}, or None"""
		md = QApplication.clipboard().mimeData()
		if md is None or not md.hasFormat(M.CLIPMIME):
			return None
		try:
			c = json.loads(bytes(md.data(M.CLIPMIME)).decode())
			return c if isinstance(c, dict) and c.get("dir") and c.get("name") else None
		except ValueError:
			return None

	def clippedfiles(self):
		"""image files copied elsewhere (in the Finder), to add as captures"""
		md = QApplication.clipboard().mimeData()
		if md is None or not md.hasUrls() or md.hasFormat(M.CLIPMIME):
			return []
		return [u.toLocalFile() for u in md.urls() if u.isLocalFile() and isimage(u.toLocalFile())]

	def updateclipacts(self):
		on = self.listentry() is not None
		self.cutact.setEnabled(on)
		self.copyact.setEnabled(on)
		self.delcapact.setEnabled(on)
		self.pasteact.setEnabled(self.journal is not None and (self.clipped() is not None or bool(self.clippedfiles())))

	def clipcapture(self, cut):
		"""put the capture selected on the clipboard; a cut one is moved
		from its journal when pasted"""
		e = self.listentry()
		if e is None:
			return
		self.savenotes()
		if (e.name in self.pending or M.NOTESPFX + e.name in self.pending) and not self.keepdrawings("copying it"):
			return
		md = QMimeData()
		md.setData(M.CLIPMIME, json.dumps({"dir": self.journal.dir, "name": e.name, "cut": cut}).encode())
		md.setUrls([QUrl.fromLocalFile(self.journal.path(e))])
		md.setText(self.journal.path(e))
		QApplication.clipboard().setMimeData(md)
		self.markcut()
		self.statusBar().showMessage(f"{'Cut' if cut else 'Copied'} {e.name}: paste it in "
			f"{'another' if cut else 'this or another'} journal", 4000)

	def markcut(self):
		"""show the capture cut in gray until it is pasted"""
		c = self.clipped()
		cut = c["name"] if c and c.get("cut") and self.journal and samepath(c["dir"], self.journal.dir) else None
		self.cutname = cut
		for name, it in self.items.items():
			if len(it.data(0, M.NAMESROLE) or []) < 2:
				it.setData(0, Qt.ItemDataRole.ForegroundRole, QBrush(QColor("gray")) if name == cut else None)
		self.list.viewport().update()

	def pastecapture(self):
		"""paste the capture cut or copied in this journal, keeping its date,
		with the next name free for it; image files copied elsewhere are added"""
		if self.journal is None:
			return
		c = self.clipped()
		if c is None:
			files = self.clippedfiles()
			if files:
				self.addcaptures(files)
			return
		same = os.path.realpath(c["dir"]) == os.path.realpath(self.journal.dir)
		if same and c.get("cut"):
			self.statusBar().showMessage(f"{c['name']} is already in this journal", 4000)
			return
		self.savenotes()
		try:
			src = self.journal if same else Journal(c["dir"])
			self.journal.load()	# the names in use now
			e = src.find(c["name"])
			if e is None:
				raise OSError(f"{c['name']} is not in {os.path.basename(c['dir'])} any more")
			name = self.journal.paste(src, e, move=bool(c.get("cut")))
		except OSError as x:
			QMessageBox.warning(self, "Paste", f"Can't paste {c['name']}: {x}")
			return
		if c.get("cut"):
			QApplication.clipboard().clear()	# it was moved; it can't be pasted again
		self.statusBar().showMessage(f"Pasted {c['name']} as {name}", 4000)
		self.reload()
		self.reveal(self.journal.find(name))

	def selectedentries(self):
		"""the capture selected in the list, or the ones shown in the
		group (year, month or week) selected"""
		it = self.list.currentItem()
		if it is None or self.journal is None:
			return []
		if it.data(0, M.NAMESROLE):	# a row: the capture shown of it
			e = self.listentry()
			return [e] if e is not None else []
		out, todo = [], [it]
		while todo:
			x = todo.pop(0)
			for name in x.data(0, M.NAMESROLE) or []:
				e = self.journal.find(name)
				if e is not None:
					out.append(e)
			todo[0:0] = [x.child(i) for i in range(x.childCount())]
		return out

	def export(self, every):
		"""save the captures shown (every) or selected as PNGs, with their
		drawings, in a zip file the user picks; in the data view, its
		studies instead (exportstudies), each as one chart. From a pane of
		the multi-TF view it is its window's"""
		host = self.host or self
		if host.journal is None:
			return
		if host.datamode:
			host.exportstudies(every)
			return
		self.view.commitedit()
		entries = list(self.shown) if every else self.selectedentries()
		if not entries:
			QMessageBox.information(self, "Export", "No captures to export: select one, or a group of them, "
				"or let the search show some.")
			return
		name = entries[0].base() if not every and len(entries) == 1 else None
		path = self.askzip("Export Captures", name)
		if not path:
			return
		n, bad = self.exportto(path, entries)
		msg = f"{n} capture{'s' if n != 1 else ''} exported to {os.path.basename(path)}"
		if bad:
			msg += f"; can't read {', '.join(bad)}"
		self.statusBar().showMessage(msg, 5000)

	def askzip(self, title, name=None):
		"""the zip file to export to, asked starting with name (or the
		journal's) in the folder of the last export; None when cancelled"""
		name = name or os.path.basename(os.path.normpath(self.journal.dir)) or "journal"
		start = os.path.join(M.settings().value("exportdir", os.path.expanduser("~")), name + ".zip")
		path, _ = QFileDialog.getSaveFileName(self, title, start, "Zip files (*.zip)")
		if not path:
			return None
		if not path.lower().endswith(".zip"):
			path += ".zip"
		M.settings().setValue("exportdir", os.path.dirname(path))
		return path

	def exportto(self, path, entries):
		"""write entries as PNGs, drawings included, to the zip file path;
		(how many were written, names that could not be read)"""
		from PySide6.QtCore import QBuffer, QByteArray, QIODevice
		n, bad, used = 0, [], set()
		with busy():
			with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
				for i, e in enumerate(entries):
					if i % 5 == 0:
						self.statusBar().showMessage(f"Exporting {i + 1} of {len(entries)}…")
						QApplication.processEvents()
					src = self.journal.path(e)
					drawing = self.drawingof(e)
					if not (drawing or {}).get("shapes") and src.lower().endswith(".png") and os.path.isfile(src):
						with open(src, "rb") as f:
							data = f.read()
					else:
						img = renderfile(src, drawing)
						if img is None:
							bad.append(e.name)
							continue
						ba = QByteArray()
						buf = QBuffer(ba)
						buf.open(QIODevice.OpenModeFlag.WriteOnly)
						img.save(buf, "PNG")
						buf.close()
						data = bytes(ba.data())
					arc = e.base() + ".png"
					k = 2
					while arc in used:
						arc = f"{e.base()}-{k}.png"
						k += 1
					used.add(arc)
					z.writestr(arc, data)
					n += 1
		return n, bad

	def deletecapture(self, e=None):
		"""delete capture e (the one selected in the list), with its notes
		and drawings, asking first unless told not to ask again"""
		e = e or self.listentry()
		if e is None:
			return
		self.savenotes()
		if M.settings().value("askdelete", True) not in (False, "false"):
			qm = QMessageBox(QMessageBox.Icon.Question, "Delete Capture",
				f"Delete {e.name}, {e.label()}, with its notes and drawings?",
				QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, self)
			qm.setDefaultButton(QMessageBox.StandardButton.Cancel)
			qm.button(QMessageBox.StandardButton.Yes).setText("Delete")
			dontask = QCheckBox("Don't ask again")
			qm.setCheckBox(dontask)
			self.deldlg = qm	# for the tests
			if qm.exec() != QMessageBox.StandardButton.Yes:
				return
			if dontask.isChecked():
				M.settings().setValue("askdelete", False)
		# where to go next: the one after it in the list, or the one before
		shown = [x.name for x in self.shown]
		i = shown.index(e.name) if e.name in shown else -1
		near = [n for n in shown[i + 1:] + shown[:i][::-1] if n != e.name] if i >= 0 else []
		try:
			self.journal.delete(e)
		except OSError as x:
			QMessageBox.warning(self, "Delete Capture", f"Can't delete {e.name}: {x}")
			return
		self.forget(e.name)
		self.statusBar().showMessage(f"Deleted {e.name}", 4000)
		gone = self.current is not None and self.current.name == e.name
		if gone:
			self.current = None
		self.reload()
		if gone:
			nxt = next((self.journal.find(n) for n in near if self.journal.find(n)), None)
			self.show_(nxt, force=True)

	def mouseon(self, w):
		"""whether the mouse is on widget w"""
		return w.isVisible() and w.rect().contains(w.mapFromGlobal(QCursor.pos()))

	def delpressed(self, onimage):
		"""Del with the focus on the image (onimage) or in the list: with the
		mouse on the list it deletes the capture; else the drawings selected,
		when the focus or the mouse is on the image. Whether it took it."""
		if self.mouseon(self.list):
			self.deletecapture()
			return True
		i = self.hideunder() if onimage else None
		if i is not None:	# on the handle of a time hidden: forgotten
			self.hideend(i)
			return True
		if onimage:
			return False	# the image deletes its drawings selected
		if self.view.scene().selectedItems() and self.mouseon(self.view):
			self.view.deleteselected()
		else:
			self.deletecapture()
		return True

	def forget(self, name):
		"""drop what is kept of a capture removed: its drawing not saved, and
		the clipboard if it has it"""
		if self.pending.pop(name, None) is not None or self.pending.pop(M.NOTESPFX + name, None) is not None:
			self.updatetitle()
		c = self.clipped()
		if c and c["name"] == name and os.path.realpath(c["dir"]) == os.path.realpath(self.journal.dir):
			QApplication.clipboard().clear()

	def showpanel(self, w, a, on=None, keep=True):
		"""show or hide panel w (the list or the notes), as action a says;
		keep makes it the default for the next windows"""
		on = a.isChecked() if on is None else on
		a.setChecked(on)
		w.setVisible(on)
		if keep and not self.child:
			M.settings().setValue("showlist" if w is self.left else "shownotes", on)
		f = QApplication.focusWidget()
		if not on and f is not None and w.isAncestorOf(f):
			self.view.setFocus()

	def find(self):
		if not self.left.isVisible():
			self.showpanel(self.left, self.listact, True)
		self.searchbox.setFocus()
		self.searchbox.selectAll()

	def editnotes(self):
		if not self.bottom.isVisible():
			self.showpanel(self.bottom, self.notespanelact, True)
		self.notes.setFocus()

	def itemdoubleclicked(self, item, _col):
		name = self.rowentry(item)
		e = self.journal.find(name) if name and self.journal else None
		if e is not None:
			QTimer.singleShot(0, lambda: self.changedate(e))	# after the click is over

	def changedate(self, e):
		"""ask for another date or kind for capture e, and rename it"""
		self.savenotes()
		self.journal.load()
		e = self.journal.find(e.name)
		if e is None:
			return
		dlg = CaptureDialog(self.journal, self.journal.path(e), self, entry=e)
		if dlg.exec() != QDialog.DialogCode.Accepted:
			return
		if dlg.title() != e.title:
			self.journal.settitle(e, dlg.title())
			if dlg.name() in (None, e.name):
				self.applysearch()
				self.reveal(e, force=True)
		name = dlg.name()
		if name is None or name == e.name:
			return
		self.renamecapture(e, name, "Change Date")

	def renamecapture(self, e, name, what):
		"""rename capture e to name, with its notes, drawing and tags, and show it"""
		self.view.commitedit()
		try:
			self.journal.rename(e, name)
		except OSError as x:
			QMessageBox.warning(self, what, f"Can't rename {e.name}: {x}")
			self.showcalendarday()
			return
		for a, b in ((e.name, name), (M.NOTESPFX + e.name, M.NOTESPFX + name)):
			if a in self.pending:
				self.pending[b] = self.pending.pop(a)
		self.statusBar().showMessage(f"{e.name} is now {name}", 3000)
		n = self.journal.find(name)
		self.current = None	# its notes were saved; don't save the ones shown into it
		self.applysearch()
		self.reveal(n, force=True)
