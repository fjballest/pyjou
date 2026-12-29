#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_globalstudy.py
# what is drawn on m15 and above goes in the global study (Francisco,
# Dec 27): kept by week (gw261130-h1.drw, Dec 29) or month, shown with
# every study, on every chart its times reach, of any week or month (that
# only says where it is kept); their chips in the data list.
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

def box(g, t):
	y = g.T + g.ph / 2
	return add(RectShape(QRectF(QPointF(g.X(t), y - 20), QPointF(g.X(t + 0.5), y + 20)), "#2962ff", 2))

def level(g, t, extend="after", span=1):
	y = g.T + g.ph / 3
	return add(LineShape(QPointF(g.X(t), y), QPointF(g.X(t + span), y), "#e53935", 2, extend=extend))

def globals_(day, tf=15):
	"""the global drawings shown on the chart of day"""
	return [x for x in v.shapes() if getattr(x, "study", None) == dataview.GLOBALSTUDY]

dec = ("gw", date(2026, 11, 30))	# the week's, from Monday 30 Nov
decname = w.drawkey(dec, 15)
novname = decname

# ---- drawn on m15: global, kept with its week's ----
g = shown(date(2026, 12, 2))
b = box(g, 3)
check(b.study == dataview.GLOBALSTUDY and b.owner == decname, "a box on m15 is global, of its week's: " + str(b.owner))
kept = w.pending.get(decname, {})
check(len(kept.get("shapes", [])) == 1 and dataview.istimeprice(kept), "kept with its week's, in times and prices")
check(not w.pending.get(w.drawkey(("d", date(2026, 12, 2)), 15), {}).get("shapes"), "not with the day's")
check(w.globallabels(dec) == [dataview.GLOBALSTUDY] and not w.globallabels(("g", date(2026, 12, 1))),
	"its week has a global study, December not")
b.moveBy(10, 0)
settle()
check(len(w.pending[decname]["shapes"]) == 1, "moved: still one")

# ---- shown with any study, on the charts its times reach ----
g = shown(date(2026, 12, 2), study="london")
check(len(globals_(date(2026, 12, 2))) == 1, "shown with london too")
g = shown(date(2026, 12, 3))
check(not globals_(date(2026, 12, 3)), "not on the next day: its times don't reach it")
g = shown(date(2026, 12, 2))
lv = level(g, 5, span=12)
g = shown(date(2026, 12, 3))
check(len(globals_(date(2026, 12, 3))) == 1, "a level extended right does, the next day")

# ---- drawn on 30 Nov: shown on 3 Dec ----
g = shown(date(2026, 11, 30))
nl = level(g, 4, span=12)
check(nl.owner == novname, "drawn on 30 Nov: its week's too")
g = shown(date(2026, 12, 3))
check(len(globals_(date(2026, 12, 3))) == 2, "30 Nov's level shows on 3 Dec too")
g = shown(date(2026, 12, 3), tf=60)
check(len(globals_(date(2026, 12, 3), 60)) == 2, "on h1 too: lines go up (Francisco, Dec 27, see dataview.goesup)")
g = shown(date(2026, 12, 2), tf=60)
check(not [x for x in globals_(date(2026, 12, 2), 60) if isinstance(x, RectShape)], "but not the box: no rule hides it there")

# ---- saved by week, read back ----
w.savedrawings()
for k in (dec,):
	path = w.data.drawpath(*k, 15)
	check(os.path.exists(path) and json.load(open(path, encoding="utf-8"))["shapes"], "saved: " + os.path.basename(path))
w.pending.clear()
g = shown(date(2026, 12, 3))
check(len(globals_(date(2026, 12, 3))) == 2, "read back from the files")
import phone
import studies
gp = dataview.Geom(w.data, "d", date(2026, 12, 3), 15)
got = phone.chartshapes(w.data, w.getlow, "d", date(2026, 12, 3), 15, gp)
check(sum(1 for sh in got if sh.get("study") == dataview.GLOBALSTUDY) == 2, "and on the phone page")

# ---- a global drawing put in a study: the day's own then, and back ----
day3 = w.drawkey(("d", date(2026, 12, 3)), 15)
x = next(x for x in globals_(date(2026, 12, 3)) if x.owner == decname)	# the level extended from 2 Dec
v.scene().clearSelection()
x.setSelected(True)
w.putinstudy("london")
settle()
check(x.owner is None and x.study == "london", "put in london: no longer global")
check(sorted(sh["kind"] for sh in w.pending[decname]["shapes"]) == ["line", "rect"] and
	[sh.get("study") for sh in w.pending.get(day3, {}).get("shapes", [])] == ["london"],
	"kept with 3 Dec's own drawings now, gone from its week's: " + str((w.pending.get(decname), w.pending.get(day3))))
v.undo.undo()
settle()
def decshapes():
	return (w.pending.get(decname) or w.data.readdrawing(*dec, 15))["shapes"]
check(x.owner == decname and len(decshapes()) == 3, "undo: global again, its week's, as saved")
v.undo.redo()
settle()
x.setSelected(True)
w.putinstudy(dataview.GLOBALSTUDY)
settle()
check(x.owner == decname and len(decshapes()) == 3 and not (w.pending.get(day3) or {}).get("shapes"),
	"put in global: its week's again")

# ---- deleted on another day: gone from its week ----
x = next(x for x in globals_(date(2026, 12, 3)) if x is not None and x.owner == novname
	and isinstance(x, LineShape) and x.sceneBoundingRect().left() < g.X(0.5))
