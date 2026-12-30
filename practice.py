#
# the practice journal of the tutorials (Help ▸ Tutorials, util/tutor.py):
# made up m1 candles of the last weeks, in a journal of its own in a
# temporary directory, so the lessons can be followed without touching a
# real journal. Being temporary, it is never a recent journal nor the one
# DayJournal starts with; it is made again once the system removes it.
#
import os
import tempfile
from datetime import date, timedelta

import numpy as np

import jconf
import m15

LABEL = "Open the Practice Journal"
NAME = "DayJournalPractice"
DAYS = 15		# trading days of candles, up to yesterday
DAYMINS = 23 * 60	# m1 candles of a trading day (18:00 to 17:00 New York)
START = 20000.0	# the first price
VOL = 1.6		# of the prices of a minute
SEED = 7		# the same candles every time

dir = None	# where it is made: in the temporary directory by default

def where():
	return dir or os.path.join(tempfile.gettempdir(), NAME)

def tradingdays(last, n):
	"""the n days Monday to Friday up to last"""
	out, d = [], last
	while len(out) < n:
		if d.weekday() < 5:
			out.append(d)
		d -= timedelta(days=1)
	return out[::-1]

def candles(days):
	"""[(time, o, h, l, c)] of m1 for days: a random walk with a drift of
	its own each day, so some trend and some go sideways"""
	rng = np.random.default_rng(SEED)
	rows, p = [], START
	for d in days:
		t0 = int(m15.daystart([m15.Data.dayn(d)])[0])
		drift = rng.choice((-0.25, 0.0, 0.0, 0.25))
		for k in range(DAYMINS):
			o = p
			p = round(p + drift + rng.normal(0, VOL), 2)
			h = round(max(o, p) + abs(rng.normal(0, VOL / 2)), 2)
			l = round(min(o, p) - abs(rng.normal(0, VOL / 2)), 2)
			rows.append((t0 + 60 * k, o, h, l, p))
	return rows

def make(today=None):
	"""the practice journal, made if there is none; its directory"""
	d = where()
	if jconf.exists(d):
		return d
	os.makedirs(d, exist_ok=True)
	jconf.save(d, {"name": "Practice", "symbol": "MNQ", "tvsymbol": "", "auto": False})
	last = (today or date.today()) - timedelta(days=1)
	src = tempfile.mkdtemp(prefix="dj-practice-")
	path = os.path.join(src, "MNQ.m1.csv")
	with open(path, "w", encoding="utf-8") as f:
		f.write("time,open,high,low,close\n")
		for r in candles(tradingdays(last, DAYS)):
			f.write("%d,%g,%g,%g,%g\n" % r)
	m15.importfile(d, path)
	os.remove(path)
	os.rmdir(src)
	return d

def isin(win):
	"""whether win is on the practice journal"""
	j = getattr(win, "journal", None)
	return j is not None and os.path.realpath(j.dir) == os.path.realpath(where())

windows = []	# the practice windows open

def show(win):
	"""a window on the practice journal, in the data view, next to win;
	the window. It is made as New Window makes one, so it is not kept as a
	window to open at start, but with its list and notes"""
	import mainwin as M
	w = M.MainWindow(make())
	w.child = True	# never the main one, nor kept at quit
	w.setAttribute(M.Qt.WidgetAttribute.WA_DeleteOnClose)
	windows.append(w)
	w.destroyed.connect(lambda _=None, w=w: windows.remove(w) if w in windows else None)
	if win is not None:
		w.resize(win.size())
		w.move(win.pos() + M.QPoint(40, 40))
	w.show()
	if not w.datamode:
		w.setdatamode(True)
	return w
