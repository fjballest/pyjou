#
# Window configurations: the windows open, where they are (on which
# screen), and what each shows (view, day, time frame, multi-TF and its
# layout, indicators, panels, sync), saved under a name (named.py) as
# JSON in ~/lib/dayjournal/winsets, to go back to them. PLAIN, DayJournal's
# own, is one window as it opens.
#
import json
import os

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox
from shiboken6 import isValid

import mainwin as M
import named
from util import winlayout

PLAIN = "Plain"	# one window, as DayJournal opens: no multi-TF, list and notes shown
HEAD = "# DayJournal window configuration (JSON)"
TITLE = "Window Configurations"

def text(conf):
	return HEAD + "\n" + json.dumps(conf, indent=1) + "\n"

def parse(t):
	"""the configuration saved as text t; ValueError when it isn't one"""
	lines = [l for l in t.splitlines() if not l.startswith("#")]
	conf = json.loads("\n".join(lines))
	if not isinstance(conf, dict) or not isinstance(conf.get("windows"), list) or not conf["windows"]:
		raise ValueError("no windows in it")
	return conf

class WinSetsMixin:
	"""saving the windows open as a configuration, and going back to one"""
	def winsetdir(self):
		return os.path.join(M.libdir(), "winsets")

	def winsetname(self):
		"""the name of the configuration last picked or saved"""
		return str(M.settings().value("winsetname", PLAIN) or PLAIN)

	def mainof(self):
		"""the window of the configurations: the first one made (not New Window)"""
		ws = [w for w in QApplication.topLevelWidgets() if isinstance(w, M.MainWindow) and w.host is None
			and not w.child and isValid(w)]
		return self if self in ws or not ws else ws[0]

	def winstate(self):
		"""what this window shows, and where (see applystate)"""
		data = self.datamode and self.datakey is not None
		return {
			"main": not self.child,
			"spot": winlayout.spotof(self),
			"dir": self.journal.dir if self.journal else "",
			"mode": "data" if self.datamode else "captures",
			"capture": self.current.name if self.current else "",
			"datakey": repr(self.datakey) if data else "",
			"tf": self.datatf,
			"multi": bool(self.multion()),
			"indon": list(self.indon),
			"indhidden": bool(self.indhidden),
			"list": self.listact.isChecked(),
			"notes": self.notespanelact.isChecked(),
			"sync": self.syncact.isChecked(),
		}

	def winconf(self):
		"""the configuration of the windows open: the main one first"""
		main = self.mainof()
		wins = [main] + [w for w in M.windows if isValid(w) and w.isVisible() and w is not main]
		return {
			"windows": [w.winstate() for w in wins],
			"continuous": self.continuous(),
			"layout": main.multilayout(),
			"layoutname": main.layoutname(),
		}

	def applystate(self, st):
		"""show what state st (see winstate) says, where it says"""
		if st.get("dir") and (self.journal is None or not M.samepath(st["dir"], self.journal.dir)) and os.path.isdir(st["dir"]):
			self.openjournal(st["dir"])
		self.indon = list(st.get("indon", self.indon))
		self.indhidden = bool(st.get("indhidden", False))
		if self.multion():
			self.setmultitf(False)
		if st.get("mode") != "data" and self.datamode:
			self.setdatamode(False)
		self.showview(M.View(st.get("dir", ""), st.get("mode", "captures"), st.get("capture", ""),
			st.get("datakey", ""), st.get("tf")))
		if st.get("multi") and self.datamode:
			self.setmultitf(True)
		for panel, a, key in ((self.left, self.listact, "list"), (self.bottom, self.notespanelact, "notes")):
			self.showpanel(panel, a, bool(st.get(key, True)), keep=False)
		if self.child:
			self.syncact.setChecked(bool(st.get("sync")))
		if "spot" in st:
			winlayout.putspot(self, st["spot"])

	def closechildren(self):
		"""close the windows made with New Window: whether they all closed
		(one with drawings not saved may stay)"""
		for w in list(M.windows):
			if isValid(w):
				w.close()
		QApplication.processEvents()
		return not any(isValid(w) and w.isVisible() for w in M.windows)

	def usewinset(self, name):
		"""go to the configuration saved as name (PLAIN: one window)"""
		if name == PLAIN:
			conf = None
		else:
			t = named.read(self.winsetdir(), name)
			try:
				conf = parse(t) if t is not None else None
			except ValueError as e:
				QMessageBox.warning(self, TITLE, f"DayJournal: can't read the window configuration {name}: {e}")
				return
			if conf is None:
				QMessageBox.warning(self, TITLE, f"DayJournal: there is no window configuration {name}")
				return
		main = self.mainof()
		if not main.closechildren():
			return
		M.settings().setValue("winsetname", name)
		if conf is None:
			main.plainwindow()
			main.raise_()
			main.activateWindow()	# macOS: the menu bar was the closed window's
			return
		import multitf
		if conf.get("continuous") is not None and bool(conf["continuous"]) != main.continuous():
			main.contact.setChecked(bool(conf["continuous"]))
			main.togglecont()
		if conf.get("layout"):
			main.layout_ = None
			main.savelayout(multitf.loads(json.dumps(conf["layout"])))
			M.settings().setValue("multilayoutname", conf.get("layoutname") or multitf.DEFAULTNAME)
		sts = conf["windows"]
		main.applystate(sts[0])
		for st in sts[1:]:
			w = M.mkchild(st.get("dir") or (main.journal.dir if main.journal else None),
				M.View(st.get("dir", ""), st.get("mode", "captures"), st.get("capture", ""), st.get("datakey", ""),
					st.get("tf"), bool(st.get("multi"))), st.get("indon", main.indon))
			w.show()
			w.applystate(st)
		main.raise_()
		main.activateWindow()

	def plainwindow(self):
		"""this window as DayJournal opens: one chart, the list and notes
		shown, its size, in the middle of its screen"""
		if self.multion():
			self.setmultitf(False)
		for panel, a in ((self.left, self.listact), (self.bottom, self.notespanelact)):
			self.showpanel(panel, a, True, keep=False)
		self.showNormal()
		self.resize(M.WINSIZE)
		r = winlayout.screenof(self)
		fg = self.frameGeometry()
		self.move(r.left() + max(0, (r.width() - fg.width()) // 2), r.top() + max(0, (r.height() - fg.height()) // 2))

	def savewinset(self, name):
		"""the windows open saved as configuration name, replacing one of that name"""
		if name == PLAIN:
			QMessageBox.information(self, TITLE, f"{name} is DayJournal's own: give this one another name")
			return
		try:
			name = named.write(self.winsetdir(), name, text(self.winconf()))
		except (OSError, ValueError) as e:
			QMessageBox.warning(self, TITLE, f"DayJournal: can't save the window configuration {name}: {e}")
			return
		M.settings().setValue("winsetname", name)

	def delwinset(self, name):
		try:
			named.remove(self.winsetdir(), name)
		except OSError as e:
			QMessageBox.warning(self, TITLE, f"DayJournal: can't delete the window configuration {name}: {e}")

	def renamewinset(self, name):
		"""ask for another name for configuration name"""
		new, ok = QInputDialog.getText(self, TITLE, f"New name for {name}:", text=name)
		new = new.strip()
		if not ok or not new or new == name:
			return
		if new == PLAIN:
			QMessageBox.information(self, TITLE, f"{new} is DayJournal's own: pick another name")
			return
		try:
			new = named.rename(self.winsetdir(), name, new)
		except (OSError, ValueError) as e:
			QMessageBox.warning(self, TITLE, f"DayJournal: can't rename the window configuration {name}: {e}")
			return
		if self.winsetname() == name:
			M.settings().setValue("winsetname", new)

	def fillwinsets(self, m):
		"""fill menu m with the configurations saved, to go to one, rename
		or delete it, and a field to save the windows open as one"""
		name = self.winsetname()
		def use(n):	# once the menu is gone: the window of this menu may be closed
			QTimer.singleShot(0, lambda: self.mainof().usewinset(n))
		named.fillmenu(m, named.names(self.winsetdir()), use, self.delwinset,
			self.savewinset, "" if name == PLAIN else name, (PLAIN,), name, self.renamewinset, field=False)
