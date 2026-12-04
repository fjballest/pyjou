#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_mtflayout.py
# The layout of the multi-TF view changed: charts and columns (or rows)
# added, removed and moved, kept; and New Window from it.
#
import faulthandler
faulthandler.dump_traceback_later(80, exit=True)
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import date, datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()

import numpy as np

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
import sandbox
import m15
import link
import mainwin
import multitf
import query
from dataview import Geom
from PySide6.QtCore import Qt
from shiboken6 import isValid

# a journal of 15 trading days of m1 candles (m15 made from them)
days = [n for n in range(query.dayn(date(2026, 3, 2)), query.dayn(date(2026, 3, 23))) if (n + 3) % 7 < 5]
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
data, low = m15.Data(J), m15.Data(J, 1)


n = days[-1]
mainwin.recentjournals = lambda: [J]
w = mainwin.MainWindow(J)
w.resize(1600, 950)
w.show()
app.processEvents()
w.setdatamode(True)
w.showdata(("d", m15.Data.daydate(n)), force=True)
w.setmultitf(True)
app.processEvents()
lay = w.multilayout()
check(lay == multitf.default() and sorted(w.panes) == [1, 3, 5, 60, 240], "the default layout")
h4 = w.panes[240]

def act(m, text):
	for a in m.actions():
		if a.menu() is not None and a.menu().title() == text:
			return a.menu()
		if a.text() == text:
			return a
	raise AssertionError(f"no {text} in {[a.text() for a in m.actions()]}")

# the right button on a chart, off its drawings: the menu of the layout
from PySide6.QtCore import QPoint
from PySide6.QtGui import QContextMenuEvent
got = []
real = w.panemenu
w.panemenu = lambda p, pos: got.append(p)
vp = w.panes[60].view.viewport()
QApplication.sendEvent(vp, QContextMenuEvent(QContextMenuEvent.Reason.Mouse, QPoint(50, 50), vp.mapToGlobal(QPoint(50, 50))))
check(got == [w.panes[60]], "the right button on a chart: the menu of the layout")
w.panemenu = real

from PySide6.QtWidgets import QMenu
m = w.layoutmenu(QMenu(w), w.panes[1])
act(act(m, "Add Chart Below"), "m30").trigger()
app.processEvents()
lay = w.multilayout()
check(lay["groups"][1] == [[15, 15], [1, 1], [1000, 30]] and w.panes[1000].datatf == 30 and w.panes[1000].datageom is not None,
	"a chart in m30 added below the m1 one")
check(w.panes[240] is h4 and isValid(h4), "the others kept as they were")
check(w.panes[1000].multinow() == w.multiend, "up to the same time")
m = w.layoutmenu(QMenu(w), w.panes[1000])
act(m, "Move Up").trigger()
app.processEvents()
check(w.multilayout()["groups"][1] == [[15, 15], [1000, 30], [1, 1]], "moved up, over the m1 one")
m = w.layoutmenu(QMenu(w), w.panes[1000])
act(m, "Move to the Column Left").trigger()
app.processEvents()
check(w.multilayout()["groups"][0] == [[240, 240], [1000, 30], [60, 60]], "to the column on the left, at its height")
m = w.layoutmenu(QMenu(w), w.panes[5])
act(act(m, "Add Column Right"), "h1").trigger()
app.processEvents()
lay = w.multilayout()
check(len(lay["groups"]) == 4 and lay["groups"][3] == [[1001, 60]] and w.grid.count() == 4, "a column added on the right")
m = w.layoutmenu(QMenu(w), w)
check(not act(m, "Remove This Chart").isEnabled() and not act(m, "Remove This Column").isEnabled(), "the window's own chart stays")
m = w.layoutmenu(QMenu(w), w.panes[1001])
act(m, "Remove This Column").trigger()
app.processEvents()
check(len(w.multilayout()["groups"]) == 3 and 1001 not in w.panes, "and removed")
gone = w.panes[1000]
m = w.layoutmenu(QMenu(w), gone)
act(m, "Remove This Chart").trigger()
app.processEvents()
app.processEvents()
check(1000 not in w.panes and w.multilayout()["groups"][0] == [[240, 240], [60, 60]], "a chart removed")
m = w.layoutmenu(QMenu(w), w.panes[3])
act(m, "Arrange in Rows").trigger()
app.processEvents()
check(w.multilayout()["orient"] == "rows" and w.grid.orientation() == Qt.Orientation.Vertical, "in rows")
m = w.layoutmenu(QMenu(w), w.panes[3])
check(act(m, "Move Left").isEnabled() and act(m, "Add Row Below") is not None, "with the words of rows")
w.selectpane(w.panes[5])
w.setdatatf(2)
app.processEvents()
check(multitf.tfof(w.multilayout(), 5) == 2, "a time frame picked is kept in the layout")
check(multitf.loads(mainwin.settings().value("multilayout")) == w.multilayout(), "the layout is kept")
w.setmultitf(False)
w.setmultitf(True)
app.processEvents()
check(w.grid.orientation() == Qt.Orientation.Vertical and w.panes[5].datatf == 2, "and shown again so")

# New Window from it: one chart, in the time frame of the pane selected
w.selectpane(w.panes[5])
nw = w.newwindow()
app.processEvents()
check(not nw.multion() and nw.datamode and nw.datatf == 2 and mainwin.settings().value("datamultitf") in (True, "true"),
	"New Window: a chart of its own in m2, the pane's; the view stays for this one")
nw.close()

m = w.layoutmenu(QMenu(w), w)
act(m, "Reset Layout").trigger()
app.processEvents()
check(w.multilayout() == multitf.default() and sorted(w.panes) == [1, 3, 5, 60, 240], "and back to the default")
w.close()
print("ALL OK")
