# scrolls on a capture work as on a data chart: zoom at the center,
# stretch by the edges, scroll elsewhere; a double click by an edge undoes
# the stretch
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QColor, QWheelEvent
from PySide6.QtCore import QPoint, QPointF, Qt, QEvent
from PySide6.QtTest import QTest
import tempfile
app = QApplication([])
from util import viewer

def check(c, what):
	if not c:
		raise AssertionError(what)
	print("ok", what)

d = tempfile.mkdtemp()
p = os.path.join(d, "x.png")
img = QImage(1600, 1000, QImage.Format.Format_RGB32)
img.fill(QColor("white"))
img.save(p)
v = viewer.ImageView()
v.resize(800, 600)
v.show()
v.setimage(p)
app.processEvents()
v.fit()

def wheel(x, y, dy, mods=Qt.KeyboardModifier.NoModifier):
	at = QPointF(x, y)
	ev = QWheelEvent(at, QPointF(v.viewport().mapToGlobal(at.toPoint())), QPoint(0, dy), QPoint(0, dy),
		Qt.MouseButton.NoButton, mods, Qt.ScrollPhase.NoScrollPhase, False)
	v.wheelEvent(ev)

t = v.transform()
w, h = v.viewport().width(), v.viewport().height()
check(v.wheelzone(QPoint(w // 2, h // 2)) == "s" and v.wheelzone(QPoint(5, h // 2)) == "p"
	and v.wheelzone(QPoint(w // 2, 5)) == "t" and v.wheelzone(QPoint(w // 5, h // 2)) == "s", "the zones")
s0 = t.m11()
wheel(w // 2, h // 2, 120, Qt.KeyboardModifier.ShiftModifier)
t = v.transform()
check(t.m11() > s0 and abs(t.m11() - t.m22()) < 1e-9, "shift zooms in at the center")
wheel(5, h // 2, 120)
t = v.transform()
check(t.m22() > t.m11(), "the left edge stretches it up and down")
a = t.m11()
wheel(w // 2, h - 5, -120)
t = v.transform()
check(t.m11() < a, "the bottom edge sideways")
QTest.mouseDClick(v.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(5, h // 2))
t = v.transform()
check(abs(t.m11() - t.m22()) < 1e-9, "a double click by an edge: as tall as wide again")
def swheel(x, y, dy):
	at = QPointF(x, y)
	ev = QWheelEvent(at, QPointF(v.viewport().mapToGlobal(at.toPoint())), QPoint(0, 0), QPoint(dy, 0),
		Qt.MouseButton.NoButton, Qt.KeyboardModifier.ShiftModifier, Qt.ScrollPhase.NoScrollPhase, False)
	v.wheelEvent(ev)
v.fit()
v.zoom(3)
app.processEvents()
z = v.transform().m11()
p0 = v.mapToScene(QPoint(w // 5, h // 2))
swheel(w // 5, h // 2, 120)
p1 = v.mapToScene(QPoint(w // 5, h // 2))
check(v.transform().m11() > z and abs(v.transform().m11() - v.transform().m22()) < 1e-9, "with shift, a scroll anywhere zooms")
check((p1 - p0).manhattanLength() < 2, "around the mouse")
v.datalike = False
b = v.transform().m11()
wheel(w // 2, h // 2, 120)
check(v.transform().m11() == b, "off, the scrolls scroll")
v.fit()
check(abs(v.transform().m11() - v.transform().m22()) < 1e-9, "fit is unstretched")
