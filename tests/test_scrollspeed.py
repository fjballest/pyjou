#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_scrollspeed.py
# Scrolling a data chart stays smooth with indicators on that draw a lot,
# and with another window open in the multi-TF view (Francisco, Dec 25
# 2026: a guard so a change doesn't make it slow again). The steps are
# timed against the same chart without indicators, so a slower machine
# doesn't fail it: what is checked is what the indicators and the other
# window add, that no step is a hitch (much slower than the others), and
# an upper bound for a step. The bounds are what it takes now with some
# room (Dec 27 2026, his ask: never perceived slower than now). Windows
# are timed only once settled: indicators run, panes resized and drawn.
# Those bounds are relative to the bare chart, so the steps are also
# timed in units of a fixed drawing of the test's own (refdraw), which a
# slower or faster machine moves as well: the bare step, the step with
# indicators, alone or with the other window, its slowest steps, and how
# long the panes that follow take to catch up once it stops.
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

from PySide6.QtCore import QLineF, QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QWheelEvent
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
import sandbox  # noqa: F401 (settings and sockets of its own)
import indicators
import m15
import mainwin
import query

STEPS = 30	# wheel steps timed, each a burst drawn once
STEPPX = 40	# pixels a step scrolls
MAXSTEP = 0.25	# seconds a step may take at most (about 0.1 now in the container)
INDSLOWER = 6.0	# times slower than without indicators a step may be (4 to 4.7 now: the bare step is short, so noisy)
MULTISLOWER = 2.0	# and with a multi-TF window open too (1.1 to 1.6 now; 2.5 before Dec 25)
HITCH = 2.5	# times the median step the slowest one may take (about 1.2 now)
TRIES = 3	# runs of the steps timed, the fastest kept: a busy machine slows some, a slower app all

# What a step may take in units of refdraw (2.2 ms on Francisco's Mac):
# what it takes now (Dec 27 2026) and a third more, about what starts
# to be felt; the slowest steps (SLOWQ of them) too, seen as stutter.
BARESTEPS = 3.8	# a step without indicators (2.8 now)
INDSTEPS = 13.0	# with the indicators on, alone or with a multi-TF window open (10 now)
SLOWSTEPS = 14.0	# the slowest steps with indicators (10.5 now)
CATCHUP = 15.0	# a pane that follows, drawn once it stops (FOLLOWMS later; 11.5 now)
SLOWQ = 0.9	# the quantile of the steps taken as the slowest ones
REFRUNS = 31	# runs of refdraw, the fastest kept (as the steps' fastest run)
SLACK = 0.001	# seconds added to each bound, for machines so fast refdraw is noise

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

def busy(w):
	"""whether window w (or pane) still has work queued: indicators to
	run, a move to draw or a resize to fill"""
	timer = getattr(w, "resizetimer", None)
	return (getattr(w, "datamoving", False) or getattr(w, "datapending", False)
		or (timer is not None and timer.isActive()))

def settle(w, limit=120):
	"""till window w and its panes have their indicators run and are
	drawn at their sizes"""
	end = time.time() + limit
	while time.time() < end:
		app.processEvents()
		wins = [w] + [p for _, p in w.multiwins()] if w.multion() else [w]
		if not any(busy(x) for x in wins):
			break
		time.sleep(0.02)
	app.processEvents()

def smooth(took, what):
	"""steps took (seconds) without a hitch and under MAXSTEP"""
	m = statistics.median(took)
	check(max(took) <= max(HITCH * m, m + 0.02) and max(took) <= MAXSTEP,
		f"{what}: no step a hitch, the slowest {1000 * max(took):.0f} ms (median {1000 * m:.0f} ms)")
	return m

def refdraw():
	"""seconds of a fixed drawing like a chart's (boxes, lines, text, made
	in Python), the fastest of a few: the unit of the bounds above"""
	img = QImage(1600, 950, QImage.Format.Format_ARGB32_Premultiplied)
	fill, took = QColor(20, 120, 200, 120), []
	for _ in range(REFRUNS):
		t = time.perf_counter()
		img.fill(QColor("white"))
		p = QPainter(img)
		p.setRenderHint(QPainter.RenderHint.Antialiasing)
		for i in range(1500):
			x, y = (i * 37) % 1580, (i * 53) % 930
			p.fillRect(QRectF(x, y, 6, 20 + i % 30), fill)
			p.drawLine(QLineF(x, y, x + 12, y + 3))
			if i % 10 == 0:
				p.drawText(QPointF(x, y), str(i))
		p.end()
		took.append(time.perf_counter() - t)
	return min(took)

