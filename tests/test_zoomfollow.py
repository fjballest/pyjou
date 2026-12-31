#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_zoomfollow.py
# Zooming a chart that others follow (Francisco, Dec 31 2026): a chart of a
# higher time frame zoomed out moves none of those showing a part of it
# (the m1 chart under an HTF Graph, the lower panes of the multi-TF view);
# zoomed in till they are out of it, they slide along, inside it again.
# A burst of wheel steps keeps the time under the mouse there, in a pane
# with room after its now too (its margin): the H4 pane "jumped" as it
# was zoomed, the zoom read the mouse in a view without that margin.
#
import faulthandler
faulthandler.dump_traceback_later(300, exit=True)
import os
import sys
import tempfile
import time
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

from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
import sandbox  # noqa: F401 (settings and sockets of its own)
import m15
import mainwin
import query

# ten trading days of m1 candles (m15 made from them)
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

def settle(s=0.5):
	end = time.time() + s
	while time.time() < end:
		app.processEvents()
		time.sleep(0.01)

def times(w):
	"""the times w's chart shows (t)"""
	g = w.pendinggeom(w.datageom)
	return round(g.t0, 6), round(g.vt1, 6)

def under(w, pos):
	"""the time (see Geom.when) under viewport point pos of w's chart"""
	g = w.datageom
	q = w.view.mapToScene(pos)
	return g.when(q.x(), q.y())[0]

def wheel(w, pos, dy, n):
	"""a burst of n shift-wheel steps (zoom) at pos, none drawn in between"""
	vp = w.view.viewport()
	for _ in range(n):
		ev = QWheelEvent(QPointF(pos), QPointF(vp.mapToGlobal(pos)), QPoint(0, 0), QPoint(0, dy),
			Qt.MouseButton.NoButton, Qt.KeyboardModifier.ShiftModifier, Qt.ScrollPhase.NoScrollPhase, False)
		app.sendEvent(vp, ev)

def nested(a, b):
	"""whether the narrower view of charts a and b is inside the wider"""
	x, y = a.viewspan(), b.viewspan()
	if y[1] - y[0] < x[1] - x[0]:
		x, y = y, x
	return y[0] - 1e-6 <= x[0] and x[1] <= y[1] + 1e-6

mainwin.settings().setValue("datacontinuous", True)
w = mainwin.MainWindow(J)
w.resize(1600, 950)
w.show()
w.setdatamode(True)
w.pickdata(("d", m15.Data.daydate(days[-2])), force=True)
w.setdatatf(1)
settle()

# an h4 Graph In Graph on the m1 chart: zoomed out, the m1 chart stays
p = w.mkinset(QRect(900, 80, 600, 400), 240)
settle(1)
g = p.pendinggeom(p.datageom)
p.setdataview((g.top, g.bot, g.t0 - 40, g.vt1 - 40))
settle(1)
check(nested(p, w), "the m1 chart inside the h4 one")
was = times(w)
pos = QPoint(p.view.viewport().width() // 3, p.view.viewport().height() // 2)
for _ in range(3):
	wheel(p, pos, -120, 2)
	settle()
	check(times(w) == was, "h4 zoomed out: the m1 chart where it was")
for _ in range(6):
	at = under(p, pos)
	wheel(p, pos, 120, 3)
	settle()
	check(abs(under(p, pos) - at) < 0.01, "h4 zoomed in: the same time under the mouse")
check(times(w) != was and nested(p, w), "zoomed in past it: the m1 chart slid along, inside it")
w.dropinsets()
settle()

# the multi-TF view: its h4 pane (with room after its now) zoomed in
# keeps the time under the mouse; zoomed out, the lower panes stay
w.setmultitf(True)
settle(1.5)
panes = dict(w.multiwins())
h4 = panes[240]
check(h4.datageom.margin > 0, "the h4 pane has room after its now")
pos = QPoint(h4.view.viewport().width() // 3, h4.view.viewport().height() // 2)
for _ in range(3):
	at = under(h4, pos)
	wheel(h4, pos, 120, 3)
	settle(0.8)
	check(abs(under(h4, pos) - at) < 0.01, "the h4 pane zoomed in: the same time under the mouse")
check(all(nested(h4, x) for tf, x in panes.items() if x is not h4), "the others nested with it")
was = {tf: times(x) for tf, x in panes.items() if tf < 240}
inside = [tf for tf in was if nested(h4, panes[tf]) and panes[tf].viewspan()[1] - panes[tf].viewspan()[0]
	<= h4.viewspan()[1] - h4.viewspan()[0]]
check(inside, f"lower panes inside the h4 one: {inside}")
for _ in range(2):
	wheel(h4, pos, -120, 2)
	settle(0.8)
	moved = [tf for tf in inside if times(panes[tf]) != was[tf]]
	check(not moved, f"the h4 pane zoomed out: the lower panes inside it where they were {moved}")
w.setmultitf(False)
w.close()
print("ALL OK")
sys.stdout.flush()
os._exit(0)
