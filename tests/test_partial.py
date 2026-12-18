#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_partial.py
# a download from TradingView takes the m1 candle still going (Wed 9 Dec
# 2026 07:37 kept as O=H=L=C, a gap to the next one in the chart): it is
# left out, and the next download replaces candles stored half made, in
# m1 and in the m15 made from them. Prices keep their quarter ticks.
#
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from datetime import datetime, timezone

import autofeed
import m15
import tvfeed
import yahoofeed

def noyahoo(symbol, minutes=1):
	raise OSError("Yahoo: no downloads in the tests")

yahoofeed.bars = noyahoo	# what TradingView sends only

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

# Wed 9 Dec 2026 07:00 New York (EST) is 12:00 UTC
START = int(datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc).timestamp())

def candles(n):
	"""n whole m1 candles from START, as tvfeed.bars gives them"""
	out = []
	for k in range(n):
		p = 26400.25 + 2 * k
		out.append((START + 60 * k, p, p + 3.5, p - 1.75, p + 1.25, 10.0))
	return out

rows = candles(40)
check(tvfeed.closed(rows, 1, START + 60 * 40) == rows, "whole candles are kept")
check(tvfeed.closed(rows, 1, START + 60 * 39 + 5) == rows[:39], "the one still going is left out")
check(tvfeed.closed([], 1, START) == [], "no candles, none kept")

tmp = tempfile.mkdtemp()
path = os.path.join(tmp, "MNQ.m1.csv")
tvfeed.writecsv(path, rows[:1])
check(m15.readrows(path)[0][1] == 26400.25, "prices keep their quarter ticks")

def journal():
	"""a journal whose m1 data ends at 07:37 with a candle half made"""
	d = tempfile.mkdtemp()
	half = list(rows[:38])
	t, o = half[37][0], half[37][1]
	half[37] = (t, o, o, o, o, 1.0)
	tvfeed.writecsv(path, half)
	m15.importfile(d, path)
	return d

def row(data, t):
	i = int(list(data.t).index(t))
	return data.rows()[i].tolist()

whole = [float(x) for x in rows[37][:5]]
d = journal()
tvfeed.writecsv(path, rows)
m15.importfile(d, path)
check(row(m15.Data(d, 1), rows[37][0]) != whole, "an import keeps the candles there")
d = journal()
before = len(m15.Data(d, 1))
tvfeed.writecsv(path, rows)
done = m15.importfile(d, path, replace=True)
low = m15.Data(d, 1)
check(row(low, rows[37][0]) == whole, "a download replaces the half candle")
check(len(low) == 40 and before == 38, "and adds the ones after it")
check(done[0] == (1, 3, 37), "counted as added")
m = m15.Data(d)
check(row(m, START + 1800)[2] == max(r[2] for r in rows[30:40]), "the m15 candle is made again")
check(m15.importfile(d, path, replace=True) == [(1, 0, 40), (15, 0, 3)], "nothing changes the second time")

# autofeed.get: what TradingView sends, without its candle going on
d = journal()
real, now = tvfeed.bars, autofeed.time.time
tvfeed.bars = lambda sym, minutes=1, backadjust=False: rows + [(START + 60 * 40, 1.0, 1.0, 1.0, 1.0, 0.0)]
autofeed.time.time = lambda: START + 60 * 40 + 30
try:
	autofeed.get(d, "CME_MINI:MNQ1!", "MNQ")
finally:
	tvfeed.bars, autofeed.time.time = real, now
low = m15.Data(d, 1)
check(len(low) == 40 and row(low, rows[37][0]) == whole, "a download fixes the half candle, leaves out the one going")

# dates in titles and on the crosshair: 26-12-30
import dataview
from datetime import date
check(dataview.datetext(date(2026, 12, 30)) == "Wed 26-12-30", "a day as titles say it")
check(dataview.weektext(date(2026, 12, 7)) == "26-12-07", "a week as titles say it")
check(dataview.title(m15.Data(d), "d", date(2026, 12, 9)).endswith("· Wed 26-12-09"), "the chart's title")
shutil.rmtree(tmp)
print("ALL OK")
