#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_labels.py
# text boxes of the data charts (Francisco, Dec 27): shown clear of the
# candles, near where they were put, kept where they were; a text box
# can be a note for drawings, swings and spans of candles (Note for… in
# its context menu, picked with the red cross), and then shows on higher
# time frames while all of those do there.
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

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt
from PySide6.QtWidgets import QApplication, QMenu
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import sandbox  # noqa: F401 (settings and sockets of its own)
import dataview
import labels
from util import viewer
from util.drawing import LineShape, RectShape, TextShape

def settle():
	for _ in range(10):
		app.processEvents()
		time.sleep(0.02)

# ---- clearat: the nearest place that hides no candle ----
boxes = (np.array([0.0, 10, 20]), np.array([8.0, 18, 28]), np.array([40.0, 30, 50]), np.array([60.0, 70, 80]))
plot = (0, 0, 200, 200)
check(labels.clearat((40, 0, 20, 10), boxes, plot) == (40, 0), "clear already: where it was")
x, y = labels.clearat((0, 35, 20, 10), boxes, plot)
check(y + 10 + labels.CLEARPAD <= 40 or y >= 70 + labels.CLEARPAD or x > 28, "on candles: moved off them " + str((x, y)))
check(abs(x) + abs(y - 35) <= labels.CLEARREACH, "and not far")
x, y = labels.clearat((0, 35, 20, 10), boxes, (0, 25, 200, 60))
check(y >= 25 and y + 10 <= 85, "inside the plot " + str((x, y)))

# ---- a day of m1: up to a high at candle 60, down to a low at 100, up after ----
DAY = date(2026, 12, 1)
START = int(m15.daystart([m15.Data.dayn(DAY)])[0]) + 9 * 3600	# a part of the day, from 03:00 New York
rows = []
for k in range(150):
	p = 1000 + k if k <= 60 else 1060 - (k - 60) * 2 if k <= 100 else 980 + (k - 100)
	rows.append((START + 60 * k, p, p + 1, p - 1, p))
j, src = tempfile.mkdtemp(), tempfile.mkdtemp()
path = os.path.join(src, "MNQ.m1.csv")
with open(path, "w") as f:
	f.write("time,open,high,low,close\n")
	for r in rows:
		f.write("%d,%g,%g,%g,%g\n" % r)
m15.importfile(j, path)

w = mainwin.MainWindow(j)
w.resize(1500, 850)
w.show()
w.setdatamode(True)
v = w.view
key = ("d", DAY)

def shown(tf):
	w.datatf = tf
	w.pickdata(key)
	w.datastudy = None
	w.showdata(key, force=True)
	settle()
	return w.datageom

def add(it):
	v.additem(it)
	v.pushadd(it)
	settle()
	return it

def texts():
	return [x for x in v.shapes() if isinstance(x, TextShape)]

def hides(g, r):
	"""whether scene rect r hides a candle of the chart of g"""
	left, right, top, bot = labels.candleboxes(g)
	return bool(((right > r.left()) & (left < r.right()) & (top < r.bottom()) & (bot > r.top())).any())

# ---- a text box put on the candles shows clear of them, kept where it was ----
g = shown(1)
check(g is not None and g.ok, "an m1 chart")
k = 30
x, y = g.X((rows[k][0] + m15.nyoffset(rows[k][0]) - g.bars[5]) / g.unit), g.Y(rows[k][1])
t = add(TextShape(QPointF(x - 20, y - 10), "here", "#000000", 14))
name = w.drawkey(key, 1)
kept = w.pending[name]["shapes"][0]
check(hides(g, t.sceneBoundingRect()), "drawn on the candles")
g = shown(1)
t = texts()[0]
check(not hides(g, t.sceneBoundingRect()), "shown again: clear of them")
check((t.scenePos() - QPointF(x - 20, y - 10)).manhattanLength() <= 2 * labels.CLEARREACH, "near where it was")
check(w.pending[name]["shapes"][0]["pos"] == kept["pos"], "kept where it was put")
back = dataview.keptas(w.tocanon(v.drawingdata()), g.unzoomed())["shapes"][0]["pos"]
check(np.allclose(back, kept["pos"], atol=1), "as kept, from the chart, it is where it was put")

# ---- Note for…: the cross is red while points are wanted ----
v.settool("line")
check(v.viewport().cursor().shape() == Qt.CursorShape.BitmapCursor, "drawing a line: the red cross")
v.settool("select")
check(v.viewport().cursor().shape() != Qt.CursorShape.BitmapCursor, "selecting: not")
m = QMenu()
w.notemenu(m, t)
check([a.text() for a in m.actions() if a.text()] == ["Note for…"], "a text box's menu has Note for…")
got = []
v.startpick(lambda *a: got.append(a))
check(v.viewport().cursor().shape() == Qt.CursorShape.BitmapCursor, "picking: the red cross")
v.endpick(False)
settle()
check(not got and v.picker is None, "Esc: nothing picked")

