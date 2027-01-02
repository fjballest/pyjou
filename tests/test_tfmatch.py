#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_tfmatch.py
# drawings matched across time frames (Francisco, Dec 27): a point is a
# swing of a chart only at the high (low) of a candle not under (over)
# its neighbours'; the magnet puts a point of a higher time frame on the
# first m1 candle making that price; fibs of a lower time frame show on a
# higher one only when their points are swings there too; in the multi-TF
# view a drawing shows on the pane of its time frame, or the nearest.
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

from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import m15
import sandbox  # noqa: F401 (settings and sockets of its own)
import dataview
import mainwin
import multitf
from util.drawing import LineShape

DAY = date(2026, 12, 1)	# a Tuesday
START = int(m15.daystart([m15.Data.dayn(DAY)])[0])
N = 60	# m1 candles: twelve of m5

def m1rows():
	"""m1 candles going up to a high at m1 candle 27 (the 3rd of m5
	candle 5, made again at 28), then down to a low at 44, up after"""
	rows = []
	for k in range(N):
		if k <= 27:
			p = 1000 + k
		elif k <= 44:
			p = 1027 - (k - 27) * 1.5
		else:
			p = 1001.5 + (k - 44)
		hi = p + 1
		if k == 28:
			hi = 1028	# the same high again, later
		rows.append((START + 60 * k, p, hi, p - 1, p))
	return rows

def journal(rows):
	j, src = tempfile.mkdtemp(), tempfile.mkdtemp()
	path = os.path.join(src, "MNQ.m1.csv")
	with open(path, "w") as f:
		f.write("time,open,high,low,close\n")
		for r in rows:
			f.write("%d,%g,%g,%g,%g\n" % r)
	m15.importfile(j, path)
	m15.writerows(os.path.join(j, m15.filename("MNQ", rows[0][0], 15)), m15.resample(np.array(rows, dtype=float), 15))
	return j

