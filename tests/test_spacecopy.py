#
# space while placing a point, cmd-click copies:
# QT_QPA_PLATFORM=offscreen python3 tests/test_spacecopy.py
# space held while the second point of a line is placed, or a handle
# dragged, keeps it level or plumb with the other point (as shift) and
# shows no tools; cmd (control) and a drag on a drawing leaves a copy
# where let go, one undo step; a cmd-click with no drag copies nothing
#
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

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

d = tempfile.mkdtemp()
img = QImage(1600, 900, QImage.Format.Format_RGB32)
img.fill(QColor(240, 240, 230))
img.save(os.path.join(d, "day261012.png"))
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

app = QApplication(sys.argv)
w = mainwin.MainWindow(d)
w.resize(1500, 950)
w.show()
QTest.qWaitForWindowExposed(w)
v = w.view
vp = v.viewport()
NO = Qt.KeyboardModifier.NoModifier
CMD = Qt.KeyboardModifier.ControlModifier	# cmd on macOS
L = Qt.MouseButton.LeftButton
wait = QApplication.doubleClickInterval() + 100

def click(p, mods=NO):
	QTest.mouseClick(vp, L, mods, p)
	app.processEvents()

def move(p):
	QTest.mouseMove(vp, p)
	app.processEvents()

def ends(it):
	l = it.line()
	return it.mapToScene(l.p1()), it.mapToScene(l.p2())

def space(press):
	(QTest.keyPress if press else QTest.keyRelease)(vp, Qt.Key.Key_Space)
	app.processEvents()

# a line's second point with space held: level, no tools
w.toolacts["line"].trigger()
click(QPoint(100, 100))
move(QPoint(400, 130))
space(True)
check(w.drawbar.quickbar is None, "space while placing shows no tools")
a, b = ends(v.drawing)
check(abs(a.y() - b.y()) < 1e-6, "the point goes level with the first one")
move(QPoint(130, 400))
a, b = ends(v.drawing)
check(abs(a.x() - b.x()) < 1e-6, "or plumb, when it is more up or down")
click(QPoint(130, 400))
QTest.qWait(wait)
space(False)
line = v.shapes()[-1]
a, b = ends(line)
check(line.kind == "line" and abs(a.x() - b.x()) < 1e-6 and v.drawing is None, "drawn plumb")
check(not v.ingesture() and w.drawbar.quickbar is None, "let go: no tools")

# without space it follows the mouse
w.toolacts["line"].trigger()
click(QPoint(600, 100))
move(QPoint(800, 160))
a, b = ends(v.drawing)
check(abs(a.y() - b.y()) > 10, "without space it slants")
click(QPoint(800, 160))
QTest.qWait(wait)
slant = v.shapes()[-1]

# a handle dragged with space held
v.scene().clearSelection()
slant.setSelected(True)
app.processEvents()
end = v.mapFromScene(ends(slant)[1])
QTest.mousePress(vp, L, NO, end)
check(v.reshaping is not None, "a press on its end reshapes it")
move(end + QPoint(40, 30))
space(True)
a, b = ends(slant)
check(w.drawbar.quickbar is None and abs(a.y() - b.y()) < 1e-6, "space keeps the handle level")
QTest.mouseRelease(vp, L, NO, end + QPoint(40, 30))
app.processEvents()
space(False)
a, b = ends(slant)
check(abs(a.y() - b.y()) < 1e-6 and v.reshaping is None, "and it stays level")
v.undo.undo()
a, b = ends(slant)
check(abs(a.y() - b.y()) > 10, "one undo puts it back")

# space with nothing being placed: the tools, as before
move(QPoint(900, 500))
QTest.keyClick(vp, Qt.Key.Key_Space)
app.processEvents()
check(w.drawbar.quickbar is not None, "space otherwise shows the tools")
w.drawbar.quickbar.close()
app.processEvents()

# cmd and a drag: a copy where let go
n = len(v.shapes())
v.scene().clearSelection()
mid = v.mapFromScene((ends(line)[0] + ends(line)[1]) / 2)
was = ends(line)
QTest.mousePress(vp, L, CMD, mid)
app.processEvents()
for k in range(1, 6):
	move(mid + QPoint(40 * k, 0))
QTest.mouseRelease(vp, L, CMD, mid + QPoint(200, 0))
app.processEvents()
shapes = v.shapes()
c = shapes[-1]
check(len(shapes) == n + 1 and c is not line and c.kind == "line", "a copy is added")
check(ends(line) == was, "the original stays")
ca, cb = ends(c)
dx = v.mapToScene(mid + QPoint(200, 0)).x() - v.mapToScene(mid).x()
check(abs(ca.x() - was[0].x() - dx) < 1 and abs(ca.y() - was[0].y()) < 1, "the copy is where it was let go")
check(c.isSelected() and not line.isSelected(), "the copy is selected")
v.undo.undo()
check(len(v.shapes()) == n and line in v.shapes(), "one undo takes the copy away")
v.undo.redo()
check(len(v.shapes()) == n + 1, "redo puts it back")

# a cmd-click with no drag copies nothing; on no drawing it does nothing
click(mid, CMD)
check(len(v.shapes()) == n + 1 and v.copying is None, "a cmd-click alone copies nothing")
click(QPoint(1000, 700), CMD)
check(len(v.shapes()) == n + 1, "nor one off the drawings")

w.pending = {}
w.close()
print("ALL OK")
