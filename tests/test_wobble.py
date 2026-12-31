#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_wobble.py
# A click at the first point of a fib or a line, with the mouse wobbling a
# pixel or two between press and release, is a click, not a drag to the
# second point: with the magnet on, the wobble snapped the end to another
# candle and the next click only ended the fib's lines (H1, multi-TF).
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
from PySide6.QtCore import QPoint, QPointF, Qt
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

L, NO = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
h1 = next(p for p in w.panes.values() if p.datatf == 60)
v, vp, g = h1.view, h1.view.viewport(), h1.datageom
far = QApplication.startDragDistance() + 20

def press(tool, d):
	"""tool started with a press and a release d pixels off, magnet on"""
	v.canceldrawing()
	v.settool(tool)
	a = v.mapFromScene(QPointF(g.W * 0.4, g.H * 0.5))
	QTest.mousePress(vp, L, NO, a)
	QTest.mouseMove(vp, a + QPoint(d, d))
	QTest.mouseRelease(vp, L, NO, a + QPoint(d, d))
	app.processEvents()

v.setmagnet(True)
for d in (0, 1, 2, 3):
	press("fib", d)
	check(v.drawstep == "p2", f"a fib: a click {d} px off is the first point")
press("fib", far)
check(v.drawstep == "right", "a fib: a drag is the first and second points")
for d in (1, 3):
	press("line", d)
	check(v.drawstep == "p2", f"a line: a click {d} px off is the first point")
v.canceldrawing()
press("line", far)
check(v.drawing is None and v.drawstep is None, "a line: a drag draws it")
print("ALL OK")
os._exit(0)
