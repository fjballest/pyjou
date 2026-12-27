#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_scrollspeed.py
# Scrolling a data chart stays smooth with indicators on that draw a lot,
# and with another window open in the multi-TF view (Francisco, Dec 25
# 2026: a guard so a change doesn't make it slow again). The steps are
# timed against the same chart without indicators, so a slower machine
# doesn't fail it: what is checked is what the indicators and the other
# window add, and an upper bound for a step.
#
import faulthandler
faulthandler.dump_traceback_later(400, exit=True)
import os
import statistics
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

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QImage, QWheelEvent
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
import sandbox  # noqa: F401 (settings and sockets of its own)
import indicators
import m15
import mainwin
import query

STEPS = 30	# wheel steps timed, each a burst drawn once
STEPPX = 40	# pixels a step scrolls
MAXSTEP = 0.4	# seconds a step may take at most, whatever the machine
INDSLOWER = 5.0	# times slower than without indicators a step may be (about 3 now)
MULTISLOWER = 2.0	# and with a multi-TF window open too (about 1.3 now; 2.5 before Dec 25)

# a journal of 10 trading days of m1 candles (m15 made from them)
days = [n for n in range(query.dayn(date(2026, 3, 2)), query.dayn(date(2026, 3, 16))) if (n + 3) % 7 < 5]
J = tempfile.mkdtemp()
rows = []
for k, n in enumerate(days):
	for c in range(23 * 60):
		wall = n * 86400 + (-6 * 3600) + c * 60
		t = wall - m15.nyoffset(wall + 5 * 3600)
		p = 1000 + 40 * np.sin((k * 1380 + c) / 300.0) + 8 * np.sin(c / 7.0) + k
		rows.append([t, p, p + 1.5, p - 1.5, p + 0.25])
rows = np.array(rows, dtype=float)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 1)), rows)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 15)), m15.resample(rows, 15))

# indicators that draw much, as Francisco's do: boxes, lines, labels, plots
SCRIPTS = {
	"Boxes": '''indicator("Boxes", overlay = true, max_boxes_count = 500)
if bar_index % 3 == 0
    box.new(bar_index, high, bar_index + 12, low, bgcolor = color.new(color.teal, 80), text = "fvg")
''',
	"Lines": '''indicator("Lines", overlay = true, max_lines_count = 500)
if bar_index % 4 == 0
    line.new(bar_index, close, bar_index + 1, close, extend = extend.right, color = color.purple)
''',
	"Labels": '''indicator("Labels", overlay = true, max_labels_count = 500)
if bar_index % 5 == 0
    label.new(bar_index, high, str.tostring(close), style = label.style_label_down)
''',
	"Plots": '''indicator("Plots", overlay = true)
plot(ta.sma(close, 20))
plot(ta.ema(close, 50), color = color.orange)
''',
}
src = tempfile.mkdtemp()
for name, text in SCRIPTS.items():
	p = os.path.join(src, name + ".pine")
	with open(p, "w", encoding="utf-8") as f:
		f.write(text)

def settle(w, limit=120):
	"""till the window's indicators are run and drawn"""
	end = time.time() + limit
	while time.time() < end:
		app.processEvents()
		if not getattr(w, "datamoving", False) and not getattr(w, "datapending", False):
			break
		time.sleep(0.02)
	app.processEvents()

def window(tf, multi=False):
	w = mainwin.MainWindow(J)
	w.resize(1600, 950)
	w.show()
	app.processEvents()
	w.setdatamode(True)
	w.showdata(("d", m15.Data.daydate(days[-2])), force=True)
	w.setdatatf(tf)
	if multi:
		w.setmultitf(True)
	settle(w)
	return w

saves = []	# images saved: none while it scrolls (each step saved its PNG and read it back)
realsave = QImage.save
def counted(img, *args):
	saves.append(args[0] if args else None)
	return realsave(img, *args)
QImage.save = counted

def steps(w):
	"""the seconds each wheel step over the chart of window w takes, drawn
	(left then right, so it stays in the day)"""
	vp = w.view.viewport()
	g = w.datageom
	at = w.view.mapFromScene(QPointF(g.L + g.pw * 0.4, g.T + g.ph * 0.5))
	took = []
	for i in range(STEPS):
		dx = STEPPX if (i // 5) % 2 == 0 else -STEPPX
		ev = QWheelEvent(QPointF(at), QPointF(vp.mapToGlobal(at)), QPoint(dx, 0), QPoint(3 * dx, 0),
			Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.ScrollUpdate, False)
		t = time.perf_counter()
		QApplication.sendEvent(vp, ev)
		app.processEvents()
		w.dataviewnow()	# the burst's last view drawn now, not 15 ms later
		app.processEvents()
		took.append(time.perf_counter() - t)
	return took

w = window(2)
indicators.setfolders([src])
for name in SCRIPTS:	# as the Indicators menu does: off in this window
	w.setindicator(name, False)
settle(w)
bare = statistics.median(steps(w))
for name in SCRIPTS:
	w.setindicator(name, True)
settle(w)
check(w.dataoverlay is not None, "the indicators drawn on the chart")
del saves[:]
withind = steps(w)
check(not saves, f"no image saved while it scrolls: {len(saves)}")
ind = statistics.median(withind)
check(ind <= max(INDSLOWER * bare, bare + 0.02) and max(withind) <= MAXSTEP,
	f"a step with indicators: {1000 * ind:.0f} ms (without {1000 * bare:.0f} ms, the slowest {1000 * max(withind):.0f} ms)")
check(not w.datapending or w.datamoving, "the indicators are not run while it moves")
other = window(15, multi=True)
check(other.multion() and len(list(other.multiwins())) == 6, "another window in the multi-TF view, its indicators run")
settle(w)
for _, p in other.multiwins():
	settle(p)
drawn = []	# the panes drawn while it scrolls: none, they follow once it stops (they are drawn in this process)
w.FOLLOWMS = 2000	# a stop longer than any step, even with the machine busy
for _, p in other.multiwins():
	p.renderdata = (lambda f, p=p: lambda *a, **k: (drawn.append(p), f(*a, **k))[1])(p.renderdata)
withmulti = steps(w)
check(not drawn, f"no pane drawn while it scrolls: {len(drawn)}")
multi = statistics.median(withmulti)
check(multi <= max(MULTISLOWER * ind, ind + 0.02) and max(withmulti) <= MAXSTEP,
	f"with it open: {1000 * multi:.0f} ms a step (alone {1000 * ind:.0f} ms, the slowest {1000 * max(withmulti):.0f} ms)")
check(not any(p.datapending for _, p in other.multiwins()), "its panes were not stopped and drawn again")
print("ALL OK")
os._exit(0)
