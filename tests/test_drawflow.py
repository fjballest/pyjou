#
# drawing in steps, as fibs: QT_QPA_PLATFORM=offscreen python3 tests/test_drawflow.py
# a click, then the second point with the shape following the mouse, a
# double click to extend it, the right button to drop it; the select tool
# after each one (Tab takes the tool again); the undo of an image kept when
# going to another one and back; the space bar shows the tools at the mouse
#
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import mainwin
from util import ocrworker
import sandbox
from util.drawbar import QuickBar

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

d = tempfile.mkdtemp()
for i, n in enumerate(["day261012.png", "day261013.png"]):
	img = QImage(1600, 900, QImage.Format.Format_RGB32)
	img.fill(QColor(240, 240 - 40 * i, 230))
	img.save(os.path.join(d, n))
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

app = QApplication(sys.argv)
w = mainwin.MainWindow(d)
w.resize(1500, 950)
w.show()
QTest.qWaitForWindowExposed(w)
v = w.view
vp = v.viewport()
NO = Qt.KeyboardModifier.NoModifier
L, R = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton
wait = QApplication.doubleClickInterval() + 100

def kinds():
	return [s.kind for s in v.shapes()]

def click(p, mods=NO):
	QTest.mouseClick(vp, L, mods, p)
	app.processEvents()

def dclick(p):
	"""a double click: a click, then the double click event"""
	click(p)
	QTest.mouseDClick(vp, L, NO, p)
	app.processEvents()

def sc(p):
	return v.mapToScene(p)

# a line: click, move (it follows), click
w.toolacts["line"].trigger()
click(QPoint(100, 100))
check(v.drawing is not None and v.drawstep == "p2", "a click starts a line")
QTest.mouseMove(vp, QPoint(300, 160))
app.processEvents()
l = v.drawing.line()
check(abs(v.drawing.mapToScene(l.p2()).x() - sc(QPoint(300, 160)).x()) < 1, "it follows the mouse")
click(QPoint(300, 160))
QTest.qWait(wait)
check(kinds() == ["line"] and v.drawing is None, "a second click ends it")
check(v.tool == "select" and w.toolacts["select"].isChecked(), "then the select tool")
line = v.shapes()[0]
check(not line.extend, "not extended")

# Tab takes the line tool again; a double click on the second point extends it
QTest.keyClick(v, Qt.Key.Key_Tab)
check(v.tool == "line" and w.toolacts["line"].isChecked(), "Tab takes the line tool again")
click(QPoint(100, 300))
QTest.mouseMove(vp, QPoint(250, 320))
dclick(QPoint(250, 320))
check(kinds() == ["line", "line"] and v.shapes()[1].extend and v.tool == "select", "a double click extends it")

# the right button drops it
QTest.keyClick(v, Qt.Key.Key_Tab)
click(QPoint(400, 400))
QTest.mouseMove(vp, QPoint(500, 450))
QTest.mouseClick(vp, R, NO, QPoint(500, 450))
app.processEvents()
check(kinds() == ["line", "line"] and v.drawing is None and v.tool == "line", "the right button drops it")
# shift keeps it level
click(QPoint(400, 400))
QTest.mouseMove(vp, QPoint(600, 420))
click(QPoint(600, 420), Qt.KeyboardModifier.ShiftModifier)
QTest.qWait(wait)
h = v.shapes()[-1].handles()
check(abs(h[0].y() - h[1].y()) < 0.1, "shift keeps it horizontal")
# Tab in a tool goes back to select
QTest.keyClick(v, Qt.Key.Key_Tab)
check(v.tool == "line", "Tab again: the line tool")
QTest.keyClick(v, Qt.Key.Key_Tab)
check(v.tool == "select", "and back to select")

# an arrow, extended on to the edge
w.toolacts["arrow"].trigger()
click(QPoint(200, 500))
QTest.mouseMove(vp, QPoint(300, 500))
dclick(QPoint(300, 500))
a = v.shapes()[-1]
check(a.kind == "arrow" and abs(a.handles()[1].x() - v.sceneRect().right()) < 1, "an arrow extended to the edge")

