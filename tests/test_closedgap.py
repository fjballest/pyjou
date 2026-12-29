#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_closedgap.py
# a time the market is closed other than 17:00 to 18:00, as an early
# close (Christmas Eve, to 13:15) then a holiday, is drawn as narrow as a
# night in the continuous day view (squeezenights); a hole shorter than
# CLOSEDHOURS is not, and times still map both ways
#
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp()
from datetime import date

import numpy as np

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import m15
import dataview
from dataview import Geom

EARLY = 77	# m15 candles from 18:00 to 13:15
HOLE = (40, 42)	# two m15 candles missing on Wednesday: half an hour
j = tempfile.mkdtemp()
src = tempfile.mkdtemp()
rng = np.random.default_rng(3)
rows = []
p = 1000.0
for d in (date(2026, 12, 22), date(2026, 12, 23), date(2026, 12, 24), date(2026, 12, 28), date(2026, 12, 29)):
	n = EARLY if d.day == 24 else 92
	for k in range(n):
		if d.day == 23 and HOLE[0] <= k < HOLE[1]:
			continue
		t = int(m15.daystart([m15.Data.dayn(d)])[0]) + k * 900
		o = p
		p = round(p + rng.normal(0, 2), 2)
		rows.append((t, o, max(o, p) + 1, min(o, p) - 1, p))
with open(os.path.join(src, "MNQ.m15.csv"), "w") as f:
	f.write("time,open,high,low,close\n")
	for r in rows:
		f.write("%d,%g,%g,%g,%g\n" % r)
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))
data = m15.Data(j, 15)

check(dataview.joinedtimes([(5, 6), (1, 2), (2, 3), (5.5, 7)]) == [(1, 3), (5, 7)], "times that touch or overlap are joined")

g = Geom(data, "d", date(2026, 12, 28), 15, cont=True)
g.squeezenights()
ks = {k: d for k, d, _ in g.segs}
check(ks.get(-1) == date(2026, 12, 24), "the day before Monday 28 is Thursday 24")
end = -24 + 13.25	# Thursday's last candle ends at 13:15
early = [gp for gp in g.gaps if abs(gp[0] - end) < 1e-9]
check(len(early) == 1 and abs(early[0][1] - (m15.DAYSTART)) < 1e-9,
	"from 13:15 to 18:00, the night with it: " + str(g.gaps))
a, b, k = early[0]
check(abs(k - dataview.NIGHTCANDLES * g.cw) < 1e-9, "drawn as wide as a night")
check(abs(g.X(b) - g.X(a) - dataview.NIGHTCANDLES * g.slot()) < 1e-6, "two candles on screen")
nights = [gp for gp in g.gaps if abs(gp[1] - gp[0] - 1) < 1e-9]
check(len(nights) == len(g.segs) - 2, "the other days: their nights, as before")
hole = -48 + (m15.DAYSTART + HOLE[0] / 4)	# Wednesday's, in the continuous view
check(not any(a2 <= hole + 0.1 <= b2 for a2, b2, _ in g.gaps), "a half hour with no candles is not squeezed")
for t in (-30.0, end, (a + b) / 2, b, 3.0):
	check(abs(g.t(g.X(t)) - t) < 1e-9, f"t {t:.2f} maps both ways")
g1 = Geom(data, "d", date(2026, 12, 24), 15)
g1.squeezenights()
check(not g1.gaps, "a day alone: what is after its last candle is not between two")
print("ALL OK")
