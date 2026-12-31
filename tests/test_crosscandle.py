#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_zoomfollow.py
# Settings ▸ Crosshair on the middle of the candle (Francisco, Dec 31
# 2026): on, the vertical of the crosshair is at the middle of the candle
# under the mouse, its time tag that candle's; off, where the mouse is.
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

mainwin.settings().setValue("datacontinuous", True)
w = mainwin.MainWindow(J)
w.resize(1600, 950)
w.show()
w.setdatamode(True)
w.pickdata(("d", m15.Data.daydate(days[-2])), force=True)
w.setdatatf(15)
settle()
import settingswin
v, g = w.view, w.datageom
v.setcrosshair(True)
check(not settingswin.crosscandle(), "off by default")
k = g.shownbars() // 2
start = float(g.bars[0][k] - g.bars[5]) / g.unit
mid = g.X(start + g.cw / 2)
x = g.X(start + g.cw * 0.15)	# in the candle, off its middle
at = v.mapFromScene(QPointF(x, g.T + g.ph / 2))
p = v.crossat(at, Qt.MouseButton.NoButton)
check(p is not None and abs(p.x() - v.mapToScene(at).x()) < 1e-6, "off: the crosshair where the mouse is")
mainwin.settings().setValue(settingswin.CROSSCANDLE, True)
p = v.crossat(at, Qt.MouseButton.NoButton)
check(p is not None and abs(p.x() - mid) < 1e-6, f"on: at the middle of the candle ({p.x():.1f}, {mid:.1f})")
check(abs(p.y() - v.mapToScene(at).y()) < 1e-6, "its horizontal still where the mouse is")
w.close()
print("ALL OK")
sys.stdout.flush()
os._exit(0)
