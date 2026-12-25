#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_liveday.py
# the day going on (the last of the data, its candles up to the morning):
# its chart ends at its last candle, the now, at the margin's grip, and what
# the indicators draw past their last bar goes in the margin, as in the
# panes of the multi-TF view (the bug of 3.59: the chart went on to 17:00,
# the margin after it, and the indicators stopped in the middle).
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

from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import sandbox
import indicators
import dataview
from util import ocrworker
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

# m15 of two weeks; the last day, Thu 10 Dec 2026, up to 08:00 (56 candles from 18:00)
j = tempfile.mkdtemp()
src = tempfile.mkdtemp()
rng = np.random.default_rng(7)
rows = []
p = 1000.0
mon = date(2026, 11, 30)
for day in range(11):
	if day % 7 in (5, 6):
		continue
	for k in range(56 if day == 10 else 92):
		t = int(m15.daystart([m15.Data.dayn(mon) + day])[0]) + k * 900
		o = p
		p = round(p + rng.normal(0, 2), 2)
		rows.append((t, o, max(o, p) + 1, min(o, p) - 1, p))
with open(os.path.join(src, "MNQ.m15.csv"), "w") as f:
	f.write("time,open,high,low,close\n")
	for r in rows:
		f.write("%d,%g,%g,%g,%g\n" % r)
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))
today, older = date(2026, 12, 10), date(2026, 12, 9)
check(m15.Data(j).last() == today, "the last day of the data is today")

script = os.path.join(src, "Ahead.txt")
with open(script, "w") as fh:
	fh.write('''indicator("Ahead", overlay = true)
if barstate.islast
    label.new(bar_index + 6, high, "ahead")
    line.new(bar_index - 5, low, bar_index + 6, low)
''')
def settle():
	for _ in range(40):
		app.processEvents()
		time.sleep(0.02)

w = mainwin.MainWindow(j)
w.resize(1500, 850)
w.show()
indicators.importfiles([script])
w.setdatamode(True)

def shown(key):
	w.showdata(key, force=True)
	settle()
	time.sleep(0.3)
	settle()
	return w.datageom

def ahead(g):
	"""x of the bar 6 past the last one, where the script draws"""
	return g.X(g.tx(g.lastend()) + 5 * g.cw + g.cw / 2)

g = shown(("d", today))
now = g.tx(g.lastend())
check(abs(now - 8.0) < 1e-9, "the last candle ends at 08:00")
check(abs(g.vt1 - now) < 1e-9 and g.margin > 0 and g.t1 > g.vt1,
	f"the chart of today ends at its now, the margin after it (vt1 {g.vt1}, t1 {g.t1})")
check(abs(dataview.gripx(g) - g.X(now)) < 1, "the margin's grip at the last candle")
check(g.cut is None and abs(g.cutx() - g.X(now)) < 1, "and the indicators' grip too")
x = ahead(g)
check(dataview.gripx(g) < x <= g.L + g.pw, "what the indicators draw past their last bar is in the margin")
check(w.dataoverlay is not None and getattr(w.dataoverlay, "reach", None) is not None, "the indicator drew past its last bar")
check(g.t0 == g.lim[0], "from the start of the day, at the scale of the whole day")

# the same in m5 (from m15 here: no m1) and continuous, as always (not
# keeping the candles' width, see test_datadraw)
import settingswin
settingswin.settings().setValue(settingswin.KEEPCANDLES, False)
w.setdatatf(5)
g = shown(("d", today))
check(abs(g.vt1 - g.tx(g.lastend())) < 1e-9 and g.margin > 0, "in another time frame too")
w.contact.setChecked(True)
w.togglecont()
settle()
g = shown(("d", today))
check(w.continuous() and abs(g.vt1 - g.tx(g.lastend())) < 1e-9 and g.margin > 0,
	"and in the continuous view")
check(abs((g.vt1 - g.t0) - (dataview.trange("d")[1] - dataview.trange("d")[0])) < 1e-9,
	"which shows a day's span back from the now")
w.contact.setChecked(False)
w.togglecont()
settle()
w.setdatatf(15)
settingswin.settings().setValue(settingswin.KEEPCANDLES, True)

# a day that is over is shown whole, as it was
g = shown(("d", older))
check(g.vt1 == dataview.trange("d")[1] and g.view() is None, "a day that is over is shown whole")

# a view zoomed past the now is moved to end at it, at its scale
g = shown(("d", today))
w.datazooms[("d", today, 15)] = (g.top, g.bot, 2.0, 14.0)
g = shown(("d", today))
check(abs(g.vt1 - g.tx(g.lastend())) < 1e-9 and abs((g.vt1 - g.t0) - 12.0) < 1e-9,
	"a view past the now ends at it, as wide")

# the week going on, too
w.datazooms.clear()
g = shown(("w", date(2026, 12, 7)))
check(abs(g.vt1 - g.tx(g.lastend())) < 1e-9 and g.margin > 0, "the week going on ends at its now")
print("ALL OK")
