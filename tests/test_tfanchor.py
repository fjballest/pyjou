#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_tfanchor.py
# The multi-TF view: six charts of the same moment, as View ▸ Multi-TF shows
# them and RoadBook asks for captures of them, through the local socket.
#
import faulthandler
faulthandler.dump_traceback_later(80, exit=True)
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
import time
from datetime import date

import numpy as np

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
import sandbox
import m15
import mainwin
import query

# a change of time frame keeps a time in place: the middle of the chart
# (the menus), or where the mouse is (the tools at the mouse, space); in
# the multi-TF view, the pane changed only, the others as they were

days = [n for n in range(query.dayn(date(2026, 3, 2)), query.dayn(date(2026, 3, 16))) if (n + 3) % 7 < 5]
J = tempfile.mkdtemp()
rows = []
for k, n in enumerate(days):
	for c in range(23 * 60):
		wall = n * 86400 + (-6 * 3600) + c * 60
		t = wall - m15.nyoffset(wall + 5 * 3600)
		p = 1000 + 40 * np.sin((k * 1380 + c) / 300.0) + k
		rows.append([t, p, p + 1, p - 1, p + 0.25])
rows = np.array(rows, dtype=float)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 1)), rows)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 15)), m15.resample(rows, 15))

def settle():
	for _ in range(20):
		app.processEvents()
		time.sleep(0.02)

def across(w, hours):
	"""how far across w's chart time hours is"""
	g = w.datageom
	p = g.where(hours, g.bot)
	return None if p is None else (g.shown(g.t(p[0])) - g.shown(g.t0)) / g.drawnspan()

mainwin.recentjournals = lambda: [J]
mainwin.settings().setValue("datacontinuous", True)
w = mainwin.MainWindow(J)
w.resize(1500, 900)
w.show()
w.setdatamode(True)
w.contact.setChecked(True)
w.setdatatf(5)
w.pickdata(("d", m15.Data.daydate(days[-3])))
settle()
g = w.pendinggeom(w.datageom)
w.setdataview((g.top, g.bot, g.t0 + 2, g.t0 + 6))	# four hours, early in the day
settle()

mid = w.tfanchor()
check(mid is not None and abs(mid[1] - 0.5) < 0.01, "the anchor of the menus: the middle")
next(a for a in w.tfmenu.actions() if a.data() == 15).trigger()
settle()
check(w.datashowntf == 15 and abs(across(w, mid[0]) - 0.5) < 0.02, "View ▸ Time Frame m15: the same time in the middle")
g = w.datageom
q = QPointF(g.L + g.pw * 0.2, g.T + g.ph / 2)
at = w.tfanchor(q)
check(abs(at[1] - 0.2) < 0.02, "the anchor at the mouse, a fifth across")
w.picktf(5, at)
settle()
check(w.datashowntf == 5 and abs(across(w, at[0]) - 0.2) < 0.02, "the tools at the mouse, m5: that time where the mouse is")
mid = w.tfanchor()
w.tfcombo.activated.emit(w.tfcombo.findData(1))
settle()
check(w.datashowntf == 1 and abs(across(w, mid[0]) - 0.5) < 0.02, "the toolbar's m1: the same time in the middle")

# the multi-TF view: the pane changed keeps its time, the others stay
w.setmultitf(True)
settle()
panes = dict(w.multiwins())
p = panes[5]
g = p.datageom
q = QPointF(g.L + g.pw * 0.3, g.T + g.ph / 2)
at = p.tfanchor(q)
others = {tf: (o.datakey, o.datazooms.get((*o.datakey, o.datashowntf))) for tf, o in panes.items() if o is not p}
p.picktf(3, at)
settle()
check(p.datashowntf == 3 and abs(across(p, at[0]) - at[1]) < 0.02, "a pane to m3 at the mouse: that time where the mouse is")
check(all((o.datakey, o.datazooms.get((*o.datakey, o.datashowntf))) == others[tf] for tf, o in panes.items() if o is not p),
	"the other panes as they were")
w.setmultitf(False)
w.close()
print("ALL OK")
