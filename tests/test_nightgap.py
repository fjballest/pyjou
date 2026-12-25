#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_nightgap.py
# the hour the market is closed (17:00 to 18:00) between two trading days
# is drawn two candles wide on screen, not a whole hour (squeezenights):
# in the week chart and in the continuous day view; times and places
# still map both ways, drawings are kept as on the whole chart without it,
# a time hidden by hand over it wins, and the axis labels don't overlap
# (and an indicator's box extended right, made days before the times
# shown, still goes right across them)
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
from datetime import date

import numpy as np

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import sandbox
import dataview
from dataview import Geom
from util.drawing import AddCmd, RectShape

# m15 of three weeks, whole days
j = tempfile.mkdtemp()
src = tempfile.mkdtemp()
rng = np.random.default_rng(7)
rows = []
p = 1000.0
mon = date(2026, 11, 30)
for day in range(19):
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
data = m15.Data(j, 15)
wk = date(2026, 12, 7)
day = date(2026, 12, 9)

# ---- the geometry ----
g = Geom(data, "w", wk, 15)
check(not g.gaps and not g.mapped(), "a chart is made without them: drawings are kept so")
g.squeezenights()
h = 1 / 24
check(len(g.gaps) == 4 and all(abs(b - a - h) < 1e-9 and abs(k - 2 * g.cw) < 1e-9 for a, b, k in g.gaps),
	"a week: the four nights between its days, each two m15 candles wide")
a, b, _ = g.gaps[0]
check(abs(a - 17 * h) < 1e-9 and abs(b - 18 * h) < 1e-9, "from 17:00 to 18:00")
check(abs((g.X(b) - g.X(a)) - 2 * g.slot()) < 1e-6, "drawn as two candles")
check(g.mapped(), "so its drawings are moved onto it")
for t in (0.1, a, (a + b) / 2, b, 2.5, 4.6):
	check(abs(g.t(g.X(t)) - t) < 1e-9, f"t {t:.4f} maps both ways")
xs = [g.X(t) for t in np.linspace(g.t0, g.t1, 400)]
check(all(x1 > x0 for x0, x1 in zip(xs, xs[1:])), "later times are always further right")
check(abs(g.X(g.t0) - g.L) < 1e-6 and abs(g.X(g.t1) - (g.L + g.pw)) < 1e-6, "the chart still fills its plot")
u = g.unzoomed()
check(not u.gaps and not u.mapped(), "the whole chart, as drawings are kept, has none")
sh = {"shapes": [{"kind": "line", "points": [[u.X(0.5), 300.0], [u.X(3.2), 400.0]]}]}
moved = dataview.mapdrawing(sh, u, g)
back = dataview.mapdrawing(moved, g, u)
check(all(abs(p - q) < 0.2 for a2, b2 in zip(sh["shapes"][0]["points"], back["shapes"][0]["points"]) for p, q in zip(a2, b2)),
	"a drawing shown and kept again is where it was")
check(abs(g.t(moved["shapes"][0]["points"][1][0]) - 3.2) < 1e-3, "and on screen at the same time")

v = (g.top, g.bot, a - 0.2, b + 0.2)	# a view with a night in the middle
gz = Geom(data, "w", wk, 15, view=v)
gz.squeezenights()
x = gz.X(b + 0.05)
z = Geom(data, "w", wk, 15, view=gz.zoomed("t", b + 0.05, 0.5))
z.squeezenights()
check(abs(z.X(b + 0.05) - x) < 1, "a zoom keeps the time under the mouse where it was")
t0 = gz.startat(b + 0.05, 0.3, 0.4)
z = Geom(data, "w", wk, 15, view=(g.top, g.bot, t0, t0 + 0.4))
z.squeezenights()
check(abs((z.X(b + 0.05) - z.L) / z.pw - 0.3) < 1e-3, "a view started so has that time that far across")
gn = Geom(data, "w", wk, 15, view=(g.top, g.bot, a, a + 0.4))	# a view starting at a night
gn.squeezenights()
dt = gn.drawnby((gn.X(b) - gn.X(a)) / gn.pw * gn.drawnspan())
check(abs(dt - (b - a)) < 1e-6, "a drag as wide as a night drawn moves the view over it all")
g.hides = [(a - 2 * h, b + h)]	# a time hidden by hand over the first night
check(len(g.squeezes()) == 4 and g.squeezes()[0][2] == 0, "a time hidden over a night: hidden, not squeezed")
check(abs(g.t(g.X(2.5)) - 2.5) < 1e-9, "times still map both ways")
g.hides = []

g5 = Geom(data, "w", wk, 5)
g5.squeezenights()
check(len(g5.gaps) == 4 and abs(g5.gaps[0][2] - 2 * g5.cw) < 1e-9, "in m5 two m5 candles")
g60 = Geom(data, "w", wk, 60)
g60.squeezenights()
check(not g60.gaps, "in h1 the hour is one candle already: as it was")
gd = Geom(data, "d", day, 15)
gd.squeezenights()
check(not gd.gaps, "a day alone has no night in it")
gc = Geom(data, "d", day, 15, cont=True)
gc.squeezenights()
ks = sorted(k for k, _, _ in gc.segs)
check(len(gc.gaps) == len(ks) - 1 and abs(gc.gaps[0][0] - (ks[0] * 24 + 17)) < 1e-9,
	"the continuous day view: one between each two days")
