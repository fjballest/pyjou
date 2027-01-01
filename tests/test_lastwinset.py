#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_lastwinset.py
# Quitting while a window configuration is in use: DayJournal starts
# again with all the windows open then (the newest day still the newest),
# quitting with File ▸ Quit or otherwise (the Dock); with Plain, one window.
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
from PySide6.QtCore import QEvent
realquit = QApplication.quit
QApplication.quit = staticmethod(lambda: None)	# File ▸ Quit: the windows closed, the test goes on
winsets.watchquit(app)	# as dj.py does

def start():
	"""DayJournal started again, as dj.py does"""
	winsets.unquit()	# a new process: no quit made yet
	w = mainwin.MainWindow()
	w.show()
	w.reopenwinset()
	for _ in range(20):
		settle()
	return w

def setup():
	"""the main window in multi-TF on the newest day and another on the
	day before in m5, saved as two and in use"""
	w = mainwin.MainWindow(J)
	w.show()
	settle()
	w.setdatamode(True)
	w.jump(True)
	w.setmultitf(True)
	settle()
	w.move(30, 40)
	w.resize(1200, 800)
	c = w.newwindow(5)
	settle()
	c.syncact.setChecked(False)
	keys = [k for k in c.datapanel.keys() if k[0] == "d"]
	c.showdata(keys[-2], force=True)
	c.move(100, 80)
	c.resize(500, 350)
	settle()
	w.savewinset("two")
	return w, c

w, c = setup()
k1, k2, spot = w.datakey, c.datakey, winlayout.spotof(c)
check(w.winsetname() == "two" and k1 == c.datapanel.keys()[-1] and k2 != k1, "two windows, two in use")
mainwin.quitall()
for _ in range(20):
	settle()
check(not alive() and not w.isVisible(), "File ▸ Quit closes them all")
conf = winsets.parse(str(mainwin.settings().value(winsets.LASTKEY)))
check(len(conf["windows"]) == 2 and conf["windows"][0]["datakey"] == mainwin.LASTDAY
	and conf["windows"][1]["datakey"] == repr(k2), "both kept, the main one on the newest day")

w = start()
cs = alive()
check(len(cs) == 1 and w.multion() and w.datakey == k1, "started again: the main one in multi-TF on the newest day")
c = cs[0]
s2 = winlayout.spotof(c)
check(c.datamode and c.datatf == 5 and c.datakey == k2 and not c.syncact.isChecked()
	and all(s2[k] == spot[k] for k in ("screen", "x", "y", "w", "h")), "and the other one, as and where it was")

# the Dock's Quit: the app's Quit event, the windows closed in any order
c.close()
settle()
c = w.newwindow(15)
settle()
app.sendEvent(app, QEvent(QEvent.Type.Quit))
for _ in range(20):
	settle()
check(not w.isVisible() and not alive(), "a quit by the Dock closes them all")
conf = winsets.parse(str(mainwin.settings().value(winsets.LASTKEY)))
check(len(conf["windows"]) == 2 and conf["windows"][1]["tf"] == 15, "the windows open then kept, before any closed")
w = start()
check(len(alive()) == 1 and alive()[0].datatf == 15, "and made again")

# a question while closing (drawings not saved) runs the event loop: the
# windows kept at the start of the quit stay kept, closed in any order
from PySide6.QtCore import QEventLoop, QTimer
def asking(why):
	loop = QEventLoop()
	QTimer.singleShot(30, loop.quit)
	loop.exec()
	return True
for x in alive():
	x.close()
c = w.newwindow(5)
settle()
c.keepdrawings = w.keepdrawings = asking
winsets.quitting()	# as a quit starts (quitall, QuitWatch)
c.close()	# that one closes first, with a question
w.close()
for _ in range(20):
	settle()
conf = winsets.parse(str(mainwin.settings().value(winsets.LASTKEY)))
check(len(conf["windows"]) == 2, "a question while quitting: both windows still kept")
w = start()
check(len(alive()) == 1, "and made again")

# the multi-TF view in a New Window: its own layout, named, comes back
import multitf
import named

def shown(x):
	"""the time frames of the panes x shows"""
	return {p.datatf for _, p in x.multiwins()}
for x in alive():
	x.close()
settle()
if w.multion():
	w.setmultitf(False)
c = w.newwindow(15)
settle()
three = {"tree": {"dir": "h", "kids": [[240, 240], [15, 15], [5, 5]], "sizes": [30.0, 40.0, 30.0]}}
named.write(w.layoutdir(), "three", multitf.namedtext(three))
c.uselayout("three")
settle()
check(c.multion() and shown(c) == multitf.tfset(three) and w.layoutname() == "three",
	"the other window in multi-TF, in layout three")
w.savewinset("trio")
mainwin.quitall()
for _ in range(20):
	settle()
w = start()
cs = alive()
check(len(cs) == 1 and not w.multion() and cs[0].multion()
	and shown(cs[0]) == multitf.tfset(three) and w.layoutname() == "three",
	"started again: the other window in multi-TF, in layout three")
# kept before windows kept their layout: the main one's (the default), named three
t = str(mainwin.settings().value(winsets.LASTKEY))
conf = winsets.parse(t)
for st in conf["windows"]:
	st.pop("layout", None)
conf["layout"] = multitf.default()
mainwin.settings().setValue(winsets.LASTKEY, winsets.text(conf))
for x in alive():
	x.close()
w.close()
settle()
mainwin.settings().setValue(winsets.LASTKEY, winsets.text(conf))
w = start()
cs = alive()
check(len(cs) == 1 and shown(cs[0]) == multitf.tfset(three),
	"kept by an older DayJournal: the other window in the layout named, not the main one's")
w.usewinset(winsets.PLAIN)
for _ in range(20):
	settle()

# Plain in use: one window
w.usewinset(winsets.PLAIN)
for _ in range(20):
	settle()
w.close()
settle()
check(mainwin.settings().value(winsets.LASTKEY) is None, "quit with Plain: nothing kept")
w = start()
check(not alive() and not w.multion(), "started again: one window")

# kept windows that can't be read: one window
w.close()
settle()
mainwin.settings().setValue("winsetname", "two")
mainwin.settings().setValue(winsets.LASTKEY, "nonsense")
import PySide6.QtWidgets as QW
told = []
QW.QMessageBox.warning = staticmethod(lambda *a, **k: told.append(a))
w = start()
check(not alive() and len(told) == 1, "kept ones that can't be read: one window, and it says so")

# a real quit, in the event loop: QApplication.quit sends a Quit event too
QApplication.quit = realquit
winsets.unquit()
QTimer.singleShot(0, lambda: app.sendEvent(app, QEvent(QEvent.Type.Quit)))
app.exec()
check(not w.isVisible(), "the Dock's Quit ends the event loop, once")
print("ALL OK")
