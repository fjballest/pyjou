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
from PySide6.QtCore import QPoint, Qt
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
check(not w.layoutsact.isVisible(), "no Multi-TF button on the captures")
w.setdatamode(True)
app.processEvents()
check(w.layoutsact.isVisible() and w.layoutsbtn.text() == "Multi-TF", "it shows in the data view, off (it was hidden)")
w.showdata(("d", m15.Data.daydate(n)), force=True)
w.setmultitf(True)
app.processEvents()
lay = w.multilayout()
check(lay == multitf.default() and sorted(w.panes) == [1, 3, 5, 60, 240], "the default layout")
h4 = w.panes[240]

# a chart scaled on its price axis, then dragged down to see what is above,
# also when its image can scroll a few pixels (rounding on the Mac's screens)
from PySide6.QtGui import QWheelEvent, QMouseEvent
from PySide6.QtCore import QEvent, QPointF, QPoint as _QP
p1 = w.panes[1]
vp1 = p1.view.viewport()
g1 = p1.datageom
q1 = p1.view.mapFromScene(QPointF(g1.W - 10, g1.H / 2))
for _ in range(5):
	QApplication.sendEvent(vp1, QWheelEvent(QPointF(q1), QPointF(vp1.mapToGlobal(q1)), _QP(0, 0), _QP(0, 120), Qt.MouseButton.NoButton,
		Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
	app.processEvents()
time.sleep(0.05)
app.processEvents()
key1 = (*p1.datakey, p1.datashowntf)
check(p1.datazooms.get(key1) is not None, "m1 scaled on its price axis")
def drag1():
	g = p1.datageom
	c = p1.view.mapFromScene(QPointF(g.W * 0.4, g.H * 0.5))
	def mev(t, pos, b):
		return QMouseEvent(t, QPointF(pos), QPointF(vp1.mapToGlobal(pos)), Qt.MouseButton.LeftButton, b, Qt.KeyboardModifier.NoModifier)
	QApplication.sendEvent(vp1, mev(QEvent.Type.MouseButtonPress, c, Qt.MouseButton.LeftButton))
	for k in range(1, 11):
		QApplication.sendEvent(vp1, mev(QEvent.Type.MouseMove, c + _QP(0, 8 * k), Qt.MouseButton.LeftButton))
		app.processEvents()
		time.sleep(0.04)
		app.processEvents()
	QApplication.sendEvent(vp1, mev(QEvent.Type.MouseButtonRelease, c + _QP(0, 80), Qt.MouseButton.NoButton))
	app.processEvents()
z0 = p1.datazooms[key1]
drag1()
check(p1.datazooms[key1][0] > z0[0], "dragged down: the prices above shown")
p1.view.setSceneRect(p1.view.sceneRect().adjusted(0, 0, 0, 4))
app.processEvents()
z0 = p1.datazooms[key1]
drag1()
check(p1.view.verticalScrollBar().maximum() > 0 and p1.datazooms[key1][0] > z0[0], "and so when its image scrolls a little")
p1.datazooms.clear()
p1.showdata(p1.datakey, force=True)
w.alignpanes(w.datakey, w.multiend)
app.processEvents()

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
def col(k):
	"""the panes of column k: [slot, tf] or splits (without their sizes), as in the layout"""
	def bare(n):
		return n if multitf.isleaf(n) else {"dir": n["dir"], "kids": [bare(x) for x in n["kids"]]}
	n = w.multilayout()["tree"]["kids"][k]
	return [n] if multitf.isleaf(n) else [bare(x) for x in n["kids"]]

m = w.layoutmenu(QMenu(w), w.panes[1])
act(act(m, "Add Chart Below"), "m30").trigger()
app.processEvents()
check(col(1) == [[15, 15], [1, 1], [1000, 30]] and w.panes[1000].datatf == 30 and w.panes[1000].datageom is not None,
	"a chart in m30 added below the m1 one")
check(w.panes[240] is h4 and isValid(h4), "the others kept as they were")
check(w.panes[1000].multinow() == w.multiend, "up to the same time")
m = w.layoutmenu(QMenu(w), w.panes[1000])
act(m, "Remove This Chart").trigger()
app.processEvents()
check(1000 not in w.panes and col(1) == [[15, 15], [1, 1]], "and removed")
m = w.layoutmenu(QMenu(w), w.panes[60])
act(act(m, "Add Chart Right"), "m30").trigger()
app.processEvents()
check(col(0) == [[240, 240], {"dir": "h", "kids": [[60, 60], [1000, 30]]}]
	and isinstance(w.frames[w.panes[1000]].parentWidget(), mainwin.QSplitter)
	and w.frames[w.panes[1000]].parentWidget().orientation() == Qt.Orientation.Horizontal,
	"a chart added to the right of another in its column: side by side there")
m = w.layoutmenu(QMenu(w), w.panes[1000])
act(m, "Remove This Chart").trigger()
app.processEvents()
check(col(0) == [[240, 240], [60, 60]], "and gone, the column as it was")
m = w.layoutmenu(QMenu(w), w.panes[5])
act(act(m, "Add Column Right"), "h1").trigger()
app.processEvents()
lay = w.multilayout()
check(len(lay["tree"]["kids"]) == 4 and col(3) == [[1000, 60]] and w.grid.count() == 4, "a column added on the right")
m = w.layoutmenu(QMenu(w), w)
check(not act(m, "Remove This Chart").isEnabled() and not act(m, "Remove This Column").isEnabled(), "the window's own chart stays")
m = w.layoutmenu(QMenu(w), w.panes[1000])
act(m, "Remove This Column").trigger()
app.processEvents()
check(len(w.multilayout()["tree"]["kids"]) == 3 and 1000 not in w.panes, "and removed")
m = w.layoutmenu(QMenu(w), w.panes[3])
act(m, "Arrange These Charts in a Row").trigger()
app.processEvents()
g3 = multitf.where(w.multilayout(), 3)[0]
check([k.get("dir") for k in w.multilayout()["tree"]["kids"]] == ["v", "v", "h"]
	and w.grid.widget(g3).orientation() == Qt.Orientation.Horizontal
	and w.grid.orientation() == Qt.Orientation.Horizontal, "a column in a row, only that one")
m = w.layoutmenu(QMenu(w), w.panes[3])
check(act(m, "Arrange These Charts in a Column") is not None, "and the words to undo it")
w.selectpane(w.panes[5])
w.setdatatf(2)
app.processEvents()
check(multitf.tfof(w.multilayout(), 5) == 2, "a time frame picked is kept in the layout")
check(multitf.loads(mainwin.settings().value("multilayout")) == w.multilayout(), "the layout is kept")
w.setmultitf(False)
w.setmultitf(True)
app.processEvents()
check(w.grid.widget(g3).orientation() == Qt.Orientation.Horizontal and w.panes[5].datatf == 2, "and shown again so")
m = w.layoutmenu(QMenu(w), w.panes[3])
act(m, "Arrange These Charts in a Column").trigger()
app.processEvents()

# New Window from it: one chart, in the time frame of the pane selected,
# also when the view saved at quit is this multi-TF one (a new window
# shows its maker's view, not the saved one)
w.selectpane(w.panes[5])
w.saveday()
saved = mainwin.settings().value("lastday")
nw = w.newwindow()
app.processEvents()
check(not nw.multion() and nw.datamode and nw.datatf == 2 and mainwin.settings().value("datamultitf") in (True, "true"),
	"New Window: a chart of its own in m2, the pane's; the view stays for this one")
check(nw.datakey == w.datakey, "on the same day")
nw.showdata(nw.datapanel.keys()[0], force=True)
nw.close()
app.processEvents()
check(mainwin.settings().value("lastday") == saved, "closing it doesn't change the view saved for the next start")
tw = w.tfwindow(2)
app.processEvents()
check(not tw.multion() and tw.datatf == 2 and tw.datashowntf == 2, "New Window in m2: one chart in m2, not the multi-TF view")
tw.close()
app.processEvents()

# a chart dragged by its handle: where it would go (droptarget), shown by the overlay, and dropped
check(set(w.handles) == set(x for _, x in w.multiwins()) and all(h.isVisible() for h in w.handles.values())
	and all(h.geometry().topLeft() == QPoint(4, 4) for h in w.handles.values()), "each chart has its handle, the window's too")
def gat(wd, fx, fy):
	return wd.mapToGlobal(QPoint(int(wd.width() * fx), int(wd.height() * fy)))
f = w.frames[w]
t, r = w.droptarget(5, gat(f, 0.5, 0.8))
check(t == ("chart", multitf.HOST, "below") and r.height() < f.height() and r.bottom() >= gat(f, 0, 0.99).y(), "on a chart's bottom half: below it, its half shown")
check(w.droptarget(5, gat(f, 0.5, 0.2))[0] == ("chart", multitf.HOST, "above"), "its top half: above it")
check(w.droptarget(5, gat(f, 0.9, 0.5))[0] == ("chart", multitf.HOST, "right"), "its right quarter: right of it, in its column")
check(w.droptarget(multitf.HOST, gat(f, 0.5, 0.5)) is None, "nothing on itself")
check(w.droptarget(5, gat(w.grid, 0.5, 0.999))[0] == ("edge", "below"), "the bottom edge of the view: a row under the columns")
c1, c2 = w.grid.widget(1), w.grid.widget(2)
gap = QPoint((c1.mapToGlobal(QPoint(c1.width(), 0)).x() + c2.mapToGlobal(QPoint(0, 0)).x()) // 2, gat(c1, 0, 0.5).y())
check(w.droptarget(240, gap)[0] == ("gap", (), 2), "between two columns: a column in between")
ov = mainwin.DropOverlay(w, 5)
check(ov.geometry().size() == w.grid.size() and ov.isVisible(), "the overlay covers the view while dragging")
ov.rect_ = r
img = ov.grab().toImage()
pt = ov.mapFromGlobal(r.center())
check(img.pixelColor(pt.x(), pt.y()).alpha() > 0, "and draws where the chart would go")
ov.deleteLater()
w.panedrop(5, ("chart", multitf.HOST, "right"))
app.processEvents()
check(col(1)[0] == {"dir": "h", "kids": [[15, 15], [5, 2]]}, "dropped to the right of a chart: beside it in its column")
w.panedrop(240, ("gap", (), 1))
app.processEvents()
check(col(1) == [[240, 240]] and col(0) == [[60, 60]], "dropped between columns: a column of its own")
w.panedrop(1, ("edge", "below"))
app.processEvents()
lay = w.multilayout()
check(lay["tree"]["dir"] == "v" and lay["tree"]["kids"][1] == [1, 1] and w.grid.orientation() == Qt.Orientation.Vertical,
	"dropped by the bottom edge: a row under the columns")

said = []
mainwin.QMessageBox.information = lambda *a: said.append(a[2])
w.joinsel = [w, w.panes[3]]
w.joinpanes()
check(said and 3 in w.panes, "not joined when not in one row or column")
w.joinsel = [w, w.panes[5]]
w.selectpane(w)
check("dashed" in w.frames[w.panes[5]].styleSheet(), "the charts to join shown")
m = w.layoutmenu(QMenu(w), w)
act(m, "Join Selected Charts (2)").trigger()
app.processEvents()
check(5 not in w.panes and multitf.where(w.multilayout(), 5) is None and multitf.isleaf(multitf.node(w.multilayout(), multitf.where(w.multilayout(), 15))),
	"joined: the first one kept, in the room of both")
old = {"orient": "cols", "groups": [[[240, 240]], [[15, 15], [1, 1]]], "sizes": [1, 2], "flip": [False, True]}
check(multitf.valid(old) == {"tree": {"dir": "h", "kids": [[240, 240], {"dir": "h", "kids": [[15, 15], [1, 1]], "sizes": [1.0, 1.0]}], "sizes": [1.0, 2.0]}},
	"layouts kept by 3.39 and 3.40 read as trees")

m = w.layoutmenu(QMenu(w), w)
act(m, "Reset Layout (multiTF6)").trigger()
app.processEvents()
check(w.multilayout() == multitf.default() and sorted(w.panes) == [1, 3, 5, 60, 240], "and back to the default")

# layouts saved under a name: multiTF6 is the default one
import named
import panes
check(w.layoutsact.isVisible() and w.layoutsbtn.text() == "Multi-TF · multiTF6", "the Multi-TF button names the layout shown")
w.relayout(multitf.remove(w.multilayout(), 3))
app.processEvents()
check(w.layoutsbtn.text() == "Multi-TF · multiTF6 *", "a * once it is changed")
keep = w.multilayout()
w.filllayouts(w.layoutsmenu)
w.layoutedit.setText("Five / charts")
w.layoutedit.returnPressed.emit()
check(named.names(w.layoutdir()) == ["Five _ charts"] and w.layoutsbtn.text() == "Multi-TF · Five _ charts",
	"saved under the name typed, as a text file: " + str(named.names(w.layoutdir())))
txt = open(os.path.join(w.layoutdir(), "Five _ charts.txt"), encoding="utf-8").read()
check(txt.startswith(multitf.NAMEDHEAD) and multitf.fromnamed(txt) == keep, "the file has the layout")
w.uselayout("multiTF6")
app.processEvents()
check(w.multilayout() == multitf.default() and w.layoutsbtn.text() == "Multi-TF · multiTF6", "the default one picked")
w.filllayouts(w.layoutsmenu)
names = [a.text() for a in w.layoutsmenu.actions() if a.text()]
check(names[:3] == ["multiTF6", "Five _ charts", "Delete"], "the menu lists the default one, then those saved: " + str(names))
act(w.layoutsmenu, "Five _ charts").trigger()
app.processEvents()
check(multitf.shape(w.multilayout()) == multitf.shape(keep) and 3 not in w.panes and w.layoutsbtn.text() == "Multi-TF · Five _ charts",
	"and a saved one")
told = []
panes.QMessageBox.information = lambda *a: told.append(a[2])
w.savenamedlayout("multiTF6")
check(told and named.names(w.layoutdir()) == ["Five _ charts"], "the default one can't be replaced")
w.relayout(multitf.settf(w.multilayout(), 1, 2))
w.savenamedlayout("Five _ charts")
check(multitf.tfof(w.namedlayout("Five _ charts"), 1) == 2 and w.layoutsbtn.text() == "Multi-TF · Five _ charts", "one saved again is replaced")
panes.QMessageBox.question = lambda *a: panes.QMessageBox.StandardButton.Yes
w.delnamedlayout("Five _ charts")
check(named.names(w.layoutdir()) == [] and w.layoutsbtn.text() == "Multi-TF · Five _ charts *", "and deleted")
# panes of days and weeks
w.uselayout("multiTF6")
app.processEvents()
h4 = w.panes[240]
w.setpanetf(h4, m15.DAILY)
app.processEvents()
g = h4.datageom
check(h4.datatf == m15.DAILY and h4.datashowntf == m15.DAILY and g is not None and g.periods, "the h4 pane can show days (D)")
k = int(np.searchsorted(g.starts, w.multiend - 1, "right")) - 1
check(abs(g.vt1 - (k + 1)) < 1e-9 and g.vt1 - g.t0 <= multitf.PANEPERIODS[m15.DAILY] + 1e-9,
	"its candles up to that of the view's day: " + str((g.t0, g.vt1, k)))
w.setpanetf(w.panes[60], m15.WEEKLY)
app.processEvents()
check(w.panes[60].datashowntf == m15.WEEKLY and w.panes[60].datageom.periods, "and the h1 one weeks (W)")
w.setpanetf(h4, 240)
w.setpanetf(w.panes[60], 60)
app.processEvents()
w.setmultitf(False)
check(w.layoutsact.isVisible() and w.layoutsbtn.text() == "Multi-TF", "the Multi-TF button off: no layout named")
w.uselayout("multiTF6")
app.processEvents()
check(w.multitf and w.multion() and w.layoutsbtn.text() == "Multi-TF · multiTF6", "a layout picked turns it on")
w.setmultitf(False)
w.close()
print("ALL OK")
