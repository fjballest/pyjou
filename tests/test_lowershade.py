#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_lowershade.py
# A candle held down on (or Show in Lower TFs from its menu, till the
# next press) shades its times on the charts of lower time frames in
# sync with it (Francisco, Dec 31 2026).
#
import faulthandler
faulthandler.dump_traceback_later(150, exit=True)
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
from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent, QWheelEvent
from PySide6.QtTest import QTest
from util import gesture

# a journal of 10 trading days of m1 candles (m15 made from them)
days = [n for n in range(query.dayn(date(2026, 3, 2)), query.dayn(date(2026, 3, 16))) if (n + 3) % 7 < 5]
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

from PySide6.QtWidgets import QMenu
import datanav

E = QEvent.Type
L, R, NB = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton, Qt.MouseButton.NoButton

def mouse(w, t, pos, button=NB, held=NB):
	app.sendEvent(w, QMouseEvent(t, QPointF(pos), QPointF(w.mapToGlobal(pos)), button, held, Qt.KeyboardModifier.NoModifier))

def settle(n=15):
	for _ in range(n):
		QTest.qWait(50)

last = ("d", m15.Data.daydate(days[-1]))
m = mainwin.MainWindow(J)
mainwin.windows.append(m)
m.resize(1500, 900)
m.show()
m.setdatamode(True)
m.pickdata(last, force=True)
m.setmultitf(True)
settle(30)
charts = [m] + list(m.panes.values())
h1 = next(p for p in charts if p.datatf == 60)
lower = [p for p in charts if p.datageom is not None and p.datageom.ok and p.datageom.tf < 60]
higher = [p for p in charts if p is not h1 and p.datageom is not None and p.datageom.ok and p.datageom.tf >= 60]
check(len(lower) >= 3 and higher, f"lower panes {[p.datatf for p in lower]}, higher {[p.datatf for p in higher]}")
v1, vp1, g1 = h1.view, h1.view.viewport(), h1.datageom
k = g1.lastbar() - 3
mid = g1.X(g1.tx(g1.barutc(k)) + g1.cw / 2)
at = v1.mapFromScene(QPointF(mid, g1.T + g1.ph * 0.5))
s0, s1 = g1.barspan(k)
check(s1 - s0 == 3600, "an h1 candle spans an hour")

def shaded():
	return [p for p in charts if p.lowershade()]

def spans(p):
	"""whether p's shade is the candle's hour, as p draws it"""
	g = p.datageom
	r = p.lowershade()[0]
	want = g.spanrect(s0, s1)
	return abs(r.x() - want[0]) < 0.01 and abs(r.width() - want[2]) < 0.01 and r.height() == g.ph

check(not shaded(), "nothing shaded at first")
before = lower[0].view.viewport().grab().toImage()
mouse(vp1, E.MouseButtonPress, at, L, L)
QTest.qWait(datanav.DataNavMixin.HOLD + 150)
check(h1.candletip, "held still: the candle's popup")
check(set(shaded()) == set(p for p in lower if p.datageom.spanrect(s0, s1)), "the lower panes shaded, not h1 or higher")
check(all(spans(p) for p in shaded()), "over the candle's hour in each")
lower[0].view.viewport().repaint()
check(lower[0].view.viewport().grab().toImage() != before, "painted")
mouse(vp1, E.MouseButtonRelease, at, L)
settle(2)
check(not shaded(), "let go: none shaded")

# Show in Lower TFs from the menu: shaded till the next press
menu = QMenu()
check(h1.addchartitems(menu, at), "the chart's items in the menu")
act = next((a for a in menu.actions() if a.text() == "Show in Lower TFs"), None)
check(act is not None, "Show in Lower TFs in it")
act.trigger()
check(shaded() and all(spans(p) for p in shaded()), "shaded from the menu")
settle(6)
check(shaded(), "and still shaded a while later")
lp = lower[0]
c = lp.view.viewport().rect().center()
mouse(lp.view.viewport(), E.MouseButtonPress, c, L, L)
mouse(lp.view.viewport(), E.MouseButtonRelease, c, L)
settle(2)
check(not shaded(), "a click: none shaded")
print("ALL OK")
os._exit(0)
