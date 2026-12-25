#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_fill.py
# data charts as wide as their window, their drawings kept as on the chart of its own width;
# charts, zooming that keeps the axes, indicator folders, room past the last bar.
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

import numpy as np

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import sandbox
import indicators
from util import ocrworker
from dataview import Geom
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])


# 70 weekdays of m15 from Sunday 18:00, 6 Sep 2026
j = tempfile.mkdtemp()
src = tempfile.mkdtemp()
first = int(datetime(2026, 9, 6, 22, 0, tzinfo=timezone.utc).timestamp())
rng = np.random.default_rng(5)
rows = []
p = 1000.0
for day in range(98):
	if day % 7 in (5, 6):
		continue
	for k in range(92):
		t = int(m15.daystart([m15.Data.dayn(date(2026, 9, 7)) + day])[0]) + k * 900
		o = p
		p = round(p + rng.normal(0, 2), 2)
		rows.append((t, o, max(o, p) + 1, min(o, p) - 1, p))
with open(os.path.join(src, "MNQ.m15.csv"), "w") as f:
	f.write("time,open,high,low,close\n")
	for r in rows:
		f.write("%d,%g,%g,%g,%g\n" % r)
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))
a = np.array(rows)

data = m15.Data(j)
d = date(2026, 11, 4)
data = m15.Data(j)
d = date(2026, 11, 4)
import dataview
from dataview import mapdrawing

def settle(w):
	for _ in range(40):
		app.processEvents()
		time.sleep(0.02)

w = mainwin.MainWindow(j)
w.resize(1900, 800)
w.show()
w.setdatamode(True)
w.showdata(("d", d), force=True)
settle(w)
g = w.datageom
vp = w.view.maximumViewportSize()
check(g.W0 == 1800 and (g.W, g.H) == (vp.width(), vp.height()),
	f"a wide window: the chart is its size ({g.W} x {g.H}, view {vp.width()} x {vp.height()})")
img = w.view.pixitem.pixmap()
dpr = w.view.devicePixelRatioF()
check(img.width() == round(g.W * dpr) and img.devicePixelRatio() == dpr, "drawn with the pixels of the screen")
check(abs(w.view.transform().m11() - 1) < 1e-9, "and shown as it is: not scaled, no blur")
check(g.mapped() and not g.unzoomed().mapped() and g.unzoomed().W == 1800, "its drawings kept as on its own width")
draw = {"shapes": [{"kind": "line", "p1": [500.0, 300.0], "p2": [900.0, 600.0]}]}
there = mapdrawing(mapdrawing(draw, g.unzoomed(), g), g, g.unzoomed())
check(all(abs(a - b) < 0.2 for a, b in zip(there["shapes"][0]["p1"] + there["shapes"][0]["p2"], [500, 300, 900, 600])),
	"and moved to the chart shown and back")
data.savedrawing("d", d, draw, 15)
w.showdata(("d", d), force=True)
settle(w)
shown = w.view.drawingdata()
x = shown["shapes"][0]["p1"][0] if shown and shown.get("shapes") else None
check(x is not None and abs(x - g.X(g.unzoomed().t(500))) < 1, "a saved drawing shown where its times are")
w.resize(1100, 800)
settle(w)
time.sleep(0.3)
settle(w)
g2 = w.datageom
check(g2.W < g.W, f"a narrower window draws it again narrower: {g2.W}")

# the room right of the last candle, set by dragging the grip on the time axis
from PySide6.QtTest import QTest
from PySide6.QtCore import QPointF, Qt as _Qt
w.resize(1600, 800)
settle(w)
time.sleep(0.3)
settle(w)
g = w.datageom
check(g.margin == 0 and w.marginshare() is None, "no margin without indicators, until set")
vp = w.view.viewport()
def at(x, y):
	return w.view.mapFromScene(QPointF(x, y))
grip = at(dataview.gripx(g), g.T + g.ph + 6)
QTest.mousePress(vp, _Qt.MouseButton.LeftButton, _Qt.KeyboardModifier.NoModifier, grip)
to = at(g.L + g.pw * 0.75, g.T + g.ph + 6)
QTest.mouseMove(vp, to)
from PySide6.QtGui import QMouseEvent
from PySide6.QtCore import QEvent
ev = QMouseEvent(QEvent.Type.MouseMove, QPointF(to), QPointF(vp.mapToGlobal(to)), _Qt.MouseButton.NoButton,
	_Qt.MouseButton.LeftButton, _Qt.KeyboardModifier.NoModifier)
