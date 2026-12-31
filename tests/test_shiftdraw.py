#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_shiftdraw.py
# A shift-click on a chart of the multi-TF view joins it to the charts to
# join, but not while drawing: there it places the second point straight.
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

from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
import sandbox
import m15
import mainwin
import query
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest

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
mainwin.recentjournals = lambda: [J]
w = mainwin.MainWindow(J)
w.resize(1600, 950)
w.show()
app.processEvents()
w.setdatamode(True)
w.showdata(("d", m15.Data.daydate(n)), force=True)
w.setmultitf(True)
for _ in range(20):
	QTest.qWait(100)	# the charts drawn, again once their sizes are known
app.processEvents()

SHIFT, L = Qt.KeyboardModifier.ShiftModifier, Qt.MouseButton.LeftButton
wait = QApplication.doubleClickInterval() + 100
p5 = w.panes[5]
v, vp = p5.view, p5.view.viewport()
g = p5.datageom

def at(fx, fy):
	return v.mapFromScene(QPointF(g.W * fx, g.H * fy))

def lines():
	return [s for s in v.shapes() if s.kind == "line"]

# a line: a click, then a shift-click at the second point
v.settool("line")
QTest.mouseClick(vp, L, Qt.KeyboardModifier.NoModifier, at(0.3, 0.5))
app.processEvents()
check(v.drawstep == "p2", "a click starts a line")
QTest.mouseMove(vp, at(0.5, 0.45))
QTest.mouseClick(vp, L, SHIFT, at(0.5, 0.45))
QTest.qWait(wait)
app.processEvents()
ls = lines()
check(len(ls) == 1 and v.drawing is None, "a shift-click places the second point")
h = ls[0].handles()
check(abs(h[0].y() - h[1].y()) < 0.1 and abs(h[0].x() - h[1].x()) > 10, "kept horizontal")
check(w.joinsel == [p5], "the chart is not joined")

# on the select tool, off the drawings, shift still joins the charts
v.settool("select")
QTest.mouseClick(vp, L, Qt.KeyboardModifier.NoModifier, at(0.6, 0.2))
p1 = w.panes[1]
QTest.mouseClick(p1.view.viewport(), L, SHIFT, p1.view.mapFromScene(QPointF(p1.datageom.W * 0.6, p1.datageom.H * 0.2)))
app.processEvents()
check(set(w.joinsel) == {p5, p1}, "a shift-click on another chart joins it")
print("ALL OK")
os._exit(0)
