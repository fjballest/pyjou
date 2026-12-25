#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_sharp.py
# a data chart shown larger than its image (a tall screen) is drawn sharp
# once for the view, not for every part painted again: a key typed in a
# text box over it doesn't paint the indicators again (each key took a
# second with many, Dec 25 2026); and what makes painting them slow:
# the x of a time with nights squeezed (one number, not numpy) and the
# bars an indicator has in view (by bisection), same as before
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
import time
from datetime import date

import numpy as np

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QContextMenuEvent, QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QStyleOptionViewItem
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import sandbox
import dataview
from util import ocrworker
from util.drawing import AddCmd, LineShape, MoveCmd, RectShape
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

# m15 of two weeks, whole days
j = tempfile.mkdtemp()
src = tempfile.mkdtemp()
rng = np.random.default_rng(5)
rows = []
p = 1000.0
mon = date(2026, 11, 30)
for day in range(12):
	if day % 7 in (5, 6):
		continue
	for k in range(92):
		t = int(m15.daystart([m15.Data.dayn(mon) + day])[0]) + k * 900
		o = p
		p = round(p + rng.normal(0, 2), 2)
		rows.append((t, o, max(o, p) + 1, min(o, p) - 1, p))
with open(os.path.join(src, "MNQ.m15.csv"), "w") as f:
	f.write("time,open,high,low,close\n")
	for r in rows:
		f.write("%d,%g,%g,%g,%g\n" % r)
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))
day = date(2026, 12, 2)	# a Wednesday

def settle():
	for _ in range(30):
		app.processEvents()
		time.sleep(0.02)

w = mainwin.MainWindow(j)
w.resize(1500, 850)
w.show()
w.setdatamode(True)
v = w.view
vp = v.viewport()
L, R, NO = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier

from PySide6.QtCore import QRect
from util.drawing import TextShape
from pine import draw

# ---- the x of times, squeezed: one number as in an array ----
cuts = [(1.0, 2.0, 0.25), (3.0, 3.5, 0.0), (6.0, 8.0, 0.5)]
ts = np.linspace(-1, 10, 221)
arr = dataview.squeezed(ts, cuts)
one = [dataview.squeezed(float(t), cuts) for t in ts]
check(np.allclose(arr, one), "squeezed: a number goes where it goes in an array")
check(dataview.squeezed(0.5, []) == 0.5 and np.isclose(dataview.squeezed(ts[200], cuts), arr[200]),
	"no cuts leave it; numpy numbers are numbers")

w = mainwin.MainWindow(j)
w.resize(1500, 850)
w.show()
w.setdatamode(True)
v = w.view
vp = v.viewport()
w.datatf = 15
w.showdata(("w", mon), force=True)
settle()
g = w.datageom
check(g.squeezes(), "the week has nights squeezed")
xs = [g.X(t) for t in np.linspace(g.t0, g.t1, 50)]
check(all(a <= b for a, b in zip(xs, xs[1:])) and abs(xs[0] - g.L) < 1e-6 and abs(xs[-1] - g.L - g.pw) < 1e-6,
	"X goes from the left edge to the right one, growing")

# ---- the bars in view, by bisection ----
class Bars:
	def __init__(self, t):
		self.t, self.n = t, len(t)

def scan(g, m, S):
	ks = [k for k in range(S.n) if g.L - draw.VISIBLEPAST <= m.X(k, "bi") <= g.L + g.pw + draw.VISIBLEPAST]
	return (ks[0], ks[-1]) if ks else (0, -1)

t0 = int(m15.daystart([m15.Data.dayn(mon) - 7])[0]) * 1000
for n, step in ((3000, 900000), (1, 900000), (0, 900000), (50, 60000), (400, 900000 * 8)):
	S = Bars(np.array([t0 + k * step for k in range(n)], dtype=np.int64))
	m = draw.Mapper(g, S, 15)
	check(draw.visible(g, m, S) == scan(g, m, S), f"visible = the bars in view, {n} bars: {draw.visible(g, m, S)}")

# ---- drawn sharp once, not for every key ----
it = v.pixitem
check(isinstance(it, dataview.ChartItem), "the chart is a ChartItem")
calls = []
def overlay(p, geom):
	calls.append(1)
it.overlay = overlay
w.resize(1500, 1900)	# a tall screen: the chart is shown larger than its image
settle()
w.showdata(("w", mon), force=True)
settle()
it = v.pixitem
it.overlay = overlay
vp.repaint()
check(v.transform().m11() > dataview.SHARPLOD and len(calls) == 1,
	f"shown at {v.transform().m11():.2f}: drawn sharp, once")
calls.clear()
g = w.datageom
txt = TextShape(QPointF(g.L + g.pw / 2, g.T + g.ph / 2), "hi", "#000000", 14)
v.additem(txt)
txt.startedit()
settle()
for ch in "typing":
	QTest.keyClick(vp, ch)
	vp.repaint()
check(txt.toPlainText() == "typing", "the text typed")
check(not calls, f"the indicators not painted again for 6 keys: {len(calls)}")
vp.repaint(QRect(10, 10, 50, 50))
check(not calls, "nor for a part painted again")
v.scale(1.2, 1.2)
vp.repaint()
check(len(calls) == 1, "zoomed: drawn again")
vp.grab().save(os.environ.get("SHARPSHOT", os.path.join(tempfile.mkdtemp(), "sharp.png")))
it.overlay = lambda p, geom: calls.append(2)
vp.repaint()
check(calls[-1] == 2, "another overlay: drawn again")
img = it.sharp[3]
dpr = vp.devicePixelRatioF()
check(img.width() <= vp.width() * dpr + 2 and img.height() <= vp.height() * dpr + 2,
	f"the image is no bigger than the view: {img.width()}x{img.height()}")
v.resetTransform()
v.scale(0.5, 0.5)
calls.clear()
vp.repaint()
check(not calls, "smaller than its image: the image is shown")
txt.clearFocus()
w.pending = {}
print("ALL OK")
os._exit(0)
