#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_dataonly.py
# A journal with data but no captures, opened from a window showing the
# data of another, opens in its data view: the other journal's chart was
# left on screen, with its symbol, taking no input (Francisco, Jan 1 2027,
# opening the new ES journal from the NQ one). A data chart is drawn once its
# window has its size: till then a notice says Starting… (it was drawn
# small and stretched), and No data where there is none.
#
import faulthandler
faulthandler.dump_traceback_later(300, exit=True)
import os
import sys
import tempfile
import time
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()

import numpy as np

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
import sandbox  # noqa: F401 (settings and sockets of its own)
import m15
import mainwin
import query

def journal(sym, first, ndays, base):
	"""a journal of ndays trading days of m1 candles of sym from date first"""
	j = tempfile.mkdtemp()
	days = [n for n in range(query.dayn(first), query.dayn(first) + 2 * ndays) if (n + 3) % 7 < 5][:ndays]
	rows = []
	for k, n in enumerate(days):
		for c in range(23 * 60):
			wall = n * 86400 + (-6 * 3600) + c * 60
			t = wall - m15.nyoffset(wall + 5 * 3600)
			p = base + 40 * np.sin((k * 1380 + c) / 300.0) + k
			rows.append([t, p, p + 1, p - 1, p + 0.25])
	rows = np.array(rows, dtype=float)
	m15.writerows(os.path.join(j, m15.filename(sym, rows[0][0], 1)), rows)
	m15.writerows(os.path.join(j, m15.filename(sym, rows[0][0], 15)), m15.resample(rows, 15))
	return j, days

def settle(s=0.5):
	end = time.time() + s
	while time.time() < end:
		app.processEvents()
		time.sleep(0.01)

NQ, nqdays = journal("MNQ", date(2026, 12, 14), 10, 20000)
ES, esdays = journal("MES", date(2026, 10, 5), 10, 6000)	# ends before NQ's days

mainwin.settings().setValue("datacontinuous", True)
w = mainwin.MainWindow(NQ)
w.resize(1400, 900)
w.setdatamode(True)	# before it is shown, as when DayJournal starts on the data
check(not w.view.hasimage() and w.view.notice is not None and w.view.notice[1], f"not shown yet: a busy notice, no stretched chart: {w.view.notice}")
w.show()
settle(1)
check(w.view.hasimage() and w.view.notice is None, "shown: its chart drawn to its size")
w.pickdata(("d", m15.Data.daydate(nqdays[-2])), force=True)
settle(1)
check(w.datamode and w.data.symbol == "MNQ", "the NQ journal's data shown")
w.openjournal(ES)
settle(1)
check(w.datamode, "the ES journal, data only, opens in its data view")
check(w.data.symbol == "MES", f"its data is MES: {w.data.symbol}")
check(w.datakey is not None and w.datakey[1] == m15.Data.daydate(esdays[-1]), f"on its last day: {w.datakey}")
w.showviewkey(mainwin.View(ES, "data", "", repr(("d", date(2026, 12, 30))), 1))	# a day ES hasn't
settle(1)
check(w.datakey is not None and w.datakey[1] == m15.Data.daydate(esdays[-1]), f"a day it hasn't: its last: {w.datakey}")
E = tempfile.mkdtemp()
w.openjournal(E)
settle(0.5)
w.setdatamode(True)
settle(0.5)
check(not w.view.hasimage(), "a journal with nothing: no image")
w.close()
print("ALL OK")
sys.stdout.flush()
os._exit(0)
