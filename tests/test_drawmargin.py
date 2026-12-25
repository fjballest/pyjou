#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_drawmargin.py
# what indicators draw stays out of the room right of the last candle
# (the margin), but for boxes and lines extended right that start before
# it (Francisco, Dec 25 2026: labels and boxes of bars ahead filled it)
#
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from datetime import datetime, timezone

import numpy as np

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
app = QGuiApplication.instance() or QGuiApplication([])
import pine
from pine import draw
from pine import runtime as R

N, TF = 50, 15

def bars():
	t0 = int(datetime(2026, 11, 2, 0, 0, tzinfo=timezone.utc).timestamp())
	t = np.arange(N) * TF * 60 + t0
	c = 100.0 + np.zeros(N)
	return R.Series(t * 1000, c, c + 1, c - 1, c, (t + TF * 60) * 1000, str(TF))

class Chart:
	"""a chart of the bars in hours from the first, linear, with margin
	hours of room after the last candle"""
	def __init__(self, t0, margin, room=0):
		self.t0s = t0
		self.L, self.T, self.pw, self.ph = 10, 10, 600, 300
		self.W, self.H = 700, 400
		self.unit, self.cw = 3600, TF / 60
		self.vt1 = N * self.cw
		self.margin = margin
		self.t0, self.t1 = 0.0, self.vt1 + margin + room	# room: times past the candles in view, no margin (scrolled back)
		self.top, self.bot = 160.0, 40.0
		self.cut = None

	def tx(self, s):
		return (s - self.t0s) / 3600

	def X(self, t):
		return self.L + (t - self.t0) / (self.t1 - self.t0) * self.pw

	def Y(self, p):
		return self.T + (self.top - p) / (self.top - self.bot) * self.ph

	def slot(self):
		return self.pw / (self.t1 - self.t0) * self.cw

SRC = """//@version=5
indicator("m", overlay=true)
if barstate.islast
	box.new(bar_index + 4, 150, bar_index + 20, 130, bgcolor=color.red, border_width=0)
	box.new(bar_index - 3, 125, bar_index + 12, 115, bgcolor=color.blue, border_width=0)
	line.new(bar_index - 3, 80, bar_index - 2, 80, extend=extend.right, color=color.green, width=4)
	line.new(bar_index - 3, 60, bar_index + 12, 60, color=color.orange, width=4)
	label.new(bar_index + 6, 140, "far", color=color.purple, style=label.style_label_center)
"""

S = bars()
r = pine.run(pine.Script(SRC.replace("\t", "    "), "m"), S, lambda k: None)
check(r.error is None and len(r.boxes) == 2 and len(r.lines) == 2 and len(r.labels) == 1, "the script draws: " + str(r.error))

check(draw.reach(r, TF) == S.t[-1] + 12 * TF * 60000, "the room asked for: the boxes from before it, not those of bars ahead")

def drawn(margin, room=0):
	g = Chart(int(S.t[0] / 1000), margin, room)
	img = QImage(g.W, g.H, QImage.Format.Format_RGB32)
	img.fill(QColor("white"))
	p = QPainter(img)
	draw.paint(p, g, r, TF)
	p.end()
	return g, img

def colorat(img, x, y):
	c = img.pixelColor(int(x), int(y))
	return c.red(), c.green(), c.blue()

def isred(c):
	return c[0] > 200 and c[1] < 100 and c[2] < 100

def edge(g):
	return draw.marginedge(g, draw.Mapper(g, S, TF))

for margin, room, how in ((4.0, 0, "a margin"), (0.0, 4.0, "scrolled back, no margin")):
	g, img = drawn(margin, room)
	past = edge(g) + 0.3 * (g.L + g.pw - edge(g))	# well inside the margin
	check(abs(edge(g) - g.X(g.vt1)) < 1e-9, how + ": the room starts after the last candle")
	check(colorat(img, past, g.Y(140)) == (255, 255, 255), "a box of bars ahead: not in the margin")
	check(colorat(img, past, g.Y(120))[2] > 200 and colorat(img, past, g.Y(120))[0] < 100, "a box from before it goes on into it")
	check(colorat(img, past, g.Y(80))[1] > 100 and colorat(img, past, g.Y(80))[0] < 100, "a line extended right from before it too")
	check(colorat(img, past, g.Y(60)) == (255, 255, 255), "a line not extended stops at it")
	check(colorat(img, edge(g) - 8, g.Y(60)) != (255, 255, 255), "drawn up to there")
	check(all(colorat(img, x, y) == (255, 255, 255) for x in range(int(edge(g)) + 1, g.L + g.pw)
		for y in range(int(g.Y(150)), int(g.Y(130)))), "nor a label of bars ahead")
g, img = drawn(0.0)
check(edge(g) == g.L + g.pw, "with no room past it, the edge of the plot")
print("ALL OK")
