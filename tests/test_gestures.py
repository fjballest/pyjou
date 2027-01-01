#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_gestures.py
# The mouse works in gestures (util/gesture.py): a press starts one, and
# it gets every event and key of its window till it is done. Here with
# events as a real mouse and keyboard send them: the shift key pressed and
# let go, moves with modifiers, the chart drawn again meanwhile, moves
# into another chart. A session as Francisco works: drawing on an m1
# chart with a graph in a graph, and in the H1 and H4 panes of a multi-TF
# window of the same journal.
#
import faulthandler
faulthandler.dump_traceback_later(150, exit=True)
import os
import sys
import tempfile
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

from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
import sandbox
import m15
import mainwin
import query
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, Qt
from PySide6.QtWidgets import QLineEdit
from PySide6.QtGui import QKeyEvent, QMouseEvent, QWheelEvent
from PySide6.QtTest import QTest
from util import gesture

# a journal of 10 trading days of m1 candles (m15 made from them)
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

E = QEvent.Type
L, R, NB = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton, Qt.MouseButton.NoButton
NO, SH = Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ShiftModifier
WAIT = QApplication.doubleClickInterval() + 100

def mouse(w, t, pos, button=NB, held=NB, mods=NO):
	"""a mouse event at pos of widget w, as Qt sends them"""
	app.sendEvent(w, QMouseEvent(t, QPointF(pos), QPointF(w.mapToGlobal(pos)), button, held, mods))

def click(w, pos, mods=NO, button=L):
	mouse(w, E.MouseButtonPress, pos, button, button, mods)
	mouse(w, E.MouseButtonRelease, pos, button, NB, mods)
	app.processEvents()

def moves(w, a, b, mods=NO, n=8):
	for i in range(1, n + 1):
		mouse(w, E.MouseMove, a + (b - a) * (i / n), NB, NB, mods)
	app.processEvents()

def key(t, k, mods=NO, to=None):
	"""a key, to the widget with the focus (as Qt sends it), whatever it is"""
	to = to or QApplication.focusWidget() or app.activeWindow()
	app.sendEvent(to, QKeyEvent(t, k, mods))

def settle(n=15):
	for _ in range(n):
		QTest.qWait(50)

def lines(v):
	return [s for s in v.shapes() if s.kind == "line"]

# the big m1 window, with an h1 graph in a graph
mainwin.recentjournals = lambda: [J]
w = mainwin.MainWindow(J)
w.resize(1500, 900)
w.show()
w.setdatamode(True)
last = ("d", m15.Data.daydate(days[-1]))
w.pickdata(last, force=True)
w.setdatatf(1)
settle()
vp = w.view.viewport()
ins = w.mkinset(QRect(vp.width() - 520, 40, 480, 380), 60)
settle()
check(w.insetwins() == [ins], "an h1 graph on the m1 chart")

# a line on the m1 chart, from a click to a shift-click, the chart drawn
# again in between (as when its indicators come back)
v, g = w.view, w.datageom
a = v.mapFromScene(QPointF(g.L + g.pw * 0.2, g.T + g.ph * 0.5))
b = a + QPoint(160, 25)
v.settool("line")
click(vp, a)
check(v.ingesture() and v.drawstep == "p2", "a click: the first point")
key(E.KeyPress, Qt.Key.Key_Shift, SH)
moves(vp, a, b, SH)
w.showdata(w.datakey, force=True)	# drawn again meanwhile: once the line is done
check(v.drawing is not None, "the line stays while the chart is to be drawn again")
click(vp, b, SH)
key(E.KeyRelease, Qt.Key.Key_Shift)
QTest.qWait(WAIT)
settle(4)
ls = lines(v)
check(len(ls) == 1 and not v.ingesture(), "a shift-click: the second point")
h = ls[0].handles()
check(abs(h[0].y() - h[1].y()) < 0.5 and abs(h[0].x() - h[1].x()) > 50, "kept level by shift")

# the wheel on the graph in a graph scrolls it, not the chart under it
iv, ivp = ins.view, ins.view.viewport()
before, ibefore = w.datageom.view(), ins.datageom.view()
c = ivp.rect().center()
for _ in range(3):
	app.sendEvent(ivp, QWheelEvent(QPointF(c), QPointF(ivp.mapToGlobal(c)), QPoint(0, 0), QPoint(0, 120), NB, NO,
		Qt.ScrollPhase.NoScrollPhase, False))
	app.processEvents()
settle(6)
check(w.datageom.view() == before, "the m1 chart stays where it was")
check(ins.datageom.view() != ibefore, "the h1 graph zoomed")