# an ellipse: its center, then a point on its edge
w.toolacts["circle"].trigger()
c, p = QPoint(700, 400), QPoint(780, 440)
click(c)
QTest.mouseMove(vp, p)
click(p)
QTest.qWait(wait)
e = v.shapes()[-1]
check(e.kind == "circle", "an ellipse drawn")
r = e.mapRectToScene(e.rect())
cc, pp = sc(c), sc(p)
check(abs(r.center().x() - cc.x()) < 1 and abs(r.center().y() - cc.y()) < 1, "centered at the first click")
rx, ry = r.width() / 2, r.height() / 2
on = ((pp.x() - cc.x()) / rx) ** 2 + ((pp.y() - cc.y()) / ry) ** 2
check(abs(on - 1) < 0.02 and abs(rx - ry) > 5, "through the second one, an ellipse")
check([v.mapFromScene(q) for q in e.handles()][0] == c, "its center is a handle")
QTest.keyClick(v, Qt.Key.Key_Tab)
click(c)
QTest.mouseMove(vp, p)
click(p, Qt.KeyboardModifier.ShiftModifier)
QTest.qWait(wait)
r = v.shapes()[-1].mapRectToScene(v.shapes()[-1].rect())
check(abs(r.width() - r.height()) < 0.1 and abs(r.width() / 2 - math.hypot(pp.x() - cc.x(), pp.y() - cc.y())) < 1,
	"shift: a circle")
# dragged, as before
QTest.keyClick(v, Qt.Key.Key_Tab)
QTest.mousePress(vp, L, NO, QPoint(900, 200))
for k in range(1, 6):
	QTest.mouseMove(vp, QPoint(900 + 10 * k, 200 + 6 * k))
QTest.mouseRelease(vp, L, NO, QPoint(950, 230))
app.processEvents()
check(v.shapes()[-1].kind == "circle" and v.tool == "select" and len(v.shapes()) == 7, "or a drag")

# a rectangle: a corner, then the opposite one; a double click to the right edge
w.toolacts["rect"].trigger()
click(QPoint(300, 250))
QTest.mouseMove(vp, QPoint(400, 330))
app.processEvents()
check(v.drawing is not None and v.drawing.rect().width() > 50, "the rectangle follows the mouse")
dclick(QPoint(400, 330))
b = v.shapes()[-1]
br = b.mapRectToScene(b.rect())
check(b.kind == "rect" and abs(br.right() - v.sceneRect().right()) < 1 and abs(br.left() - sc(QPoint(300, 250)).x()) < 1,
	"a double click takes it to the right edge")
n = len(v.shapes())

# the undo goes on after going to another image and back
steps = v.undo.count()
w.step(-1)
check(len(v.shapes()) == 0 and not v.undo.canUndo(), "another image, nothing to undo")
w.step(1)
check(len(v.shapes()) == n and v.undo.count() == steps and v.undo.canUndo(), "back: its undo is there")
v.undo.undo()
check(len(v.shapes()) == n - 1 and "rect" not in kinds(), "undo the rectangle drawn before")
v.undo.undo()
check(len(v.shapes()) == n - 2, "and the circle")
v.undo.redo()
v.undo.redo()
check(len(v.shapes()) == n and kinds()[-1] == "rect", "redo both")
for _ in range(steps):
	v.undo.undo()
check(kinds() == [] and not v.undo.canUndo(), "undo all of them")
for _ in range(steps):
	v.undo.redo()
check(len(v.shapes()) == n, "redo all of them")
# a change after undoing drops the redo
v.undo.undo()
w.toolacts["line"].trigger()
click(QPoint(100, 450))
QTest.mouseMove(vp, QPoint(200, 450))
click(QPoint(200, 450))
QTest.qWait(wait)
check(not v.undo.canRedo() and kinds()[-1] == "line", "a new drawing drops the redo")

# the space bar: the tools at the mouse, gone once one is picked
QTest.mouseMove(vp, QPoint(600, 300))
QTest.keyClick(vp, Qt.Key.Key_Space)
app.processEvents()
qb = w.drawbar.quickbar
check(isinstance(qb, QuickBar) and qb.isVisible(), "space shows the tools")
check(w.drawbar.isVisible() and w.drawbar.floating is None, "the bar stays as it was")
from PySide6.QtWidgets import QToolButton
for t in ("line", "rect", "fib"):
	qbtn, bbtn = qb.tools.widgetForAction(w.drawbar.toolacts[t]), w.drawbar.widgetForAction(w.drawbar.toolacts[t])
	check(isinstance(qbtn, QToolButton) and qbtn.toolButtonStyle() != Qt.ToolButtonStyle.ToolButtonTextOnly
		and qbtn.toolButtonStyle() == bbtn.toolButtonStyle() and not qbtn.icon().isNull(), f"{t}: the bar's icon")
