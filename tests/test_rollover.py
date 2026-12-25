#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_rollover.py
# a change of contract (rollover.py): the candles before it, in every time
# frame, moved by the difference to join the new contract, once; what is
# drawn on the charts and the profiles adjusted by hand moved with them;
# the roll kept and marked on the chart; tvfeed finds the rolls comparing
# its raw and back-adjusted candles; the prices of an old trade go to the
# level of the data and back
#
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()
from datetime import date

import numpy as np

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtGui import QGuiApplication
app = QGuiApplication.instance() or QGuiApplication([])
import dataview
import m15
import rollover
import tvfeed

# m1 of a week, Monday 14 Dec to Friday 18 Dec 2026; the contract
# changes at Tuesday's start (Monday 18:00 New York), 200 points up
SPREAD = 200.0
j, src = tempfile.mkdtemp(), tempfile.mkdtemp()
mon = date(2026, 12, 14)
roll = int(m15.daystart([m15.Data.dayn(mon) + 1])[0])
rows = []
p = 25000.0
rng = np.random.default_rng(3)
for day in range(5):
	t0 = int(m15.daystart([m15.Data.dayn(mon) + day])[0])
	for k in range(23 * 60):
		t = t0 + 60 * k
		o = p
		p = round((p + rng.normal(0, 1)) * 4) / 4
		up = SPREAD if t >= roll else 0
		rows.append((t, o + up, max(o, p) + 1 + up, min(o, p) - 1 + up, p + up))
m1 = os.path.join(src, "NQ.m1.csv")
with open(m1, "w") as f:
	f.write("time,open,high,low,close\n")
	f.writelines(f"{r[0]},{r[1]},{r[2]},{r[3]},{r[4]}\n" for r in rows)
m15.importfile(j, m1)
d15, d1 = m15.Data(j), m15.Data(j, 1)
was15, was1 = d15.rows(), d1.rows()

# a box on Monday (before the roll), a level across the roll on the week
g = dataview.Geom(d15, "d", mon)
k = int(np.searchsorted(d15.t, roll)) - 8	# a candle of Monday
box = {"kind": "rect", "rect": [g.X(g.tx(d15.t[k])), g.Y(d15.h[k]), 30, g.Y(d15.l[k]) - g.Y(d15.h[k])]}
d15.savedrawing("d", mon, {"version": 1, "shapes": [box]})
gw = dataview.Geom(d15, "w", mon)
lv = float(d15.c[k])
level = {"kind": "line", "p1": [gw.X(gw.tx(d15.t[k])), gw.Y(lv)], "p2": [gw.X(gw.tx(d15.t[-1])), gw.Y(lv)]}
d15.savedrawing("w", mon, {"version": 1, "shapes": [level], "width": gw.W})
d15.adjust("d", mon, [(-5.0, 25000.0), (10.0, 25010.0)])

check(rollover.backadjust(j, roll, SPREAD), "the data moved at the roll")
n15, n1 = m15.Data(j), m15.Data(j, 1)
before = was15[:, 0] < roll
check(np.allclose(n15.rows()[before, 1:], was15[before, 1:] + SPREAD), "m15 before the roll moved by the spread")
check(np.allclose(n15.rows()[~before, 1:], was15[~before, 1:]), "m15 from the roll on as it was")
b1 = was1[:, 0] < roll
check(np.allclose(n1.rows()[b1, 1:], was1[b1, 1:] + SPREAD) and np.allclose(n1.rows()[~b1, 1:], was1[~b1, 1:]), "m1 too")
c = n15.c
jump = abs(float(n15.o[np.searchsorted(n15.t, roll)]) - float(c[np.searchsorted(n15.t, roll) - 1]))
check(jump < 20, f"no jump at the roll: {jump}")
check(n15.rolls == [(roll, SPREAD)] and m15.readrolls(j) == [(roll, SPREAD)], "the roll kept")
check(not rollover.backadjust(j, roll, SPREAD), "not moved twice")
check(m15.Data(j).rows()[0][1] == n15.rows()[0][1], "the candles as they were after the first")

