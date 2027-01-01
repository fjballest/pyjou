#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_datadraw.py
# drawings on the data charts: a handle of a box dragged on a zoomed
# chart reshapes it till let go (the chart doesn't pan); what is drawn in
# a time frame shows in those below it, on the day and its week, and
# changed there it changes on its own chart; parts of a chart hidden
# (Hide Portion) are cut out of its drawing, and their handle shows them
# again or forgets them; rows with changes not saved are dark blue;
# the buttons under the price axis move the chart to its last candle,
# or up or down to the candles shown, scale its prices to them, or show
# a week, two sessions or one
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

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QContextMenuEvent, QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QStyleOptionViewItem
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import sandbox
import dataview
dataview.GLOBALTF = 10 ** 9	# drawn on m15 as before the global study (see test_globalstudy)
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

def shown(key, tf):
	w.datatf = tf
	w.showdata(key, force=True)
	settle()
	return w.datageom

def vpat(x, y):
	"""the viewport point of scene point x, y"""
	return v.mapFromScene(QPointF(x, y))

# ---- a box's handle dragged on a zoomed chart ----
g = shown(("d", day), 15)
lo, hi = g.price(g.T + g.ph * 0.7), g.price(g.T + g.ph * 0.3)
w.datazoom(1.5)
settle()
g = w.datageom
check(g.view() is not None, "the chart zoomed: a drag on it pans it")
box = RectShape(QRectF(QPointF(g.X(4), g.Y(hi)), QPointF(g.X(8), g.Y(lo))), "#e53935", 2)
v.additem(box)
v.undo.push(AddCmd(v.scene(), box))
settle()
corner = box.mapToScene(box.rect().bottomRight())
start = vpat(corner.x() + 3, corner.y() + 3)	# by the corner, off the box: on the chart
view0 = w.datazooms.get((*w.datakey, 15))
QTest.mousePress(vp, L, NO, start)
for k in range(1, 11):
	QTest.mouseMove(vp, start + QPoint(12 * k, 6 * k))
QTest.mouseRelease(vp, L, NO, start + QPoint(120, 60))
settle()
r = box.mapRectToScene(box.rect())
check(r.right() > corner.x() + 60 and r.bottom() > corner.y() + 25,
	"the corner went where the mouse was let go: " + str((corner, r.bottomRight())))
check(w.datazooms.get((*w.datakey, 15)) == view0, "and the chart didn't move")
v.undo.undo()
v.undo.undo()
w.pending = {}
w.datazoom(None)
settle()

# ---- drawings shared with the time frames below ----
g = shown(("d", day), 60)
y = g.T + g.ph / 2
price = g.price(y)
t0, t1 = 3.0, 9.0
line = LineShape(QPointF(g.X(t0), y), QPointF(g.X(t1), y), "#e53935", 2)
v.additem(line)
v.undo.push(AddCmd(v.scene(), line))
settle()
h1 = w.drawkey(("d", day), 60)
check(h1 in w.pending, "a line drawn on h1")

def lines():
	g = w.datageom
	return [(round(g.t(it.mapToScene(it.line().p1()).x()), 2), round(g.price(it.mapToScene(it.line().p1()).y()), 1),
		getattr(it, "owner", None)) for it in v.shapes() if isinstance(it, LineShape)]

g = shown(("d", day), 5)
got = lines()
check(len(got) == 1 and abs(got[0][0] - t0) < 0.05 and abs(got[0][1] - price) < 1 and got[0][2] == h1,
	"it shows on m5, at its time and price: " + str(got))
check(w.drawkey(("d", day), 5) not in w.pending, "the m5 chart has nothing of its own")
g = shown(("w", mon), 15)
got = lines()
wt = 2 + t0 / 24	# Wednesday, in days from Monday
check(len(got) == 1 and abs(got[0][0] - wt) < 0.01, "and on the week's m15: " + str(got))
g = shown(("d", day), 240)
check(not lines(), "not on h4, above it")
g = shown(("d", day), 5)
it = [x for x in v.shapes() if isinstance(x, LineShape)][0]
it.setPos(it.pos() + QPointF(0, -40))	# moved up on m5
v.undo.push(MoveCmd([(it, QPointF(0, 0), it.pos())]))
settle()
moved = w.datageom.price(it.mapToScene(it.line().p1()).y())
check(w.drawkey(("d", day), 5) not in w.pending and h1 in w.pending, "moved on m5, it is still h1's")
g = shown(("d", day), 60)
got = lines()
check(len(got) == 1 and abs(got[0][1] - moved) < 1 and got[0][2] is None, "on h1 it moved too: " + str((got, moved)))
g = shown(("d", day), 5)
v.clearall()
settle()
check(len(lines()) == 1, "Clear on m5 leaves h1's")
v.scene().clearSelection()
[x for x in v.shapes() if isinstance(x, LineShape)][0].setSelected(True)
v.deleteselected()
settle()
g = shown(("d", day), 60)
check(not lines(), "deleted on m5, it is gone from h1")
w.pending = {}

