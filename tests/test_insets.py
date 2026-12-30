#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_insets.py
# Graph In Graph: a right click on the data chart, Insert HTF Graph, a
# drag for its rectangle and its time frame put a chart of it there, on
# top, at the now of the chart, following it; in the captures of it too.
#
import faulthandler
faulthandler.dump_traceback_later(120, exit=True)
import os
import sys
import tempfile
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

from PySide6.QtWidgets import QApplication, QMenu
app = QApplication(sys.argv)
import sandbox
import m15
import mainwin
import query
import insets
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QContextMenuEvent, QImage, QMouseEvent
from shiboken6 import isValid

# a journal of 10 trading days of m1 candles (m15 made from them)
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
	for _ in range(5):
		app.processEvents()

mainwin.recentjournals = lambda: [J]
w = mainwin.MainWindow(J)
w.resize(1600, 950)
w.show()
w.setdatamode(True)
last, before = ("d", m15.Data.daydate(days[-1])), ("d", m15.Data.daydate(days[-2]))
w.pickdata(last, force=True)
w.setdatatf(1)
settle()
vp = w.view.viewport()
check(w.datashowntf == 1 and not w.insetwins(), "an m1 chart, nothing inset")

# its right button offers Insert HTF Graph, not in the multi-TF view
m = QMenu(w)
check(w.addinsetitems(m, w) and [a.text() for a in m.actions()] == ["Insert HTF Graph"], "Insert HTF Graph in its menu")
check(1 not in w.insettfs() and 15 in w.insettfs() and 60 in w.insettfs(), "higher time frames only: " + str(w.insettfs()))

def mouse(t, pos, button=Qt.MouseButton.LeftButton):
	b = Qt.MouseButton.NoButton if t == QEvent.Type.MouseMove else button
	held = button if t == QEvent.Type.MouseMove else Qt.MouseButton.NoButton
	if t == QEvent.Type.MouseButtonPress:
		held = button
	ev = QMouseEvent(t, QPointF(pos), QPointF(vp.mapToGlobal(pos)), b, held, Qt.KeyboardModifier.NoModifier)
	app.sendEvent(vp, ev)

def drag(a, b, pick=None):
	"""a drag from viewport point a to b; pick, the time frame picked then"""
	done = []
	def go(n=0):
		mm = getattr(w, "insetmenu", None)
		if mm is None:	# not up yet
			if n < 50:
				QTimer.singleShot(20, lambda: go(n + 1))
			return
		got = [x for x in mm.actions() if x.text() == pick]
		mm.close()
		if got:
			got[0].trigger()
		done.append(1)
	if pick is not None:
		QTimer.singleShot(20, go)
	mouse(QEvent.Type.MouseButtonPress, a)
	mouse(QEvent.Type.MouseMove, (a + b) / 2)
	mouse(QEvent.Type.MouseMove, b)
	mouse(QEvent.Type.MouseButtonRelease, b)
	for _ in range(30):
		app.processEvents()
	while pick is not None and not done and w.insetpick is None and getattr(w, "insetmenu", None) is not None:
		app.processEvents()

# a right click cancels, a click is no rectangle
w.insetstart()
check(w.insetpick is not None, "picking the rectangle")
mouse(QEvent.Type.MouseButtonPress, QPoint(200, 200), Qt.MouseButton.RightButton)
app.sendEvent(vp, QContextMenuEvent(QContextMenuEvent.Reason.Mouse, QPoint(200, 200), vp.mapToGlobal(QPoint(200, 200))))
settle()
check(w.insetpick is None and not w.insetwins() and getattr(w, "hidectx", None) is None, "a right click cancels it, no menu")
w.insetstart()
drag(QPoint(200, 200), QPoint(202, 203))
check(not w.insetwins(), "a click puts none")

