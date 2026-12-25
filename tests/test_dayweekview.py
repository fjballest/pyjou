#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_dayweekview.py
# Settings ▸ Data View: a day picked is shown in m5 and a week in m15 (or
# as set), a week in m15 or less from its start, a day only in the hours
# set; and a view of the continuous view shown in pages is cut to its own
# day or week (the bug of 4.9: two weeks shown in pages, the left one
# empty but for the indicators).
#
import os
import sys
import tempfile
import time
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()

import numpy as np

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import query
import sandbox
import settingswin
import dataview
from util import ocrworker
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

# three weeks of m1 candles (m15 made from them)
days = [n for n in range(query.dayn(date(2026, 11, 23)), query.dayn(date(2026, 12, 12))) if (n + 3) % 7 < 5]
J = tempfile.mkdtemp()
rows = []
for k, n in enumerate(days):
	for c in range(23 * 60):
		wall = n * 86400 + m15.DAYSTART * 3600 + c * 60
		t = wall - m15.nyoffset(wall + 5 * 3600)
		p = 1000 + 40 * np.sin((k * 1380 + c) / 300.0) + k
		rows.append([t, p, p + 1, p - 1, p + 0.25])
rows = np.array(rows, dtype=float)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 1)), rows)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 15)), m15.resample(rows, 15))

def settle():
	for _ in range(20):
		app.processEvents()
		time.sleep(0.01)

check(settingswin.defaulttf("d") == 5 and settingswin.defaulttf("w") == 15, "days in m5, weeks in m15 by default")
check(settingswin.daywindow() == (m15.DAYSTART, m15.DAYEND), "the whole trading day by default")
settingswin.settings().setValue(settingswin.TFKEYS["w"], 1440)
check(settingswin.defaulttf("w") == 15, "a time frame not under D is the default")
settingswin.settings().remove(settingswin.TFKEYS["w"])

w = mainwin.MainWindow(J)
w.resize(1500, 850)
w.show()
w.setdatamode(True)
settle()
check(w.datakey[0] == "d" and w.datatf == 5 and w.datashowntf == 5, "the first day shown in m5")

mon, prev = date(2026, 12, 7), date(2026, 11, 30)
w.pickdata(("w", mon))
settle()
g = w.datageom
check(w.datatf == 15 and g.view() is None, "a week picked from a day: in m15, whole")
w.setdatatf(5)
w.pickdata(("d", date(2026, 12, 8)))
check(w.datatf == 5, "a day picked from a week: in m5")
w.setdatatf(3)
w.pickdata(("d", date(2026, 12, 9)))
check(w.datatf == 3, "the time frame picked stays from day to day")

settingswin.settings().setValue(settingswin.TFKEYS["w"], 5)
w.pickdata(("w", prev))
settle()
g = w.datageom
r0, r1 = dataview.trange("w")
check(w.datatf == 5 and abs(g.t0 - r0) < 1e-9 and abs(g.vt1 - (r0 + (r1 - r0) / 3)) < 1e-9,
	"a week in m5 from its start, its candles as wide as in a whole week of m15")
g = w.datageom
w.setdataview((g.top, g.bot, g.t0 + 1, g.vt1 + 1))
w.pickdata(("w", mon))
w.pickdata(("w", prev))
check(abs(w.datageom.t0 - r0) < 1e-9, "and again when picked again")
settingswin.settings().remove(settingswin.TFKEYS["w"])

# the bug: zoomed in m5 in the continuous view, m15 shows candles of the
# week before; in pages, the view was kept, the left of it empty
w.contact.setChecked(True)
w.togglecont()
w.pickdata(("w", mon))
w.setdatatf(5)
g = w.datageom
w.setdataview(g.zoomedat(3, (g.top + g.bot) / 2, 0.5))
settle()
w.setdatatf(15)
settle()
check(w.datageom.t0 < r0, "m15 after m5 in the continuous view goes back into the week before")
w.contact.setChecked(False)
w.togglecont()
settle()
g = w.datageom
check(g.t0 >= g.lim[0] - 1e-9 and g.vt1 <= g.lim[1] + 1e-9, "in pages, only the week's own times are shown")
v = w.datazooms[("w", mon, 15)]
check(v[2] >= g.lim[0] - 1e-9, "and so kept")
hi = max(g.ohlc(k)[1] for k in range(len(g.bars[0])) if g.t0 <= (g.bars[0][k] - g.bars[5]) / g.unit < g.vt1)
check(g.top >= hi and g.top - hi < (g.top - g.bot) * 0.1, "its prices fit to the candles shown")

# the hours of a day
settingswin.settings().setValue(settingswin.DAYFROM, -1.5)
settingswin.settings().setValue(settingswin.DAYTO, 12)
w.pickdata(("d", date(2026, 12, 10)))
settle()
g = w.datageom
check(abs(g.t0 + 1.5) < 1e-9 and abs(g.vt1 - 12) < 1e-9 and g.lim == (m15.DAYSTART, m15.DAYEND),
	"a day from 22:30 the day before to 12:00, the rest of it there to scroll to")
w.setdataview(None)
settle()
check(abs(w.datageom.t0 + 1.5) < 1e-9, "Fit shows those hours again")
settingswin.settings().setValue(settingswin.DAYFROM, -9)
check(settingswin.daywindow() == (m15.DAYSTART, 12), "not before the trading day starts, at 18:00")
settingswin.settings().setValue(settingswin.DAYFROM, 13)
check(settingswin.daywindow() == (m15.DAYSTART, m15.DAYEND), "nor after it ends: then the whole day")
settingswin.settings().remove(settingswin.DAYFROM)
settingswin.settings().remove(settingswin.DAYTO)

# the dialog
dlg = settingswin.show(w)
dlg.tfs["d"].setCurrentIndex(dlg.tfs["d"].findData(1))
check(settingswin.defaulttf("d") == 1, "the dialog sets the time frame of days")
dlg.daybefore.setChecked(True)
from PySide6.QtCore import QTime
dlg.dayfrom.setTime(QTime(20, 0))
dlg.dayto.setTime(QTime(11, 30))
check(settingswin.daywindow() == (-4, 11.5), "and the hours of a day, from the day before")
dlg.close()

# the time axis of a wide week: the days named, hours between them
w.datatf = 15
w.showdata(("w", mon), force=True)
w.datazoom(None)
settle()
g = w.datageom
names = dataview.daynames(g, g.X, "w", mon, (g.t1 - g.t0) * 24)
check(len(names) == 5 and names[0][1] == f"{mon:%a %d}", "a week names its five days: " + str([t for _, t in names]))
check(all(a[0].right() < b[0].left() for a, b in zip(names, names[1:])), "apart, left to right")
most = max(3, min(dataview.TIMELABELS, int(g.pw / dataview.TIMELABELW)))
check(next(h for h in dataview.TIMESTEPS if (g.t1 - g.t0) * 24 / h <= most) < 24,
	f"and hours fit between them ({g.pw:.0f} pixels)")
check(dataview.daynames(g, g.X, "d", mon, 24) == [], "a day names none")
check(min(dataview.TIMESTEPS) <= 1 / 60, "zoomed in, minutes")
print("ALL OK")