# ---- lines extended: in the plot, labels by its edges, marked on the axes ----
g = shown(("d", day), 15)
y = g.T + g.ph * 0.4
hl = LineShape(QPointF(g.X(5), y), QPointF(g.X(8), y), "#2962ff", 2, label="PDH", valign="above", align="right",
	extend=True, mark=True)
v.additem(hl)
d = hl.drawn()
check(abs(d.x1() - g.L) < 0.5 and abs(d.x2() - (g.L + g.pw)) < 0.5, "extended across the plot only, not the axes: " + str(d))
lr = hl.labelrect()
check(lr.right() <= g.L + g.pw and lr.right() > g.L + g.pw - 10 and lr.bottom() <= y, "its label by the right edge, above it")
tag = hl.axistag()
check(tag is not None and tag[1] == f"{g.price(y):.2f}" and tag[0].left() >= g.L + g.pw, "its price on the price axis: " + str(tag))
vl = LineShape(QPointF(g.X(9), g.T + 100), QPointF(g.X(9), g.T + 300), "#ff6d00", 2, label="open", valign="below",
	align="right", extend=True, mark=True)
v.additem(vl)
d = vl.drawn()
check(min(d.y1(), d.y2()) >= g.T - 0.5 and max(d.y1(), d.y2()) <= g.T + g.ph + 0.5, "a vertical one, from the top of the plot to its bottom")
lr = vl.labelrect()
check(lr.bottom() <= g.T + g.ph and lr.bottom() > g.T + g.ph - 10 and lr.left() > g.X(9), "its label by the bottom (Below), right of it")
tag = vl.axistag()
check(tag is not None and tag[1] == w.chartaxes()[2](g.X(9)) and tag[0].top() >= g.T + g.ph, "its time on the time axis: " + str(tag))
vl.setprops({"mark": False})
check(vl.axistag() is None and "mark" not in vl.todict() and hl.todict().get("mark"), "only when asked: kept with it")
v.scene().removeItem(hl)
v.scene().removeItem(vl)
w.pending = {}

# ---- drawings moved past the plot are not drawn over the axes ----
from PySide6.QtGui import QImage, QPainter
box = RectShape(QRectF(QPointF(g.X(4), g.Y(hi)), QPointF(g.X(8), g.Y(lo))), "#e53935", 2)
v.additem(box)
v.undo.push(AddCmd(v.scene(), box))
settle()
corner = box.mapToScene(box.rect().bottomRight())
start = vpat(corner.x() + 3, corner.y() + 3)	# by the corner, off the box: on the chart
view0 = w.datazooms.get((*w.datakey, 15))
QTest.mousePress(vp, L, NO, start)
for k in range(1, 11):
	QTest.mouseMove(vp, start + QPoint(12 * k, 6 * k))
QTest.mouseRelease(vp, L, NO, start + QPoint(120, 60))
settle()
r = box.mapRectToScene(box.rect())
check(r.right() > corner.x() + 60 and r.bottom() > corner.y() + 25,
	"the corner went where the mouse was let go: " + str((corner, r.bottomRight())))
check(w.datazooms.get((*w.datakey, 15)) == view0, "and the chart didn't move")
v.undo.undo()
v.undo.undo()
w.pending = {}
w.datazoom(None)
settle()

# ---- drawings shared with the time frames below ----
g = shown(("d", day), 60)
y = g.T + g.ph / 2
price = g.price(y)
t0, t1 = 3.0, 9.0
line = LineShape(QPointF(g.X(t0), y), QPointF(g.X(t1), y), "#e53935", 2)
v.additem(line)
v.undo.push(AddCmd(v.scene(), line))
settle()
h1 = w.drawkey(("d", day), 60)
check(h1 in w.pending, "a line drawn on h1")