def slowest(took):
	"""the time of the slowest steps of took (see SLOWQ)"""
	return sorted(took)[int(SLOWQ * (len(took) - 1))]

def units(t, bound, what):
	"""t seconds, just timed, is no more than bound units of refdraw, timed
	now too: the machine's speed drifts (four times in the container)"""
	ref = refdraw()
	check(t <= bound * ref + SLACK, f"{what}: {1000 * t:.1f} ms, {t / ref:.1f} units of {1000 * ref:.2f} ms (at most {bound})")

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

def steps(w, n=STEPS, turn=5, way=1):
	"""the seconds each of n wheel steps over the chart of window w takes,
	drawn (turn of them left, then right, so it stays in the day; the
	other way first when way is -1)"""
	vp = w.view.viewport()
	g = w.datageom
	at = w.view.mapFromScene(QPointF(g.L + g.pw * 0.4, g.T + g.ph * 0.5))
	took = []
	for i in range(n):
		dx = way * (STEPPX if (i // turn) % 2 == 0 else -STEPPX)
		ev = QWheelEvent(QPointF(at), QPointF(vp.mapToGlobal(at)), QPoint(dx, 0), QPoint(3 * dx, 0),
			Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.ScrollUpdate, False)
		t = time.perf_counter()
		QApplication.sendEvent(vp, ev)
		app.processEvents()
		w.dataviewnow()	# the burst's last view drawn now, not 15 ms later
		app.processEvents()
		took.append(time.perf_counter() - t)
	return took

def besteps(w):
	"""the steps of the fastest (by median) of TRIES runs on window w"""
	return min((steps(w) for _ in range(TRIES)), key=statistics.median)

refdraw()	# warm
w = window(2)
indicators.setfolders([src])
for name in SCRIPTS:	# as the Indicators menu does: off in this window
	w.setindicator(name, False)
settle(w)
bare = smooth(besteps(w), "without indicators")
units(bare, BARESTEPS, "a step without indicators")
for name in SCRIPTS:
	w.setindicator(name, True)
settle(w)
check(w.dataoverlay is not None, "the indicators drawn on the chart")
del saves[:]
withind = besteps(w)
check(not saves, f"no image saved while it scrolls: {len(saves)}")
ind = smooth(withind, "with indicators")
check(ind <= max(INDSLOWER * bare, bare + 0.02),
	f"a step with indicators: {1000 * ind:.0f} ms (without {1000 * bare:.0f} ms)")
units(ind, INDSTEPS, "a step with indicators")
units(slowest(withind), SLOWSTEPS, "its slowest steps")
check(not w.datapending or w.datamoving, "the indicators are not run while it moves")
other = window(15, multi=True)
check(other.multion() and len(list(other.multiwins())) == 6, "another window in the multi-TF view, its indicators run")
settle(w)
settle(other)
drawn = []	# the panes drawn while it scrolls: none, they follow once it stops (they are drawn in this process)
w.FOLLOWMS = 2000	# a stop longer than any step, even with the machine busy
for _, p in other.multiwins():
	p.renderdata = (lambda f, p=p: lambda *a, **k: (drawn.append(p), f(*a, **k))[1])(p.renderdata)
withmulti = besteps(w)
check(not drawn, f"no pane drawn while it scrolls: {len(drawn)}")
multi = smooth(withmulti, "with it open")
check(multi <= max(MULTISLOWER * ind, ind + 0.02),
	f"with it open: {1000 * multi:.0f} ms a step (alone {1000 * ind:.0f} ms)")
units(multi, INDSTEPS, "a step with it open")
units(slowest(withmulti), SLOWSTEPS, "its slowest steps")
check(not any(p.datapending for _, p in other.multiwins()), "its panes were not stopped and drawn again")
def catchup(way):
	"""the seconds a pane takes to follow once it stops away from where it
	was (the steps above end where they began), and the panes drawn"""
	del drawn[:]
	steps(w, 8, turn=8, way=way)
	w.followtimer.stop()	# it stopped: the panes follow now, as when FOLLOWMS is up
	t = time.perf_counter()
	w.follownow()
	app.processEvents()
	n = len(set(map(id, drawn)))
	return (time.perf_counter() - t) / max(n, 1), n

tries = [catchup(1 if k % 2 == 0 else -1) for k in range(TRIES)]	# there and back: some may need no pane moved
check(tries[0][1] > 0, f"panes followed it: {[n for _, n in tries]} of 6")
caught = max(tries, key=lambda x: x[1])[0]	# the one with the most panes
units(caught, CATCHUP, "a pane caught up")
print("ALL OK")
sys.stdout.flush()	# os._exit doesn't: the lines above were lost when piped
os._exit(0)
