#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_fuzzview.py [seed [steps]]
# Random moves on the data charts, as a user makes them: days and weeks
# picked, time frames, zooms, scrolls, Fit, the last-candle and fit
# buttons, pages and continuous, the multi-TF view, the window resized,
# the hours of a day and the margin's share set.
# The last day of the data is going on (it ends at noon). After each one
# the chart must show a view inside the times it can move over, with
# its prices the right way up, and no error raised. With no seed, a few
# seeds run, briefly.
#
import math
import os
import random
import sys
import tempfile
import time
import traceback
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()

import numpy as np

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import query
import sandbox
import dataview
import settingswin
from util import ocrworker
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

SEEDS = 4
STEPS = 40
TFS = [1, 3, 5, 15, 60, 240, m15.DAILY, m15.WEEKLY]
EPS = 1e-6

# three weeks of m1 candles, the last day up to noon (m15 made from them)
DAYS = [n for n in range(query.dayn(date(2026, 11, 23)), query.dayn(date(2026, 12, 12))) if (n + 3) % 7 < 5]
J = tempfile.mkdtemp()
rows = []
for k, n in enumerate(DAYS):
	last = (12 - m15.DAYSTART) * 60 if n == DAYS[-1] else 23 * 60
	for c in range(last):
		wall = n * 86400 + m15.DAYSTART * 3600 + c * 60
		t = wall - m15.nyoffset(wall + 5 * 3600)
		p = 1000 + 40 * np.sin((k * 1380 + c) / 300.0) + k
		rows.append([t, p, p + 1, p - 1, p + 0.25])
rows = np.array(rows, dtype=float)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 1)), rows)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 15)), m15.resample(rows, 15))

LASTDAY = query.daydate(DAYS[-1])
errors = []	# raised in slots and timers, which Qt only prints
def hook(*exc):
	errors.append("".join(traceback.format_exception(*exc)))
	print(errors[-1], file=sys.stderr, flush=True)	# one at the top level ends the run
sys.excepthook = hook

ok = True
def check(c, what):
	global ok
	if not c:
		print("FAIL " + what, flush=True)
	ok = ok and c
	return c

def settle():
	for _ in range(10):
		app.processEvents()
		time.sleep(0.005)

