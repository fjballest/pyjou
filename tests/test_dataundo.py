#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_dataundo.py
# the undo of a data chart goes on when it is zoomed (the chart is drawn
# again) and when going to another day and back: one history for each chart
# for as long as the app runs, kept as on the whole chart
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
import mainwin
import sandbox
import dataview
from util import ocrworker
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

# m15 of two weeks; the last day, Thu 10 Dec 2026, up to 08:00 (56 candles from 18:00)
j = tempfile.mkdtemp()
src = tempfile.mkdtemp()
rng = np.random.default_rng(7)
rows = []
p = 1000.0
mon = date(2026, 11, 30)
for day in range(11):
	if day % 7 in (5, 6):
		continue
	for k in range(56 if day == 10 else 92):
		t = int(m15.daystart([m15.Data.dayn(mon) + day])[0]) + k * 900
		o = p
		p = round(p + rng.normal(0, 2), 2)
		rows.append((t, o, max(o, p) + 1, min(o, p) - 1, p))
with open(os.path.join(src, "MNQ.m15.csv"), "w") as f:
	f.write("time,open,high,low,close\n")
	for r in rows:
		f.write("%d,%g,%g,%g,%g\n" % r)
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))
today, older = date(2026, 12, 10), date(2026, 12, 9)
check(m15.Data(j).last() == today, "the last day of the data is today")

def settle():
	for _ in range(40):
		app.processEvents()
		time.sleep(0.02)

w = mainwin.MainWindow(j)
w.resize(1500, 850)
w.show()
w.setdatamode(True)

def shown(key):
	w.showdata(key, force=True)
	settle()
	return w.datageom

from PySide6.QtCore import QPointF
from util.drawing import AddCmd, LineShape

v = w.view
g = shown(("d", older))
def line(t0, p0, t1, p1):
	"""a line drawn from (time, price) to (time, price), as the mouse would"""
	g = w.datageom
	it = LineShape(QPointF(g.X(t0), g.Y(p0)), QPointF(g.X(t1), g.Y(p1)), "#e53935", 2)
	v.additem(it)
	v.undo.push(AddCmd(v.scene(), it))
	return it

def at():
	"""where the lines are, as (time, price) of their ends"""
	g = w.datageom
	r = []
	for it in v.shapes():
		d = it.todict()
		r.append(tuple(round(x, 1) for x in (g.t(d["p1"][0]), g.price(d["p1"][1]), g.t(d["p2"][0]), g.price(d["p2"][1]))))
	return r

lo, hi = g.price(g.T + g.ph * 0.8), g.price(g.T + g.ph * 0.2)
line(3, lo, 6, hi)
check(len(v.shapes()) == 1 and v.undo.canUndo(), "a line drawn")
first = at()
w.datazoom(2.0)
settle()
check(w.datageom.mapped() and len(v.shapes()) == 1, "zoomed: the chart drawn again, the line on it")
check(v.undo.canUndo() and v.undo.count() == 1, "its undo is still there")
line(4, lo, 5, lo)
check(v.undo.count() == 2, "another one, zoomed")
v.undo.undo()
check(len(v.shapes()) == 1, "undo it")
v.undo.undo()
check(len(v.shapes()) == 0, "undo the one drawn before the zoom")
v.undo.redo()
check(len(v.shapes()) == 1 and all(abs(a - b) < 0.3 for a, b in zip(at()[0], first[0])),
	"redo puts it back at its times and prices")
v.undo.redo()
second = at()
w.datazoom(None)
settle()
check(len(v.shapes()) == 2, "all the chart again, with both")
check(v.undo.count() == 2 and v.undo.index() == 2, "still both steps")
shown(("d", today))
check(len(v.shapes()) == 0 and not v.undo.canUndo(), "another day: its own undo")
shown(("d", older))
check(len(v.shapes()) == 2 and v.undo.canUndo(), "back: its lines, and its undo")
v.undo.undo()
v.undo.undo()
check(len(v.shapes()) == 0 and w.drawkey(("d", older), 15) not in w.pending,
	"undone back to as saved: nothing unsaved")
v.undo.redo()
v.undo.redo()
check(len(v.shapes()) == 2 and all(abs(a - b) < 0.3 for x, y in zip(at(), second) for a, b in zip(x, y)),
	"and redone, where they were")
w.pending = {}
w.close()
print("ALL OK")
