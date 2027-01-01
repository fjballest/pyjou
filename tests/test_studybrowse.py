#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_studybrowse.py
# Browse Objects… on a study's chip and View ▸ Studies… (Francisco, Dec
# 29): forms on top listing the objects of a study, or all the studies by
# month and week; a click shows one, ✕ removes it, not saved yet.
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

from PySide6.QtCore import Qt as _Qt
def shown(day, tf=15, study=None):
	key = ("d", day)
	w.datatf = tf
	w.pickdata(key)
	w.datastudy = (key, study) if study else None
	w.datamore = None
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

def rows(f):
	return [(" / ".join(f.path(it)), it) for it in f.items()]

w.hasdatatf = lambda tf: True	# m5 from the m15 candles: no m1 here
day = date(2026, 12, 2)
key = ("d", day)
g = shown(day, tf=5, study="london")
b1 = box(g, 10)
b2 = box(g, 14)
check(b1.study == "london" and b2.study == "london", "two boxes in london, on m5")
g = shown(day, tf=15)
gb = box(g, 20)
check(gb.study == dataview.GLOBALSTUDY, "and a global one on m15")

# ---- Browse Objects… on london's chip ----
menus.clear()
r = QRectF(tree.visualRect(tree.indexFromItem(panel.rows[key])))
at = next(b for l, b in dataview.studychips(r, QFontMetricsF(tree.font()), "d", panel.chipsof(key)) if l == "london")
panel.rowmenu(at.center().toPoint())
check("Browse Objects…" in menus[-1], "on the chip's menu")
menus[-1]["Browse Objects…"].trigger()
settle()
f = w.browsers[-1]
check(f.isVisible() and f.windowFlags() & _Qt.WindowType.WindowStaysOnTopHint, "a form, on top")
objs = [it for _, it in rows(f)]
check(len(objs) == 2 and all(it.text(0).startswith("box · m5") for it in objs), "its two boxes: " + str([it.text(0) for it in objs]))

# closed and asked again: a form again (Francisco, Dec 29: none came)
f.close()
settle()
menus[-1]["Browse Objects…"].trigger()
settle()
f = w.browsers[-1]
check(f.isVisible() and len(f.items()) == 2, "closed and asked again: there again")
menus[-1]["Browse Objects…"].trigger()
settle()
check(len([b for b in w.browsers if b.isVisible()]) == 1, "asked while open: the same one, brought up")
objs = f.items()

# a click shows the object, in m5, selected
w.pickdata(("d", date(2026, 12, 3)))
settle()
f.tree.itemClicked.emit(objs[1], 0)
settle()
sel = [it for it in v.scene().selectedItems() if hasattr(it, "todict")]
check(w.datakey == key and w.datashowntf == 5, "its chart shown, in m5: " + str((w.datakey, w.datashowntf)))
want = objs[1].data(0, _Qt.ItemDataRole.UserRole)[3]
g = w.datageom
x = g.X(g.tx(dataview.timespan(want)[0]))
check(len(sel) == 1 and abs(sel[0].sceneBoundingRect().left() - x) < 10 and sel[0].study == "london",
	"the second box selected")
seen = v.mapToScene(v.viewport().rect()).boundingRect()
check(seen.intersects(sel[0].sceneBoundingRect()), "and in view")

# ✕ removes it
f.tree.itemClicked.emit(f.items()[1], 1)
settle()
check(len(f.items()) == 1, "✕: one left in the form")
pend = w.pending[w.drawkey(key, 5)]["shapes"]
check(len([sh for sh in pend if sh.get("study") == "london"]) == 1, "and in the drawing, not saved yet")

# ---- View ▸ Studies… ----
w.studiesact.trigger()
settle()
f2 = w.browsers[-1]
paths = [p for p, _ in rows(f2)]
check(any(p.startswith("December 2026 / Week") and p.endswith("/ global (1)") for p in paths), "the week's global study: " + str(paths))
check(any("Wed 02 Dec / london (1)" in p for p in paths), "the day's london, with its object")
obj = next(it for p, it in rows(f2) if "london (1) / box" in p)
f2.tree.itemClicked.emit(obj, 0)
settle()
check(w.datakey == key and w.datashowntf == 5, "a click on an object shows it")
study = next(it for p, it in rows(f2) if p.endswith("london (1)"))
f2.tree.itemClicked.emit(study, 1)
settle()
check(not any("london" in p for p, _ in rows(f2)), "✕ on the study: removed " + str([p for p, _ in rows(f2)]))
check(not any(sh.get("study") == "london" for sh in (w.pending.get(w.drawkey(key, 5)) or {}).get("shapes", [])), "its objects gone")
# two extended fibs in another study: the one clicked is the one selected (Francisco, Dec 29)
from util.drawing import FibShape
g = shown(day, tf=5, study="fibs")
y0, y1 = g.T + g.ph * 0.3, g.T + g.ph * 0.6
for t in (5, 9):	# from the same swing: the same left end
	fb = FibShape(QPointF(g.X(3), y0), QPointF(g.X(t), y1), [0, 0.5, 1], "#2962ff", 1, extend=True)
	fb.extend = True
	v.additem(fb)
	v.pushadd(fb)
	settle()
