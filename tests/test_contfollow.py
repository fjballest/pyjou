#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_contfollow.py
# the continuous view as a window on all the data: a chart wider than the
# days around its own still scrolls on; a synced window keeps its place
# and scales while the other moves within what it shows, and only pans
# to it, its scales kept, when it goes out of it; Return on a chart moves
# the others to it and leaves that one as it was; in the multi-TF view,
# any pane scrolled moves the others and the synced windows the same way.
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
from datetime import date, timedelta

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
import sandbox
from util import ocrworker
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

# m15 of ten weeks
j = tempfile.mkdtemp()
src = tempfile.mkdtemp()
rng = np.random.default_rng(7)
rows = []
p = 1000.0
mon = date(2026, 10, 5)
for day in range(70):
	if day % 7 in (5, 6):
		continue
	for k in range(92):
		t = int(m15.daystart([m15.Data.dayn(mon) + day])[0]) + k * 900
		o = p
		p = round(p + rng.normal(0, 2), 2)
		rows.append((t, o, max(o, p) + 1, min(o, p) - 1, p))
with open(os.path.join(src, "MNQ.m15.csv"), "w", encoding="utf-8") as f:
	f.write("time,open,high,low,close\n")
	for r in rows:
		f.write("%d,%g,%g,%g,%g\n" % r)
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))

def settle():
	for _ in range(20):
		app.processEvents()
		time.sleep(0.02)

def place(w):
	"""where the chart of w is: its UTC times and prices shown"""
	g = w.pendinggeom(w.datageom)
	return g.utcat(g.t0), g.utcat(g.vt1), round(g.top, 6), round(g.bot, 6)

def pan(w, share, n):
	for _ in range(n):
		g = w.pendinggeom(w.datageom)
		w.setdataview(g.panned((g.vt1 - g.t0) * share, 0))
		settle()

mainwin.settings().setValue("datacontinuous", True)
data = m15.Data(j)
last = data.last()
wk = last - timedelta(days=last.weekday())
first = rows[0][0]

w1 = mainwin.MainWindow(j)
w1.resize(1400, 800)
w1.show()
w1.setdatamode(True)
w1.contact.setChecked(True)
w1.setdatatf(15)
w1.pickdata(("d", last - timedelta(days=1)))
settle()
w2 = mainwin.MainWindow(j)
w2.child = True
w2.syncact.setChecked(True)
w2.resize(1400, 800)
w2.show()
w2.setdatamode(True)
w2.setdatatf(240)
w2.pickdata(("w", wk))
settle()

def candlesin(w):
	"""whether candles of w's chart are in its view, and its prices span"""
	g = w.pendinggeom(w.datageom)
	p = g.pricesin(g.t0, g.vt1)
	return p is not None and p[1] < g.top and p[0] > g.bot, round(g.top - g.bot, 6)

# moving in time, the prices go with the candles, as far apart
g = w1.pendinggeom(w1.datageom)
mid = (g.top + g.bot) / 2
w1.setdataview((mid + 15, mid - 15, g.t0 + (g.vt1 - g.t0) / 2, g.vt1))
settle()
spans = set()
for _ in range(30):
	pan(w1, -0.4, 1)
	ok, ps = candlesin(w1)
	spans.add(ps)
	check(ok, f"candles in view, m15 on {w1.datakey[1]}")
check(spans == {30}, "the prices as far apart all the way")
g = w1.pendinggeom(w1.datageom)
w1.setdataview(g.panned(0, 200))
settle()
check(not candlesin(w1)[0], "moved up by hand: no candles, as asked")
w1.pickdata(("d", last - timedelta(days=1)))
settle()

# a week chart in h4 three weeks wide goes on back to the first candles
g = w2.pendinggeom(w2.datageom)
w2.setdataview((g.top, g.bot, g.vt1 - 14, g.vt1))
settle()
pan(w2, -0.2, 40)
check(place(w2)[0] <= first + 86400, "an h4 chart wider than the weeks around it scrolls back to the first candles")
pan(w2, 0.2, 40)
check(place(w2)[1] >= rows[-1][0] - 86400, "and on again to the last ones")
w2.pickdata(("w", wk))
g = w2.pendinggeom(w2.datageom)
w2.setdataview((g.top, g.bot, -1.3, 4.6))
settle()

# the m15 window crosses days inside what the h4 window shows: it stays
was = place(w2)
keys = {w1.datakey}
for _ in range(8):
	pan(w1, -0.3, 1)
	keys.add(w1.datakey)
	check(place(w2) == was and w2.datakey == ("w", wk), f"h4 as it was with m15 on {w1.datakey[1]}")
check(len(keys) >= 3, "m15 went over days")

# out of it, to the week before: h4 pans to it, its scales kept
span = was[1] - was[0]
import panes as P
def roomy(w, at):
	"""whether time at is in w's chart with FOLLOWROOM candles (or its share) of room each side"""
	g = w.pendinggeom(w.datageom)
	t, room = g.tat(at), P.followroom(g.vt1 - g.t0, g.cw)
	return t is not None and g.t0 + room - 1e-6 <= t and t + g.cw <= g.vt1 - room + 1e-6
for _ in range(15):
	pan(w1, -0.3, 1)
	check(roomy(w2, w1.viewhours()), "h4 keeps room past m15's time, on the side it goes (Francisco, Dec 27)")
now = place(w2)
mid = w1.viewhours()
check(w2.datakey[1] < wk, "h4 named after the week before")
check(abs((now[1] - now[0]) - span) < 3600 * 2 and w2.datageom.where(mid, w2.datageom.bot) is not None,
	"h4 shows m15's time, as many hours as before")