app.sendEvent(vp, ev)
settle(w)
QTest.mouseRelease(vp, _Qt.MouseButton.LeftButton, _Qt.KeyboardModifier.NoModifier, to)
settle(w)
g2 = w.datageom
share = w.marginshare()
check(share is not None and abs(share - 0.25) < 0.02, f"dragged to a quarter of the width: {share}")
check(abs((dataview.gripx(g2) - g2.L) / g2.pw - 0.75) < 0.02 and g2.margin > 0, "the candles end where the grip was left")
w.datazooms[("d", d, 15)] = (g2.whole[0], g2.whole[1], g2.whole[2] + 3, g2.whole[3] - 3)
w.showdata(("d", d), force=True)
settle(w)
g3 = w.datageom
check(abs((dataview.gripx(g3) - g3.L) / g3.pw - 0.75) < 0.02, "the same share when zoomed")
grip = at(dataview.gripx(g3), g3.T + g3.ph + 6)
QTest.mouseDClick(vp, _Qt.MouseButton.LeftButton, _Qt.KeyboardModifier.NoModifier, grip)
settle(w)
check(w.marginshare() is None and w.datageom.margin == 0, "a double click on it: as the indicators need again")

# the grip at the top sets the last candle the indicators see
w.datazooms.clear()
w.showdata(("d", d), force=True)
settle(w)
g = w.datageom
check(g.cut is None and abs(g.cutx() - g.X(g.vt1)) < 1e-6, "the indicators' grip at the last candle")
cut = at(g.cutx(), g.T - 6)
QTest.mousePress(vp, _Qt.MouseButton.LeftButton, _Qt.KeyboardModifier.NoModifier, cut)
to = at(g.L + g.pw * 0.5, g.T - 6)
ev = QMouseEvent(QEvent.Type.MouseMove, QPointF(to), QPointF(vp.mapToGlobal(to)), _Qt.MouseButton.NoButton,
	_Qt.MouseButton.LeftButton, _Qt.KeyboardModifier.NoModifier)
app.sendEvent(vp, ev)
settle(w)
QTest.mouseRelease(vp, _Qt.MouseButton.LeftButton, _Qt.KeyboardModifier.NoModifier, to)
settle(w)
g2 = w.datageom
c = w.indcuts.get(("d", d))
check(c is not None and g2.cut == c and abs(g2.cutx() - (g2.L + g2.pw * 0.5)) < g2.pw * g2.cw / (g2.t1 - g2.t0) + 1,
	"dragged to the middle: the end of the candle there")
import indicators
check(indicators.needed(data, None, g2, 15, names=[])[1] == c, "the indicators run up to it")
# what the indicators draw past their last bar goes past the last candle shown, as without the cut
from pine.draw import Mapper
class S:
	pass
s = S()
s.t = data.t[(data.t * 1000 < c * 1000) & (data.t >= data.t[0])][-5:] * 1000
s.n = len(s.t)
m = Mapper(g2, s, 15)
end = g2.lastend()
check(m.ms(s.n - 1, "bi") == s.t[-1] and m.ms(s.n + 2, "bi") == (end - 900 + 3 * 900) * 1000,
	"past the indicators' last bar, at the margin")
check(Mapper(g, s, 15).ms(s.n + 2, "bi") == s.t[-1] + 3 * 900000, "without the cut, right after their last bar")
# the crosshair shows its price and time on the axes
v = w.view
v.setcrosshair(True)
pt = QPointF(g2.L + g2.pw * 0.3, g2.T + g2.ph * 0.4)
tags = v.crosstags(pt)
texts = [t for _, t in tags]
check(len(tags) == 2 and texts[0] == f"{g2.price(pt.y()):.2f}" and ":" in texts[1] and tags[0][0].left() > g2.L + g2.pw
	and tags[1][0].top() > g2.T + g2.ph, "the crosshair's price and time on the axes: " + str(texts))
