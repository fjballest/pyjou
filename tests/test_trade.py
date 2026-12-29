# the trade position: drawn with three clicks, shown as it goes, the
# right button drops it; saved and read back; its prices on a data chart
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QColor
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
import tempfile
app = QApplication([])
from util import viewer, drawing

def check(c, what):
	if not c:
		raise AssertionError(what)
	print("ok", what)

d = tempfile.mkdtemp()
p = os.path.join(d, "x.png")
img = QImage(1000, 800, QImage.Format.Format_RGB32)
img.fill(QColor("white"))
img.save(p)
v = viewer.ImageView()
v.resize(1000, 800)
v.show()
v.setimage(p)
v.fit()
app.processEvents()
vp = v.viewport()
at = lambda x, y: v.mapFromScene(QPointF(x, y))
v.settool("trade")
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at(300, 400))
check(isinstance(v.drawing, drawing.TradeShape) and v.drawing.step == "stop", "a click at the entry starts it")
QTest.mouseMove(vp, at(500, 450))
check(abs(v.drawing.mapToScene(v.drawing.pts[1]).y() - 450) < 2, "the stop follows the mouse")
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at(500, 450))
check(v.drawing.step == "target", "a click sets the stop")
QTest.mouseMove(vp, at(600, 300))
check(abs(v.drawing.mapToScene(v.drawing.pts[2]).y() - 300) < 2 and v.drawing.dir() == 1, "the target follows it, a long")
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at(600, 300))
sh = [s for s in v.shapes() if s.kind == "trade"]
check(v.drawing is None and len(sh) == 1, "a click sets the target: drawn")
dd = v.drawingdata()
t = [s for s in dd["shapes"] if s["kind"] == "trade"][0]
check([round(x) for x in t["points"][0]] == [300, 400] and len(t["points"]) == 3, "saved with its points")
check(isinstance(drawing.fromdict(t), drawing.TradeShape), "and read back")
check(any("R 2.0" in x or "R 1.99" in x for x, _, _ in sh[0].tags()), "on a capture, the ratio of target to stop")
v.pricefn = lambda y: 1000 - y / 10
check(any(x.startswith("Target: +10.0") for x, _, _ in sh[0].tags()), "with prices, the points of its levels: " + str(sh[0].tags()))
# the right button drops one being drawn
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at(200, 200))
QTest.mouseMove(vp, at(250, 260))
QTest.mouseClick(vp, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, at(250, 260))
check(v.drawing is None and len([s for s in v.shapes() if s.kind == "trade"]) == 1, "the right button drops it")
v.undo.undo()
check(not [s for s in v.shapes() if s.kind == "trade"], "undo takes it away")
# a short, with an exit
s2 = drawing.TradeShape([QPointF(100, 300), QPointF(150, 250), QPointF(180, 400), QPointF(170, 380)], "Short #3")
check(s2.levelat(QPointF(120, 251), 4) == 1 and s2.levelat(QPointF(120, 280), 4) == 1 and s2.levelat(QPointF(120, 350), 4) == 2
	and s2.levelat(QPointF(120, 302), 4) == 0 and s2.levelat(QPointF(300, 280), 4) is None,
	"a drag on a level, or inside the stop or target zone, takes that level")
check(s2.dir() == -1 and s2.todict()["label"] == "Short #3" and len(s2.todict()["points"]) == 4, "a short with its exit")
