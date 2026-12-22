#
# headless tests of Edit ▸ Crop Panel and the gear's Scale and Crop Panel:
# QT_QPA_PLATFORM=offscreen python3 tests/test_crop.py
#
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

import journal
import mainwin
import sandbox
from util import ocrworker
from util.drawing import LineShape, TextShape
from util.viewer import movedrawing

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

# movedrawing moves every kind of shape
data = {"shapes": [{"kind": "rect", "rect": [10, 20, 30, 40]}, {"kind": "line", "p1": [1, 2], "p2": [3, 4]},
	{"kind": "text", "pos": [5, 6]}, {"kind": "trade", "points": [[7, 8], [9, 10]]}]}
m = movedrawing(data, -5, -2)["shapes"]
check(m[0]["rect"] == [5, 18, 30, 40] and m[1]["p1"] == [-4, 0] and m[1]["p2"] == [-2, 2]
	and m[2]["pos"] == [0, 4] and m[3]["points"] == [[2, 6], [4, 8]], "movedrawing moves every shape")
check(data["shapes"][0]["rect"] == [10, 20, 30, 40], "and leaves the data given as it was")

d = tempfile.mkdtemp()
for n in ("day261013.png", "day261014.png"):
	img = QImage(400, 200, QImage.Format.Format_RGB32)
	img.fill(QColor("white"))
	p = QPainter(img)
	p.fillRect(100, 50, 2, 2, QColor("red"))	# a mark at 100, 50
	p.end()
	img.save(os.path.join(d, n))
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])
app = QApplication.instance() or QApplication([])
w = mainwin.MainWindow(d)
w.resize(1200, 700)
w.show()
w.reveal(w.journal.find("day261014.png"))
app.processEvents()

tools = [a.text() for a in w.toolsmenu.actions()]
check(tools[0] == "S&wing Times…" and "Scale &Panel…" in tools and "Cro&p Panel…" in tools,
	f"the gear, with Swing Times, has Scale Panel and Crop Panel: {tools}")

v = w.view
v.realsize()
app.processEvents()
asked = []
QMessageBox.question = staticmethod(lambda *a, **k: (asked.append(a[2]), QMessageBox.StandardButton.Yes)[1])
def at(x, y):
	return v.mapFromScene(QPointF(x, y))
def drag(x0, y0, x1, y1):
	QTest.mousePress(v.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at(x0, y0))
	QTest.mouseMove(v.viewport(), at((x0 + x1) / 2, (y0 + y1) / 2))
	QTest.mouseMove(v.viewport(), at(x1, y1))
	QTest.mouseRelease(v.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at(x1, y1))
def wait():
	for _ in range(20):
		QTest.qWait(20)
		if v.cropper is None:
			break

v.additem(LineShape(QPointF(100, 50), QPointF(200, 50), "#ff0000", 2))
v.additem(TextShape(QPointF(300, 150), "note", "#000000", 12))
v.drawchanged.emit()
w.croppanel()
check(v.cropper is not None and "rectangle" in w.statusBar().currentMessage(), "cropping starts by asking for a rectangle")
drag(40, 20, 340, 170)
check(v.croprect().getRect() == (40, 20, 300, 150) and asked == [], f"a drag makes the rectangle: {v.croprect()}")
drag(340, 100, 360, 100)	# its right edge further
check(v.croprect().getRect() == (40, 20, 320, 150), f"dragging an edge changes it: {v.croprect()}")
drag(200, 100, 190, 90)	# inside: moved
check(v.croprect().getRect()[:2] == (30, 10), f"dragging inside moves it: {v.croprect()}")
drag(190, 90, 210, 110)	# and back, further: 50, 30
v.setFocus()
QTest.keyClick(v, Qt.Key.Key_Return)
wait()
check(asked and "replace day261014.png" in asked[0], f"Return asks before replacing: {asked}")
img = QImage(journal.capturepath(d, "day261014.png"))
check((img.width(), img.height()) == (320, 150), f"the image is cut to the rectangle: {img.width()}x{img.height()}")
check(img.pixelColor(50, 20) == QColor("red"), "what was at 100, 50 is at 50, 20")
saved = {sh.get("kind"): sh for sh in w.journal.readdrawing(w.journal.find("day261014.png"))["shapes"]}
check(saved["line"]["p1"] == [50, 20] and saved["text"]["pos"] == [250, 120], f"the drawings move with it: {saved}")
check(v.cropper is None and v.pixitem.pixmap().width() == 320, "cropping ends, showing the image cut")

# saying no keeps the file; a click alone, or Esc, does nothing
before = open(journal.capturepath(d, "day261013.png"), "rb").read()
w.reveal(w.journal.find("day261013.png"))
app.processEvents()
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.No)
w.croppanel()
drag(10, 10, 100, 100)
QTest.mouseDClick(v.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at(50, 50))
wait()
check(open(journal.capturepath(d, "day261013.png"), "rb").read() == before and v.cropper is None, "no: the file stays")
w.croppanel()
QTest.mouseClick(v.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at(50, 50))
check(v.cropper["rect"] is None, "a click is no rectangle")
QTest.keyClick(v, Qt.Key.Key_Return)
check(v.cropper is None, "Return with none just ends")
w.croppanel()
drag(10, 10, 100, 100)
QTest.keyClick(v, Qt.Key.Key_Escape)
check(v.cropper is None and open(journal.capturepath(d, "day261013.png"), "rb").read() == before, "Esc cancels")
print("ALL OK")
