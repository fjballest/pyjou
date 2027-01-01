#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_drawsearch.py
# the search finds the words drawn on the data charts (Francisco, Jan 1
# 2027: a box labelled Reaper wasn't found): text boxes and labels of the
# drawings of every time frame, and the global ones on the day first
# drawn, saved or not; fib labels too, on captures as well.
#
import json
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

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import sandbox  # noqa: F401 (settings and sockets of its own)
import dataview
from util.drawing import LineShape, RectShape

def settle():
	for _ in range(15):
		app.processEvents()
		time.sleep(0.02)

# m15 of a week from Monday 30 Nov to Friday 4 Dec: two months
j = tempfile.mkdtemp()
src = tempfile.mkdtemp()
rng = np.random.default_rng(3)
rows = []
p = 1000.0
mon = date(2026, 11, 30)
for day in range(5):
	for k in range(92):
		t = int(m15.daystart([m15.Data.dayn(mon) + day])[0]) + k * 900
		o = p
		p = round(p + rng.normal(0, 2), 2)
		rows.append((t, o, max(o, p) + 1, min(o, p) - 1, p))
with open(os.path.join(src, "MNQ.m15.csv"), "w") as fd:
	fd.write("time,open,high,low,close\n")
	for row in rows:
		fd.write("%d,%g,%g,%g,%g\n" % row)
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))

w = mainwin.MainWindow(j)
w.resize(1500, 850)
w.show()
w.setdatamode(True)
v = w.view

def shown(day, tf=15, study=None):
	key = ("d", day)
	w.datatf = tf
	w.pickdata(key)
	w.datastudy = (key, study) if study else None
	w.datamore = None
	w.showdata(key, force=True)
	settle()
	return w.datageom

def add(it):
	v.additem(it)
	v.pushadd(it)
	settle()
	return it

from search import Search
import journal

def found(text, kind, d):
	return Search(text).match(w.dataentry(kind, d))

wed, thu = date(2026, 12, 2), date(2026, 12, 3)

# ---- a box labelled on m15: global, kept with its week's ----
g = shown(wed)
y = g.T + g.ph / 2
add(RectShape(QRectF(QPointF(g.X(3), y - 20), QPointF(g.X(3.5), y + 20)), "#2962ff", 2, label="Reaper"))
check(found("reaper", "d", wed), "a label not saved is found on its day")
check(not found("reaper", "d", thu), "not on another day of its week")
check(found("reapers", "w", mon), "and on its week")
w.savedrawings()
check(not w.pending and found("Reaper", "d", wed) and not found("reaper", "d", thu), "saved: the same")

# ---- a text box saved on a day's m5 chart ----
sh = {"kind": "text", "text": "Judas swing here", "pos": [0, 0]}
w.data.savedrawing("d", thu, {"shapes": [sh]}, 5)
check(found("judas swing", "d", thu) and not found("judas", "d", wed), "a text box of m5 is found on its day")
check(not found("judas", "w", mon), "a day's own drawing isn't its week's")
w.data.savedrawing("w", mon, {"shapes": [dict(sh, text="weekly bias")]}, 15)
check(found("bias reaper", "w", mon) and not found("bias", "d", wed), "the week's own and global ones are")

# ---- the list: what the search leaves ----
w.searchbox.setText("reaper")
w.applysearch()
days, weeks = w.filtered()
check(days == {w.data.dayn(wed)} and weeks == {w.data.dayn(mon)}, "the search leaves the day and week drawn on")
w.searchbox.setText("")
w.applysearch()

# ---- fib labels, on captures too ----
fib = {"kind": "fib", "label": "london", "levels": [0, 1]}
check(journal.drawtext({"shapes": [fib, {"kind": "pencil"}]}) == "london", "a fib's label is a word of its drawing")
print("all ok")