j = journal(m1rows())
low = m15.Data(j, 1)
g1 = dataview.Geom(low, "d", DAY, 1, low)
g5 = dataview.Geom(low, "d", DAY, 5, low)
check(g5.shownbars() == N // 5, "twelve m5 candles")

# ---- swings
top = START + 60 * 27 + 30
BOTTOM = START + 60 * 44 + 30
check(dataview.isswing(g1, top, 1028, "high"), "the m1 high is a swing high on m1")
check(dataview.isswing(g5, top, 1028, "high"), "and on m5")
check(not dataview.isswing(g5, top, 1028, "low"), "not a low")
check(not dataview.isswing(g5, START + 60 * 12, 1013, "high"), "a high on the way up is not one on m5")
check(not dataview.isswing(g1, START + 60 * 12, 1013, "high"), "nor on m1")
check(dataview.isswing(g5, BOTTOM, 1000.5, "low"), "the low is a swing low on m5")
check(not dataview.isswing(g5, BOTTOM, 1010, "low"), "but not at another price")
check(g5.swingat(START - 3600, 1000) is None, "no candle there: no swing")

# ---- the magnet on the first m1 candle making the price
k = 5	# the m5 candle of the high: m1 candles 25 to 29
x, y = g5.snap(g5.X(g5.candlet(g5.barutc(k))), g5.Y(1028), low)
check(abs(y - g5.Y(1028)) < 1e-6, "the magnet takes the m5 high")
check(abs(g5.utcof(g5.t(x)) - top) < 1, "at the first m1 candle making it (27, not 28)")
x, y = g5.snap(g5.X(g5.candlet(g5.barutc(k))), g5.Y(1028))
check(abs(g5.utcof(g5.t(x)) - (g5.barutc(k) + 150)) < 1, "without m1 data, the middle of the m5 candle")
op = g5.ohlc(k)[0]
x, _ = g5.snap(g5.X(g5.candlet(g5.barutc(k))), g5.Y(op) + 0.01, low)
check(abs(g5.utcof(g5.t(x)) - (START + 60 * 25 + 30)) < 1, "the open at the first m1 candle")
x, _ = g1.snap(g1.X(g1.candlet(top)), g1.Y(1028), low)
check(abs(g1.utcof(g1.t(x)) - top) < 1, "on m1 itself, the middle of the candle")

# ---- fibs of m1 on m5 only on its swings
def fib(p1, p2):
	return {"kind": "fib", "p1": list(p1), "p2": list(p2), "levels": [0, 0.5, 1], "color": "#000000", "width": 1}

def shownon(g, *shapes):
	src = {"version": 1, "space": dataview.TIMEPRICE, "shapes": list(shapes)}
	got = dataview.sharedshapes(low, ("d", DAY), 1, src, g.unzoomed(), None, lambda: low)
	return got[3] if got else []

on = fib((top, 1028), (BOTTOM, 1000.5))
off = fib((START + 60 * 10 + 30, 1011), (BOTTOM, 1000.5))
check(dataview.bigenough(dataview.onchart({"space": dataview.TIMEPRICE, "shapes": [off]}, g5)["shapes"][0], g5),
	"the fib not on swings is big enough on m5")
check(shownon(g5, on, off) == [on], "an m1 fib shows on m5 only with both points on its swings")
# drawn on the bodies (Francisco, Jan 2 2027: PO3 fibs): the body high of
# m5 candle 5 is its open 1025, the body low of candle 8 its close 1001.5
onbodies = fib((START + 60 * 25 + 30, 1025), (BOTTOM, 1001.5))
check(g5.swingat(START + 60 * 25 + 30, 1025) is None and g5.swingat(START + 60 * 25 + 30, 1025, bodies=True) == "high",
	"1025 is no wick swing of m5, but a body one")
check(g5.swingat(BOTTOM, 1001.5, bodies=True) == "low", "and 1001.5 a body low")
check(shownon(g5, onbodies) == [onbodies], "a fib drawn on the bodies shows on m5 while they are its body highs and lows")
check(shownon(g5, fib((top, 1027), (BOTTOM, 1001.5))) == [], "not on a body top m5 doesn't have (1027)")
line = {"kind": "line", "p1": [START + 60 * 10 + 30, 1011], "p2": [BOTTOM, 1000.5], "color": "#000000", "width": 1}
check(shownon(g5, line) == [line], "lines need no swings")

# ---- in the multi-TF view, on the pane of its time frame or the nearest
check(dataview.nearesttf(3, {1, 5, 15}) == 5 and dataview.nearesttf(2, {1, 5}) == 1, "m3 is nearer m5, m2 nearer m1")
check(dataview.nearesttf(240, {1, 5, 15, 60}) == 60 and dataview.nearesttf(5, {5, 15}) == 5, "its own when there")

def settle():
	for _ in range(15):
		app.processEvents()
		time.sleep(0.02)

w = mainwin.MainWindow(j)
w.resize(1500, 850)
w.show()
w.setdatamode(True)
w.pickdata(("d", DAY))
w.showdata(("d", DAY), force=True)
settle()
w.pending[w.drawkey(("d", DAY), 1)] = {"version": 1, "space": dataview.TIMEPRICE, "shapes": [line]}
w.setmultitf(True)
settle()
check(set(multitf.tfset(w.multilayout())) >= {1, 5}, "the layout has m1 and m5 panes")

def has(win, tf):
	shapes = (win.chartdrawing("d", DAY, tf, win.datageom.unzoomed()) or {}).get("shapes", [])
	return any(sh.get("kind") == "line" for sh in shapes)

m1, m5 = w.panes[1], w.panes[5]
check(has(m1, 1) and not has(m5, 5), "the m1 line on the m1 pane only")
check(not [it for it in m5.view.scene().items() if isinstance(it, LineShape)], "not drawn on the m5 pane")
w.setpanetf(m1, 2)
settle()
check(has(m5, 5) is False and has(m1, 2), "m2 is nearer m1 than m5 is: on the m2 pane")
m3 = w.panes[3]
check(has(m1, 2) and not has(m3, 3), "nor on the m3 pane, further")
w.setpanetf(m1, 30)
w.setpanetf(m3, 30)
settle()
check(has(m5, 5), "with no pane under m5, on the m5 one")
lines = lambda win: [it for it in win.view.scene().items() if isinstance(it, LineShape)]
check(len(lines(m5)) == 1, "drawn there as the time frames change")
w.setpanetf(m1, 1)
w.setpanetf(m3, 3)
w.setmultitf(False)
settle()
w.datatf = 5
w.showdata(("d", DAY), force=True)
settle()
check(has(w, 5), "out of the multi-TF view, on m5 as before")

# ---- fibs, lines and notes go up past m5 while their rules hold (Dec 27)
g15 = dataview.Geom(low, "d", DAY, 15, low)
def on15(*shapes):
	src = {"version": 1, "space": dataview.TIMEPRICE, "shapes": list(shapes)}
	got = dataview.sharedshapes(low, ("d", DAY), 1, src, g15.unzoomed(), None, lambda: low)
	return got[3] if got else []
box = {"kind": "rect", "rect": [START + 600, 1000, 1200, 10], "color": "#000000", "width": 1}
level = {**line, "extend": "after"}
check(on15(level, box) == [], "an m1 level across 34 minutes doesn't show on m15 (Dec 27), nor a box with no candle at its edges")
level = {**line, "p1": [START + 30, 1000], "p2": [START + 60 * 55 + 30, 1000], "extend": "after"}
check(on15(level) == [level], "one drawn across three m15 candles does")
check(on15({**level, "label": "H"}) == [{**level, "label": "H"}], "with a short label too")
check(on15({**level, "label": "EQHs"}) == [], "not with one wider than half of its 68 pixels there")
long = {**level, "label": "a label far longer than half the line drawn " * 3}
check(on15(long) == [], "not with a label longer than half the line")
box = {"kind": "rect", "rect": [START, 999, 60 * 50, 29], "color": "#000000", "width": 1}
check(on15(box) == [box], "an m1 box across three m15 candles shows there, its top and bottom a high and a low")
check(on15({**box, "rect": [START, 999.75, 60 * 50, 28.5]}) == [{**box, "rect": [START, 999.75, 60 * 50, 28.5]}],
	"a few ticks off them still")
check(on15({**box, "rect": [START, 999, 60 * 50, 21]}) == [], "not with its top at no price of a candle")
check(on15({**box, "rect": [START, 999, 60 * 25, 29]}) == [], "nor across two candles")
check(on15({**box, "label": "a label far longer than half the box " * 3}) == [], "nor with a label longer than half the box")
check(dataview.isnote({"kind": "line", "note": [{"nid": "x"}]}) and dataview.isnote({"kind": "rect", "note": [{"nid": "x"}]})
	and not dataview.isnote({"kind": "fib", "note": [{"nid": "x"}]}), "lines and boxes can be notes, fibs not")

# ---- Show up to: a time frame it shows up to, whatever the rules (Dec 27)
g60 = dataview.Geom(low, "d", DAY, 60, low)
def on60(*shapes):
	src = {"version": 1, "space": dataview.TIMEPRICE, "shapes": list(shapes)}
	got = dataview.sharedshapes(low, ("d", DAY), 1, src, g60.unzoomed(), None, lambda: low)
	return got[3] if got else []
short = {**line, "extend": "after", "label": "EQHs"}
check(on15(short) == [], "a short level with a long label is hidden on m15 by the rules")
check(on15({**short, "upto": 15}) == [{**short, "upto": 15}], "shown up to m15, it shows there")
check(on60({**short, "upto": 15}) == [], "not above it")
check(on60({**short, "upto": 60}) == [{**short, "upto": 60}], "up to h1, on h1 too")
nobox = {"kind": "rect", "rect": [START + 600, 1000, 1200, 10], "color": "#000000", "width": 1}
check(on15(nobox) == [] and on15({**nobox, "upto": 30}) == [{**nobox, "upto": 30}], "a box on no prices, shown up to m30")
text = {"kind": "text", "pos": [START + 600, 1010], "text": "hi", "color": "#000000", "width": 1}
check(on60(text) == [] and on60({**text, "upto": 60}) == [{**text, "upto": 60}], "a text box past its reach too")
circle = {"kind": "circle", "rect": [START + 600, 1000, 1200, 10], "color": "#000000", "width": 1}
check(not dataview.goesup(circle, 1, 15) and dataview.goesup({**circle, "upto": 15}, 1, 15),
	"an ellipse, which has no rules, goes up when shown up to a time frame")
check(dataview.goesup({**circle, "upto": 1}, 1, 1), "on its own time frame always")
check(not dataview.goesup({**line, "upto": 3}, 1, 5), "and not above that time frame even of m1 to m5 (BOTHWAYS)")
vline = {"kind": "line", "p1": [START + 600, 1000], "p2": [START + 600, 1010], "extend": "across", "color": "#000000", "width": 1}
check(dataview.allpanes({**vline, "upto": 15}) and not dataview.allpanes(vline)
	and not dataview.allpanes({**short, "upto": 15}), "an extended vertical line shown up to a time frame goes on every pane")

# in the multi-TF view: on the m5 pane too
w.pending[w.drawkey(("d", DAY), 1)] = {"version": 1, "space": dataview.TIMEPRICE, "shapes": [{**vline, "upto": 5}]}
w.datatf = 1
w.showdata(("d", DAY), force=True)
w.setmultitf(True)
settle()
m1, m5 = w.panes[1], w.panes[5]
check(has(m1, 1) and has(m5, 5), "the m1 vertical line shown up to m5 is on the m1 and m5 panes")
w.pending[w.drawkey(("d", DAY), 1)] = {"version": 1, "space": dataview.TIMEPRICE, "shapes": [{**line, "upto": 5}]}
check(has(m1, 1) and not has(m5, 5), "another line shown up to m5 only on its own pane")
w.setmultitf(False)
settle()

# ---- drawn in one window, shown in the others (Francisco, Dec 29: an h4
# fib drawn in the multi-TF window didn't show in his m1 window): the
# windows on a journal share what is not saved
from PySide6.QtCore import QPointF
from util.drawing import FibShape
w.pending.clear()
w.datatf = 1
w.showdata(("d", DAY), force=True)
w2 = mainwin.MainWindow(j)
w2.resize(1200, 700)
w2.show()
w2.setdatamode(True)
w2.datatf = 1
w2.pickdata(("d", DAY))
w2.showdata(("d", DAY), force=True)
settle()
check(w2.pending is w.pending, "the windows on a journal share what is not saved")
fibs = lambda win: [it for it in win.view.scene().items() if isinstance(it, FibShape)]
lines = lambda win: [it for it in win.view.scene().items() if isinstance(it, LineShape)]
check(not fibs(w2) and not lines(w2), "nothing drawn in the other window at first")
g = w.datageom
it = LineShape(QPointF(g.X(g.tx(START + 600)), g.Y(1010)), QPointF(g.X(g.tx(START + 1800)), g.Y(1020)), "#000000", 2)
w.view.additem(it)
w.view.pushadd(it)
settle()
check(len(lines(w2)) == 1 and "(unsaved)" in w2.windowTitle(), "drawn in one: the other shows it, not saved")
g4 = {"kind": "fib", "p1": [top, 1028], "p2": [top, 1000.5], "right": top + 600, "levels": [0.5], "extend": True,
	"study": dataview.GLOBALSTUDY, "color": "#000000", "width": 1}
gname = w.drawkey(dataview.monthkey(DAY), 240)
w.pending[gname] = {"version": 1, "space": dataview.TIMEPRICE, "shapes": [g4]}
w.otherschanged([gname])	# as drawn on an h4 chart
settle()
check(len(fibs(w2)) == 1, "an h4 global fib drawn in one shows in the other's m1 chart")
w.savedrawings()
settle()
check(not w2.pending and "(unsaved)" not in w2.windowTitle() and len(fibs(w2)) == 1 and len(lines(w2)) == 1,
	"saved from one: saved for both, still shown")
it2 = LineShape(QPointF(g.X(g.tx(START + 900)), g.Y(1005)), QPointF(g.X(g.tx(START + 2100)), g.Y(1015)), "#000000", 2)
w2.view.additem(it2)
w2.view.pushadd(it2)
settle()
check(len(lines(w)) == 2, "and drawn in the other, back in the first")
w2.close()
settle()
check(not w2.isVisible() and len(lines(w)) == 2 and w.pending, "closed with the other open: nothing asked, kept there")
w.pending.clear()