w.drawbar.toolacts["rect"].trigger()
app.processEvents()
check(w.drawbar.quickbar is None and v.tool == "rect", "picking one takes it and hides them")
QTest.keyClick(vp, Qt.Key.Key_Space)
app.processEvents()
# the tools go once the menu the look was picked from is gone, not while
# it is closing (macOS left that menu stuck open, taken for a popup up,
# and the chart got no moves: Francisco, Jan 1)
during = []
menu = w.drawbar.toolacts["rect"].menu()
seen = lambda *_: during.append(w.drawbar.quickbar is not None and w.drawbar.quickbar.isVisible())
menu.triggered.connect(seen)
w.drawbar.shapeacts["rect"]["FVG"].trigger()
menu.triggered.disconnect(seen)
check(during == [True], "the tools still up while the menu's pick is handled")
app.processEvents()
check(w.drawbar.quickbar is None and v.tool == "rect" and v.rectpreset and v.rectpreset.get("label") == "FVG",
	"a look from a menu too")

# a look given to a drawing from its menu is the one of the next ones too
from PySide6.QtWidgets import QMenu
w.drawbar.setshape("rect", "Plain")
w.toolacts["rect"].trigger()
click(QPoint(500, 250))
QTest.mouseMove(vp, QPoint(560, 300))
app.processEvents()
click(QPoint(560, 300))
QTest.qWait(wait)
box = v.shapes()[-1]
check(box.kind == "rect" and not box.label, "a plain rectangle")
m = QMenu()
w.drawbar.presetmenu(m, "rect", [box])
next(a for a in m.actions() if a.text() == "IFVG+").trigger()
check(box.label == "IFVG+", "its menu makes it an IFVG+")
check(w.drawbar.shapeacts["rect"]["IFVG+"].isChecked(), "which is checked in the bar's menu")
QTest.keyClick(v, Qt.Key.Key_Tab)
click(QPoint(600, 250))
QTest.mouseMove(vp, QPoint(660, 300))
app.processEvents()
click(QPoint(660, 300))
QTest.qWait(wait)
check(v.shapes()[-1].label == "IFVG+" and box.label == "IFVG+", "the next rectangle is an IFVG+ too")
w.drawbar.shapeacts["rect"]["Plain"].trigger()
click(QPoint(700, 250))
QTest.mouseMove(vp, QPoint(760, 300))
app.processEvents()
click(QPoint(760, 300))
QTest.qWait(wait)
check(not v.shapes()[-1].label, "until the plain one is picked")
# drawings on top of each other: a click again picks the next one down
# (Francisco, Dec 25: a text label inside a fib)
from PySide6.QtCore import QRectF
from util.drawing import RectShape, TextShape
w.toolacts["select"].trigger()
for it in list(v.shapes()):
	v.scene().removeItem(it)
at = QPoint(700, 500)
q = sc(at)
low = RectShape(QRectF(q.x() - 120, q.y() - 60, 240, 120), "#2962ff", 2, fill="#2962ff")
top = RectShape(QRectF(q.x() - 40, q.y() - 30, 80, 60), "#e53935", 2, fill="#e53935")
v.additem(low)
v.additem(top)
top.setZValue(low.zValue() + 1)
QTest.qWait(wait)
click(at)
check(top.isSelected() and not low.isSelected(), "a click: the one on top")
QTest.qWait(wait)
click(at)
check(low.isSelected() and not top.isSelected(), "another there: the one under it")
QTest.qWait(wait)
click(at)
check(top.isSelected() and not low.isSelected(), "and again: round to the top")
QTest.mousePress(vp, L, NO, at)
QTest.mouseMove(vp, at + QPoint(40, 0))
QTest.mouseRelease(vp, L, NO, at + QPoint(40, 0))
app.processEvents()
check(top.isSelected() and not low.isSelected(), "a drag moves it, picks no other")
w.pending = {}
w.close()
print("ALL OK")
