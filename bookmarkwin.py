#
# Bookmarks (a part of MainWindow, mainwin.py): the Bookmarks menu, to
# add one for the chart or capture shown and to go to one, and a form
# that stays on top with them in their groups and subgroups, where they
# are dragged to arrange them, renamed, put in new groups or removed.
# They are kept in the journal's bookmarks.txt (bookmarks.py).
#
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel,
	QLineEdit, QMenu, QMessageBox, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)
from shiboken6 import isValid

import bookmarks
import dataview
import m15
from bookmarks import CAPTURE, QUERY, Group, Mark
from util import menufill

KINDROLE = Qt.ItemDataRole.UserRole	# of a row of the form: the Mark's target, None for a group
TITLE = "Bookmarks"
NEWGROUP = "New Group"
QUERYNAME = 48	# characters of a query its bookmark is named with, by default
UNNAMED = "Bookmark"	# the name of one whose name was rubbed out

def targetname(t, journal=None):
	"""what a bookmark of target t (bookmarks.parsetarget) is called by
	default: the day, week or capture, its time frame and study"""
	if t is None:
		return "?"
	if t[0] == QUERY:
		return t[2] if len(t[2]) <= QUERYNAME else t[2][:QUERYNAME - 1] + "…"
	if t[0] == CAPTURE:
		e = journal.find(t[1]) if journal is not None else None
		return e.title or e.label() if e is not None else t[1]
	_, kind, day, tf, study = t
	if kind == "h":
		got = "All the data"
	elif kind == "d":
		got = dataview.datetext(day)
	elif kind == "w":
		got = "Week " + dataview.weektext(day)
	elif kind == dataview.GLOBALWEEK:
		got = "Global, week " + dataview.weektext(day)
	else:
		got = f"Global, {day:%B %Y}"
	got += f" {m15.tfname(tf)}" if tf else ""
	return got + (f" · {study}" if study else "")

class BookmarkDialog(QDialog):
	"""asks the name of a bookmark and the group it goes in, typed as
	names between slashes (ICT / FVGs) or picked"""
	def __init__(self, parent, name, paths, path):
		super().__init__(parent)
		self.setWindowTitle("Add Bookmark")
		self.name = QLineEdit(name)
		self.name.selectAll()
		self.group = QComboBox()
		self.group.setEditable(True)
		self.group.addItems([""] + [bookmarks.pathtext(p) for p in paths])
		self.group.setEditText(bookmarks.pathtext(path))
		self.group.setToolTip("the group it goes in: none for the top, names between slashes for a subgroup "
			"(one not there is made)")
		form = QFormLayout()
		form.addRow("Name:", self.name)
		form.addRow("Group:", self.group)
		ok = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
		ok.accepted.connect(self.accept)
		ok.rejected.connect(self.reject)
		lay = QVBoxLayout(self)
		lay.addLayout(form)
		lay.addWidget(ok)

	def answer(self):
		return bookmarks.cleanname(self.name.text()), bookmarks.parsepath(self.group.currentText())

class BookmarkTree(QTreeWidget):
	"""the tree of the form: rows dragged to another place or into a group"""
	moved = Signal()

	def dropEvent(self, ev):
		super().dropEvent(ev)
		self.moved.emit()