class Fuzz:
	def __init__(self, w, seed):
		self.w, self.r, self.seed, self.log = w, random.Random(seed), seed, []

	def pick(self):
		r = self.r
		n = r.choice(DAYS)
		d = query.daydate(n)
		key = ("d", d) if r.random() < 0.6 else ("w", query.daydate(n - (n + 3) % 7))
		self.w.pickdata(key)
		return f"pick {key}"

	def tf(self):
		tf = self.r.choice(TFS)
		g, old = self.w.datageom, self.w.datatf
		self.w.setdatatf(tf)
		settle()
		n = self.w.datageom
		if (g is not None and n is not None and g.ok and n.ok and not g.periods and not n.periods
				and not self.w.multion() and tf != old):	# as wide candles, ending where it ended
			t1 = min(g.vt1, n.lim[1])
			span = (g.vt1 - g.t0) * tf / old
			whole = span >= n.lim[1] - n.lim[0] - EPS
			check(whole or n.vt1 <= t1 + EPS, f"seed {self.seed}: {old} to {tf} ends at {n.vt1:.6g}, not {t1:.6g}")
			check(whole or n.t0 <= n.lim[0] + EPS or abs((n.vt1 - n.t0) - span) < EPS or n.vt1 < t1 - EPS,
				f"seed {self.seed}: {old} to {tf} shows {n.vt1 - n.t0:.6g}, not {span:.6g}")
		return f"tf {old} to {tf}"

	def zoom(self):
		v = self.w.view.viewport()
		at = QPoint(self.r.randrange(max(1, v.width())), self.r.randrange(max(1, v.height())))
		f = self.r.choice([0.5, 0.8, 1.25, 2, 4])
		self.w.datazoom(f, at)
		return f"zoom {f} at {at.x()},{at.y()}"

	def pan(self):
		g = self.w.datageom
		if g is None:
			return "pan none"
		span = g.vt1 - g.t0
		dt, dp = self.r.uniform(-1.5, 1.5) * span, self.r.uniform(-0.5, 0.5) * (g.top - g.bot)
		self.w.setdataview(self.w.pendinggeom(g).panned(dt, dp))
		return f"pan {dt:.3g} {dp:.3g}"

	def fit(self):
		self.w.setdataview(None)
		return "fit"

	def button(self):
		g = self.w.datageom
		if g is None:
			return "button none"
		which = self.r.choice(["last", "fit"])
		v = g.lastview() if which == "last" else g.fitview()
		if v is not None:
			self.w.setdataview(v)
		return f"{which} button"

	def cont(self):
		self.w.contact.setChecked(not self.w.contact.isChecked())
		self.w.togglecont()
		return f"continuous {self.w.contact.isChecked()}"

	def multi(self):
		on = not self.w.multion()
		self.w.setmultitf(on)
		return f"multi-TF {on}"

	def resize(self):
		self.w.resize(self.r.randrange(700, 1900), self.r.randrange(500, 1100))
		return f"resize {self.w.width()}x{self.w.height()}"

	def hours(self):
		"""Settings ▸ Data View: the hours of a day (or all of them)"""
		s = settingswin.settings()
		if self.r.random() < 0.3:
			s.remove(settingswin.DAYFROM)
			s.remove(settingswin.DAYTO)
			got = "all"
		else:
			a, b = self.r.choice([-6, -4, -1.5, 0, 3]), self.r.choice([8, 11.5, 12, 17])
			s.setValue(settingswin.DAYFROM, a)
			s.setValue(settingswin.DAYTO, b)
			got = f"{a} to {b}"
		self.w.redrawall()
		return f"hours {got}"

	def share(self):
		"""the margin's grip dragged (a share of the width), or let go to auto"""
		share = self.r.choice([None, 0.1, 0.3, 0.6, 0.8])
		self.w.setmarginshare(share)
		self.w.redrawall()
		return f"margin share {share}"

	OPS = [(pick, 4), (tf, 4), (zoom, 4), (pan, 4), (fit, 1), (button, 2), (cont, 1), (multi, 1), (resize, 1), (hours, 1), (share, 1)]

	def step(self):
		fns, weights = zip(*self.OPS)
		self.log.append(self.r.choices(fns, weights)[0](self))
		settle()
		return self.invariants()

	@staticmethod
	def islast(key):
		"""whether key is the day or week going on"""
		kind, d = key
		return d == LASTDAY if kind == "d" else d <= LASTDAY < d + timedelta(days=7)

	def invariants(self):
		where = f"seed {self.seed} after {self.log[-1]}"
		good = check(not errors, f"{where}: raised\n{''.join(errors)}")
		errors.clear()
		panes = self.w.multiwins()[1:] if self.w.multion() else []	# those of a multi-TF view gone are hidden
		for name, win in [("window", self.w)] + [(f"pane {tf}", p) for tf, p in panes]:
			g = win.datageom
			if g is None or not g.ok:
				continue
			nums = (g.top, g.bot, g.t0, g.vt1, g.t1)
			v = f"view {g.top:.6g} {g.bot:.6g} {g.t0:.6g} {g.vt1:.6g} lim {g.lim[0]:.6g} {g.lim[1]:.6g}"
			good &= check(all(math.isfinite(x) for x in nums), f"{where}: {name}: {v} not all numbers")
			good &= check(g.t0 < g.vt1 <= g.t1 + EPS and g.top > g.bot, f"{where}: {name}: {v} upside down or empty")
			good &= check(g.t0 >= g.lim[0] - EPS and g.vt1 <= g.lim[1] + EPS, f"{where}: {name}: {v} past the times it has")
			share = win.marginshare()
			if share is not None and not g.periods:	# the grip set by hand: that share of the width
				got = (g.X(g.t1) - g.X(g.vt1)) / g.pw	# as drawn: nights squeezed
				good &= check(abs(got - min(share, dataview.MAXSHARE)) < 1e-6,
					f"{where}: {name}: margin {got:.4g}, not {share}")
			key = win.datakey
			alone = name == "window" and not self.w.multion()
			if (alone and key is not None and key[0] == "d" and not g.periods and not self.islast(key)
					and (*key, win.datashowntf) not in win.datazooms):	# not moved by hand: its hours
				a, b = settingswin.daywindow()
				good &= check(abs(g.t0 - a) < EPS and abs(g.vt1 - b) < EPS, f"{where}: {v}, not the hours {a} to {b}")
			if alone and self.islast(key) and not g.periods and g.lastend() is not None:
				now = g.tx(g.lastend())
				good &= check(g.vt1 <= now + EPS,
					f"{where}: the day going on shown past its now ({g.vt1:.6g} > {now:.6g}), not as its margin")
		return good

def run(w, seed, steps):
	f = Fuzz(w, seed)
	for _ in range(steps):
		if not f.step():
			print("steps:\n\t" + "\n\t".join(f.log), flush=True)
			return

w = mainwin.MainWindow(J)
w.resize(1500, 850)
w.show()
w.setdatamode(True)
settle()
args = [int(a) for a in sys.argv[1:]]
if args:
	run(w, args[0], args[1] if len(args) > 1 else STEPS)
else:
	for s in range(SEEDS):
		run(w, s, STEPS)
print("ALL OK" if ok else "FAILED", flush=True)
os._exit(0 if ok else 1)
