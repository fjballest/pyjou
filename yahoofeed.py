#
# The latest m1 candles of a future from Yahoo Finance's chart feed, with
# no login, to fill what TradingView's (tvfeed.py) lacks. It sends the
# last seven days of m1 (MNQ=F, NQ=F...), the continuous future as it is,
# not back-adjusted (autofeed.yahoorows moves them by the journal's
# rolls), about ten minutes late; most of them match TradingView's, some
# are a tick or two off, so TradingView's are kept where both are. For personal
# use; mind Yahoo's terms. It runs on its own too:
#
#	python3 yahoofeed.py MNQ=F
#
# prints the candles as CSV (time in seconds since 1970 UTC).
#
import json
import re
import sys
import urllib.parse
import urllib.request

URL = "https://query1.finance.yahoo.com/v8/finance/chart/"
RANGE = "7d"	# the most of m1 it sends at once
# TradingView's exchanges whose futures Yahoo has as ROOT=F
EXCHANGES = ("CME", "CME_MINI", "CBOT", "CBOT_MINI", "COMEX", "COMEX_MINI", "NYMEX")

def symbolof(tvsym):
	"""Yahoo's symbol for TradingView's tvsym (CME_MINI:MNQ1!: MNQ=F), or
	None when it has none: only the front continuous future of the
	American exchanges"""
	m = re.fullmatch(r"(\w+):([A-Z0-9]+?)1!", (tvsym or "").upper())
	if not m or m.group(1) not in EXCHANGES:
		return None
	return m.group(2) + "=F"

def bars(symbol, minutes=1):
	"""the candles of the last RANGE of symbol (Yahoo's, MNQ=F) of so many
	minutes: [(t, open, high, low, close, volume)], t the start of the
	candle in seconds since 1970 (UTC), oldest first, as tvfeed.bars"""
	q = urllib.parse.urlencode({"interval": f"{minutes}m", "range": RANGE})
	req = urllib.request.Request(URL + urllib.parse.quote(symbol) + "?" + q,
		headers={"User-Agent": "Mozilla/5.0"})
	with urllib.request.urlopen(req, timeout=30) as r:
		d = json.load(r)
	return rowsof(symbol, d, minutes)

def rowsof(symbol, d, minutes=1):
	"""the candles in Yahoo's answer d for symbol (see bars): those with
	no prices (null) left out, and the last tick it adds, at a time
	within the candle going on"""
	chart = d.get("chart") or {}
	if chart.get("error"):
		e = chart["error"]
		raise OSError(f"Yahoo: {symbol}: {e.get('description') or e.get('code') or e}")
	res = (chart.get("result") or [None])[0] or {}
	quote = ((res.get("indicators") or {}).get("quote") or [{}])[0]
	cols = [quote.get(k) or [] for k in ("open", "high", "low", "close", "volume")]
	out = []
	for i, t in enumerate(res.get("timestamp") or []):
		v = [c[i] if i < len(c) else None for c in cols]
		if None not in v[:4] and t % (60 * minutes) == 0:
			out.append((int(t), *map(float, v[:4]), float(v[4] or 0)))
	return sorted(out)

if __name__ == "__main__":
	if len(sys.argv) != 2:
		print("usage: yahoofeed.py SYMBOL (MNQ=F)", file=sys.stderr)
		sys.exit(2)
	print("time,open,high,low,close,Volume")
	for r in bars(sys.argv[1]):
		print(f"{r[0]},{r[1]:.10g},{r[2]:.10g},{r[3]:.10g},{r[4]:.10g},{r[5]:.10g}")
