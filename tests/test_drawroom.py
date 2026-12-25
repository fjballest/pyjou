#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_drawroom.py
# drawings on a data chart draw nothing in the room right of its last
# candle (the margin, or the chart past its data when scrolled back) but
# boxes and lines extended right that start before it; indicators draw
# there as before (Francisco, Dec 25 2026)
#
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication, QGraphicsScene
app = QApplication.instance() or QApplication([])
from util.drawing import FibShape, LineShape, RectShape

W, H = 400, 300
PLOT = QRectF(10, 0, 380, 300)
ROOM = 300	# the room past the last candle starts here
PAST = 350	# an x well in it

def drawn(it, room=ROOM):
	sc = QGraphicsScene(QRectF(0, 0, W, H))
	it.plotfn = lambda: PLOT
	it.roomfn = lambda: room
	sc.addItem(it)
	img = QImage(W, H, QImage.Format.Format_RGB32)
	img.fill(QColor("white"))
	p = QPainter(img)
	sc.render(p, QRectF(0, 0, W, H), QRectF(0, 0, W, H))
	p.end()
	sc.removeItem(it)
	return img

def ink(img, x, y):
	return img.pixelColor(x, y) != QColor("white")

def line(x1, x2, y, extend=""):
	return LineShape(QPointF(x1, y), QPointF(x2, y), "#e53935", 4, extend=extend)

img = drawn(line(100, 380, 50))
check(ink(img, 200, 50) and not ink(img, PAST, 50), "a line from before it stops at it")
img = drawn(line(100, 150, 60, "after"))
check(ink(img, PAST, 60), "one extended right from before it goes on")
img = drawn(line(320, 330, 70, "after"))
check(not ink(img, PAST, 70), "but not one extended from inside it")
img = drawn(RectShape(QRectF(200, 100, 180, 40), "#2962ff", 2, fill="#2962ff"))
check(ink(img, PAST, 120), "a box from before it goes on into it")
img = drawn(RectShape(QRectF(320, 150, 60, 40), "#2962ff", 2, fill="#2962ff"))
check(not ink(img, PAST, 170), "one inside it isn't drawn")
img = drawn(line(100, 380, 50), room=None)
check(ink(img, PAST, 50), "without room (a capture, or candles to the edge), all of it")
img = drawn(line(100, 380, 50), room=500)
check(ink(img, PAST, 50), "and with the room off the plot")
fib = FibShape(QPointF(320, 200), QPointF(370, 260), [0, 1], "#2962ff", 2)
img = drawn(fib)
check(not any(ink(img, x, y) for x in range(ROOM + 2, W - 10) for y in range(195, 265)), "a fib in it: not drawn")
print("ALL OK")