def lines():
	g = w.datageom
	return [(round(g.t(it.mapToScene(it.line().p1()).x()), 2), round(g.price(it.mapToScene(it.line().p1()).y()), 1),
		getattr(it, "owner", None)) for it in v.shapes() if isinstance(it, LineShape)]

g = shown(("d", day), 5)
got = lines()
check(len(got) == 1 and abs(got[0][0] - t0) < 0.05 and abs(got[0][1] - price) < 1 and got[0][2] == h1,
	"it shows on m5, at its time and price: " + str(got))
check(w.drawkey(("d", day), 5) not in w.pending, "the m5 chart has nothing of its own")
g = shown(("w", mon), 15)
got = lines()
wt = 2 + t0 / 24	# Wednesday, in days from Monday
check(len(got) == 1 and abs(got[0][0] - wt) < 0.01, "and on the week's m15: " + str(got))
g = shown(("d", day), 240)
check(not lines(), "not on h4, above it")
g = shown(("d", day), 5)
it = [x for x in v.shapes() if isinstance(x, LineShape)][0]
it.setPos(it.pos() + QPointF(0, -40))	# moved up on m5
v.undo.push(MoveCmd([(it, QPointF(0, 0), it.pos())]))
settle()
moved = w.datageom.price(it.mapToScene(it.line().p1()).y())
check(w.drawkey(("d", day), 5) not in w.pending and h1 in w.pending, "moved on m5, it is still h1's")
g = shown(("d", day), 60)
got = lines()
check(len(got) == 1 and abs(got[0][1] - moved) < 1 and got[0][2] is None, "on h1 it moved too: " + str((got, moved)))
g = shown(("d", day), 5)
v.clearall()
settle()
check(len(lines()) == 1, "Clear on m5 leaves h1's")
v.scene().clearSelection()
[x for x in v.shapes() if isinstance(x, LineShape)][0].setSelected(True)
v.deleteselected()
settle()
g = shown(("d", day), 60)
check(not lines(), "deleted on m5, it is gone from h1")
w.pending = {}

# ---- lines extended: in the plot, labels by its edges, marked on the axes ----
g = shown(("d", day), 15)
y = g.T + g.ph * 0.4
hl = LineShape(QPointF(g.X(5), y), QPointF(g.X(8), y), "#2962ff", 2, label="PDH", valign="above", align="right",
	extend=True, mark=True)
v.additem(hl)
d = hl.drawn()
check(abs(d.x1() - g.L) < 0.5 and abs(d.x2() - (g.L + g.pw)) < 0.5, "extended across the plot only, not the axes: " + str(d))
lr = hl.labelrect()
check(lr.right() <= g.L + g.pw and lr.right() > g.L + g.pw - 10 and lr.bottom() <= y, "its label by the right edge, above it")
tag = hl.axistag()
check(tag is not None and tag[1] == f"{g.price(y):.2f}" and tag[0].left() >= g.L + g.pw, "its price on the price axis: " + str(tag))
vl = LineShape(QPointF(g.X(9), g.T + 100), QPointF(g.X(9), g.T + 300), "#ff6d00", 2, label="open", valign="below",
	align="right", extend=True, mark=True)
v.additem(vl)
d = vl.drawn()
check(min(d.y1(), d.y2()) >= g.T - 0.5 and max(d.y1(), d.y2()) <= g.T + g.ph + 0.5, "a vertical one, from the top of the plot to its bottom")
lr = vl.labelrect()
check(lr.bottom() <= g.T + g.ph and lr.bottom() > g.T + g.ph - 10 and lr.left() > g.X(9), "its label by the bottom (Below), right of it")
tag = vl.axistag()
check(tag is not None and tag[1] == w.chartaxes()[2](g.X(9)) and tag[0].top() >= g.T + g.ph, "its time on the time axis: " + str(tag))
vl.setprops({"mark": False})
check(vl.axistag() is None and "mark" not in vl.todict() and hl.todict().get("mark"), "only when asked: kept with it")
v.scene().removeItem(hl)
v.scene().removeItem(vl)
w.pending = {}

# ---- drawings moved past the plot are not drawn over the axes ----
from PySide6.QtGui import QImage, QPainter
def magenta(it, x0, x1):
	"""the pixels of it drawn between scene x0 and x1, across the plot"""
	r = QRectF(x0, g.T, x1 - x0, g.ph)
	img = QImage(int(r.width()), int(r.height()), QImage.Format.Format_RGB32)
	img.fill(0xffffff)
	p = QPainter(img)
	it.paint(p, None)
	p.end()
	return img