# a line over the high, the swing high, and a span of candles
xh = g.X((rows[60][0] + m15.nyoffset(rows[60][0]) - g.bars[5]) / g.unit + g.cw / 2)
line = add(LineShape(QPointF(g.X(g.tx(rows[40][0])), g.Y(1041)), QPointF(xh, g.Y(1061)), "#2962ff", 2))
v.startpick(lambda *a: got.append(a))
v.pickat(v.mapFromScene(line.sceneBoundingRect().center()))
v.picker["points"].append(QPointF(xh, g.Y(1061)))
v.picker["spans"].append((g.X(g.tx(rows[70][0])), g.X(g.tx(rows[90][0]))))
v.endpick(True)
settle()
check(len(got) == 1 and got[0][0] == [line], "picked the line, a point and a span")
m = QMenu()
w.notemenu(m, line)
check([a.text() for a in m.actions() if a.text()] == ["Note for…"], "a line can be a note too, as an EQHs level (Dec 27)")
m = QMenu()
w.notemenu(m, add(RectShape(QRectF(g.X(g.tx(rows[10][0])), g.Y(1030), 40, 20), "#2962ff", 2)))
check([a.text() for a in m.actions() if a.text()] == ["Note for…"], "and a box")
v.undo.undo()	# the box
settle()
w.setnote(t, *got[0])
settle()
note = t.note
check([next(iter(n)) for n in note] == ["nid", "swing", "span"], "a note for them: " + str(note))
check(note[1]["swing"][1:] == [1061.0, "high", 1], "the swing high of m1")
check(labels.notetext(note) == "1 drawing, 1 swing, 1 span", "said in words: " + labels.notetext(note))
saved = w.pending[name]["shapes"]
check(any(sh.get("note") == note for sh in saved) and any(sh.get("nid") == line.nid for sh in saved), "kept, and the line's id")

# ---- on higher time frames: while what it is for shows there ----
check(not labels.shownote({"note": [{"nid": "gone"}]}, g, set()), "a note for a drawing not shown doesn't show")
owner = w.drawkey(("d", DAY), 1)
check(w.notesshown([{"kind": "line", "note": [{"nid": "gone"}], "owner": owner},
	{"kind": "rect", "note": [{"nid": "gone"}], "owner": owner}, {"kind": "line", "owner": owner}], g, 5) == [False, False, True],
	"nor does a line or box that is a note, on a higher time frame; a plain line by its own rules")
check(not dataview.reaches({"kind": "text"}, 1, 5), "a plain m1 text box doesn't show on m5")
g = shown(5)
check(len(texts()) == 1, "the note does, its line, swing and span shown there")
check(not hides(g, texts()[0].sceneBoundingRect()), "clear of the candles there too")
g = shown(1)
v.undo.undo()	# not a note
settle()
check(not getattr(texts()[0], "note", None), "undone")
v.undo.redo()
settle()
check(texts()[0].note == note, "redone")
# a swing that is not one on m5
t = texts()[0]
w.setnote(t, [], [QPointF(g.X(g.tx(rows[30][0]) + g.cw / 2), g.Y(rows[30][2]))], [])
settle()
check(t.note[0]["swing"][2] == "high", "a high on the way up")
check(not labels.shownote({"note": t.note}, dataview.Geom(w.data, "d", DAY, 5, w.getlow()), set()), "not a swing on m5")
g = shown(5)
check(not texts(), "so the note doesn't show there")
g = shown(1)
check(len(texts()) == 1, "on its own chart it always does")
# a span of two m1 candles: one m5 candle
w.setnote(texts()[0], [], [], [(g.X(g.tx(rows[70][0])), g.X(g.tx(rows[71][0])))])
settle()
g = shown(5)
check(not texts(), "a span of under three candles there: not shown")

# ---- picking, Francisco's Dec 27 bugs: a drag picks candles, it doesn't
# move the chart; clicks at the same place go round what is there
from PySide6.QtCore import QEvent
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
g = shown(1)
w.setdataview((g.top, g.bot, g.t0 + (g.vt1 - g.t0) * 0.1, g.vt1 - (g.vt1 - g.t0) * 0.1))
settle()
g = w.datageom
was = (g.t0, g.vt1)
a = v.mapFromScene(QPointF(g.X(g.tx(rows[70][0])), g.Y(990)))
b = a + QPoint(120, 0)
v.startpick(lambda *x: got.append(x))
vp = v.viewport()
QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, a)
for k in range(1, 7):	# QTest.mouseMove says no button is down
	q = QPointF(a + QPoint(20 * k, 0))
	QApplication.sendEvent(vp, QMouseEvent(QEvent.Type.MouseMove, q, QPointF(vp.mapToGlobal(q.toPoint())),
		Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
	settle()
QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, b)
settle()
g = w.datageom
check(len(v.picker["spans"]) == 1 and (g.t0, g.vt1) == was, "a drag while picking: a span, the chart stays")
v.endpick(False)
settle()
mid = QPointF(g.X(g.tx(rows[120][0])), g.Y(1000))
l1 = add(LineShape(mid - QPointF(60, 30), mid + QPointF(60, 30), "#2962ff", 2))
l2 = add(LineShape(mid - QPointF(60, -30), mid + QPointF(60, -30), "#e53935", 2))
at = v.mapFromScene(mid)
v.startpick(lambda *x: got.append(x))
steps = []
for _ in range(5):
	v.pickat(at)
	pk = v.picker
	steps.append((len(pk["items"]), len(pk["points"])))
check(set(v.picker["items"]) <= {l1, l2} and steps[:4] == [(1, 0), (1, 0), (0, 1), (0, 0)],
	"clicks there go round: a line, the other, the point, none " + str(steps))
first = v.picker["items"][0]	# the 5th click: round again
v.pickat(at)
check(v.picker["items"] == [l1 if first is l2 else l2], "and the other line again")
v.endpick(False)
settle()

# a point a candle off its swing still finds it
gp = dataview.Geom(w.data, "d", DAY, 1, w.getlow())
check(gp.swingat(rows[61][0], rows[60][2]) == "high", "a candle after the high: still the swing high")
check(gp.swingat(rows[63][0], rows[60][2]) is None, "three after: not")

print("ALL OK")