g2 = dataview.Geom(n15, "d", mon)
dr = dataview.onchart(dataview.fitted(n15.readdrawing("d", mon), g2, 15), g2)["shapes"][0]
check(abs(g2.price(dr["rect"][1]) - n15.h[k]) < 0.01, "a box drawn before the roll still on its candle")
gw2 = dataview.Geom(n15, "w", mon)
ln = dataview.onchart(dataview.fitted(n15.readdrawing("w", mon), gw2, 15), gw2)["shapes"][0]
check(abs(ln["p1"][1] - ln["p2"][1]) < 0.01 and abs(gw2.price(ln["p1"][1]) - (lv + SPREAD)) < 0.01,
	"a level across the roll moved with its first point, still level")
check(n15.adjusted("d", mon) == [(-5.0, 25000.0 + SPREAD), (10.0, 25010.0 + SPREAD)], "a profile adjusted by hand moved")
check(n15.backadjustment(roll - 60) == SPREAD and n15.backadjustment(roll) == 0, "the back-adjustment of a time")

img = dataview.render(n15, "w", mon)
check(img is not None, "the week drawn with its roll marked")
x = int(gw2.X(gw2.tx(roll)) - dataview.ROLLSIZE / 2 + 3)	# by the R
y = int(gw2.T + gw2.ph - 3 - dataview.ROLLSIZE / 2)
col = img.pixelColor(x, y)
check(abs(col.red() - dataview.ROLLCOLOR.red()) < 40 and abs(col.blue() - dataview.ROLLCOLOR.blue()) < 40,
	"the R of the roll at its time: " + col.name())
check(dataview.render(n15, "d", mon + date.resolution * 2) is not None, "a day without a roll drawn")

# tvfeed: the rolls in raw and back-adjusted candles
raw = [(t, 1, 1, 1, 100.0 + (SPREAD if t >= 6000 else 0), 0) for t in range(0, 12000, 60)]
adj = [(t, 1, 1, 1, 100.0 + SPREAD, 0) for t in range(0, 12000, 60)]
check(tvfeed.rollsof(raw, adj) == [(6000, SPREAD)], "a roll found where the back-adjustment ends")
check(tvfeed.rollsof(raw, raw) == [] and tvfeed.rollsof([], adj) == [], "none without one")
# as TradingView sent MNQ1! on 15 Dec 2026: +273 at 14 Dec 23:00 UTC, a
# candle a tick off on 11 Dec, and the last one going on changed between
# the two requests
T0 = 1797289200 - 3000 * 60
raw = [(T0 + 60 * k, 1, 1, 1, 25000.0 + k % 7 + (273.0 if T0 + 60 * k >= 1797289200 else 0), 0) for k in range(5000)]
adj = [(t, o, h, l, c + (273.0 if t < 1797289200 else 0), v) for t, o, h, l, c, v in raw]
adj[1000] = adj[1000][:4] + (adj[1000][4] - 0.25, 0)
adj[-1] = adj[-1][:4] + (adj[-1][4] + 0.25, 0)
check(tvfeed.rollsof(raw, adj) == [(1797289200, 273.0)], "only the real roll, not a tick off or the last candle")
check(tvfeed.iscontinuous("CME_MINI:NQ1!") and not tvfeed.iscontinuous("PEPPERSTONE:GER40"), "continuous futures")

# the prices of a trade before the roll, to the data's level and back
import mainwin
import trades
class W(trades.TradesMixin):
	data = n15
w = W()
check(w.datalevel(roll - 60, {"price": 25000.0, "sl": None}) == {"price": 25000.0 + SPREAD, "sl": None},
	"a trade before the roll at the level of the data")
check(w.reallevel(roll - 60, 25200.0, None) == (25000.0, None) and w.reallevel(roll, 25200.0) == (25200.0,),
	"and back as it was")
print("all ok")