box = RectShape(QRectF(-80, 10, 160, 100), "#ff00ff", 2, fill="#ff00ff", alpha=255)
v.additem(box)
edge = g.L + g.pw
box.setPos(edge, g.T)	# half of it right of the plot, over the price axis
def drawn(x0, x1):
	img = QImage(int(edge + 100), int(g.T + g.ph), QImage.Format.Format_RGB32)
	img.fill(0xffffff)
	p = QPainter(img)
	p.translate(box.pos())
	box.paint(p, None)
	p.end()
	return sum(1 for x in range(int(x0), int(x1), 2) for y in range(int(g.T), int(g.T + 110), 2)
		if img.pixel(x, y) == 0xffff00ff)
check(drawn(edge + 2, edge + 70) == 0 and drawn(edge - 70, edge - 2) > 100, "a box moved half off the plot: only its half inside drawn")
saved, v.plotfn = v.plotfn, None
check(drawn(edge + 2, edge + 70) > 100, "on a capture (no plot), all of it")
v.plotfn = saved
v.scene().removeItem(box)

# ---- labels of rows not saved ----
opt = QStyleOptionViewItem()
row = next(it for it in (w.datapanel.rows.items()) if it[0] == ("d", day))[1]
idx = w.datapanel.tree.indexFromItem(row)
dl = w.datapanel.tree.itemDelegate()
dl.initStyleOption(opt, idx)
check(opt.palette.color(QPalette.ColorRole.Text) != mainwin.UNSAVEDCOLOR, "a row saved: as always")
w.pending[w.drawkey(("d", day), 5)] = {"version": 1, "shapes": []}
opt = QStyleOptionViewItem()
dl.initStyleOption(opt, idx)
check(opt.palette.color(QPalette.ColorRole.Text) == mainwin.UNSAVEDCOLOR, "drawn on and not saved: dark blue")

def dots():
	"""the pixels of the dots of rows not saved in the data list"""
	tree = w.datapanel.tree
	tree.viewport().repaint()
	img = tree.viewport().grab().toImage()
	c = mainwin.UNSAVEDDOTCOLOR.rgb()
	return sum(1 for y in range(0, img.height(), 2) for x in range(0, img.width(), 2) if img.pixel(x, y) == c)

check(dots() > 5, "with a blue dot by it, and by the week and month holding it")
w.pending = {}
check(dots() == 0, "saved: no dots")

# ---- a change of time frame keeps the candles' width ----
import settingswin
g = shown(("d", day), 15)
w.datazooms[("d", day, 15)] = (g.whole[0], g.whole[1], 8.0, 12.0)
g = shown(("d", day), 15)
slot = g.slot()
w.setdatatf(60)
settle()
g2 = w.datageom
check(abs(g2.slot() - slot) < 0.5 and abs(g2.vt1 - 12.0) < 1e-6 and abs((g2.vt1 - g2.t0) - 16.0) < 1e-6,
	"m15 to h1: candles as wide, four times the hours, ending where it ended: " + str((slot, g2.slot(), g2.t0, g2.vt1)))
w.setdatatf(15)
settle()
check(abs(w.datageom.slot() - slot) < 0.5 and abs(w.datageom.vt1 - w.datageom.t0 - 4.0) < 1e-6, "and back")
settingswin.settings().setValue(settingswin.KEEPCANDLES, False)
w.datazooms.pop(("d", day, 60), None)
w.setdatatf(60)
settle()
check(w.datageom.view() is None, "with the setting off, the chart as always (all the day)")
settingswin.settings().setValue(settingswin.KEEPCANDLES, True)
w.datatf = 15
w.datazooms.clear()

# ---- the buttons in the corners by the price axis, no column of their own ----
g = shown(("d", day), 15)
boxes = {n: dataview.buttonrect(g, n) for n in dataview.BUTTONS}
right = g.L + g.pw
check(all(right < b.left() and b.right() <= right + g.R and (b.bottom() <= g.T if dataview.BUTTONCELLS[n][1] == 0
	else b.top() >= g.T + g.ph) for n, b in boxes.items()),
	"the buttons over the price labels' column, above and under the plot: " + str(boxes))
