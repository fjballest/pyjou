#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_globalchips.py
# the global studies' chips on the week and month rows of the data list
# (Francisco, Dec 29): a click shows only it, shift-click shows or hides
# it, their menu renames, combines, removes and draws in one, a drag
# from a week row to a month row keeps it by month, and back by week.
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

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QFontMetricsF
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import sandbox  # noqa: F401 (settings and sockets of its own)
import dataview
from util.drawing import RectShape

def settle():
	for _ in range(15):
		app.processEvents()
		time.sleep(0.02)

# m15 of a week from Monday 30 Nov to Friday 4 Dec: two months
j = tempfile.mkdtemp()
src = tempfile.mkdtemp()
rng = np.random.default_rng(5)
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
panel = w.datapanel
tree = panel.tree
vp = tree.viewport()
asked = []
w.askglobalname = lambda title, label: asked.pop(0) if asked else ""
menus = []
panel.popup = lambda m, at: menus.append({a.text(): a for a in m.actions() if a.text()})

def shown(day):
	key = ("d", day)
	w.datatf = 15
	w.pickdata(key)
	w.showdata(key, force=True)
	settle()
	return w.datageom

def box(g, t):
	y = g.T + g.ph / 2
	it = RectShape(QRectF(QPointF(g.X(t), y - 20), QPointF(g.X(t + 0.5), y + 20)), "#2962ff", 2)
	v.additem(it)
	v.pushadd(it)
	settle()
	return it

def boxes():
	"""the global boxes shown, by study"""
	return sorted(getattr(x, "study", "") for x in v.shapes() if isinstance(x, RectShape) and getattr(x, "owner", None))

def chips(gk):
	"""[(label, center)] of the global chips of the row of key gk"""
	settle()	# the list may be filled again meanwhile
	if gk[0] == dataview.GLOBALWEEK:
		it = panel.rows[("w", gk[1])]
	else:
		it = panel.groups[("m", gk[1].year, gk[1].month)]
	tree.scrollToItem(it)
	idx = tree.indexFromItem(it)
	got = panel.globalchipsof(idx, QRectF(tree.visualRect(idx)), QFontMetricsF(tree.font()))[1]
	return [(label, b.center().toPoint()) for label, b in got]

def click(gk, label, mods=Qt.KeyboardModifier.NoModifier):
	at = dict(chips(gk))[label]
	QTest.mouseClick(vp, Qt.MouseButton.LeftButton, mods, at)
	settle()

def menu(gk, label):
	menus.clear()
	panel.rowmenu(dict(chips(gk))[label])
	return menus[-1]

week = ("gw", mon)
dec = ("g", date(2026, 12, 1))
nov = ("g", date(2026, 11, 1))
for gk in (week, dec):
	it = panel.rows[("w", mon)] if gk == week else panel.groups[("m", 2026, 12)]
	p = it.parent()
	while p is not None:
		p.setExpanded(True)
		p = p.parent()
	it.setExpanded(True)

# ---- two global studies drawn in the week ----
g = shown(date(2026, 12, 2))
box(g, 3)
asked.append("swing")
w.newglobal()
check(w.globaldest == "swing", "New Global Study… draws in it")
b = box(g, 8)
check(b.study == "swing" and b.owner == w.drawkey(week, 15), "the box drawn then is swing's, kept by week")
check([l for l, _ in chips(week)] == ["global", "swing"], "both chips on the week's row: " + str(chips(week)))
check(chips(dec) == [], "none on December's")

# ---- a click shows only it, again all; shift-click hides one, keeps the rest ----
click(week, "global")
check(boxes() == ["global"], "a click on global: only it shown " + str(boxes()))
check(w.globaldest == "global", "and drawn in")
click(week, "global")
check(boxes() == ["global", "swing"], "clicked again: all")
click(week, "swing", Qt.KeyboardModifier.ShiftModifier)
check(boxes() == ["global"], "shift-click on swing: swing hidden, global still shown")
click(week, "swing", Qt.KeyboardModifier.ShiftModifier)
check(boxes() == ["global", "swing"], "shift-click again: shown again")
check(not getattr(w, "datastudy", None), "the day's own studies left as they were")

# ---- its menu: rename, draw in it ----
m = menu(week, "swing")
check(set(m) >= {"Hide swing", "Draw In It", "Rename…", "Combine With…", "Keep by Month", "Remove swing", "New Global Study…"},
	"the chip's menu: " + str(list(m)))
asked.append("htf levels")
m["Rename…"].trigger()
settle()
check([l for l, _ in chips(week)] == ["global", "htf levels"] and boxes() == ["global", "htf levels"], "renamed")
menu(week, "global")["Draw In It"].trigger()
check(w.globaldest == "global", "Draw In It: drawn in global")

# ---- dragged to December's row: kept by month; back: by week ----
at = dict(chips(week))["htf levels"]
QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
mrow = tree.visualItemRect(panel.groups[("m", 2026, 12)]).center()
QTest.mouseMove(vp, mrow)
QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, mrow)
settle()
check([l for l, _ in chips(week)] == ["global"] and [l for l, _ in chips(dec)] == ["htf levels"],
	"dragged onto December: kept by month " + str((chips(week), chips(dec))))
