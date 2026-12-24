#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_hidestudies.py
# parts of a data chart hidden (Hide Portion) are kept like its drawings:
# in its drawing file, not saved till they are, each in the study shown
# when it was made (shown with it or with all), removed and renamed with
# it; a capture of the chart keeps the parts hidden, and Drawings to Data
# reads its time axis with them out and puts them back on the chart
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
import m15
import mainwin
import sandbox  # noqa: F401 (settings and sockets of its own)
import capture
import dataview
import hides
from util import ocrworker
from util.drawing import AddCmd, LineShape
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])	# captures added: no OCR

# ---- a drawing's parts hidden ----
check(hides.withhides(None, []) is None, "nothing drawn nor hidden: no drawing")
h = {"from": 1, "to": 2, "hidden": True}
d = hides.withhides(None, [h])
check(d["shapes"] == [] and hides.hidesof(d) == [h], "only hidden parts: a drawing with them")
check(hides.withhides(d, []) is None and "hides" not in hides.withhides({"shapes": [{}]}, []), "none: the key goes")
check(m15.studiesof({"shapes": [], "hides": [{**h, "study": "asia"}]}) == {"asia"}, "a study of hidden parts only is a study")
check(not mainwin.samedrawing(d, None) and mainwin.samedrawing(None, {"shapes": []}), "a part hidden is a change")

# m15 of a week, whole days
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
with open(os.path.join(src, "MNQ.m15.csv"), "w") as f:
	f.write("time,open,high,low,close\n")
	for r in rows:
		f.write("%d,%g,%g,%g,%g\n" % r)
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))
day = date(2026, 12, 2)
key = ("d", day)

def settle():
	for _ in range(20):
		app.processEvents()
		time.sleep(0.02)

w = mainwin.MainWindow(j)
w.resize(1500, 850)
w.show()
w.setdatamode(True)
v = w.view

def shown(study=None):
	w.datatf = 15
	w.pickdata(key)
	w.datastudy = (key, study) if study else None
	w.showdata(key, force=True)
	settle()
	return w.datageom

# ---- in a study ----
g = shown("london")
y = g.T + g.ph / 2
it = LineShape(QPointF(g.X(3), y), QPointF(g.X(8), y), "#e53935", 2)
v.additem(it)
v.undo.push(AddCmd(v.scene(), it))
settle()
w.hidestart(g.X(4))
w.hidepicked(g.X(6))
settle()
g = w.datageom
hs = w.charthides(*key, 15)
check(len(hs) == 1 and hs[0]["study"] == "london" and hs[0]["hidden"], "hidden in study london: of it")
check(len(g.hides) == 1 and abs(g.hides[0][0] - 4) < 1e-6 and abs(g.hides[0][1] - 6.25) < 1e-6, "cut out of the chart, to the end of the candle at 06:00: " + str(g.hides))
name = w.drawkey(key, 15)
check(name in w.pending and hides.hidesof(w.pending[name]) == hs and w.pending[name]["shapes"], "not saved yet, with the drawing")
g = shown("nyam")
check(not g.hides and not w.chartcuts(), "another study: not hidden there")
g = shown(None)
check(len(g.hides) == 1, "all the drawings: hidden")
it2 = LineShape(QPointF(g.X(9), y), QPointF(g.X(10), y), "#000000", 2)
v.additem(it2)
v.undo.push(AddCmd(v.scene(), it2))
settle()
check(hides.hidesof(w.pending[name]) == hs, "drawing more keeps them")
check(w.savedrawings() and hides.hidesof(w.data.readdrawing(*key, 15)) == hs, "saved in the chart's file")
w2 = mainwin.MainWindow(j)
w2.setdatamode(True)
w2.datatf = 15
w2.pickdata(key)
w2.showdata(key, force=True)
settle()
check(len(w2.datageom.hides) == 1, "another window shows them hidden")
w2.close()

# ---- a capture of the study ----
g = shown("london")
xs = (g.X(3), g.X(8))
cap = w.addchart()
settle()
e = w.journal.find(cap)
drawn = w.journal.readdrawing(e)
check(drawn and hides.hidesof(drawn) == [{"from": hs[0]["from"], "to": hs[0]["to"], "hidden": True}],
	"the capture keeps the part hidden, as the chart had it")
line = next(s for s in drawn["shapes"] if s["kind"] == "line")
check(abs(line["p1"][0] - xs[0]) < 1 and abs(line["p2"][0] - xs[1]) < 1, "its drawing where the chart showed it")

# its title, and its time and price axes, as the OCR would read them off the chart
raw, boxes = [["MNQ m15 · Wed 26-12-02   (New York time)", 0.9]], [[16, 10, 500, 30]]
check(capture.isownchart(raw) and not capture.isownchart([["Micro E-mini Nasdaq-100 Index Futures", 0.9]]),
	"a chart DayJournal drew, told by its title")
for hr in (-4, -2, 0, 2, 7, 9, 11, 13, 15):
	x = g.X(hr)
	raw.append([f"{hr % 24:02d}:00", 0.9])
	boxes.append([x - 18, g.T + g.ph + 6, x + 18, g.T + g.ph + 20])
for pr in np.linspace(g.bot + 2, g.top - 2, 5):
	raw.append([f"{pr:.2f}", 0.9])
	boxes.append([g.L + g.pw + 6, g.Y(pr) - 6, g.L + g.pw + 60, g.Y(pr) + 6])
cut = [(4.0, 6.25)]
hours, price, edge = capture.axesof(raw, boxes, g.W, g.H, cut)
check(abs(hours(g.X(3)) - 3) < 1e-3 and abs(hours(g.X(8)) - 8) < 1e-3, "its times read with the part hidden out")
hours0, _, _ = capture.axesof(raw, boxes, g.W, g.H)
check(abs(hours0(g.X(8)) - 8) > 0.2, "without them they would be off")

pending = {}
w.datastudy = None
tf, _, msg, n = w.capturemoves(e, key, drawn, raw, boxes, 15, "copy", pending)
got = pending[name]
gu = dataview.Geom(w.data, *key, 15)
moved = [s for s in got["shapes"] if s.get("study") == "copy" and s["kind"] == "line"]
check(n == len(drawn["shapes"]) and moved and abs(gu.t(moved[0]["p1"][0]) - 3) < 0.01 and abs(gu.t(moved[0]["p2"][0]) - 8) < 0.01,
	"Drawings to Data: the line at its times, not half a candle off, " + str([gu.t(moved[0][k][0]) for k in ("p1", "p2")]))
check([h for h in hides.hidesof(got) if h.get("study") == "copy"] == [{**hs[0], "study": "copy"}],
	"and the part hidden there too, in the study")
check(len(hides.hidesof(got)) == 2, "the chart's own kept")

# ---- with the study ----
w.pending[name] = got
w.askyes = lambda *a: True
w.renamestudy(key, "copy", "copied")
check(any(h.get("study") == "copied" for h in hides.hidesof(w.pending[name])), "renamed with its study")
w.removestudy(key, "copied")
check([h.get("study") for h in hides.hidesof(w.pending[name])] == ["london"], "removed with its study")
w.removestudy(key, "london")
check(not hides.hidesof(w.pending.get(name)), "none left")
g = shown(None)
check(not g.hides, "nothing hidden")
w.pending = {}
w.close()
print("ALL OK")