grips = [dataview.cutpath(g).boundingRect(), dataview.marginpath(g).boundingRect()]
check(not any(b.intersects(q) for b in boxes.values() for q in grips) and
	not any(a.intersects(b) for a in boxes.values() for b in boxes.values() if a is not b),
	"clear of the grips at the plot's edge and of each other")
v.setcross(QPointF(g.L + g.pw / 2, g.T + g.ph / 2))
tag = v.crosstags(v.cross)[0][0]
check(tag.right() <= g.W + 1e-6, "the price column no wider than the crosshair's tag needs: " + str((tag, g.W)))
v.setcross(None)
# ---- the button to the last candle ----
g = shown(("d", day), 15)
top, bot = g.whole[0] + 300, g.whole[1] + 300
w.datazooms[("d", day, 15)] = (top, bot, g.lim[0] + 1, g.lim[0] + 5)
g = shown(("d", day), 15)
c = dataview.lastpath(g).boundingRect().center()
QTest.mouseMove(vp, vpat(c.x(), c.y()))
settle()
check(v.pixitem.hot == "last", "the button under the price axis lights up under the mouse")
QTest.mouseClick(vp, L, NO, vpat(c.x(), c.y()))
settle()
g2 = w.datageom
wall, o, h, l, cl, zero = g2.bars
k = g2.ownlast
end = (wall[k] - zero) / g2.unit + g2.cw
check(abs(g2.vt1 - end) < 1e-6 and abs(g2.vt1 - g2.t0 - 4) < 1e-6,
	"a click on it: the chart ends at the day's last candle, as many hours shown: " + str((g2.t0, g2.vt1, end)))
check(abs((g2.top - g2.bot) - (top - bot)) < 1e-6 and g2.bot < l[k] and h[k] < g2.top,
	"at the same price scale, the last candle in view: " + str((g2.top, g2.bot, h[k], l[k])))
check(w.datageom.lastview() is None, "there already: a click does nothing")
for tf in (m15.DAILY,):
	g = shown(("d", day), tf)
	w.datazooms[("d", day, tf)] = (g.whole[0] + 500, g.whole[1] + 500, g.t0, g.t0 + 2)
	g = shown(("d", day), tf)
	w.pressbutton("last")
	settle()
	g2 = w.datageom
	k = g2.ownlast
	check(abs(g2.vt1 - (k + 1)) < 1e-6 and g2.bot < g2.bars[3][k] and g2.bars[2][k] < g2.top,
		"and on a chart of days, the day's candle: " + str((g2.t0, g2.vt1, k)))
# the one left of it: up or down to the candles shown, times kept
g = shown(("d", day), 15)
w.datazooms[("d", day, 15)] = (g.whole[0] + 300, g.whole[1] + 300, g.lim[0] + 1, g.lim[0] + 3)
g = shown(("d", day), 15)
c = dataview.fitpath(g).boundingRect().center()
QTest.mouseClick(vp, L, NO, vpat(c.x(), c.y()))
settle()
g2 = w.datageom
wall, o, h, l, cl, zero = g2.bars
tt = (wall - zero) / g2.unit
on = (tt + g2.cw > g2.t0) & (tt < g2.vt1)
check((g2.t0, g2.vt1) == (g.t0, g.vt1) and abs((g2.top - g2.bot) - (g.top - g.bot)) < 1e-6
	and g2.bot < l[on].min() and h[on].max() < g2.top, "a click on the one left: those candles in view, at the same scale and times")
check(g2.fitview() is None, "there already: a click does nothing")
k = int(np.flatnonzero(on)[-1])
w.datazooms[("d", day, 15)] = (cl[k] + 3, cl[k] - 1, g2.t0, g2.vt1)	# too tall for them
g = shown(("d", day), 15)
w.pressbutton("fit")
settle()
g2 = w.datageom
check(abs((g2.top + g2.bot) / 2 - cl[k]) < 1e-6 and abs(g2.top - g2.bot - 4) < 1e-6,
	"when they don't fit, the last one's close in the middle: " + str((g2.top, g2.bot, cl[k])))