# a line drawn on the graph in a graph, space held for level
ig = ins.datageom
ia = iv.mapFromScene(QPointF(ig.L + ig.pw * 0.3, ig.T + ig.ph * 0.4))
ib = ia + QPoint(120, 30)
iv.settool("line")
click(ivp, ia)
key(E.KeyPress, Qt.Key.Key_Space)	# to whatever has the focus: the gesture takes it
moves(ivp, ia, ib)
click(ivp, ib)
key(E.KeyRelease, Qt.Key.Key_Space)
QTest.qWait(WAIT)
settle(4)
il = lines(iv)
check(len(il) == 1 and len(lines(v)) == 1, "a line on the h1 graph, none more on the m1 chart")
h = il[0].handles()
check(abs(h[0].y() - h[1].y()) < 0.5, "kept level by space")

# the multi-TF window: a CE fib in its H1 pane, clicks with a wobble
m = mainwin.MainWindow(J)
mainwin.windows.append(m)
m.resize(1500, 900)
m.show()
m.setdatamode(True)
m.pickdata(last, force=True)
m.setmultitf(True)
settle(30)
h1 = next(p for p in m.panes.values() if p.datatf == 60)
h4 = next(p for p in m.panes.values() if p.datatf == 240)
v1, vp1, g1 = h1.view, h1.view.viewport(), h1.datageom
p1 = v1.mapFromScene(QPointF(g1.L + g1.pw * 0.3, g1.T + g1.ph * 0.3))
p2 = p1 + QPoint(140, 90)
v1.setmagnet(True)
v1.settool("fib")
mouse(vp1, E.MouseButtonPress, p1, L, L)
mouse(vp1, E.MouseMove, p1 + QPoint(1, 1), NB, L)
mouse(vp1, E.MouseButtonRelease, p1 + QPoint(1, 1), L)
check(v1.drawstep == "p2", "a fib: a click with a wobble is its first point")
moves(vp1, p1, p2)
h1.showdata(h1.datakey, force=True)
click(vp1, p2)
check(v1.drawstep == "right", "the second point, though the pane was to be drawn again")
moves(vp1, p2, p2 + QPoint(80, 0))
click(vp1, p2 + QPoint(80, 0))
QTest.qWait(WAIT)
settle(4)
check([s.kind for s in v1.shapes()].count("fib") == 1 and not v1.ingesture(), "the fib is drawn")

# a line in H1 whose second point is clicked over the H4 pane: it stays
# H1's, at its edge; H4 starts nothing and no pane is joined
joined = list(m.joinsel)
n1, n4 = len(lines(v1)), len(h4.view.shapes())	# the m1 line shows on H1 too
v1.settool("line")
q = v1.mapFromScene(QPointF(g1.L + g1.pw * 0.5, g1.T + g1.ph * 0.6))
click(vp1, q)
vp4 = h4.view.viewport()
o = vp4.rect().center()
moves(vp4, o - QPoint(40, 0), o, SH)
click(vp4, o, SH)
QTest.qWait(WAIT)
settle(4)
check(len(lines(v1)) == n1 + 1 and len(h4.view.shapes()) == n4, "the line is H1's, none on H4")
check(m.joinsel == joined, "no pane joined by that shift-click")

# Esc drops a drawing, the right button too, with no menu
v1.settool("line")
click(vp1, q)
key(E.KeyPress, Qt.Key.Key_Escape)
check(v1.drawing is None and not v1.ingesture() and len(lines(v1)) == n1 + 1, "Esc drops it")
v1.settool("line")
click(vp1, q)
moves(vp1, q, q + QPoint(50, 50))
click(vp1, q + QPoint(50, 50), button=R)
check(v1.drawing is None and not gesture.router().active() and len(lines(v1)) == n1 + 1, "the right button drops it")

# on the select tool, a shift-click off the drawings still joins panes
v1.settool("select")
click(vp1, v1.mapFromScene(QPointF(g1.L + g1.pw * 0.8, g1.T + g1.ph * 0.9)))
click(vp4, vp4.rect().center() + QPoint(0, 100), SH)
check(set(m.joinsel) == {h1, h4}, "a shift-click joins H4 to H1")

# the m1 window active, its chart with the focus, the mouse on the H4 pane
# of the other window: space shows H4's tools, that window is made the
# active one, the tool picked is H4's and the m1 chart keeps its own;
# the line is drawn on H4 (Francisco, Jan 1: the m1 chart took the tool)
from PySide6.QtGui import QCursor
from util.viewer import viewat
m.move(0, 0)
w.move(1000, 0)	# off the screen (800 wide headless): the mouse isn't on it
w.activateWindow()
QTest.qWaitForWindowActive(w)
v.setFocus()
v.settool("select")
h4.view.settool("select")
settle(2)
g4, vp4 = h4.datageom, h4.view.viewport()
o = h4.view.mapFromScene(QPointF(g4.L + g4.pw * 0.4, g4.T + g4.ph * 0.4))
check(vp4.mapToGlobal(o).x() < 790, "a point of H4 on the screen")
QCursor.setPos(vp4.mapToGlobal(o))
settle(2)
check(viewat(QCursor.pos()) is h4.view, "the view under the mouse is H4's, the m1 window active")
key(E.KeyPress, Qt.Key.Key_Space)
key(E.KeyRelease, Qt.Key.Key_Space)
settle(2)
check(h4.drawbar.quickbar is not None and w.drawbar.quickbar is None, "space: H4's tools, not the m1 chart's")
h4.drawbar.toolacts["line"].trigger()
settle(2)
check(m.isActiveWindow() and h4.view.hasFocus(), "its window active, H4 with the focus")
check(h4.view.tool == "line" and v.tool == "select", "the line tool is H4's; the m1 chart keeps the select tool")
n4 = len(lines(h4.view))
click(vp4, o)
moves(vp4, o, o + QPoint(60, 20))
check(h4.view.drawing is not None, "moving after the first click: the line shows")
def natives(view):
	w, l = view.viewport(), []
	while not w.isWindow():
		if w.internalWinId():
			l.append(type(w).__name__)
		w = w.parentWidget()
	return l