check(candlesin(w2) == (True, round(was[2] - was[3], 6)), "its candles in view, prices as far apart")

# Return on h4 at a time m15 doesn't show: m15 moves there, h4 stays
g = w2.datageom
at = QPointF(g.L + g.pw * 0.3, g.T + g.ph / 2)
hours = g.when(at.x(), at.y())[0]
before, key = place(w2), w2.datakey
w2.syncpanes(at)
settle()
check(place(w2) == before and w2.datakey == key, "Return on h4 leaves h4 as it was")
check(w1.datageom.where(hours, w1.datageom.bot) is not None, "and m15 shows that time")
check(abs(w1.datageom.when(*w1.datageom.where(hours, w1.datageom.bot))[0] - hours) < 0.01, "at that time")

# the multi-TF view (m15 data only: the panes under it drawn in m15):
# scrolling any of its charts moves every chart in sync whose view is
# not nested with its own (the narrower inside the wider), the panes and
# the other window alike (Francisco, Dec 31: a chart scrolled or zoomed
# out moves no chart that shows a part of it)
def shows(w, at):
	g = w.pendinggeom(w.datageom)
	t = g.tat(at)
	return t is not None and g.t0 - 1e-6 <= t <= g.vt1 + 1e-6

def nested(w, other):
	"""whether the narrower of the views of charts w and other is inside the wider"""
	a, b = w.viewspan(), other.viewspan()
	if b[1] - b[0] < a[1] - a[0]:
		a, b = b, a
	return b[0] - 1e-6 <= a[0] and a[1] <= b[1] + 1e-6

w1.setmultitf(True)
settle()
panes = {tf: p for tf, p in w1.multiwins() if p.datageom is not None and p.datageom.ok}
check(len(panes) == 6, "six panes with charts")
spans = {tf: p.pendinggeom(p.datageom).vt1 - p.pendinggeom(p.datageom).t0 for tf, p in panes.items()}
w2span = w2.pendinggeom(w2.datageom).vt1 - w2.pendinggeom(w2.datageom).t0
for mover in (w1, panes[60]):
	for _ in range(25):
		pan(mover, -0.3, 1)
		bad = [m15.tfname(p.datatf) for p in [*panes.values(), w2] if p is not mover and not nested(p, mover)]
		check(not bad, f"{m15.tfname(mover.datatf)} moved: the others nested with it {bad}")
	check(all(abs(p.pendinggeom(p.datageom).vt1 - p.pendinggeom(p.datageom).t0 - spans[tf]) < 1e-6 for tf, p in panes.items()),
		"the panes' scales kept")
	check(abs(w2.pendinggeom(w2.datageom).vt1 - w2.pendinggeom(w2.datageom).t0 - w2span) < 1e-6, "and the window's")
# a scroll by hand, then a change of day (not by hand) before the others
# follow it: they follow the day shown then, not the time left behind
# (test_news failed now and then on it, Dec 27)
p = panes[60]
day = w1.datakey[1]
other = next(k for k in w1.datapanel.rows if k[0] == "d" and abs((k[1] - day).days) > 1)
g = p.pendinggeom(p.datageom)
p.setdataview(g.panned((g.vt1 - g.t0) * -0.3, 0))
w1.showdata(other)
settle()
check(all(nested(q, p) for q in [*panes.values(), w2] if q is not p), "followed where it is when they follow")

# a chart that follows fits its prices to its candles as a scroll by hand
# does, even when the time it follows is in view (Francisco, Dec 27)
w1.setmultitf(False)
settle()
pan(w1, 0.02, 1)	# h4 with room past m15's view
g = w2.pendinggeom(w2.datageom)
mainwin.following = True	# moved by itself, not followed
w2.setdataview((g.top + 3000, g.bot + 3000, g.t0, g.vt1))
settle()
mainwin.following = False
check(not candlesin(w2)[0], "h4 moved off its candles")
times = place(w2)[:2]
pan(w1, 0.02, 1)
check(place(w2)[:2] == times and candlesin(w2)[0], "m15 moved a bit: h4 stays in time, its prices on its candles")

# h4 panned back pushes the lower panes inside it along by its edge,
# inside it at every step: its edge in a closed hour or past the days a
# pane has too (they were left out, Dec 31)
w2.syncact.setChecked(False)
w1.pickdata(("d", last - timedelta(days=1)))
w1.setmultitf(True)
settle()
panes = {tf: p for tf, p in w1.multiwins() if p.datageom is not None and p.datageom.ok}
h4 = panes[240]
def within(a, b):
	"""whether the times of chart a are all in b's"""
	sa, sb = a.viewspan(), b.viewspan()
	return sb[0] - 1e-6 <= sa[0] and sa[1] <= sb[1] + 1e-6
for _ in range(4):
	g = h4.pendinggeom(h4.datageom)
	h4.setdataview(g.zoomed("t", g.t0 + (g.vt1 - g.t0) * 0.25, 1.25))
	settle()
inside = [q for q in panes.values() if q is not h4 and within(q, h4)]
check(len(inside) >= 4, "the lower panes inside h4 zoomed out")
for _ in range(10):
	g = h4.pendinggeom(h4.datageom)
	h4.setdataview(g.panned((g.vt1 - g.t0) * -0.15, 0))
	settle()
	check(all(within(q, h4) for q in inside), f"h4 panned back to {h4.viewspan()[1] % 24:.1f}h: the lower panes inside it")
w1.setmultitf(False)
w2.close()
w1.close()
print("ALL OK")