# the next one: the prices scaled to the candles shown, times kept
w.datazooms[("d", day, 15)] = (g2.whole[0] + 300, g2.whole[1] - 300, g2.lim[0] + 2, g2.lim[0] + 6)
g = shown(("d", day), 15)
c = dataview.scalepath(g).boundingRect().center()
QTest.mouseMove(vp, vpat(c.x(), c.y()))
settle()
check(v.pixitem.hot == "scale", "the button to fit the prices lights up under the mouse")
QTest.mouseClick(vp, L, NO, vpat(c.x(), c.y()))
settle()
g2 = w.datageom
on = g.inview()
hi, lo = g.bars[2][on].max(), g.bars[3][on].min()
room = (g2.top - g2.bot) * dataview.LASTPAD
check((g2.t0, g2.vt1) == (g.t0, g.vt1) and abs(g2.top - hi - room) < 1e-6 and abs(lo - g2.bot - room) < 1e-6,
	"a click on it: those candles fill the chart, a little room above and below: " + str((g2.top, g2.bot, hi, lo)))
check(g2.scaleview() is None, "there already: a click does nothing")
# the one after it: the times to a week, two sessions or one, prices kept
sat = date(2026, 12, 7)	# the Monday of the second week
g = shown(("w", sat), 15)
w.datazooms[("w", sat, 15)] = (g.whole[0] + 50, g.whole[1] + 50, 2.1, 2.4)
g = shown(("w", sat), 15)
wk = g.spans(2.3)[0]
want = (max(wk[0], g.lim[0]), min(wk[1], g.lim[1]))
old = dataview.SPANPX
dataview.SPANPX = g.cw * g.pw / (g.shown(want[1]) - g.shown(want[0]))	# the week fits (the chart has the window's pixels)
c = dataview.spanpath(g).boundingRect().center()
QTest.mouseClick(vp, L, NO, vpat(c.x(), c.y()))
settle()
g2 = w.datageom
check(abs(wk[0] - (-1.25)) < 1e-9 and abs(wk[1] - (4 + 17 / 24)) < 1e-9, "a week: from the Friday before it: " + str(wk))
check(abs(g2.t0 - want[0]) < 1e-6 and abs(g2.vt1 - want[1]) < 1e-6 and abs(g2.top - g.top) < 1e-6,
	"a click on it: the week of m15 shown, as far as the chart goes, prices kept: " + str((g2.t0, g2.vt1, want)))
check(g2.spanview() is None, "there already: a click does nothing")
dataview.SPANPX = old
w.datazooms[("w", sat, 15)] = (g.whole[0], g.whole[1], 2.1, 2.4)
g = shown(("w", sat), 15)
dataview.SPANPX = g.cw * g.pw / (g.shown(2 + 17 / 24) - g.shown(0.75)) * 0.99	# two sessions fit, not a week
v2 = g.spanview()
check(v2 is not None and abs(v2[2] - 0.75) < 1e-6 and abs(v2[3] - (2 + 17 / 24)) < 1e-6,
	"with thinner candles, Wednesday and the session before: " + str(v2))
dataview.SPANPX = g.cw * g.pw / (g.shown(2 + 17 / 24) - g.shown(1.75)) * 0.99	# a session fits
v2 = g.spanview()
check(v2 is not None and abs(v2[2] - 1.75) < 1e-6 and abs(v2[3] - (2 + 17 / 24)) < 1e-6,
	"thinner still, Wednesday alone, 18:00 to 17:00: " + str(v2))
dataview.SPANPX = 1e6	# none fits
v2 = g.spanview()
check(v2 is not None and abs(v2[2] - (2 - 1 / 24)) < 1e-6 and abs(v2[3] - (2 + 7 / 24)) < 1e-6,
	"and else the part of it in the middle of the view, London's, 23:00 to 07:00: " + str(v2))
dataview.SPANPX = old
# a week going on: from the Friday before to its last candle, not slid back
# into the week before to end at Friday 17:00
w.datazooms[("w", sat, 15)] = (g.whole[0], g.whole[1], 2.1, 2.4)
g = shown(("w", sat), 15)
k = g.shownbars() // 2	# its now, Wednesday or so
g.shownbars = lambda: k + 1
tt = (g.bars[0] - g.bars[5]) / g.unit
v2 = g.spanview()
check(v2 is not None and abs(v2[3] - (tt[k] + g.cw)) < 1e-6 and v2[2] <= tt[k],
	"a week going on: up to its now: " + str((v2, tt[k] + g.cw)))
