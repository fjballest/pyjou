#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_magnet.py
# the magnet of the drawing bar: only on data charts; with it on, the
# points of a line drawn or dragged go to the open, high, low or close of
# the candle nearest; M turns it on and off; it is kept for the next ones
#
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
import time
from datetime import date, datetime, timezone

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import sandbox
from util import drawbar, ocrworker
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

j, src = tempfile.mkdtemp(), tempfile.mkdtemp()
start = int(datetime(2026, 11, 22, 23, 0, tzinfo=timezone.utc).timestamp())
with open(os.path.join(src, "MNQ.m15.csv"), "w") as f:
	f.write("time,open,high,low,close\n")
	for k in range(96 * 5):
		p = 1000 + (k % 40) * 3
		f.write(f"{start + 900 * k},{p},{p + 6},{p - 6},{p + 2}\n")
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))
img = QImage(1600, 900, QImage.Format.Format_RGB32)
img.fill(QColor(240, 240, 230))
img.save(os.path.join(j, "day261124.png"))

w = mainwin.MainWindow(j)
w.resize(1800, 900)
w.show()
QTest.qWaitForWindowExposed(w)
v, bar = w.view, w.drawbar
vp = v.viewport()
L, NO = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
wait = QApplication.doubleClickInterval() + 100

def settle():
	end = time.time() + 0.5
	while time.time() < end:
		app.processEvents()
		time.sleep(0.01)

check(not bar.magnetact.isVisible() and v.snapfn is None and not v.magnet, "no magnet on a capture, off at first")
w.setdatamode(True)
w.showdata(("d", date(2026, 11, 24)), force=True)
settle()
check(bar.magnetact.isVisible() and v.snapfn is not None, "the magnet on the drawing bar of a data chart")
g = w.datageom
k = g.shownbars() // 2
o, h, l, c = g.ohlc(k)
mid = g.X((g.bars[0][k] - g.bars[5]) / g.unit + g.cw / 2)

def vpoint(x, y):
	return v.mapFromScene(x, y)

def ends(it):
	d = it.todict()
	return d["p1"], d["p2"]

def near(p, x, y):
	return abs(p[0] - x) < 0.6 and abs(p[1] - y) < 0.6

def drawline(a, b):
	v.settool("line")
	QTest.mouseClick(vp, L, NO, a)
	QTest.mouseMove(vp, b)
	QTest.mouseClick(vp, L, NO, b)
	QTest.qWait(wait)
	app.processEvents()
	return v.shapes()[-1]

off = 0.3 * (g.X(g.cw) - g.X(0))	# a bit off the candle's middle
it = drawline(vpoint(mid + off, g.Y(h) - 9), vpoint(mid + 40, g.Y(l) + 30))
p1, p2 = ends(it)
check(not near(p1, mid, g.Y(h)), "magnet off: the line starts where clicked")
bar.magnetact.trigger()
check(v.magnet and bar.magnetact.isChecked() and drawbar.ismagnet(), "the button turns it on, kept")
it = drawline(vpoint(mid + off, g.Y(h) - 9), vpoint(mid + off, g.Y(l) + 3))
p1, p2 = ends(it)
check(near(p1, mid, g.Y(h)), "magnet on: the first point at the high of the candle")
check(near(p2, mid, g.Y(l)), "and the second at its low")
far = 60 / (v.transform().m11() or 1)	# 60 pixels of the screen
it = drawline(vpoint(mid + off, g.Y(h) - far), vpoint(mid + 40, g.Y(l) + 30))
check(not near(ends(it)[0], mid, g.Y(h)), "a price far from the mouse (same time) doesn't take the point")
it = drawline(vpoint(mid, g.Y(c) + 1), vpoint(g.L + g.pw + 40, g.Y(o)))
p1, p2 = ends(it)
check(near(p1, mid, g.Y(c)), "at its close")
check(abs(p2[1] - g.Y(o)) < 1 and p2[0] > g.X(g.t1) - 60, "with no candle near, the point stays")
v.settool("select")
v.scene().clearSelection()
it = v.shapes()[1]
a = it.mapToScene(it.line().p2())
QTest.mousePress(vp, L, NO, vpoint(a.x(), a.y()))
QTest.mouseMove(vp, vpoint(mid + off, g.Y(o) - 2))
QTest.mouseRelease(vp, L, NO, vpoint(mid + off, g.Y(o) - 2))
app.processEvents()
check(near(ends(it)[1], mid, g.Y(o)), "a point dragged goes to the open")
v.setFocus()
QTest.keyClick(vp, Qt.Key.Key_M)
check(not v.magnet and not bar.magnetact.isChecked() and not drawbar.ismagnet(), "M turns it off")
QTest.keyClick(vp, Qt.Key.Key_M)
check(v.magnet and bar.magnetact.isChecked(), "and on again")
w2 = mainwin.MainWindow(j)
check(w2.view.magnet and w2.drawbar.magnetact.isChecked(), "a new window has it on")
w2.close()
w.setdatamode(False)
settle()
check(not bar.magnetact.isVisible() and v.snapfn is None, "back on the captures: no magnet")
v.settool("line")
QTest.keyClick(vp, Qt.Key.Key_M)
check(v.magnet, "nor M for it")
print("ALL OK")
os._exit(0)