check(boxes() == ["global", "htf levels"], "still shown on 2 Dec")
g = shown(date(2026, 12, 2))
box(g, 12)
check(w.pending[w.drawkey(week, 15)]["shapes"][-1]["study"] == "global", "global still drawn by week")
menu(dec, "htf levels")["Draw In It"].trigger()
b = box(g, 16)
check(b.owner == w.drawkey(dec, 15), "htf levels drawn in December's now: " + str(b.owner))
menu(dec, "htf levels")["Keep by Week"].trigger()
settle()
check([l for l, _ in chips(dec)] == [] and "htf levels" in [l for l, _ in chips(week)], "Keep by Week: back in its week")

# ---- Keep by Month: the month whose row has the week (30 Nov's is December's), and back ----
menu(week, "htf levels")["Keep by Month"].trigger()
settle()
check("htf levels" in [l for l, _ in chips(dec)] and not w.globallabels(nov),
	"Keep by Month: in December, the month of its row, not November (Francisco, Dec 29)")
menu(dec, "htf levels")["Keep by Week"].trigger()
settle()
check("htf levels" in [l for l, _ in chips(week)], "and back")
w.savedrawings()
names = sorted(os.listdir(os.path.join(j, m15.DRAWDIR)))
check(not [n for n in names if n.startswith("g2")], "saved: no file for the month left empty " + str(names))

# ---- a line extended back, kept by month, split by week: in the week of its points (Francisco, Dec 29) ----
from datetime import datetime, timezone
t = int(datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc).timestamp())
back = {"kind": "line", "p1": [t, 1000.0], "p2": [t + 3600, 1000.0], "color": "#000", "width": 1, "study": "back", "extend": "before"}
w.pending[w.drawkey(nov, 60)] = {"version": 1, "space": dataview.TIMEPRICE, "shapes": [back]}
w.rescopeglobal(nov, "back", week)
check("back" in w.globallabels(week) and not w.globallabels(nov), "in the week of 3 Dec, not that of the month's first day")
check(dataview.firsttime(back) == t and dataview.timespan(back)[0] < t, "kept by its first point, not where it extends from")
w.removeglobal(week, "back")
check("back" not in w.globallabels(week), "and removed: no chip without objects")

# ---- combine with: the next chip clicked; Esc cancels ----
menu(week, "htf levels")["Combine With…"].trigger()
QTest.keyClick(tree, Qt.Key.Key_Escape)
settle()
check(w.combining is None and "htf levels" in [l for l, _ in chips(week)], "Esc: nothing combined")
menu(week, "htf levels")["Combine With…"].trigger()
click(week, "global")
check([l for l, _ in chips(week)] == ["global"] and boxes() == ["global"] * 4, "combined into global " + str(boxes()))

# ---- removed ----
menu(week, "global")["Remove global"].trigger()
settle()
check(chips(week) == [] and boxes() == [], "removed: none left")
check(not w.pending[w.drawkey(week, 15)]["shapes"], "not saved yet: pending, empty")

# ---- dragged onto a day's row: its drawings of that day a study of the day (Francisco, Jan 1) ----
def rowat(day):
	it = panel.rows[("d", day)]
	tree.scrollToItem(it)
	return tree.visualRect(tree.indexFromItem(it)).center()

asked.append("asia")
w.newglobal()
g = shown(date(2026, 12, 2))
box(g, 4)
g = shown(date(2026, 12, 3))
box(g, 4)
check([l for l, _ in chips(week)] == ["asia"], "asia drawn on two days of the week")
panel.dropglobal(week, "asia", rowat(date(2026, 12, 4)))
check([l for l, _ in chips(week)] == ["asia"], "let go on a day it has no drawings on: nothing moves")
panel.dropglobal(week, "asia", rowat(date(2026, 12, 2)))
settle()
day2 = w.pending[w.drawkey(("d", date(2026, 12, 2)), 15)]
check([sh.get("study") for sh in day2["shapes"]] == ["asia"] and dataview.istimeprice(day2),
	"on 2 Dec's row: its box with the day's own drawings, in study asia")
check([sh.get("study") for sh in w.pending[w.drawkey(week, 15)]["shapes"]] == ["asia"],
	"3 Dec's box still global, in its week")
check("asia" in w.chartstudies("d", date(2026, 12, 2)), "a chip of the day: " + str(w.chartstudies("d", date(2026, 12, 2))))
shown(date(2026, 12, 2))
check(boxes() == [] and [getattr(x, "study", None) for x in v.shapes() if isinstance(x, RectShape)] == ["asia"],
	"shown on 2 Dec as one of its own")
w.savedrawings()
w.pending = {}
shown(date(2026, 12, 2))
check([getattr(x, "study", None) for x in v.shapes() if isinstance(x, RectShape)] == ["asia"], "saved and read back")
w.pending = {}
w.close()
print("ALL OK")