g = shown(("d", day), 15)
sp = g.spans(10)
check(sp == [(-6 - 3 * 24, 17 + 2 * 24), (-6 - 24, 17), (-6, 17), (7, 17)],
	"on a day's chart, Wednesday: from the Friday before to its Friday, with Tuesday, alone, its New York: " + str(sp))
check(g.spans(-3)[3] == (-6, -1) and g.spans(-1)[3] == (-1, 7), "its evening, its night and London")
w.datatf = 15
w.datazooms.clear()

# ---- the time frame first in the tools at the mouse ----
g = shown(("d", day), 15)
w.settfs([1, 5, 15, 60, 240], 15)
bar = w.drawbar
bar.quick(vp.mapToGlobal(QPoint(400, 300)))
settle()
q = bar.quickbar
first = q.tools.actions()[0]
check(q is not None and first is bar.frontact and first.text() == "m15", "the tools at the mouse start with the time frame")
from util.drawbar import WheelPick
bar.looks(q.tools.widgetForAction(first))
check(isinstance(bar.wheelpick, WheelPick) and bar.wheelpick.current().text() == "m15", "the wheel on it turns the time frames")
bar.wheelpick.menu.close()
settle()
bar.quick(vp.mapToGlobal(QPoint(400, 300)))
settle()
first = bar.quickbar.tools.actions()[0]
next(x for x in first.menu().actions() if x.text() == "h1").trigger()
settle()
check(w.datashowntf == 60 and bar.quickbar is None, "picking one shows the chart in it, and the tools go")
w.datatf = 15

# ---- space with the mouse on the chart and the focus elsewhere ----
from PySide6.QtGui import QCursor
bar.quickbar is None or bar.quickbar.close()
settle()
w.activateWindow()
QTest.qWaitForWindowActive(w)
w.datapanel.tree.setFocus()
settle()
QCursor.setPos(vp.mapToGlobal(QPoint(500, 300)))
settle()
check(v.hasFocus(), "the mouse on the chart: it takes the focus, as acme's point to type")
QTest.keyClick(QApplication.focusWidget(), Qt.Key.Key_Space)
settle()
check(bar.quickbar is not None and v.hasFocus(), "space with the mouse on the chart shows the tools there")
bar.quickbar.close()
settle()
w.activateWindow()	# on macOS the tools closing leave no window active
QTest.qWaitForWindowActive(w)
w.notes.setFocus()
QTest.keyClick(w.notes, Qt.Key.Key_Space)
settle()
check(bar.quickbar is None and w.notes.hasFocus(), "but not while writing notes")
w.pending = {}

# ---- hide portion ----
g = shown(("d", day), 15)
n0 = len(g.bars[0])
xa, xb = g.X(4.0) + 2, g.X(7.0) + 2
ya = g.T + g.ph / 2

def menu(x, y, pick):
	"""a right click at scene x, y; pick, the menu's first item or not"""
	at = vpat(x, y)
	def go():
		m = w.hidectx
		if m is not None:
			if pick:
				m.setActiveAction(m.actions()[0])
				QTest.keyClick(m, Qt.Key.Key_Return)
			else:
				m.close()
	QTimer.singleShot(100, go)
	app.sendEvent(vp, QContextMenuEvent(QContextMenuEvent.Reason.Mouse, at, vp.mapToGlobal(at)))
	settle()

from PySide6.QtWidgets import QMenu
pm = QMenu(w)
pm.addAction("Layout")
check(w.addchartitems(pm, vpat(xa, ya)) and [a.text() for a in pm.actions()[:3]] == ["Hide Portion", "Mark Time", "Mark Price"],
	"a pane's menu (of the layout) gets Hide Portion, Mark Time and Mark Price first")
check(not w.addchartitems(QMenu(w), vpat(xa, g.T + g.ph + 20)), "not off the plot")
n = len(v.shapes())
next(a for a in pm.actions() if a.text() == "Mark Price").trigger()
settle()
mk = v.shapes()[-1]
check(len(v.shapes()) == n + 1 and isinstance(mk, LineShape) and mk.extend and mk.mark and mk.axistag()[1] == f"{g.price(ya):.2f}",
	"Mark Price: a line across at that price, shown on the axis")