check(natives(h4.view) == [], f"no native widget between H4 and its window (macOS drops its small repaints): {natives(h4.view)}")
click(vp4, o + QPoint(60, 20))
QTest.qWait(WAIT)
settle(4)
check(len(lines(h4.view)) == n4 + 1 and not gesture.router().active(), "the second click: a line on H4")
check(v.tool == "select" and v.drawing is None, "the m1 chart draws nothing")

# a menu gone that macOS keeps as the app's popup (the space tools'
# EQHs, Francisco, Jan 1): the line still follows the mouse after the
# first click, not only at the second one
from PySide6.QtWidgets import QMenu
stuck = QMenu()
popup = QApplication.activePopupWidget
QApplication.activePopupWidget = staticmethod(lambda: stuck)
h4.view.settool("line")
n4 = len(lines(h4.view))
click(vp4, o)
moves(vp4, o, o + QPoint(60, 20))
d = h4.view.drawing
end = d is not None and h4.view.mapFromScene(d.mapToScene(d.line().p2()))
check(d is not None and abs(end.x() - (o.x() + 60)) <= 2, f"a popup up before the press: the line follows the mouse ({end})")
click(vp4, o + QPoint(60, 20))
QTest.qWait(WAIT)
settle(4)
QApplication.activePopupWidget = popup
check(len(lines(h4.view)) == n4 + 1, "and the second click ends it")

# the chart getting the input has a thin border: H4 now, not the m1
# chart, nor the other panes (Francisco, Jan 1)
check(h4.view.inputframe and h4.view.getsinput(), "H4 gets the input")
check(not v.getsinput() and not h1.view.getsinput(), "the m1 chart and H1 don't")
def edge(view):
	"""the color of the middle of the left edge of view's viewport"""
	img = view.viewport().grab().toImage()
	return img.pixelColor(0, img.height() // 2)
on, off = edge(h4.view), edge(h1.view)
check(on != off and on.blue() > on.red(), f"H4 has a blue border, H1 none: {on.name()} {off.name()}")
click(vp1, vp1.rect().center() + QPoint(0, 120))
settle(2)
check(h1.view.getsinput() and not h4.view.getsinput(), "a click on H1: H1 gets it")
check(edge(h1.view) != off and edge(h4.view) == off, "the border went to H1")

# point to type, as acme (Francisco, Jan 1): one current chart, the one
# pointed at; no click needed. Moving over H4 makes it the one with the
# focus, the pane selected and the one with the border; back on H1, H1
m.activateWindow()
QTest.qWaitForWindowActive(m)
vp1 = h1.view.viewport()
c1 = QPoint(vp1.width() // 2, vp1.height() // 2)
moves(vp4, o, o + QPoint(5, 5))
check(h4.view.hasFocus() and m.selected is h4 and h4.view.getsinput(), "pointed at, no click: H4 is the current chart")
moves(vp1, c1, c1 + QPoint(5, 5))
check(h1.view.hasFocus() and m.selected is h1 and not h4.view.getsinput(), "then H1, the border with it")
check(m.frames[h1].styleSheet() == m.frames[h4].styleSheet(), "the frame of the pane selected is as the others': the border marks it")
# a box being typed in keeps the keys
box = next(b for b in m.findChildren(QLineEdit) if b.isVisible())
box.setFocus()
moves(vp4, o, o + QPoint(5, 5))
check(box.hasFocus() and m.selected is h1, "a box typed in keeps the focus when the mouse goes over a chart")
# a key typed with the mouse on H4 of the other window goes to H4, as space does
w.activateWindow()
QTest.qWaitForWindowActive(w)
v.setFocus()
QCursor.setPos(vp4.mapToGlobal(o))
settle(2)
got = []
class KeySpy(QObject):
	def eventFilter(self, obj, ev):
		if ev.type() == E.KeyPress:
			got.append(ev.key())
		return False
spy = KeySpy()
h4.view.installEventFilter(spy)
key(E.KeyPress, Qt.Key.Key_Escape)
settle(2)
check(m.isActiveWindow() and h4.view.hasFocus() and got == [Qt.Key.Key_Escape], f"a key with the mouse on H4 of the other window: that window active, H4 gets it {got}")
print("ALL OK")
os._exit(0)
