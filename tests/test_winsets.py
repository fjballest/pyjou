#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_winsets.py
# Window configurations: the windows open saved under a name, with where
# they are and what each shows, and gone back to; renamed, deleted; Plain
# is one window as DayJournal opens.
#
import faulthandler
faulthandler.dump_traceback_later(80, exit=True)
import os
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()

import numpy as np

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtWidgets import QApplication, QMenu
app = QApplication(sys.argv)
import sandbox  # noqa: F401
import m15
import mainwin
import named
import query
import winsets
from util import winlayout
from shiboken6 import isValid

# a journal of 5 trading days of m1 candles (m15 made from them)
days = [n for n in range(query.dayn(date(2026, 3, 2)), query.dayn(date(2026, 3, 9))) if (n + 3) % 7 < 5]
J = tempfile.mkdtemp()
rows = []
for k, n in enumerate(days):
	for c in range(23 * 60):
		wall = n * 86400 + (-6 * 3600) + c * 60
		t = wall - m15.nyoffset(wall + 5 * 3600)
		p = 1000 + 40 * np.sin((k * 1380 + c) / 300.0) + k
		rows.append([t, p, p + 1, p - 1, p + 0.25])
rows = np.array(rows, dtype=float)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 1)), rows)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 15)), m15.resample(rows, 15))

def settle():
	for _ in range(5):
		app.processEvents()

def alive():
	return [x for x in mainwin.windows if isValid(x) and x.isVisible()]

mainwin.recentjournals = lambda: [J]
w = mainwin.MainWindow(J)
w.show()
settle()
d1, d2 = m15.Data.daydate(days[-1]), m15.Data.daydate(days[-2])
w.setdatamode(True)
w.showdata(("d", d1), force=True)
w.setmultitf(True)
settle()
w.move(30, 40)
w.resize(1200, 800)
c = w.newwindow(5)
settle()
c.syncact.setChecked(False)
c.showdata([k for k in c.datapanel.keys() if k[0] == "d" and k != w.datakey][0], force=True)
c.move(100, 80)
c.resize(500, 350)
settle()
spot = winlayout.spotof(c)
k1, k2 = w.datakey, c.datakey
check(k1 is not None and k2 is not None and k1 != k2, "two windows on two days")

# saved
m = QMenu()
w.fillwinsets(m)
check(m.actions()[0].text() == winsets.PLAIN and m.actions()[0].isChecked(), "Plain first, in use at first")
from PySide6.QtWidgets import QInputDialog, QWidgetAction
check(not any(isinstance(x, QWidgetAction) for x in m.actions()), "no field in it (it closes a menu of the macOS menu bar)")
QInputDialog.getItem = staticmethod(lambda *a, **k: ("two", True))
[x for x in m.actions() if x.text() == "Save As…"][0].trigger()
check(named.names(w.winsetdir()) == [], "Save As… asks once the menu is gone (macOS: a menu stuck open)")
settle()
check(named.names(w.winsetdir()) == ["two"] and w.winsetname() == "two", "the windows saved as two")
conf = winsets.parse(named.read(w.winsetdir(), "two"))
a, b = conf["windows"]
check(a["main"] and a["multi"] and a["mode"] == "data" and a["datakey"] == repr(k1), "the main one first, multi-TF on its day")
check(not b["main"] and not b["multi"] and b["tf"] == 5 and b["datakey"] == repr(k2) and not b["sync"]
	and not b["list"], "the other one: its day in m5, not synced, no list")
check(b["spot"]["screen"] == app.primaryScreen().name() and (b["spot"]["w"], b["spot"]["h"]) == (spot["w"], spot["h"]),
	"with its screen and frame")

# plain
cm = QMenu()
c.fillwinsets(cm)
cm.actions()[0].trigger()	# Plain, from the other window's menu: done once that menu is gone
check(isValid(c) and c.isVisible(), "picked in the other window: not while its menu is up")
for _ in range(20):
	settle()
from PySide6.QtTest import QTest
check(not alive() and QTest.qWaitForWindowActive(w), "then it is closed, and the main window is the active one (macOS: its menu bar)")
check(not alive() and not w.multion() and w.left.isVisible() and w.size() == mainwin.WINSIZE and w.datakey == k1,
	"Plain: one window as DayJournal opens, on the day it showed")

# back to two
w.usewinset("two")
settle()
cs = alive()
check(len(cs) == 1 and w.multion() and w.datakey is not None and w.datakey == k1, "two again: the main one in multi-TF")
c = cs[0]
check(c.datamode and c.datatf == 5 and c.datakey == k2 and not c.syncact.isChecked() and not c.left.isVisible(),
	"and the other one, as it was")
s2 = winlayout.spotof(c)
check(all(s2[k] == spot[k] for k in ("screen", "x", "y", "w", "h")), "where it was: " + str((s2, spot)))

# renamed, deleted
w.renamewinset = lambda name: winsets.WinSetsMixin.renamewinset(w, name)
import PySide6.QtWidgets as QW
QW.QInputDialog.getText = staticmethod(lambda *a, **k: ("pair", True))
w.renamewinset("two")
check(named.names(w.winsetdir()) == ["pair"] and w.winsetname() == "pair", "renamed: pair, the one in use")
m = QMenu()
w.fillwinsets(m)
texts = [x.text() for x in m.actions()]
check(texts[:2] == [winsets.PLAIN, "pair"] and "Rename" in texts and "Delete" in texts, "the menu: Plain, pair, Rename, Delete")
w.delwinset("pair")
check(named.names(w.winsetdir()) == [], "deleted")

# bad files
named.write(w.winsetdir(), "bad", "nonsense")
QW.QMessageBox.warning = staticmethod(lambda *a, **k: None)
w.usewinset("bad")
check(len(alive()) == 1, "one that can't be read changes nothing")
wm = w.winsetmenu.parent()
app.processEvents()
fixed = wm.actions()[:len(wm.actions()) - len(winlayout.windows())]	# all but the windows listed
wm.aboutToShow.emit()
wm.aboutToHide.emit()
app.processEvents()
check(w.winsetmenu.menuAction() in wm.actions() and wm.actions()[:len(fixed)] == fixed and len(wm.actions()) == len(fixed) + len(winlayout.windows())
	and [x.text() for x in fixed[:5]] == ["&Minimize", "", "Window &Configurations", "", "&Tile"],
	"in the Window menu, which keeps its items when filled again")
for x in alive():
	x.close()
w.close()
print("ALL OK")
