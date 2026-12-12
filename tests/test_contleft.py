#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_contleft.py
# moving left in the continuous (not paged) view, the candles go on: the
# weeks of a week chart one after the other, with no weekend gap; the
# panes of the multi-TF view take more days as they reach the start of
# those they have. And the frame around the plot.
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
from datetime import date, timedelta

import numpy as np

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import sandbox
import dataview
from util import ocrworker
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

# m15 of eight weeks
j = tempfile.mkdtemp()
src = tempfile.mkdtemp()
rng = np.random.default_rng(7)
rows = []
p = 1000.0
mon = date(2026, 10, 5)
for day in range(60):
	if day % 7 in (5, 6):
		continue
	for k in range(92):
		t = int(m15.daystart([m15.Data.dayn(mon) + day])[0]) + k * 900
		o = p
		p = round(p + rng.normal(0, 2), 2)
		rows.append((t, o, max(o, p) + 1, min(o, p) - 1, p))
with open(os.path.join(src, "MNQ.m15.csv"), "w", encoding="utf-8") as f:
	f.write("time,open,high,low,close\n")
	for r in rows:
		f.write("%d,%g,%g,%g,%g\n" % r)
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))

def settle():
	for _ in range(20):
		app.processEvents()
		time.sleep(0.02)

def leftgap(g):
	"""the time from the left edge of g's view to its first candle"""
	t = (g.bars[0] - g.bars[5]) / g.unit
	on = t[t + g.cw >= g.t0]
	return float(on.min() - g.t0) if len(on) else None

w = mainwin.MainWindow(j)
w.resize(1500, 850)
w.show()
w.setdatamode(True)
mainwin.settings().setValue("datacontinuous", True)
w.contact.setChecked(True)
last = m15.Data(j).last()
wk = last - timedelta(days=last.weekday())
for tf in (15, 60):
	w.setdatatf(tf)
	w.showdata(("w", wk), force=True)
	settle()
	gaps, keys = [], set()
	for i in range(25):
		g = w.pendinggeom(w.datageom)
		w.setdataview(g.panned(-(g.vt1 - g.t0) * 0.1, 0))
		settle()
		gaps.append(leftgap(w.datageom))
		keys.add(w.datakey)
	check(len(keys) >= 3 and all(x is not None and x < tf / 1440 * 1.5 for x in gaps),
		f"m{tf} week chart: moving left over weeks, candles at the left all the way (no weekend gap)")
g = w.datageom
k, d, _ = g.segs[0]
check(g.dayat(k * g.per()) == d and g.dayat(k * g.per() + 4.5) == d + timedelta(days=4), "the days of the week before named right")

# a pane of the multi-TF view: more days as it reaches the start of those it has
w.setdatatf(15)
w.showdata(("w", wk), force=True)
w.setmultitf(True)
settle()
pane = dict(w.multiwins())[240]
n0 = pane.datageom.contn
for i in range(25):
	g = pane.pendinggeom(pane.datageom)
	pane.setdataview(g.panned(-(g.vt1 - g.t0) * 0.2, 0))
	settle()
g = pane.datageom
check(g.contn > n0 and leftgap(g) is not None and leftgap(g) < 1, "the h4 pane takes more days as it goes left, candles at the left")
w.setmultitf(False)
w.close()

# the line where the edges' scroll bands start, at the window's scale; not in the images saved
from PySide6.QtGui import QImage, QPainter, QPixmap, QTransform
from PySide6.QtWidgets import QStyleOptionGraphicsItem
def column(img, x, y0, y1):
	"""whether column x of img is black from y0 to y1, a line"""
	return all(QColor(img.pixel(x, y)) == QColor("black") for y in range(y0, y1))
def row(img, y, x0, x1):
	return all(QColor(img.pixel(x, y)) == QColor("black") for x in range(x0, x1))
d = m15.Data(j)
g = dataview.Geom(d, "w", wk, 15)
img = dataview.render(d, "w", wk, tf=15)
check(not column(img, int(g.L), int(g.T) + 1, int(g.T + g.ph) - 1), "not in the chart's image")
it = dataview.ChartItem(QPixmap.fromImage(img), (g, d, "w", wk, 15, False, None))
def painted(scale):
	out = QImage(int(g.W * scale) + 1, int(g.H * scale) + 1, QImage.Format.Format_RGB32)
	out.fill(QColor("white"))
	p = QPainter(out)
	p.setWorldTransform(QTransform.fromScale(scale, scale))
	it.paint(p, QStyleOptionGraphicsItem())
	p.end()
	return out
s = 0.5
out = painted(s)
bx, by = dataview.edgebands(g, s)
x, y0, y1 = int(g.L * s), int(g.T * s) + 1, int((g.T + g.ph) * s) - 1
check(bx == dataview.EDGEBAND / s and column(out, x, y0, y1), "a line at the left edge of the plot, a pixel of the window")
check(row(out, int(g.T * s), x + 1, int((g.L + g.pw) * s) - 1), "and at the top one, under the title")
check(not column(out, int((g.L + bx) * s), y0, y1), "none where the band ends")
dataview.FRAME = False
check(not column(painted(s), x, y0, y1), "none when set off")
dataview.FRAME = True
print("ALL OK")