# a drag and h1 picked: an h1 chart there, on top, up to the m1 chart's now
X = vp.width() - 600
w.insetstart()
drag(QPoint(X, 80), QPoint(X + 550, 480), "h1")
ins = w.insetwins()
check(len(ins) == 1, "an inset made")
p = ins[0]
f = p.insetframe
r = f.geometry().translated(-vp.pos())
check(p.datashowntf == 60 and p.view.hasimage() and p.datakey is not None, "it shows an h1 chart")
check(f.parent() is w.view and f.isVisible() and r.x() == X and r.y() == 80 and r.width() == 551 and r.height() == 401,
	"in the rectangle dragged, over the chart: " + str(r))
check(p.candleends.get(p.datakey) == w.multiendof(last), "it ends at the now of the chart")
check(m15.dayof(p.datageom.lastend() - 1) == last[1], "on its day")

# a rectangle too small is made as large as a chart can be
w.insetstart()
drag(QPoint(40, 600), QPoint(140, 650), "h4")
q = w.insetwins()[1]
check(q.datashowntf == 240 and q.insetframe.width() == insets.INSETMIN and q.insetframe.height() == insets.INSETMIN,
	"a small one grown to INSETMIN")

# the window resized: they keep their place in it
W0 = vp.width()
w.resize(1300, 800)
settle()
r2 = f.geometry().translated(-vp.pos())
check(abs(r2.x() - r.x() * vp.width() / W0) <= 2 and r2.right() < vp.width(), "the same place after a resize: " + str(r2))
w.resize(1600, 950)
settle()

# another day picked: they go to its now
w.pickdata(before, force=True)
settle()
check(p.candleends.get(p.datakey) == w.multiendof(before) and m15.dayof(p.datageom.lastend() - 1) == before[1],
	"another day picked: the inset to its now")

# the chart scrolled: the inset follows its time (as the panes of the multi-TF view do)
check(set(w.synccharts()) == {p, q} and w in p.synccharts(), "the chart and its insets move together")

# its menu: time frame, move or resize, remove
m = QMenu(w)
w.addinsetitems(m, p)
texts = [a.text() for a in m.actions()]
check("Move or Resize HTF Graph" in texts and "Remove HTF Graph" in texts and "HTF Graph Time Frame" in texts,
	"its own menu: " + str(texts))
w.setinsettf(p, 240)
settle()
check(p.datashowntf == 240, "its time frame changed")
w.insetstart(p)
drag(QPoint(300, 100), QPoint(700, 500))
r3 = p.insetframe.geometry().translated(-vp.pos())
check(len(w.insetwins()) == 2 and r3.x() == 300 and r3.y() == 100, "moved: " + str(r3))

# a capture of the chart has them drawn in it
plain = QImage(w.dataimage)
path = w.chartfile()
check(path.endswith("-insets.png"), "the chart's file with the insets: " + path)
img = QImage(path)
check(img.size() == plain.size(), "as large as the chart")
diff = sum(img.pixel(x, y) != plain.pixel(x, y) for x in range(310, 690, 23) for y in range(110, 490, 19))
check(diff > 50, f"the inset drawn where it is ({diff} pixels differ)")
name = w.takecapture()	# the camera: Add Chart as Capture
check(name is not None and os.path.exists(w.journal.file(name)), "the camera made a capture: " + str(name))
cap = QImage(w.journal.file(name))
diff = sum(cap.pixel(x, y) != plain.pixel(x, y) for x in range(310, 690, 23) for y in range(110, 490, 19))
check(cap.size() == plain.size() and diff > 50, f"with the inset in it ({diff} pixels differ)")
w.setdatamode(True)
settle()
out = os.path.join(tempfile.mkdtemp(), "chart.png")
check(w.savechart(out) and os.path.exists(out), "savechart with them")

# removed; and all gone back in the captures
w.dropinset(q)
settle()
check(w.insetwins() == [p] and q not in w.synccharts(), "one removed")
w.setmultitf(True)
settle()
check(not w.insetwins(), "the multi-TF view drops them")
w.setmultitf(False)
settle()
w.insetstart()
drag(QPoint(X, 80), QPoint(X + 550, 480), "h1")
check(len(w.insetwins()) == 1, "one again")
w.setdatamode(False)
settle()
check(not w.insetwins(), "the captures drop them")
w.close()
print("ALL OK")
