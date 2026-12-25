#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_labeloff.py
# a drawing scrolled off the plot of a data chart takes its label with it
# (Francisco, Dec 25 2026: the labels of lines left of the view, EQHs and
# EQLs, stayed at its left edge, cut); one partly on keeps it on the plot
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
from PySide6.QtWidgets import QApplication, QGraphicsScene
app = QApplication.instance() or QApplication([])
from util.drawing import CircleShape, LineShape

PLOT = QRectF(18, 0, 382, 300)	# the plot, right of the price axis's room
sc = QGraphicsScene(QRectF(0, 0, 400, 300))

def line(x1, x2, align="right", plot=True):
	it = LineShape(QPointF(x1, 100), QPointF(x2, 100), "#2962ff", 1, label="EQHs", align=align)
	if plot:
		it.plotfn = lambda: PLOT
	sc.addItem(it)
	return it.labelrect()

r = line(-300, -100)
check(r.left() < -90, "a line left of the plot: its label past its end, off too: " + str(r))
r = line(-300, -100, "left")
check(r.right() < 0, "and aligned left: " + str(r))
r = line(-300, 100, "left")
check(r.left() == PLOT.left(), "a line partly on: its label on the plot, not under the axis: " + str(r))
r = line(500, 700, "left")
check(r.left() >= 500, "one right of it, off too: " + str(r))
r = line(380, 700, "right")
check(r.right() == PLOT.right(), "partly on at the right: by the edge: " + str(r))
r = line(-300, 100, "left", plot=False)
check(r.left() == 0, "no plot (a capture): on the image, as before: " + str(r))
c = CircleShape(QRectF(-200, 80, 50, 40), "#2962ff", 1, label="LIQ")
c.plotfn = lambda: PLOT
sc.addItem(c)
check(c.labelrect().right() < 0, "a circle off the plot too: " + str(c.labelrect()))
print("ALL OK")