f2.fill()
fibrows = [it for p, it in rows(f2) if "/ fibs (2) / " in p]
check(len(fibrows) == 2, "both fibs listed: " + str([p for p, _ in rows(f2)]))
xs = []
for it in fibrows:
	f2.tree.itemClicked.emit(it, 0)
	settle()
	sel = [x for x in v.scene().selectedItems() if hasattr(x, "todict")]
	check(len(sel) == 1, "one selected")
	xs.append(sel[0].todict()["p2"][0])
check(xs[0] != xs[1], "each its own fib, not the first one again: " + str(xs))
# the same fibs kept in pixels, as drawings were before times and prices: each found, in view
n = next(k for k, dr in w.pending.items() if any(sh.get("study") == "fibs" for sh in dr.get("shapes", [])))
dr = w.pending[n]
w.pending[n] = dataview.onchart(dr, dataview.framed({}, w.datageom.unzoomed(), 5))
check(not dataview.istimeprice(w.pending[n]), "kept in pixels")
w.reloaddrawing()
settle()
f2.fill()
fibrows = [it for p, it in rows(f2) if "/ fibs (2) / " in p]
ys = []
for it in fibrows:
	f2.tree.itemClicked.emit(it, 0)
	settle()
	sel = [x for x in v.scene().selectedItems() if hasattr(x, "todict")]
	check(len(sel) == 1, "one selected, kept in pixels")
	r = v.mapToScene(v.viewport().rect()).boundingRect()
	check(r.contains(sel[0].sceneBoundingRect().center()) or r.intersects(sel[0].sceneBoundingRect()), "in view")
	ys.append(sel[0].todict()["p2"][0])
check(ys[0] != ys[1], "each its own fib, kept in pixels: " + str(ys))
glob = next(it for p, it in rows(f2) if p.endswith("global (1)"))
f2.tree.itemClicked.emit(glob, 0)
settle()
check(w.datakey == ("d", date(2026, 12, 3)) and w.datashowntf == 15,
	"a click on the global study shows its first object, on its trading day (20:00 is the next day's)")
# the look each object was made with, named on its row (Francisco, Jan 1
# 2027): FVG, OTE and a saved one; none for a plain box or a custom fib
import studybrowse
from util import drawbar
from util.drawing import RECTSETS
drawbar.saveshape("line", "EQHs", {"color": "#e53935", "width": 2.0, "label": "EQHs"})
fvg = {"kind": "rect", "rect": [0, 0, 10, 10], **RECTSETS["FVG"], "label": "gap"}
check(drawbar.lookname(fvg) == "", "a box with its label changed has no look")
fvg["label"] = "FVG"
check(drawbar.lookname(fvg) == "FVG", "an FVG box is FVG")
check("[" not in studybrowse.objectname(fvg, 5, False), "and its row does not say it twice: " + studybrowse.objectname(fvg, 5, False))
fib = {"kind": "fib", "p1": [0, 0], "p2": [10, 10], "right": 20, "levels": [0.5, 0.62, 0.705, 0.79]}
check(studybrowse.objectname(fib, 5, False) == "fib [OTE] · m5", "an OTE fib: " + studybrowse.objectname(fib, 5, False))
fib["levels"] = [0, 0.3]
check(studybrowse.objectname(fib, 5, False) == "fib · m5", "a custom fib: none")
eq = {"kind": "line", "p1": [0, 0], "p2": [10, 0], "color": "#1e63d6", "label": "EQHs"}
check(drawbar.lookname(eq) == "EQHs", "a saved look, by its label, though its color changed")
eq["label"] = "highs"
check(studybrowse.objectname(eq, 15, False) == "line “highs” · m15", "a line relabelled: none")
check(drawbar.lookname({"kind": "pencil"}) == "" and drawbar.lookname({}) == "", "nor for kinds with no looks")
w.pending = {}
w.close()
print("ALL OK")
