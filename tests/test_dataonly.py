#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_dataonly.py
# A journal with data but no captures, opened from a window showing the
# data of another, opens in its data view: the other journal's chart was
# left on screen, with its symbol, taking no input (Francisco, Jan 1 2027,
# opening the new ES journal from the NQ one). A data chart is drawn once its
# window has its size: till then a notice says Starting… (it was drawn
# small and stretched), and No data where there is none; when the window
# then grows, Drawing… covers the chart till drawn at the new size. A journal opened
# from the data view opens in its data view, captures or not: going back
# from ES to NQ showed an NQ capture, which he took for a chart taking no
# input (Jan 1 2027); and the keys went to the list's search box, so
# space typed there instead of bringing up the tools; and the wheel on a
# capture that fits the window did nothing: it goes a little past its edge
# and springs back, as on a phone; so does a drag of it, once let go.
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
import datamode
import m15
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QKeyEvent, QMouseEvent, QWheelEvent
from util import ocrworker
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])	# no OCR of the capture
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
os.makedirs(os.path.join(NQ, "2612"))
shot = QImage(1200, 700, QImage.Format.Format_RGB32)
shot.fill(QColor("white"))
shot.save(os.path.join(NQ, "2612", "day261222.png"))	# NQ has a capture

mainwin.settings().setValue("datacontinuous", True)
w = mainwin.MainWindow(NQ)
w.resize(1400, 900)
w.setdatamode(True)	# before it is shown, as when DayJournal starts on the data
check(not w.view.hasimage() and w.view.notice is not None and w.view.notice[1], f"not shown yet: a busy notice, no stretched chart: {w.view.notice}")
w.show()
settle(1)
check(w.view.hasimage() and w.view.notice is None, "shown: its chart drawn to its size")
w.resize(1700, 1000)	# as when DayJournal starts: shown, then made bigger
app.processEvents()
check(w.view.hasimage() and w.view.notice is not None and w.view.notice[0] == datamode.DRAWING,
	f"made bigger: the chart drawn for the old size covered, not stretched: {w.view.notice}")
settle(1)
check(w.view.notice is None and w.datageom.W == w.view.viewport().width(), "then drawn at the new size")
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
w.openjournal(NQ)
settle(1)
check(w.datamode and w.data.symbol == "MNQ", "back to NQ from the data view: its data view, not its capture")
check(w.datakey is not None and w.datakey[1] == m15.Data.daydate(nqdays[-1]), f"on its last day: {w.datakey}")
w.setmultitf(True)
settle(1.5)
w.openjournal(ES)
settle(1.5)
check(w.datamode and w.multion() and w.data.symbol == "MES", "from the multi-TF view: its multi-TF view")
w.openjournal(NQ)
settle(1.5)
check(w.datamode and w.multion() and all(p.data.symbol == "MNQ" for p in w.panes.values()), "and back, its panes on NQ")
w.setmultitf(False)
w.setdatamode(False)
settle(0.5)
w.openjournal(NQ)
settle(1)
check(not w.datamode and w.current is not None, "from the captures: its captures")
check(app.focusWidget() is w.view, f"the keys go to the chart, not the search box: {type(app.focusWidget()).__name__}")
app.sendEvent(app.focusWidget(), QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier, " "))
app.sendEvent(app.focusWidget(), QKeyEvent(QEvent.Type.KeyRelease, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier, " "))
settle(0.5)
check(app.activePopupWidget() is not None, "space with no click first: the tools")
app.activePopupWidget().close()
settle(0.3)
vp = w.view.viewport()
mid = QPointF(vp.width() / 2, vp.height() / 2)
scale = w.view.transform().m11()
app.sendEvent(vp, QWheelEvent(mid, QPointF(vp.mapToGlobal(mid.toPoint())), QPoint(0, 120), QPoint(0, 120),
	Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
app.processEvents()
moved = w.view.mapFromScene(QPointF(0, 0))
check(moved.y() > 0 and w.view.transform().m11() == scale, f"the wheel on a capture with nothing to scroll: it goes past its edge: {moved}")
settle(1)
check(w.view.mapFromScene(QPointF(0, 0)) == QPoint(0, 0) and w.view.over is None, "and springs back")
def wheelup():
	app.sendEvent(vp, QWheelEvent(mid, QPointF(vp.mapToGlobal(mid.toPoint())), QPoint(0, 120), QPoint(0, 120),
		Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
peak = 0
for i in range(12):	# a long scroll, as a trackpad sends
	wheelup()
	app.processEvents()
	peak = max(peak, w.view.mapFromScene(QPointF(0, 0)).y())
	time.sleep(0.02)
check(30 <= peak <= 45 and w.view.overeat, f"a long scroll: out {peak} pixels, then back at once, the rest ignored")
settle(1)
check(w.view.mapFromScene(QPointF(0, 0)) == QPoint(0, 0) and w.view.over is None and not w.view.overeat, "back in place, and the next scroll counts")
L, NB, NO = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier
def mouse(t, pos, b, held):
	app.sendEvent(vp, QMouseEvent(t, pos, QPointF(vp.mapToGlobal(pos.toPoint())), b, held, NO))
mouse(QEvent.Type.MouseButtonPress, mid, L, L)
for i in range(1, 6):
	mouse(QEvent.Type.MouseMove, mid + QPointF(0, 20 * i), NB, L)
app.processEvents()
dragged = w.view.mapFromScene(QPointF(0, 0)).y()
check(0 < dragged < 100, f"dragged 100 pixels with nothing to pan: it follows, held back: {dragged}")
mouse(QEvent.Type.MouseButtonRelease, mid + QPointF(0, 100), L, NB)
settle(0.5)
check(w.view.mapFromScene(QPointF(0, 0)) == QPoint(0, 0) and w.view.over is None, "let go: back in its place")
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
