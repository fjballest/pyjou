#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_drawtp.py
# drawings on the data charts are kept in times and prices (UTC seconds,
# price; dataview.keptas), not pixels: one kept on a chart shows at the
# same times and prices on a chart of another width, on its week and in
# another time frame; drawings kept in pixels before still read where
# they were, and are kept in times and prices once changed
#
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
import json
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
import dataview
from dataview import Geom, fitted, keptas, onchart, mapdrawing
from util import ocrworker
from util.drawing import AddCmd, LineShape
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

# m15 of two weeks, whole days
j, src = tempfile.mkdtemp(), tempfile.mkdtemp()
rng = np.random.default_rng(7)
rows, p = [], 1000.0
mon = date(2026, 11, 30)
for n in range(12):
	if n % 7 in (5, 6):
		continue
	for k in range(92):
		t = int(m15.daystart([m15.Data.dayn(mon) + n])[0]) + k * 900
		o = p
		p = round(p + rng.normal(0, 2), 2)
		rows.append((t, o, max(o, p) + 1, min(o, p) - 1, p))
with open(os.path.join(src, "MNQ.m15.csv"), "w") as f:
	f.write("time,open,high,low,close\n")
	for r in rows:
		f.write("%d,%g,%g,%g,%g\n" % r)
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))
data = m15.Data(j)
day = date(2026, 12, 2)	# a Wednesday

def line(a, b):
	return {"version": 1, "shapes": [{"kind": "line", "p1": list(a), "p2": list(b), "color": "#e53935", "width": 2}]}

def close(a, b, tol=1e-6):
	return all(abs(x - y) < tol for x, y in zip(a, b))

# ---- kept in times and prices, shown on any chart ----
g = Geom(data, "d", day, 15)
t1, t2 = g.utcat(g.t(g.X(2))), g.utcat(g.t(g.X(9)))
pa, pb = (g.top * 2 + g.bot) / 3, (g.top + g.bot * 2) / 3
d = line((g.X(2), g.Y(pa)), (g.X(9), g.Y(pb)))
k = keptas(d, g)
sh = k["shapes"][0]
check(k["space"] == dataview.TIMEPRICE and close(sh["p1"], (t1, pa), 1e-3) and close(sh["p2"], (t2, pb), 1e-3),
	"a line kept: its ends in UTC seconds and prices")
check(keptas(k, g) is k, "kept so already: as it is")
back = onchart(k, g)["shapes"][0]
check(close(back["p1"], d["shapes"][0]["p1"]) and close(back["p2"], d["shapes"][0]["p2"]) and "space" not in onchart(k, g),
	"shown on the chart it was drawn on: where it was drawn")
wide = Geom(data, "d", day, 15, width=3000)
on = onchart(k, wide)["shapes"][0]
check(close(on["p1"], (wide.X(wide.tx(t1)), wide.Y(pa))) and wide.W != g.W, "on a wider chart: at the same time and price")
wk = Geom(data, "w", mon, 15)
on = onchart(k, wk)["shapes"][0]
check(abs(wk.utcat(wk.t(on["p1"][0])) - t1) <= 1 and abs(wk.price(on["p1"][1]) - pa) < 1e-6, "on its week's chart too")
r = {"version": 1, "shapes": [{"kind": "rect", "rect": [g.X(3), g.Y(pa), g.X(6) - g.X(3), g.Y(pb) - g.Y(pa)]}]}
rk = keptas(r, g)
check(close(onchart(rk, g)["shapes"][0]["rect"], r["shapes"][0]["rect"]), "a box too")

# ---- drawings kept in pixels before ----
old = line((g.X(2), g.Y(pa)), (g.X(9), g.Y(pb)))
old = {**old, "width": g.W0, "frame": list(g.whole)}
f = fitted(old, g, 15)
check(dataview.istimeprice(f) and close(onchart(f, g)["shapes"][0]["p1"], old["shapes"][0]["p1"]),
	"one kept in pixels with its frame: read where it was")
older = {"version": 1, "shapes": [dict(old["shapes"][0])]}	# no width, no frame: on the old, wider charts
was = mapdrawing(older, dataview.framed(older, g, 15), g)["shapes"][0]
check(close(onchart(fitted(older, g, 15), g)["shapes"][0]["p1"], was["p1"], 0.11), "one older still: as it was read before")

# ---- in the window: drawn, kept in times and prices, saved, read on another width ----
def settle():
	for _ in range(25):
		app.processEvents()
		time.sleep(0.02)

w = mainwin.MainWindow(j)
w.resize(1500, 850)
w.show()
w.setdatamode(True)
w.datatf = 15
w.pickdata(("d", day))
settle()
v = w.view
g = w.datageom
a, b = QPointF(g.X(2), g.Y(pa)), QPointF(g.X(9), g.Y(pb))
it = LineShape(a, b, "#e53935", 2)
v.additem(it)
v.undo.push(AddCmd(v.scene(), it))
settle()
kept = w.pending.get(w.drawkey(("d", day), 15))
check(dataview.istimeprice(kept) and abs(kept["shapes"][0]["p1"][0] - t1) <= 60 and abs(kept["shapes"][0]["p1"][1] - pa) < 0.5,
	"drawn on the chart: kept in times and prices, not saved yet")
w.savedrawings()
with open(data.drawpath("d", day, 15), encoding="utf-8") as fh:
	saved = json.load(fh)
check(saved.get("space") == dataview.TIMEPRICE and "frame" not in saved, "saved so")
check(not w.pending.get(w.drawkey(("d", day), 15)), "nothing left to save")
w.resize(1100, 850)
settle()
w.showdata(("d", day), force=True)
settle()
g2 = w.datageom
ln = next(x for x in v.shapes() if isinstance(x, LineShape))
s1 = ln.todict()["p1"]
check(abs(g2.utcat(g2.t(s1[0])) - t1) <= 60 and abs(g2.price(s1[1]) - pa) < 0.5,
	"read on a chart of another width: at the same time and price")
check(not w.pending.get(w.drawkey(("d", day), 15)), "and shown again it isn't taken for a change")
w.close()
print("ALL OK")
