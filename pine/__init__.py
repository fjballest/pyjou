"""Pine indicators on frozen candles: a script is compiled to Python once
and run bar by bar up to the last candle shown, as if that one were the
last; what it draws is kept in a Result (see draw.py).

Only the part of Pine v6 the journal's indicators use is supported."""

import bisect
import threading
import hashlib
import time as _time
import traceback

from . import runtime as R
from .compile import compile_script, namespace
from .parse import PineError

NBARS = 5000	# the chart bars a script runs on by default, as TradingView keeps
LOCK = threading.RLock()	# one run at a time: the runtime is one

class Script:
	"""a compiled Pine script; error is why it could not be compiled"""
	_cache = {}

	def __init__(self, src, name="script"):
		self.src = src
		self.name = name
		self.error = None
		self.code = None
		self.title = name
		key = hashlib.sha1(src.encode()).hexdigest()
		hit = Script._cache.get(key)
		try:
			if hit is None:
				hit = compile_script(src, name)
				Script._cache[key] = hit
			self.py, self.code, self.consts, self.lines = hit
		except PineError as x:
			self.error = str(x)
		except RecursionError:
			self.error = "too deeply nested"
		except Exception as x:	# a bug here, not in the script: said, not raised
			self.error = f"can't compile it: {type(x).__name__}: {x}"
		import re
		m = re.search(r'indicator\s*\(\s*(?:title\s*=\s*)?"([^"]*)"', src)
		if m:
			self.title = m.group(1)

class Result:
	"""what a run drew: lines, labels, boxes, tables, linefills (alive ones),
	plots {site: (kind, {bar: (value, args, kwargs)}, title)}, the chart
	bars S, and error, a message when the run stopped"""
	def __init__(self):
		self.lines = []
		self.labels = []
		self.boxes = []
		self.tables = []
		self.linefills = []
		self.plots = {}
		self.S = None
		self.error = None
		self.seconds = 0
		self.title = ""
		self.inputs = []	# [runtime.Input], as the script asked for them
		self.cancelled = False	# stopped midway: not what it draws
		self.strategy = None	# a strategy's: its strategy.Broker, with the trades

def run(script, chart, sources, symbol="NQ", inputs=None, tz="America/New_York", stop=None, progress=None, plots=True, onstrategy=None):
	"""run script on the chart bars (a runtime.Series) and those sources
	returns for a time frame key (see runtime.tfkind): a Result. stop, a
	threading.Event, stops it midway when set: the Result says cancelled"""
	r = Run(script, chart, sources, symbol, inputs, tz, plots, onstrategy)
	r.step(stop=stop, progress=progress)
	return r.result()

class Run:
	"""a run of script on the chart bars, that goes on bar by bar (step)
	and keeps its state between steps: its own runtime.Runtime, globals
	and call contexts, so a program can keep several runs going at once.
	While it steps, its Runtime is runtime.RT (under LOCK)"""
	def __init__(self, script, chart, sources, symbol="NQ", inputs=None, tz="America/New_York", plots=True, onstrategy=None):
		self.script, self.chart = script, chart
		self.i = 0	# the next bar to run
		self.error = script.error
		self.trace = None
		self.cancelled = False
		self.seconds = 0
		rt = self.rt = R.Runtime()
		rt.tz = tz
		rt.keepplots = plots
		rt.sources = sources
		rt.inputs = inputs or {}
		rt.chart = chart.tfp
		rt.tfp = chart.tfp
		rt.symbol = symbol
		root = symbol.rstrip("!").rstrip("1") or symbol
		rt.sym = {"ticker": root + "1!", "tickerid": "CME_MINI:" + root + "1!", "root": root, "prefix": "CME_MINI",
			"description": DESCRIPTIONS.get(root, root + " Futures"), "type": "futures",
			"pointvalue": POINTVALUES.get(root, 1)}
		st = rt.st
		st.S = chart
		st.pointvalue = rt.sym["pointvalue"]
		st.mintick = rt.mintick
		st.hook = onstrategy
		self.ns = None
		self.ctx = R.Ctx()

	def step(self, upto=None, stop=None, progress=None):
		"""run the bars from the next one up to bar upto (excluded; all of
		them by default); stopped midway when stop is set (cancelled)"""
		if self.error is not None or self.cancelled:
			return
		S, rt = self.chart, self.rt
		n = S.n if upto is None else min(upto, S.n)
		t0 = _time.time()
		with LOCK:
			was, R.RT = R.RT, rt
			try:
				if S.n == 0:
					raise R.PineRuntimeError("no candles")
				if self.ns is None:
					ns = self.ns = namespace()
					ns.update(self.script.consts)
					rt.ns = ns
					exec(self.script.code, ns)
					R.setbar(ns, S, 0)
					ns["_init"](self.ctx)
				ns, ctx, st = self.ns, self.ctx, rt.st
				bar = ns["_bar"]
				for i in range(self.i, n):
					if stop is not None and not i & 15 and stop.is_set():
						self.cancelled = True
						break
					if progress is not None and not i & 1023:
						progress(i, S.n)
					R.setbar(ns, S, i)
					if st.on:
						st.before(i)
						bar(ctx)
						st.after(i)
					else:
						bar(ctx)
					self.i = i + 1
			except Exception as x:
				tb = traceback.extract_tb(x.__traceback__)
				where = ""
				for fr in reversed(tb):
					if fr.filename == self.script.name:
						k = bisect.bisect_right(self.script.lines, (fr.lineno, 1 << 30)) - 1
						if k >= 0:
							where = f" (line {self.script.lines[k][1]})"
						break
				self.error = f"{type(x).__name__}: {x}{where} at bar {rt.bar}"
				self.trace = traceback.format_exc()
			finally:
				R.RT = was
		self.seconds += _time.time() - t0

	def result(self):
		"""what the run drew so far: a Result"""
		rt = self.rt
		res = Result()
		res.S = self.chart
		res.title = self.script.title
		res.error = self.error
		res.cancelled = self.cancelled
		if self.trace is not None:
			res.trace = self.trace
		res.lines = [o for o in rt.objs["line"] if o.alive]
		res.labels = [o for o in rt.objs["label"] if o.alive]
		res.boxes = [o for o in rt.objs["box"] if o.alive]
		res.tables = [o for o in rt.objs["table"] if o.alive]
		res.linefills = [o for o in rt.objs["linefill"] if o.alive]
		res.plots = rt.plots
		res.inputs = list(rt.specs.values())
		res.strategy = rt.st if rt.st.on else None
		res.seconds = self.seconds
		return res

DESCRIPTIONS = {"NQ": "E-mini Nasdaq-100 Futures", "MNQ": "Micro E-mini Nasdaq-100 Futures",
	"ES": "E-mini S&P 500 Futures", "MES": "Micro E-mini S&P 500 Futures", "YM": "E-mini Dow Futures",
	"MYM": "Micro E-mini Dow Futures", "RTY": "E-mini Russell 2000 Futures", "M2K": "Micro E-mini Russell 2000 Futures",
	"FDAX": "DAX Futures", "FDXM": "Mini-DAX Futures"}
POINTVALUES = {"NQ": 20, "MNQ": 2, "ES": 50, "MES": 5, "YM": 5, "MYM": 0.5, "RTY": 50, "M2K": 5}