x.setSelected(True)
v.deleteselected()
settle()
check(len(w.pending.get(novname, {}).get("shapes", [])) == 2, "deleted on 3 Dec: gone from its week's")

# ---- a trade's marks stay with their chart ----
g = shown(date(2026, 12, 3))
mark = add(LineShape(QPointF(g.X(2), g.T + 50), QPointF(g.X(3), g.T + 50), "#000000", 1, label="IN"))
check(getattr(mark, "owner", None) is None and getattr(mark, "study", None) != dataview.GLOBALSTUDY, "an IN line is not global")

# ---- drawings made before: moved to the global study, once asked ----
w.savedrawings()
day4 = ("d", date(2026, 12, 4))
old = {"version": 1, "space": dataview.TIMEPRICE, "shapes": [
	{"kind": "rect", "rect": [float(rows[-40][0]), 990.0, 3600.0, 20.0], "color": "#2962ff", "width": 2, "study": "london"},
	{"kind": "line", "p1": [float(rows[-30][0]), 1000.0], "p2": [float(rows[-20][0]), 1000.0], "color": "#000000",
		"width": 1, "label": "IN"}]}
w.data.savedrawing(*day4, old, 60)
before = w.data.readdrawing(*dec, 60)
was = len(before["shapes"]) if before else 0
asked = []
studies.QMessageBox.question = staticmethod(lambda *a, **k: asked.append(a[2]) or studies.QMessageBox.StandardButton.Yes)
n = w.drawingstoglobal()
check(n == 1 and asked, "the box of 4 Dec's h1 moved, asked first: " + str((n, asked)))
check(len(w.data.readdrawing(*dec, 60)["shapes"]) == was + 1, "into its week's h1 global drawings")
left = w.data.readdrawing(*day4, 60)["shapes"]
check([sh.get("label") for sh in left] == ["IN"], "the trade's mark stays with its chart")
check(any(n.startswith(m15.DRAWDIR + ".bak-") for n in os.listdir(j)), "a copy of the drawings folder kept")
check(w.drawingstoglobal() == 0, "run again: nothing more to move")
check(dataview.GLOBALTF == 15, "global from m15")

# ---- Move Here: one of m5 shown on m15 made global, as if drawn there (Francisco, Dec 27) ----
w.pending = {}
day = date(2026, 12, 2)
g = shown(day, tf=5)
lv5 = level(g, 2, span=12)
m5name = w.drawkey(("d", day), 5)
check(getattr(lv5, "owner", None) is None and len(w.pending[m5name]["shapes"]) == 1, "a level drawn on m5, the day's")
g = shown(day, tf=15)
it = next(x for x in v.shapes() if getattr(x, "owner", None) == m5name)
drawn = w.drawinginfo(it)[1]
check(drawn[0] == "Drawn on: m5, Move Here (m15)", "its menu offers to move it here: " + drawn[0])
drawn[1]()
settle()
check(it.study == dataview.GLOBALSTUDY and it.owner == w.globalowner(it, 15), "global now: " + str(it.owner))
check(not w.pending.get(m5name, {}).get("shapes")
	and len(w.pending[w.globalowner(it, 15)]["shapes"]) == len(w.data.readdrawing(*dec, 15)["shapes"]) + 1,
	"out of the m5 drawing, into its week's global ones")
v.undo.undo()
settle()
check(it.owner == m5name and len(w.pending[m5name]["shapes"]) == 1, "undone: back on m5")

# ---- its form: Show up to and Drawn at (Francisco, Dec 27) ----
from PySide6.QtCore import QTimer
def setform(upto, drawn, ok=True):
	"""the form of the drawing being edited given upto and drawn, then closed"""
	def go():
		dlg = v.shapedlg
		dlg.uptobox.setCurrentIndex(dlg.uptobox.findData(upto))
		dlg.drawnbox.setCurrentIndex(dlg.drawnbox.findData(drawn))
		dlg.accept() if ok else dlg.reject()
	QTimer.singleShot(100, go)
it = next(x for x in v.shapes() if getattr(x, "owner", None) == m5name)
setform(60, 5, ok=False)
v.editshape(it)
check(getattr(it, "upto", None) is None and it.owner == m5name, "the form cancelled changes nothing")
n = v.undo.index()
setform(60, 15)
v.editshape(it)
settle()
check(it.upto == 60 and it.study == dataview.GLOBALSTUDY and it.owner == w.globalowner(it, 15),
	"shown up to h1, and drawn at m15: global now")
check(v.undo.index() == n + 1 and v.undo.undoText() == "Change drawing", "one undo step: " + v.undo.undoText())
check(any(sh.get("upto") == 60 for sh in w.pending[w.globalowner(it, 15)]["shapes"]), "kept with what it shows up to")
v.undo.undo()
settle()
check(getattr(it, "upto", None) is None and it.owner == m5name, "undone, both")
bar = v.fibform.__self__
seen = []
def fibrows():
	dlg = bar.fibdlg
	seen.append(dlg is not None and hasattr(dlg, "uptobox") and hasattr(dlg, "drawnbox"))
	dlg.reject()
QTimer.singleShot(100, fibrows)
v.fibform([0, 1], False, more=lambda dlg: w.drawingform(dlg, it))
check(seen == [True], "a fib's form has them too")
w.pending = {}
w.close()
print("ALL OK")