gwc = Geom(data, "w", wk, 15, cont=True)
gwc.squeezenights()
check(len(gwc.gaps) == 5 * len(gwc.segs) - 1, "the continuous week view: the weekends too")
gp = Geom(data, "w", wk, m15.DAILY)
gp.squeezenights()
check(not gp.gaps, "none in charts of days")

# ---- a box extended right, made days before the times shown ----
from PySide6.QtGui import QImage, QPainter, QColor
from pine import draw
from pine.runtime import Box
gc = Geom(data, "d", day, 15, cont=True)
gc = Geom(data, "d", day, 15, view=(gc.top, gc.bot, 10, 12), cont=True)	# two hours of it, zoomed in
gc.squeezenights()
mon = int(m15.daystart([m15.Data.dayn(wk)])[0])
top, bot = gc.top - (gc.top - gc.bot) * 0.2, gc.top - (gc.top - gc.bot) * 0.3
bx = Box(left=(mon + 15 * 3600) * 1000, right=(mon + 16 * 3600) * 1000, top=top, bottom=bot, extend="r", xloc="bt",
	bgcolor=(255, 0, 0, 0), border_width=0)
check(gc.X(gc.tx(bx.right / 1000)) < -4 * (gc.W + gc.H), "its end is far left of the chart")
img = QImage(gc.W, gc.H, QImage.Format.Format_RGB32)
img.fill(QColor("white"))
pa = QPainter(img)
draw.box(pa, gc, draw.Mapper(gc, None, 15), bx, 4 * (gc.W + gc.H))
pa.end()
y = int(gc.Y((top + bot) / 2))
check(all(img.pixelColor(int(x), y).red() > 200 and img.pixelColor(int(x), y).green() < 50
	for x in (gc.L + 5, gc.L + gc.pw / 2, gc.L + gc.pw - 5)), "it still goes right across the chart")

# ---- drawn past the last bar, after a day's close: the bug, all of it
# went in the squeezed hour to 18:00, a line down the chart's end ----
gc = Geom(data, "d", day, 15, cont=True)
gc.squeezenights()
class Bars:	# a run's bars: those of the day, to its close
	pass
S = Bars()
wall, zero = gc.bars[0], gc.bars[5]
own = (wall - zero) / gc.unit
S.t = [int(u) * 1000 for u in gc.utcs[(own >= m15.DAYSTART) & (own < m15.DAYEND)]] if gc.utcs is not None else []
if not S.t:
	S.t = [int(m15.daystart([m15.Data.dayn(day)])[0] + k * 900) * 1000 for k in range(92)]
S.n = len(S.t)
m = draw.Mapper(gc, S, 15)
px = m.X(S.n - 1, "bi") - m.X(S.n - 2, "bi")
xs = [m.X(S.n - 1 + k, "bi") for k in (0, 4, 20)]
check(abs(xs[1] - xs[0] - 4 * px) < 1e-6 and abs(xs[2] - xs[0] - 20 * px) < 1e-6,
	"bars to come are a candle's width apart, as many as bars: " + str((px, xs)))
check(abs(m.X(S.t[-1] + 4 * 900000, "bt") - xs[1]) < 1e-6, "and so are times to come")

# ---- in the window ----
def settle():
	for _ in range(30):
		app.processEvents()
		time.sleep(0.02)

w = mainwin.MainWindow(j)
w.resize(1500, 850)
w.show()
w.setdatamode(True)
v = w.view
w.datatf = 15
w.showdata(("w", wk), force=True)
settle()
g = w.datageom
check(len(g.gaps) == 4, "the week shown squeezes its nights")
a, b, _ = g.gaps[1]
box = RectShape(QRectF(QPointF(g.X(a - 0.1), g.Y(g.top - 5)), QPointF(g.X(b + 0.1), g.Y(g.bot + 5))), "#e53935", 2)
v.additem(box)
v.undo.push(AddCmd(v.scene(), box))
settle()
kept = w.chartdrawing("w", wk, 15, g.unzoomed())
u = g.unzoomed()
xs = sorted(pt[0] for s in kept["shapes"] for pt in ([s["rect"][:2], [s["rect"][0] + s["rect"][2], 0]] if "rect" in s else s["points"]))
check(abs(u.t(xs[0]) - (a - 0.1)) < 1e-3 and abs(u.t(xs[-1]) - (b + 0.1)) < 1e-3,
	"a box drawn over a night is kept at its times, as on the whole chart: " + str((u.t(xs[0]), u.t(xs[-1]))))
img = dataview.render(w.data, "w", wk, tf=15, geom=g)
check(img is not None and abs(g.X(b) - g.X(a) - 2 * g.slot()) < 1e-6, "and drawn with it squeezed")
w.pending = {}
w.close()
print("ALL OK")