v.setcross(pt)
r0 = v.mapFromScene(tags[0][0]).boundingRect()
got = []
vp.update = lambda *a: got.append(a[0] if a else None)
v.setcross(QPointF(pt.x() + g2.pw * 0.2, pt.y() + g2.ph * 0.3))
del vp.update
check(any(r is not None and r.contains(r0) for r in got), "the crosshair's old tags are erased as it moves")
# the title tells the prices of the candle under the crosshair, else the last one's
import dataview
gc = w.datageom
check(gc.ohlcbox is not None, "the title's prices are placed")
xs = [gc.L + gc.pw * f for f in (0.1, 0.25, 0.5)]
ks = [gc.barat(x) for x in xs]
check(all(k is not None for k in ks), "candles under the crosshair")
for x, k in zip(xs, ks):
	more = v.moretags(QPointF(x, gc.T + gc.ph / 2))
	check(more and more[-1][1].strip() == dataview.ohlctext(*gc.ohlc(k)), "the prices of candle %d in the title" % k)
check(v.moretags(QPointF(gc.L - 5, gc.T + 5)) == [], "none off the candles: the last one's")
r, inchart = gc.ohlcbox
cut = dataview.cutpath(gc).boundingRect()
for x in xs:
	for tr, *_ in v.moretags(QPointF(x, gc.T + gc.ph / 2)):
		check(inchart or tr.bottom() < cut.top(), "the prices of a candle in the title stay above the grip of the cut")
		check(tr.right() < gc.L + gc.pw and tr.width() < gc.pw / 2, "and take the room of their text: %.0f" % tr.width())
# the grips show when the mouse is over them
it = w.view.pixitem
check(isinstance(it, dataview.ChartItem) and it.hot is None, "no grip under the mouse")
def hover(q):
	ev = QMouseEvent(QEvent.Type.MouseMove, QPointF(q), QPointF(vp.mapToGlobal(q)), _Qt.MouseButton.NoButton,
		_Qt.MouseButton.NoButton, _Qt.KeyboardModifier.NoModifier)
	app.sendEvent(vp, ev)
	settle(w)
hover(at(gc.cutx(), gc.T - 6))
check(w.view.pixitem.hot == "cut", "the grip of the cut under the mouse")
hover(at(dataview.gripx(gc), gc.T + gc.ph + 6))
check(w.view.pixitem.hot == "margin", "the grip of the margin under the mouse")
hover(at(gc.L + gc.pw / 2, gc.T + gc.ph / 2))
check(w.view.pixitem.hot is None, "and none off them")
# the grips over the crosshair's time tag
from PySide6.QtGui import QImage, QPainter
gx = dataview.gripx(gc) - dataview.GRIP / 2
v.setcross(QPointF(gx, gc.T + gc.ph / 2))
tag = v.crosstags(v.cross)[-1][0]
check(tag.contains(QPointF(gx, gc.T + gc.ph + 6)), "the time tag is where the grip of the margin is")
img = QImage(gc.W, gc.H, QImage.Format.Format_RGB32)
img.fill(0xffffff)
qp = QPainter(img)
v.drawcrosstags(qp, v.cross)
v.overfn(qp)
qp.end()
c = img.pixelColor(int(dataview.gripx(gc) - dataview.GRIPW / 3), int(gc.T + gc.ph + 8))
check(c.lightness() > dataview.QColor(50, 54, 62).lightness() + 30, "and the grip is drawn over it: " + c.name())
check(v.crosstags(QPointF(gx, gc.T + gc.ph + 6)) == [] and v.crosstags(QPointF(gc.L + gc.pw + 20, gc.T + 50)) == [],
	"no price or time tags with the crosshair on an axis")
# the candles: green up and grey down, edged in black, black wicks
img = w.view.pixitem.pixmap().toImage()
cols = {img.pixelColor(x, y).name() for x in range(int(gc.L), int(gc.L + gc.pw), 2) for y in range(int(gc.T), int(gc.T + gc.ph), 2)}
check({dataview.UP.name(), dataview.DOWN.name(), "#000000"} <= cols, "the candles' colors")
QTest.mouseDClick(vp, _Qt.MouseButton.LeftButton, _Qt.KeyboardModifier.NoModifier, at(g2.cutx(), g2.T - 6))
settle(w)
check(("d", d) not in w.indcuts and w.datageom.cut is None, "a double click: the last candle again")
print("ALL OK")
os._exit(0)
