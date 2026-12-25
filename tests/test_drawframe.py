#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_drawframe.py
# drawings on a data chart stay at their prices and times: when the day
# goes on and its prices get wider (new candles imported), and while parts
# are hidden and shown again and studies, each hiding parts of its own,
# are shown one after the other, with lines drawn by those parts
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

from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import dataview
import m15
import mainwin
import sandbox  # noqa: F401 (settings and sockets of its own)
import dataview
from util import ocrworker
from util.drawing import AddCmd, LineShape
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

j, src = tempfile.mkdtemp(), tempfile.mkdtemp()
day = date(2026, 12, 2)
key = ("d", day)

def importrows(k0, k1, base, name):
	"""candles k0 to k1 of the day, around base, imported"""
	path = os.path.join(src, name)
	with open(path, "w", encoding="utf-8") as f:
		f.write("time,open,high,low,close\n")
		for k in range(k0, k1):
			t = int(m15.daystart([m15.Data.dayn(day)])[0]) + k * 900
			p = base + 5 * np.sin(k / 5)
			f.write("%d,%g,%g,%g,%g\n" % (t, p, p + 1, p - 1, p))
	m15.importfile(j, path)

def settle():
	for _ in range(20):
		app.processEvents()
		time.sleep(0.02)

def window():
	w = mainwin.MainWindow(j)
	w.resize(1500, 850)
	w.show()
	w.setdatamode(True)
	return w

def shown(w, study=None):
	w.datatf = 15
	w.pickdata(key)
	w.datastudy = (key, study) if study else None
	w.showdata(key, force=True)
	settle()
	return w.datageom

def draw(w, t0, t1, price):
	g = w.datageom
	it = LineShape(QPointF(g.X(t0), g.Y(price)), QPointF(g.X(t1), g.Y(price)), "#e53935", 2)
	w.view.additem(it)
	w.view.undo.push(AddCmd(w.view.scene(), it))
	settle()
	return it

def lines(w):
	"""[(t0, t1, price)] of the lines shown, sorted: their times as drawn
	(see Geom.shown: an end in a part hidden is where it was cut out,
	whatever its time there) and their price"""
	g = w.datageom
	out = []
	for it in w.view.shapes():
		a, b = it.mapToScene(it.line().p1()), it.mapToScene(it.line().p2())
		out.append((float(g.shown(g.t(a.x()))), float(g.shown(g.t(b.x()))), g.price(a.y())))
	return sorted(out)

def near(a, b):
	"""the same lines, to a hundredth of an hour and of a point"""
	return len(a) == len(b) and all(abs(x - y) < 0.01 for p, q in zip(a, b) for x, y in zip(p, q))

def hide(w, t0, t1):
	g = w.datageom
	w.hidestart(g.X(t0))
	w.hidepicked(g.X(t1))
	settle()

# ---- the day goes on, lower: what was drawn stays at its price ----
importrows(0, 40, 1000, "a.m15.csv")
w = window()
shown(w)
draw(w, -4, 2, 1002)
was = lines(w)
check(w.savedrawings() and w.data.readdrawing(*key, 15).get("space") == dataview.TIMEPRICE, "saved in times and prices")
w.close()
importrows(40, 60, 980, "b.m15.csv")	# new candles, a new low
w = window()
g = shown(w)
check(g.bot < 980 and near(lines(w), was), "the day went on lower: the line is where it was, " + str((was, lines(w))))
check(w.drawkey(key, 15) not in w.pending, "and nothing to save for it")

# ---- studies hiding parts, lines drawn by them ----
draw(w, 0.5, 3.5, 1001)	# by the part london will hide
check(w.savedrawings(), "saved")
shown(w, "london")
hide(w, 1, 3)
draw(w, 0.25, 0.75, 1003)
shown(w, "nyam")
hide(w, 2, 4)
hide(w, 6, 7)
draw(w, 3.5, 5, 999)
inny = lines(w)
shown(w, "london")
inlon = lines(w)
shown(w, None)
every = lines(w)
for _ in range(2):	# toggled and shown one after the other, again
	shown(w, "nyam")
	w.hidetoggle(0)
	settle()
	w.hidetoggle(0)
	settle()
	check(near(lines(w), inny), "nyam, a part shown and hidden again: its line where it was")
	shown(w, "london")
	check(near(lines(w), inlon), "london: its line where it was")
	shown(w, None)
	check(near(lines(w), every), "all of them: every line where it was")
check(w.savedrawings(), "saved")
importrows(60, 70, 970, "c.m15.csv")	# and the day goes on lower still
w.close()
w = window()
for study, want in (("nyam", inny), ("london", inlon), (None, every)):
	shown(w, study)
	check(near(lines(w), want), f"after more data, {study or 'all'}: where they were " + str((want, lines(w))))
w.pending = {}
w.close()
print("ALL OK")
