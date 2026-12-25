"""The processes the indicators run in (indicators.runner), one per time
frame, kept while the program runs: each reads the journal's data
itself, once (processes share no objects: the data read is kept here,
and the bars built from it in pine.feed, for all the scripts and charts
run in this process), and runs the scripts of a chart up to its time,
so the charts of the multi-TF view (and windows) run at the same time
instead of one after the other. No Qt here: only m15 and pine."""

import os

_data = {}		# {(dir, tf): m15.Data}, read once in this process
_epoch = None	# multiprocessing.Value: changed by indicators.cancel, so the runs going on stop

def init(epoch):
	global _epoch
	_epoch = epoch

class Stop:
	"""set when the epoch is no longer the one the run started in"""
	def __init__(self, at):
		self.at = at

	def is_set(self):
		return _epoch is not None and _epoch.value != self.at

def dataof(dir, tf, n):
	"""the data of dir in tf, with n candles (read again when it has others), or None"""
	import m15
	d = _data.get((dir, tf))
	if d is None or len(d) != n:
		d = _data[(dir, tf)] = m15.Data(dir, tf)
	return d if len(d) == n else None

def scriptof(name, path):
	"""the script of file path, compiled (pine.Script keeps those compiled
	by their text); one saying the error when it can't be read"""
	import pine
	try:
		with open(path, encoding="utf-8", errors="replace") as f:
			return pine.Script(f.read(), name)
	except OSError as x:
		script = pine.Script("", name)
		script.error = str(x)
		return script

def run(dir, n, lowtf, nlow, tf, upto, todo, at, bars=None):
	"""the runs of todo [(name, path, run key, inputs)] on the chart of tf up
	to upto, on bars[name] chart bars (pine.NBARS when not), with the data of
	dir (n candles) and of its time frame lowtf (nlow candles): {run key:
	pine.Result, without its bars (S)}, or None when the data on disk isn't the one asked for
	(it is run in the program then)"""
	import pine
	from pine import feed as pfeed
	data = dataof(dir, 15, n)
	low = dataof(dir, lowtf, nlow) if lowtf else None
	if data is None or (lowtf and low is None):
		return None
	stop = Stop(at)
	feed = pfeed.get(data, low, upto)	# shared by the scripts and runs on these candles
	out = {}
	for name, path, key, values in todo:
		if stop.is_set():
			break
		chart = feed.chart(tf, (bars or {}).get(name, pine.NBARS))	# built once for each number of bars
		script = scriptof(name, path)
		r = pine.run(script, chart, feed, symbol=data.symbol or "NQ", inputs=values, stop=stop)
		if r.cancelled:
			break
		r.name = name
		r.S = None	# not sent back: the program has the same bars (indicators.withbars)
		if r.strategy is not None:
			r.strategy.S = None
		out[key] = r
	return out
