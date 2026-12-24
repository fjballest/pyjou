#
# headless tests: python3 tests/test_chartview.py
# The rules of the view a data chart is drawn with (chartview.py), on
# charts of a few days of candles, no window: a view kept cut to its
# chart, the hours of a day, the day going on ending at its now, the
# margin, a change of time frame and a week from its start.
#
import os
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np

import chartview
import dataview
import m15
import query
from dataview import Geom

EPS = 1e-9

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

# two weeks of m1, the last day up to noon
DAYS = [n for n in range(query.dayn(date(2026, 11, 30)), query.dayn(date(2026, 12, 12))) if (n + 3) % 7 < 5]
J = tempfile.mkdtemp()
rows = []
for k, n in enumerate(DAYS):
	last = (12 - m15.DAYSTART) * 60 if n == DAYS[-1] else 23 * 60
	for c in range(last):
		wall = n * 86400 + m15.DAYSTART * 3600 + c * 60
		t = wall - m15.nyoffset(wall + 5 * 3600)
		p = 1000 + 40 * np.sin((k * 1380 + c) / 300.0) + k
		rows.append([t, p, p + 1, p - 1, p + 0.25])
rows = np.array(rows, dtype=float)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 1)), rows)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 15)), m15.resample(rows, 15))
data, low = m15.Data(J), m15.Data(J, 1)
LAST, MON = query.daydate(DAYS[-1]), date(2026, 12, 7)
DAY = date(2026, 12, 9)

def maker(kind, d, tf, cont=False):
	return lambda view, margin=0: Geom(data, kind, d, tf, low if m15.needslow(tf) else None, view, margin, None, cont)

check(chartview.islive(data, "d", LAST) and chartview.islive(data, "w", MON)
	and not chartview.islive(data, "d", DAY) and not chartview.islive(data, "h", LAST), "the day and week going on")

mk = maker("d", DAY, 5)
g, keep, moved = chartview.viewfor(mk, None)
check(g.view() is None and keep is None and not moved, "nothing kept: the whole day")
g, keep, moved = chartview.viewfor(mk, None, (-1.5, 12))
check(abs(g.t0 + 1.5) < EPS and abs(g.vt1 - 12) < EPS and keep is None, "the hours of a day, not kept as asked for")
g, _, _ = chartview.viewfor(mk, None, dataview.trange("d"))
check(g.view() is None, "all its hours: the whole day")
w = mk(None).whole
v = (w[0], w[1], w[2] + 2, w[3] - 2)
g, keep, _ = chartview.viewfor(mk, v, (-1.5, 12))
check(g.view() == v and keep == v, "a view kept wins over the hours")

mkc = maker("w", MON, 15, cont=True)
gc = mkc(None)
v = gc.zoomedat(gc.lim[0] + 0.5, (gc.top + gc.bot) / 2, 0.5)
check(v[2] < dataview.trange("w")[0], "a view of the continuous view in the week before")
mkp = maker("w", MON, 15)
g, keep, _ = chartview.viewfor(mkp, v)
check(keep is not None and keep[2] >= g.lim[0] - EPS and g.t0 >= g.lim[0] - EPS, "in pages, cut to its week, and kept so")
far = (g.lim[0] - 3, g.lim[0] - 2)
g, keep, _ = chartview.viewfor(mkp, (v[0], v[1], *far))
check(keep is None and g.view() is None, "none of its times left: the whole week, nothing kept")
mkd = maker("d", DAY, 5)
wd = mkd(None).whole
g, keep, _ = chartview.viewfor(mkd, (wd[0], wd[1], wd[2] - 30, wd[2] - 29), (-1.5, 12))
check(keep is None and abs(g.t0 + 1.5) < EPS and abs(g.vt1 - 12) < EPS, "and a day: its hours, as with none kept")

mkl = maker("d", LAST, 5)
g, keep, moved = chartview.viewfor(mkl, None, live=True)
now = g.tx(g.lastend())
check(moved and abs(g.vt1 - now) < EPS and keep is None, "the day going on ends at its now")
whole = mkl(None)
check(abs((g.vt1 - g.t0) - (whole.vt1 - whole.t0)) < EPS or abs(g.t0 - g.lim[0]) < EPS, "at the same scale")
z = (whole.top + 50, whole.bot - 50, now - 3, now + 2)
g, _, moved = chartview.viewfor(mkl, z, live=True)
check(moved and abs(g.vt1 - now) < EPS and abs(g.vt1 - g.t0 - 5) < EPS and g.top == z[0], "zoomed: moved to its now, its prices kept")
g, _, moved = chartview.viewfor(mkl, (z[0], z[1], now - 6, now - 1), live=True)
check(not moved and abs(g.vt1 - (now - 1)) < EPS, "moved back from its now: left there")
g, _, moved = chartview.viewfor(mkl, None, (-1.5, 12), live=False)
check(not moved and abs(g.vt1 - 12) < EPS, "not live (a pane): its hours, not its now")

g = mk(None)
check(chartview.marginfor(g) == 0, "no margin asked for: none")
m = chartview.marginfor(g, 0.2)
check(abs(m / (g.vt1 - g.t0 + m) - 0.2) < 1e-9, "the share set by hand")
check(abs(chartview.marginfor(g, 0.9) - dataview.marginof(dataview.MAXSHARE, g.vt1 - g.t0)) < EPS, "at most MAXSHARE")
far = g.utcat(g.vt1 + 1)
check(abs(chartview.marginfor(g, None, far) - (1 + 3 * g.cw)) < 1e-6, "what the indicators draw past the last candle")
check(abs(chartview.marginfor(g, None, g.utcat(g.vt1 + 100)) - dataview.MAXMARGIN * (g.vt1 - g.t0)) < 1e-6,
	"at most MAXMARGIN of it")
import multitf
check(abs(chartview.marginfor(g, None, None, room=True) - multitf.ROOM * (g.vt1 - g.t0)) < 1e-9,
	"room after the now, as in the panes")

g5, g1 = mk(None), maker("d", DAY, 1)(None)
v = chartview.tfview(g5, g1, (g5.vt1 - g5.t0) / 5)
check(v is not None and abs(v[3] - g5.vt1) < EPS and abs(v[3] - v[2] - (g5.vt1 - g5.t0) / 5) < EPS,
	"m5 to m1: as wide candles, ending where it ended")
check(chartview.tfview(g5, g1, None) is None and chartview.tfview(g1, g5, 100) is None, "no span, or all of it: the whole day")

r0, r1 = dataview.trange("w")
gw = maker("w", MON, 5)(None)
v = chartview.weekview(gw, 5)
check(abs(v[2] - r0) < EPS and abs(v[3] - (r0 + (r1 - r0) / 3)) < EPS, "a week in m5 from its start, a third of it")
check(chartview.weekview(maker("w", MON, 15)(None), 15) is None, "in m15, the whole week")
print("ALL OK")