check(w.drawkey(w.datakey, 15) in w.pending, "a drawing of the chart, not saved yet")
pm2 = QMenu(w)
w.addchartitems(pm2, vpat(xa, ya + 80))	# off the line
next(a for a in pm2.actions() if a.text() == "Mark Time").trigger()
settle()
mk = v.shapes()[-1]
check(mk.vertical() and mk.mark and abs(mk.mapToScene(mk.line().p1()).x() - xa) < 2, "Mark Time: up and down at that time (to a pixel of the screen)")
v.undo.undo()
v.undo.undo()
settle()
check(len(v.shapes()) == n and w.drawkey(w.datakey, 15) not in w.pending, "undone")
w.hiding = None
menu(xa, ya, True)
check(w.hiding is not None, "Hide Portion: then a click picks where it ends")
QTest.mouseMove(vp, vpat(xb, ya))
settle()
check(v.pixitem.pick is not None and abs(v.pixitem.pick[1] - xb) < 2, "the part to hide is shaded as the mouse goes")
QTest.mouseClick(vp, L, NO, vpat(xb, ya))
settle()
g = w.datageom
check(w.hiding is None and len(g.hides) == 1, "hidden: " + str(g.hides))
a, b = g.hides[0]
check(abs(a - 4.0) < 1e-6 and abs(b - 7.25) < 1e-6, "from the candle at the first click to the end of the one at the second")
check(abs(g.X(a) - g.X(b)) < 1e-6 and abs((g.X(10) - g.X(3)) / (g.X(12) - g.X(10)) - (10 - 3 - (b - a)) / 2) < 1e-6,
	"what is after it is drawn right after what is before it")
check(abs(g.t(g.X(2.0)) - 2.0) < 1e-6 and abs(g.t(g.X(9.0)) - 9.0) < 1e-6, "times and places still map both ways")
check(g.ishidden(5.0) and not g.ishidden(7.25), "inside it is hidden, its end isn't")
check(len(g.bars[0]) == n0, "the indicators still see every candle")
hx = g.X(a)
hy = dataview.hidehandle(g, hx).center().y()
QTest.mouseClick(vp, L, NO, vpat(hx, hy))
settle()
g = w.datageom
check(not g.hides and w.charthides(*w.hideskey())[0]["hidden"] is False, "a click on its handle shows it again")
check(w.chartcuts() and v.pixitem.cuts, "with its handle still there")
QTest.mouseClick(vp, L, NO, vpat(g.X(w.chartcuts()[0][0]), hy))
settle()
check(len(w.datageom.hides) == 1, "and again hides it")
menu(w.datageom.X(a), hy, False)
check(not w.charthides(*w.hideskey()) and not w.datageom.hides, "a right click on its handle forgets it")
menu(xa, ya, True)
QTest.mouseClick(vp, R, NO, vpat(xb, ya))
settle()
check(w.hiding is None and not w.datageom.hides and w.hidectx is None, "a right click while picking hides nothing")
shown(("d", day), 5)
check(not w.datageom.hides, "each chart has its own")
w.pending = {}
w.close()
# ---- m1 to m5 share their drawings both ways, the rest only down ----
saved = dict(w.pending)
w.pending = {w.drawkey(("d", day), 1): {"shapes": []}, w.drawkey(("d", day), 15): {"shapes": []}}
check((("d", day), 1) in w.sharedcharts("d", day, 5), "what is drawn on m1 shows on m5")
import dataview
check((("d", day), 1) in w.sharedcharts("d", day, 15), "on m15 the m1 chart shares too (only fibs, lines and notes, see goesup)")
check(dataview.goesup({"kind": "rect"}, 1, 5) and dataview.goesup({"kind": "rect"}, 1, 15)
	and not dataview.goesup({"kind": "circle"}, 1, 15)
	and dataview.goesup({"kind": "fib"}, 1, 60) and dataview.goesup({"kind": "rect"}, 60, 15),
	"boxes too, by their rules (Dec 27), not circles")
check((("d", day), 15) in w.sharedcharts("d", day, 5), "m15 shows on m5, as before")
check(all((("d", day), 1) in w.sharedcharts("d", day, t) for t in (2, 3, 4, 5)), "m1 shows on m2 to m5 (Francisco, Dec 25)")
check(dataview.reaches({"kind": "text"}, 1, 2) and not dataview.reaches({"kind": "text"}, 1, 5)
	and dataview.reaches({"kind": "rect"}, 1, 5) and dataview.reaches({"kind": "text"}, 15, 1),
	"a text box of m1 on m2, not on m5 (too big there); other shapes and those from above as before")
w.pending = saved
print("ALL OK")