class BookmarkBrowser(QWidget):
	"""the form with the bookmarks of win's journal: a click on one shows
	it; dragged, it goes elsewhere; its menu adds, renames and removes"""
	def __init__(self, win):
		super().__init__(win, Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
		self.win = win
		self.setWindowTitle(TITLE)
		self.info = QLabel("Click a bookmark to show it; drag it, or a group, to arrange them; "
			"its menu (right click) adds, renames and removes")
		self.info.setWordWrap(True)
		self.tree = BookmarkTree()
		self.tree.setHeaderHidden(True)
		self.tree.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
		self.tree.setDefaultDropAction(Qt.DropAction.MoveAction)
		self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
		self.tree.customContextMenuRequested.connect(self.menuat)
		self.tree.itemClicked.connect(self.clicked)
		self.tree.itemChanged.connect(lambda it, col: self.store())
		self.tree.moved.connect(self.store)
		lay = QVBoxLayout(self)
		lay.addWidget(self.info)
		lay.addWidget(self.tree)
		self.resize(380, 480)
		self.fill()

	def fill(self):
		"""the tree again, from the journal's file, the groups open kept open"""
		was = {self.path(it) for it in self.items() if it.isExpanded()}
		first = not self.tree.topLevelItemCount()
		self.tree.blockSignals(True)
		self.tree.clear()
		def add(parent, nodes):
			for n in nodes:
				it = self.item(n)
				parent.addChild(it)
				if isinstance(n, Group):
					add(it, n.kids)
		add(self.tree.invisibleRootItem(), self.win.bookmarks())
		for it in self.items():
			it.setExpanded(first or self.path(it) in was)
		self.tree.blockSignals(False)

	@staticmethod
	def item(n):
		"""a row for node n: a group takes rows dropped on it, a bookmark not"""
		it = QTreeWidgetItem([n.name])
		flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEditable | Qt.ItemFlag.ItemIsDragEnabled
		if isinstance(n, Group):
			flags |= Qt.ItemFlag.ItemIsDropEnabled
			f = it.font(0)
			f.setBold(True)
			it.setFont(0, f)
		else:
			it.setData(0, KINDROLE, n.target)
			it.setToolTip(0, n.target)
		it.setFlags(flags)
		return it

	def items(self):
		got = []
		def walk(it):
			for i in range(it.childCount()):
				got.append(it.child(i))
				walk(it.child(i))
		walk(self.tree.invisibleRootItem())
		return got

	@staticmethod
	def path(it):
		"""the names from the top to row it"""
		got = []
		while it is not None:
			got.append(it.text(0))
			it = it.parent()
		return tuple(reversed(got))

	def nodes(self):
		"""the bookmarks and groups as the tree has them now"""
		def of(it):
			got = []
			for i in range(it.childCount()):
				c = it.child(i)
				target = c.data(0, KINDROLE)
				name = bookmarks.cleanname(c.text(0))
				if target is not None:
					got.append(Mark(name or UNNAMED, target))
				else:
					got.append(Group(name or NEWGROUP, of(c)))
			return got
		return of(self.tree.invisibleRootItem())

	def store(self):
		"""what the tree has, kept as the journal's bookmarks"""
		self.win.setbookmarks(self.nodes(), self)

	def clicked(self, it, col):
		target = it.data(0, KINDROLE)
		if target is not None:
			self.win.gotobookmark(target)

	def grouppath(self, it):
		"""the path of the group row it is, or is in (() for the top)"""
		if it is not None and it.data(0, KINDROLE) is not None:
			it = it.parent()
		return self.path(it) if it is not None else ()

	def menuat(self, pos):
		it = self.tree.itemAt(pos)
		m = QMenu(self)
		here = self.grouppath(it)
		add = m.addAction("Add Bookmark Here…" if here else "Add Bookmark…")
		add.setToolTip("a bookmark of the chart or capture shown, in this group")
		add.triggered.connect(lambda: self.win.addbookmark(here))
		m.addAction("New Group" if not here else "New Subgroup").triggered.connect(lambda: self.newgroup(here))
		if it is not None:
			m.addSeparator()
			m.addAction("Rename").triggered.connect(lambda: self.tree.editItem(it, 0))
			m.addAction("Remove").triggered.connect(lambda: self.remove(it))
		m.exec(self.tree.viewport().mapToGlobal(pos))

	def newgroup(self, path):
		"""a new group in the group of path, its name being typed"""
		nodes = self.nodes()
		kids = bookmarks.groupof(nodes, path)
		names = {n.name for n in kids}
		name = next(f"{NEWGROUP} {i}".strip() for i in ["", *range(2, len(names) + 3)] if f"{NEWGROUP} {i}".strip() not in names)
		kids.append(Group(name))
		self.win.setbookmarks(nodes)
		it = next((x for x in self.items() if self.path(x) == path + (name,)), None)
		if it is not None:
			self.tree.scrollToItem(it)
			self.tree.editItem(it, 0)

	def remove(self, it):
		"""row it removed, a group with what is in it (asked first)"""
		n = len([x for x in self.items() if self.path(x)[:len(self.path(it))] == self.path(it)]) - 1
		if n and not self.win.askremovegroup(it.text(0), n):
			return
		(it.parent() or self.tree.invisibleRootItem()).removeChild(it)
		self.store()

	def keyPressEvent(self, ev):
		it = self.tree.currentItem()
		if it is not None and self.tree.state() != QAbstractItemView.State.EditingState:
			if ev.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
				return self.remove(it)
			if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
				return self.clicked(it, 0)
		super().keyPressEvent(ev)

class BookmarksMixin:
	"""the Bookmarks menu and form (see BookmarkBrowser), of the journal open"""
	def bookmarkmenu(self, mb):
		"""the Bookmarks menu, in menu bar mb"""
		m = mb.addMenu("&Bookmarks")
		self.addbookmarkact = self.mkaction("&Add Bookmark…", lambda: self.addbookmark(), None, "Ctrl+D",
			"a bookmark of the chart shown (the day, week or all the data, its time frame and the study shown) "
			"or of the capture shown, in a group")
		self.bookmarksact = self.mkaction("&Bookmarks…", self.viewbookmarks, None, "Ctrl+Alt+B",
			"the bookmarks in their groups, in a form that stays on top: a click shows one, "
			"drag them to arrange them, their menu adds groups, renames and removes")
		m.addAction(self.addbookmarkact)
		m.addAction(self.bookmarksact)
		m.addSeparator()
		self.bookmarksmenu = m
		self.keepfilled(m, lambda: self.fillbookmarks(m))

	def fillbookmarks(self, m):
		"""menu m: its two actions, then the bookmarks, a submenu a group"""
		for a in m.actions()[3:]:
			m.removeAction(a)
			if a.menu() is not None:
				a.menu().deleteLater()
		def add(menu, nodes):
			for n in nodes:
				if isinstance(n, Group):
					add(menu.addMenu(n.name), n.kids)
				else:
					a = menu.addAction(n.name)
					a.setToolTip(n.target)
					a.triggered.connect(lambda _=False, t=n.target: self.gotobookmark(t))
		add(m, self.bookmarks())

	def bookmarks(self):
		"""the bookmarks of the journal open, [] with none"""
		host = self.host or self
		if host.journal is None:
			return []
		try:
			return bookmarks.load(host.journal.dir)
		except (OSError, UnicodeDecodeError) as e:
			host.statusBar().showMessage(f"Bookmarks: can't read {bookmarks.FILE}: {e}", 8000)
			return []

	def setbookmarks(self, nodes, source=None):
		"""nodes kept as the bookmarks of the journal open; the menus and
		forms listing them again, but source, the form they come from"""
		host = self.host or self
		if host.journal is None:
			return
		try:
			bookmarks.save(host.journal.dir, nodes)
		except OSError as e:
			QMessageBox.warning(host, TITLE, f"DayJournal: can't save the bookmarks in {bookmarks.FILE}: {e}")
		menufill.changed()
		for f in host.bookmarkforms():
			if f is not source:
				f.fill()

	def bookmarkforms(self):
		host = self.host or self
		host.bmforms = [f for f in getattr(host, "bmforms", []) if isValid(f) and f.isVisible()]
		return host.bmforms

	def viewbookmarks(self):
		"""Bookmarks…: the form with them, the one open brought up"""
		host = self.host or self
		f = next(iter(host.bookmarkforms()), None)
		if f is None:
			f = BookmarkBrowser(host)
			f.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
			host.bmforms.append(f)
		else:
			f.fill()
		f.show()
		f.raise_()
		f.activateWindow()
		return f

	def bookmarkhere(self):
		"""the target of a bookmark of what is shown (bookmarks.py), None for nothing"""
		host = self.host or self
		if host.datamode:
			if host.datakey is None or host.data is None:
				return None
			kind, day = host.datakey
			w = getattr(host, "selected", host) if host.multion() else host
			return bookmarks.datatarget(kind, None if kind == "h" else day, w.datashowntf, host.studyshown())
		if host.current is None:
			return None
		return bookmarks.capturetarget(host.current.name)

	def addbookmark(self, path=None, target=None):
		"""Add Bookmark…: one of target (what is shown by default), named
		and put in a group, path by default (the last one used)"""
		host = self.host or self
		target = target or host.bookmarkhere()
		if target is None:
			host.statusBar().showMessage("Nothing shown to bookmark", 5000)
			return
		nodes = host.bookmarks()
		path = path if path is not None else getattr(host, "bmpath", ())
		got = host.askbookmark(targetname(bookmarks.parsetarget(target), host.journal), bookmarks.grouppaths(nodes), path)
		if got is None or not got[0]:
			return
		name, path = got
		host.bmpath = path
		bookmarks.groupof(nodes, path).append(Mark(name, target))
		host.setbookmarks(nodes)
		host.statusBar().showMessage(f"Bookmark {name} added" + (f" to {bookmarks.pathtext(path)}" if path else ""), 5000)

	def askbookmark(self, name, paths, path):
		"""(name, group path) typed for a new bookmark, or None (the tests patch it)"""
		d = BookmarkDialog(self, name, paths, path)
		return d.answer() if d.exec() == QDialog.DialogCode.Accepted else None

	def askremovegroup(self, name, n):
		"""whether to remove group name with its n rows (the tests patch it)"""
		return QMessageBox.question(self, TITLE, f"Remove {name} and the {n} bookmarks and groups in it?") == QMessageBox.StandardButton.Yes

	def gotobookmark(self, target):
		"""show what bookmark target shows: the capture, or the chart of the
		data in its time frame, with its study"""
		host = self.host or self
		t = bookmarks.parsetarget(target)
		if t is None:
			host.statusBar().showMessage(f"Bookmark not understood: {target}", 8000)
			return False
		if t[0] == QUERY:
			return host.runquery(t[2], t[1])
		if t[0] == CAPTURE:
			e = host.journal.find(t[1]) if host.journal is not None else None
			if e is None:
				host.statusBar().showMessage(f"The capture {t[1]} is no longer in the journal", 8000)
				return False
			if host.datamode:
				host.setdatamode(False)
			host.reveal(e)
			return True
		_, kind, day, tf, study = t
		data = host.data
		there = data is not None and len(data) and ((kind == "h") or (kind == "d" and day in data.days())
			or (kind == "w" and day in data.weeks()) or (dataview.isglobal((kind, day)) and study))
		if not there:
			host.statusBar().showMessage(f"{targetname(t)} is not in the data", 8000)
			return False
		if not host.datamode:
			host.setdatamode(True)
		if dataview.isglobal((kind, day)):
			host.showglobal((kind, day), study)
			return True
		key = ("h", data.first()) if kind == "h" else (kind, day)
		host.pickstudy(key, study)
		if kind == "h":
			if tf in m15.PERIODS and not host.multion():
				host.setdatatf(tf)
		else:
			host.showtf(key, tf)
		return True
