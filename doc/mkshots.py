#
# The screenshots of the README and the manual, taken again after the UI
# changes: a sample journal made up here (m1 candles of a random walk, no
# user data), each window opened on it and grabbed. Run from the top of
# the repo:
#
#	QT_QPA_PLATFORM=offscreen python3 doc/mkshots.py [shot...]
#
# with no shots it takes them all; -l lists them. The same tool, the same
# way, is in RoadBook (rb doc/mkshots.py).
#
import os
import shutil
import sys
import tempfile
from datetime import date, timedelta

TOP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, TOP)
sys.path.insert(0, os.path.join(TOP, "tests"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
D = os.path.join(tempfile.gettempdir(), "trade")	# as the user's /u/trade, shown in the shots
shutil.rmtree(D, ignore_errors=True)
os.makedirs(D)
os.environ["HOME"] = D

import json
import numpy as np
from PySide6.QtCore import QTimer
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
import sandbox	# the settings, sockets and downloads of the tests: none of the user's
import indicators
import link
import m15
import mainwin
import query
mainwin.MainWindow.startocr = lambda self, entries=None: None	# no tags read: the OCR would start this script again
import datamode
datamode.flash = lambda win: None	# no camera flash over the captures taken

SEED = 2026	# the sample is the same every time
SYMBOL = "MNQ"
START, END = date(2026, 6, 1), date(2026, 12, 24)
PRICE = 21000.0	# where the sample starts
DAYMIN = 23 * 60	# m1 candles of a day: 18:00 to 17:00 New York
VOL = ((-6, 0.6), (3, 1.3), (8, 1.0), (9.5, 2.6), (11, 1.4), (13.5, 1.8), (16, 0.8))	# (hour, how far a candle goes): Asia, London, NY

# the sample indicators, in Pine as TradingView's: the levels of the day
# before and the fair value gaps of the chart (the sessions are DayJournal's)
LEVELS = """//@version=5
indicator("Day Levels", overlay = true)
[ph, pl] = request.security(syminfo.tickerid, "D", [high[1], low[1]], lookahead = barmerge.lookahead_on)
plot(ph, "PDH", color.green, 2)
plot(pl, "PDL", color.red, 2)
"""
FVGS = """//@version=5
indicator("FVGs", overlay = true, max_boxes_count = 100)
up = input.color(color.green, "bull")
dn = input.color(color.red, "bear")
min = input.float(0.6, "least size (x ATR)")
atr = ta.atr(14)
if low > high[2] and low - high[2] > min * atr
	box.new(bar_index - 2, low, bar_index + 6, high[2], border_color = up, bgcolor = color.new(up, 80), text = "FVG", text_color = up, text_size = size.tiny)
if high < low[2] and low[2] - high > min * atr
	box.new(bar_index - 2, low[2], bar_index + 6, high, border_color = dn, bgcolor = color.new(dn, 80), text = "FVG", text_color = dn, text_size = size.tiny)
"""

def utcof(n, hours):
	"""the UTC time (s) of day number n at hours, New York time"""
	wall = n * 86400 + int(hours * 3600)
	return wall - m15.nyoffset(wall + 5 * 3600)

def sampledata(dir):
	"""m1 and m15 candles of a random walk, START to END, in journal dir"""
	rnd = np.random.default_rng(SEED)
	hours = -6 + np.arange(DAYMIN) / 60
	vol = np.interp(hours, *zip(*VOL))
	days = [n for n in range(query.dayn(START), query.dayn(END)) if (n + 3) % 7 < 5]
	rows = []
	p = PRICE
	trend = 0.0
	for n in days:
		trend = 0.7 * trend + rnd.normal(0, 0.6) + (PRICE - p) / 3000	# some days go one way, around PRICE
		moves = (rnd.normal(trend * 0.03, 1, DAYMIN) + 0.2 * np.sin(np.arange(DAYMIN) / 40)) * vol * 3
		c = p + np.cumsum(moves)
		o = np.concatenate(([p], c[:-1]))
		h = np.maximum(o, c) + np.abs(rnd.normal(0, 1.5, DAYMIN)) * vol
		l = np.minimum(o, c) - np.abs(rnd.normal(0, 1.5, DAYMIN)) * vol
		t = np.array([utcof(n, x) for x in hours])
		rows.append(np.column_stack((t, *(np.round(x * 4) / 4 for x in (o, h, l, c)))))
		p = float(c[-1])
	rows = np.concatenate(rows)
	m15.writerows(os.path.join(dir, m15.filename(SYMBOL, rows[0][0], 1)), rows)
	m15.writerows(os.path.join(dir, m15.filename(SYMBOL, rows[0][0], 15)), m15.resample(rows, 15))
	return days, rows

def sampleindicators():
	src = os.path.join(D, "pine")
	os.makedirs(src)
	paths = []
	for name, text in (("Day Levels", LEVELS), ("FVGs", FVGS)):
		paths.append(os.path.join(src, name + ".txt"))
		with open(paths[-1], "w", encoding="utf-8") as f:
			f.write(text)
	indicators.importfiles(paths)

def settle(n=40):
	for _ in range(n):
		app.processEvents()

def grab(w, path, crop=None):
	settle()
	img = w.grab()
	if crop:
		img = img.copy(*crop)
	img.save(os.path.join(TOP, path))
	print("mkshots:", path, img.width(), "x", img.height())

def gaps(g):
	"""the fair value gaps of the candles of chart geometry g, biggest
	first: [(size, k, top, bottom, up)], k the candle after the gap"""
	_, o, h, l, c, _ = g.bars
	n = g.shownbars()
	fs = []
	for k in range(2, n):
		if l[k] > h[k - 2]:
			fs.append((l[k] - h[k - 2], k - 1, l[k], h[k - 2], True))
		if h[k] < l[k - 2]:
			fs.append((l[k - 2] - h[k], k - 1, l[k - 2], h[k], False))
	return sorted(fs, reverse=True)

def rect(g, k0, k1, top, bot, color, label):
	"""a rectangle of the Rect menu, from candle k0 to k1, top to bot"""
	x = lambda k: g.X((g.bars[0][k] - g.bars[5]) / g.unit)
	y0, y1 = g.Y(top), g.Y(bot)
	return {"kind": "rect", "rect": [x(k0), y0, x(k1) - x(k0), y1 - y0], "color": color, "width": 1,
		"fill": color, "alpha": 60, "label": label, "align": "center"}

NOTES = """Two FVGs on the way up from the London low and an IFVG+ after the NY open.
Entry in the second FVG, target the high of the day before. #fvg #ifvg"""

def capture(w, n):
	"""a capture of day number n from its m5 chart, with two FVGs and an
	IFVG+ drawn on it and notes; its name"""
	w.setdatamode(True)
	w.showdata(("d", m15.Data.daydate(n)), force=True)
	settle()
	g = w.datageom
	n0 = g.shownbars()
	fs = [f for f in gaps(g) if n0 // 3 < f[1] < n0 - 20]
	ups = []
	for f in (f for f in fs if f[4]):	# two apart
		if len(ups) < 2 and all(abs(f[1] - u[1]) > 30 for u in ups):
			ups.append(f)
	down = [f for f in fs if not f[4]][:1]
	shapes = [rect(g, k - 1, k + 30, top, bot, "#f7a600", "FVG") for _, k, top, bot, _ in ups]
	shapes += [rect(g, k - 1, k + 40, top, bot, "#2962ff", "IFVG+") for _, k, top, bot, _ in down]
	name = w.addchart()
	j = w.journal
	j.load()
	e = j.find(name)
	j.savedrawing(e, {"shapes": shapes})
	return name

def captures(w, days):
	"""captures of the days, the one before last with drawings and notes; its name"""
	w.setdatamode(True)
	w.picktf(5)
	for n in days[:-2] + days[-1:]:
		w.showdata(("d", m15.Data.daydate(n)), force=True)
		settle()
		w.addchart()
	name = capture(w, days[-2])
	w.setdatamode(False)
	settle()
	j = w.journal
	j.load()
	j.savenotes(j.find(name), NOTES)
	w.statusBar().clearMessage()
	return name

def showcapture(w, name):
	w.journal.load()
	w.applysearch()
	e = w.journal.find(name)
	w.show_(e, force=True)
	w.notes.blockSignals(True)
	w.notes.setPlainText(e.notes)	# as read again, not the ones pending from before
	w.notes.blockSignals(False)
	w.tagslabel.clear()	# no tags read (no OCR)
	settle()

def fvg1(w, s, path):
	showcapture(w, s["capture"])
	grab(w, path)

def fvg2(w, s, path):
	showcapture(w, s["capture"])
	for panel, a in ((w.left, w.listact), (w.bottom, w.notespanelact)):
		w.showpanel(panel, a, False)
	settle()
	for _ in range(2):
		w.view.zoom(1.25)
	grab(w, path)
	for panel, a in ((w.left, w.listact), (w.bottom, w.notespanelact)):
		w.showpanel(panel, a, True)

def composed(w, dialogs, path):
	"""w grabbed with dialogs [(dialog, (x, y))] over it, where they are
	shown on a screen (offscreen they are not placed)"""
	settle()
	img = w.grab()
	p = QPainter(img)
	for d, at in dialogs:
		p.drawPixmap(*at, d.grab())
	p.end()
	img.save(os.path.join(TOP, path))
	print("mkshots:", path, img.width(), "x", img.height())

def dataday(w, n, tf):
	w.setdatamode(True)
	w.picktf(tf)
	w.showdata(("d", m15.Data.daydate(n)), force=True)
	settle()

def matchweek(w, s, path):
	"""Edit ▸ Match Week on the Tuesday of the last week"""
	w.resize(1500, 985)
	dataday(w, s["days"][-2], 15)
	w.matchweek()
	d = w.matchdlg
	settle()
	composed(w, [(d, (w.width() - d.width() - 20, w.height() - d.height() - 20))], path)
	d.close()
	w.clearmatch()
	w.resize(1600, 1000)

def indicators_(w, s, path):
	"""the sample indicators on, in m15, with the inputs of FVGs"""
	dataday(w, s["days"][-3], 15)
	for name in ("Day Levels", "FVGs"):
		w.setindicator(name, True)
	w.redrawdata(wait=True)
	settle()
	def shoot():
		d = QApplication.activeModalWidget()
		d.resize(d.sizeHint())
		composed(w, [(d, (w.width() - d.width() - 40, 160))], path)
		d.reject()
	QTimer.singleShot(200, shoot)
	w.indicatorinputs("FVGs")
	for name in ("Day Levels", "FVGs"):
		w.setindicator(name, False)

QUERY = "share day takes asia.low then asia.high by weekday tf 5"

def queries(w, s, path):
	"""View ▸ Queries: the days that took the Asia low, then its high"""
	w.setdatamode(True)
	w.queries()
	q = w.querywin
	q.resize(1100, 640)
	q.edit.setEditText(QUERY)
	q.run()
	grab(q, path)
	q.close()

def multitf(w, s, path):
	"""a trade sent from RoadBook for the multi-TF view"""
	n = s["days"][-3]
	rows = s["rows"]
	am = rows[(rows[:, 0] >= utcof(n, 9.5)) & (rows[:, 0] < utcof(n, 10.5))]
	at = int(am[np.argmin(am[:, 4])][0])	# in at the low of the open
	on = rows[(rows[:, 0] > at + 600) & (rows[:, 0] < at + 5400)]
	out = on[np.argmax(on[:, 4])]	# out at the best close after it
	w.resize(1800, 1000)
	r = {"instrument": "NASDAQ", "names": ["MNQ*"], "at": at, "exitat": int(out[0]), "dir": 1, "trade": 4,
		"price": price(rows, at), "exitprice": float(out[4]), "multitf": True}
	r["out"] = r["exitprice"] - r["price"]
	mainwin.gotorequest(link.parse(json.dumps(r)), w)
	settle(80)
	grab(w.grid, path)
	w.setmultitf(False)
	w.resize(1600, 1000)

def price(rows, t):
	"""the close of the m1 candle of rows at UTC time t"""
	return float(rows[int(np.searchsorted(rows[:, 0], t, "right")) - 1][4])

SHOTS = {	# name: (file, what takes it)
	"fvg1": ("screenshots/fvg1.png", fvg1),
	"fvg2": ("screenshots/fvg2.png", fvg2),
	"matchweek": ("screenshots/matchweek.png", matchweek),
	"indicators": ("screenshots/indicators.png", indicators_),
	"queries": ("screenshots/queries.png", queries),
	"multitf": ("doc/img/multitf.png", multitf),
}

def main():
	names = sys.argv[1:] or list(SHOTS)
	if names == ["-l"]:
		for n, (p, _) in SHOTS.items():
			print(n, p)
		return
	bad = [n for n in names if n not in SHOTS]
	if bad:
		sys.exit(f"mkshots: no shot {', '.join(bad)} (-l lists them)")
	j = os.path.join(D, "DayJournalNQ")
	os.makedirs(j)
	days, rows = sampledata(j)
	mainwin.recentjournals = lambda: [j]
	w = mainwin.MainWindow(j)
	w.resize(1600, 1000)
	w.show()
	sampleindicators()
	indicators.setenabled([])	# on only for their shot
	settle()
	s = {"days": days, "rows": rows}	# the sample, as the shots need it
	s["capture"] = captures(w, days[-8:-1])
	for n in names:
		p, fn = SHOTS[n]
		fn(w, s, p)
	shutil.rmtree(D, ignore_errors=True)

if __name__ == "__main__":
	main()
