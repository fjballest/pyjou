#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_yahoofeed.py
# Yahoo's m1 (yahoofeed.py) when TradingView refuses its candles: the
# symbols it has, its answer read (candles with no prices left out, its
# errors told), and autofeed.get taking them, moved to join the data
# there (Yahoo's are not back-adjusted); TradingView's error kept when
# Yahoo fails too or has no such symbol
#
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from datetime import datetime, timezone

import autofeed
import m15
import tvfeed
import yahoofeed

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

for tv, y in (("CME_MINI:MNQ1!", "MNQ=F"), ("CME_MINI:ES1!", "ES=F"), ("COMEX:GC1!", "GC=F"),
		("CBOT_MINI:YM1!", "YM=F"), ("NYMEX:CL1!", "CL=F"), ("CME_MINI:MNQ2!", None),
		("PEPPERSTONE:GER40", None), ("EUREX:FDAX1!", None), ("", None), (None, None)):
	check(yahoofeed.symbolof(tv) == y, f"{tv} is {y} at Yahoo")

ans = {"chart": {"result": [{"timestamp": [120, 60, 180, 200],
	"indicators": {"quote": [{"open": [2.0, 1.0, None], "high": [2.5, 1.5, 3.5],
	"low": [1.5, 0.5, 2.5, 3.0], "close": [2.25, 1.25, 3.25, 3.0], "volume": [5, None, 7, 0]}]}}],
	"error": None}}
ans["chart"]["result"][0]["indicators"]["quote"][0]["open"].append(3.0)
ans["chart"]["result"][0]["indicators"]["quote"][0]["high"].append(3.0)
check(yahoofeed.rowsof("MNQ=F", ans) == [(60, 1.0, 1.5, 0.5, 1.25, 0.0), (120, 2.0, 2.5, 1.5, 2.25, 5.0)],
	"its candles in order, those with no prices and its last tick (at 200) left out")
check(yahoofeed.rowsof("MNQ=F", {"chart": {"result": [{}]}}) == [], "none sent, none read")
try:
	yahoofeed.rowsof("XX=F", {"chart": {"result": None, "error": {"code": "Not Found", "description": "No data found"}}})
	check(False, "an error")
except OSError as e:
	check(str(e) == "Yahoo: XX=F: No data found", "its error told")

# autofeed.get: a journal at the old contract, Yahoo at the new one (+273)
START = int(datetime(2026, 12, 14, 14, 30, tzinfo=timezone.utc).timestamp())
ROLL = 273.0

def candles(t0, n, add=0.0):
	out = []
	for k in range(n):
		p = 25000.25 + (k % 37) * 1.5 + add
		out.append((t0 + 60 * k, p, p + 3.5, p - 1.75, p + 1.25, 10.0))
	return out

d = tempfile.mkdtemp()
path = os.path.join(tempfile.mkdtemp(), "MNQ.m1.csv")
old = candles(START, 600)
tvfeed.writecsv(path, old)
m15.importfile(d, path)
new = candles(START, 900, ROLL)	# the 600 there and 300 more
refused = OSError("TradingView: CME_MINI:MNQ1!: without a login it sends only daily candles")

def norefused(*a, **k):
	raise refused

real = (tvfeed.bars, yahoofeed.bars, autofeed.time.time)
tvfeed.bars = norefused
yahoofeed.bars = lambda sym, minutes=1: new if sym == "MNQ=F" else []
autofeed.time.time = lambda: START + 60 * 900
try:
	done = autofeed.get(d, "CME_MINI:MNQ1!", "MNQ")
	low = m15.Data(d, 1)
	check(len(low) == 900 and done[0][1] == 300, "Yahoo's candles taken when TradingView refuses")
	last = low.rows()[-1].tolist()
	check(last[4] == new[-1][4] - ROLL and low.rows()[599][4] == old[-1][4],
		"moved to join the data there: no jump")
	yahoofeed.bars = norefused
	try:
		autofeed.get(d, "CME_MINI:MNQ1!", "MNQ")
		check(False, "Yahoo fails too")
	except OSError as e:
		check(e is refused, "Yahoo failing too: TradingView's error (it wants a login)")
	try:
		autofeed.get(d, "PEPPERSTONE:GER40", "GER40")
		check(False, "not at Yahoo")
	except OSError as e:
		check(e is refused, "a symbol Yahoo hasn't: TradingView's error")
finally:
	tvfeed.bars, yahoofeed.bars, autofeed.time.time = real
print("ALL OK")
