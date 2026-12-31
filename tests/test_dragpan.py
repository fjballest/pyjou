#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_zoomfollow.py
# A drag on a data chart pans it with the mouse, the candle under it kept
# there, in a window and in a pane of the multi-TF view: the chart drawn
# again as it moves cancelled the drag (ImageView.setimage cancelled any
# gesture), so it went one candle at a time (Francisco, Dec 31 2026).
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

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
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

def mouse(w, t, pos, held):
	vp = w.view.viewport()
	b = Qt.MouseButton.NoButton if t == QEvent.Type.MouseMove else Qt.MouseButton.LeftButton
	h = Qt.MouseButton.LeftButton if held else Qt.MouseButton.NoButton
	app.sendEvent(vp, QMouseEvent(t, QPointF(pos), QPointF(vp.mapToGlobal(pos)), b, h, Qt.KeyboardModifier.NoModifier))

def drag(w, dx, n):
	"""a drag of dx pixels in n moves from the middle of w's chart, drawn
	as it goes: the candles it moved, the hours the time under the mouse did"""
	vp = w.view.viewport()
	a = QPoint(vp.width() // 2, vp.height() // 2)
	g = w.pendinggeom(w.datageom)
	t0, at = g.t0, under(w, a)
	mouse(w, QEvent.Type.MouseButtonPress, a, True)
	for i in range(1, n + 1):
		mouse(w, QEvent.Type.MouseMove, a + QPoint(dx * i // n, 0), True)
		settle(0.05)
	mouse(w, QEvent.Type.MouseButtonRelease, a + QPoint(dx, 0), False)
	settle()
	g = w.pendinggeom(w.datageom)
	return (t0 - g.t0) / g.cw, under(w, a + QPoint(dx, 0)) - at

mainwin.settings().setValue("datacontinuous", True)
w = mainwin.MainWindow(J)
w.resize(1600, 950)
w.show()
w.setdatamode(True)
w.pickdata(("d", m15.Data.daydate(days[-2])), force=True)
w.setdatatf(15)
settle()

for name, x in (("a window", None), ("an h1 pane", 60)):
	if x is not None:
		w.setmultitf(True)
		settle(1.5)
		x = dict(w.multiwins())[x]
	else:
		x = w
	g = x.pendinggeom(x.datageom)
	span = g.vt1 - g.t0
	x.setdataview((g.top, g.bot, g.t0 + 0.3 * span, g.vt1 - 0.3 * span))	# room to pan both ways
	settle(1)
	g = x.pendinggeom(x.datageom)
	for dx in (-300, 300):
		n, moved = drag(x, dx, 20)
		check(abs(n) > 20 and n * dx > 0, f"{name} dragged {dx} pixels: {n:.1f} candles")
		check(abs(moved) <= 2 * g.cw * (1 if g.kind == "d" else 24), f"the time under the mouse kept: {moved:+.2f} h")
w.setmultitf(False)
w.close()
print("ALL OK")
sys.stdout.flush()
os._exit(0)
