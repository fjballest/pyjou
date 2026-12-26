#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_sharp.py
# a data chart is drawn at the view's size with the screen's pixels (on a
# tall screen it was shown larger than its image, blurred, and drawn sharp
# again), not for every part painted again: a key typed in a text box
# over it doesn't paint the indicators again (each key took a second
# with many, Dec 25 2026); and what makes painting them slow:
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

# ---- what falls out of the plot is not painted (a scroll paints them all) ----
from unittest import mock
from pine import runtime as R
S = Bars(np.array([t0 + k * 900000 for k in range(3000)], dtype=np.int64))
m = draw.Mapper(g, S, 15)
lo, hi = draw.visible(g, m, S)
mid = (lo + hi) // 2
pmid = g.price(g.T + g.ph / 2)
res = type("Res", (), {"S": S})()
ink = (0, 0, 0, 0)
def painted(fn, *args):
	p = mock.MagicMock()
	fn(p, *args)
	return any(c[0].startswith("draw") or c[0] == "fillRect" for c in p.method_calls)
big = 4 * (g.W + g.H)
cases = [
	(draw.line, (m, R.Line(lo - 50, pmid, lo - 40, pmid, color=ink), big), False, "a line before the view"),
	(draw.line, (m, R.Line(lo - 50, pmid, lo - 40, pmid, extend="r", color=ink), big), True, "one before it, extended right"),
	(draw.line, (m, R.Line(mid, pmid, mid + 2, pmid, color=ink), big), True, "a line in view"),
	(draw.line, (m, R.Line(mid, 10 * pmid, mid + 2, 10 * pmid, color=ink), big), False, "one far above"),
	(draw.box, (g, m, R.Box(left=lo - 50, right=lo - 40, top=pmid + 1, bottom=pmid, bgcolor=ink), big), False,
		"a box before the view"),
	(draw.box, (g, m, R.Box(left=lo - 50, right=lo + 2, top=pmid + 1, bottom=pmid, bgcolor=ink), big), True,
		"a box that ends in it"),
	(draw.box, (g, m, R.Box(left=lo - 50, right=lo - 40, top=pmid + 1, bottom=pmid, bgcolor=ink, extend="r"), big), True,
		"one before it, extended right"),
	(draw.label, (g, m, res, R.Label(lo - 50, pmid, "x", color=ink)), False, "a label before the view"),
	(draw.label, (g, m, res, R.Label(mid, pmid, "x", color=ink)), True, "a label in view"),
	(draw.label, (g, m, res, R.Label(S.n + 5, pmid, "past the last bar", color=ink)), True,
		"a label past the last bar, kept in sight"),
]
for fn, args, want, what in cases:
	check(painted(fn, *args) == want, what + (": painted" if want else ": not painted"))
import copy
h = copy.copy(g)	# with a margin: its last quarter
h.vt1 = h.t0 + 0.75 * (h.t1 - h.t0)
end = h.utcof(h.vt1) * 1000
S2 = Bars(np.array([t for t in S.t if t < end], dtype=np.int64))
m2 = draw.Mapper(h, S2, 15)
res2 = type("Res", (), {"S": S2})()
room = h.X(h.vt1)
def textrect(k, style):
	p = mock.MagicMock()
	draw.label(p, h, m2, res2, R.Label(k, pmid, "a long label that does not fit in the margin at all", color=ink, style=style))
	return [c[1][0] for c in p.method_calls if c[0] == "drawText"][0]
r = textrect(S2.n + 3, "label_left")
check(r.left() >= room and r.right() > h.L + h.pw,
	"an indicator's label in the margin: from the margin on, cut at the edge, not moved over the candles")
r = textrect(S2.n - 1, "label_down")
check(abs(r.center().x() - m2.X(S2.n - 1, "bi")) < 1, "one on the last bar: where it is, not moved")

# ---- drawn with the view's pixels, once, not for every key ----
it = v.pixitem
check(isinstance(it, dataview.ChartItem), "the chart is a ChartItem")
w.resize(1500, 1900)	# a tall screen: the chart was shown larger than its image, blurred
settle()
w.showdata(("w", mon), force=True)
settle()
g = w.datageom
size = v.maximumViewportSize()
dpr = vp.devicePixelRatioF()
pix = v.pixitem.pixmap()
check((g.W, g.H) == (size.width(), size.height()) and abs(v.transform().m11() - 1) < 1e-9
	and pix.width() == round(g.W * dpr) and pix.devicePixelRatio() == dpr,
	f"a tall view: the chart its size ({g.W}x{g.H}), with the screen's pixels, not scaled")
calls = []
was = dataview.paintchart
dataview.paintchart = lambda *a, **k: (calls.append(1), was(*a, **k))[1]
txt = TextShape(QPointF(g.L + g.pw / 2, g.T + g.ph / 2), "hi", "#000000", 14)
v.additem(txt)
txt.startedit()
settle()
for ch in "typing":
	QTest.keyClick(vp, ch)
	vp.repaint()
check(txt.toPlainText() == "hityping", "the text typed, after what it had")
check(not calls, f"the chart (candles, indicators) not painted again for 6 keys: {len(calls)}")
vp.repaint(QRect(10, 10, 50, 50))
check(not calls, "nor for a part painted again")
dataview.paintchart = was
txt.clearFocus()
w.pending = {}
print("ALL OK")
os._exit(0)
