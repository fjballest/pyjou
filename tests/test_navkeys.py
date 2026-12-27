#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_navkeys.py
# The keys of the image: ← up from a day to its week and to the HTF, →
# back down the way it came; a time frame typed and Return (also with
# the tools at the mouse up), the time at the mouse kept; I the indicators.
#
import faulthandler
faulthandler.dump_traceback_later(80, exit=True)
import os
import sys
import tempfile
import time
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()

import numpy as np

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QCursor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
import sandbox
from util import ocrworker
import m15
import mainwin
import query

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
img = QImage(200, 100, QImage.Format.Format_RGB32)
img.fill(QColor("white"))
for name in ("day260310.png", "day260311.png", "day260309weekprof.png", "htf260302.png"):
	img.save(os.path.join(J, name))

def settle():
	for _ in range(20):
		app.processEvents()
		time.sleep(0.02)

def keys(v, *ks):
	for k in ks:
		QTest.keyClick(v, k)
	settle()

ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])
mainwin.recentjournals = lambda: [J]
w = mainwin.MainWindow(J)
w.resize(1500, 900)
w.show()
settle()
v = w.view

# the captures: day, its week profile, the HTF, and back down
w.show_(w.journal.find("day260311.png"))
v.setFocus()
keys(v, Qt.Key.Key_Left)
check(w.current.name == "day260309weekprof.png", "← from a day: the profile of its week")
keys(v, Qt.Key.Key_Left)
check(w.current.name == "htf260302.png", "← from a week: the HTF")
keys(v, Qt.Key.Key_Left)
check(w.current.name == "htf260302.png", "← on the HTF: nothing above")
keys(v, Qt.Key.Key_Right, Qt.Key.Key_Right)
check(w.current.name == "day260311.png", "→ twice: back down to the day it came from")
keys(v, Qt.Key.Key_Up)
check(w.current.name != "day260311.png", "↑ still the previous capture")
was = w.current.name
keys(v, "w")
check(w.current.name == was, "W no longer goes to the week")

# the data: day, week, HTF, and back down
w.setdatamode(True)
w.setdatatf(5)
day = ("d", m15.Data.daydate(days[-3]))
w.pickdata(day)
settle()
v.setFocus()
keys(v, Qt.Key.Key_Left)
check(w.datakey == ("w", date(2026, 3, 9)), "← from a day of the data: its week")
keys(v, Qt.Key.Key_Left)
check(w.datakey[0] == "h", "← from a week: the HTF")
keys(v, Qt.Key.Key_Right)
check(w.datakey == ("w", date(2026, 3, 9)), "→ from the HTF: the week it came from")
keys(v, Qt.Key.Key_Right)
check(w.datakey == day, "→ from the week: the day it came from")
w.cameup.clear()
w.pickdata(("w", date(2026, 3, 9)))
settle()
keys(v, Qt.Key.Key_Right)
check(w.datakey == ("d", date(2026, 3, 9)), "→ from a week not climbed to: its first day")
w.pickdata(day)
settle()

# a time frame typed, the time at the mouse kept
def across(w, hours):
	g = w.datageom
	p = g.where(hours, g.bot)
	return None if p is None else (g.shown(g.t(p[0])) - g.shown(g.t0)) / g.drawnspan()

def mouseat(fx):
	g = w.datageom
	q = v.mapFromScene(g.L + g.pw * fx, g.T + g.ph / 2)
	QCursor.setPos(v.viewport().mapToGlobal(q))
	return w.tfanchor(v.mapToScene(q))

at = mouseat(0.3)
keys(v, "1", "5")
check(w.datashowntf == 5 and v.typed == "15", "a number typed waits for Return")
keys(v, Qt.Key.Key_Return)
check(w.datashowntf == 15 and v.typed == "", "1 5 Return: m15")
check(at is not None and abs(at[1] - 0.3) < 0.02 and abs(across(w, at[0]) - at[1]) < 0.02, "the time at the mouse where it was")
keys(v, "1", "h", Qt.Key.Key_Return)
check(w.datashowntf == 60, "1 h Return: h1 (h not the drawings' key while typing)")
keys(v, "1", "d", Qt.Key.Key_Return)
check(w.datashowntf == m15.DAILY, "1 d Return: days")
keys(v, "5", Qt.Key.Key_Escape, Qt.Key.Key_Return)
check(w.datashowntf == m15.DAILY and v.typed == "", "Esc drops what was typed")
keys(v, "7", "x", Qt.Key.Key_Return)
check(w.datashowntf == m15.DAILY, "7 x: no time frame, nothing changes")
keys(v, "5", Qt.Key.Key_Return)
check(w.datashowntf == 5, "5 Return: m5")
keys(v, "r")
check(v.typed == "", "a letter alone is still a tool key")
keys(v, Qt.Key.Key_Escape)

# with the tools at the mouse up
w.drawbar.quick(QCursor.pos())
settle()
q = w.drawbar.quickbar
check(q is not None and q.isVisible(), "the tools at the mouse up")
QTest.keyClick(q, "1")
settle()
check(w.drawbar.quickbar is None and v.typed == "1", "a digit there: they go, the image takes it")
keys(v, "5", Qt.Key.Key_Return)
check(w.datashowntf == 15, "and 5 Return: m15")

# I: the indicators hidden and shown
on = w.isindshown()
keys(v, "i")
check(w.isindshown() != on, "I hides the indicators")
keys(v, "i")
check(w.isindshown() == on, "I again shows them")
w.close()
print("ALL OK")
