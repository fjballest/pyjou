"""Pine indicators on the data charts: the scripts imported (kept in DIR,
for every journal), which of them are on and their inputs (remembered in
the settings), and what they draw on a chart, run up to its last candle
shown (see pine). Runs are made in the background: a chart shows what it
has (the last run of the same chart) and is drawn again when they are
done (runner().done).

The rest of the program only calls the functions here, so taking this file
and pine/ out leaves it as it was."""

import json
import os
import shutil
import sys
import threading

import numpy as np

import named


DIR = None	# set by the main window: …/DayJournal/indicators
EXTS = (".txt", ".pine")
KEEP = 40	# runs kept
NPROCS = max(2, min(10, (os.cpu_count() or 4) - 2))	# the processes the runs are made in, at once (a core free for the program)
PROCESSES = True	# runs in processes of their own (indworker); the tests that aren't run as __main__ can't

_settings = None
_cache = {}		# {run key: pine.Result}
_latest = {}	# {(script name, chart key): pine.Result}, the last run of a chart
_seconds = {}	# {script name: the seconds its last run took}, the slowest started first
_lock = threading.Lock()

def setup(dirpath, settings):
	"""where the scripts are kept, and a function giving the QSettings"""
	global DIR, _settings
	DIR = dirpath
	_settings = settings

def folders():
	"""the other folders searched for scripts, in order (before DIR)"""
	if _settings is None:
		return []
	v = _settings().value("indicators/folders", [])
	if isinstance(v, str):
		v = [v] if v else []
	return [str(f) for f in (v or []) if f]

def setfolders(paths):
	if _settings is not None:
		_settings().setValue("indicators/folders", [p for p in dict.fromkeys(paths) if p])

def searched():
	"""the folders scripts are looked for in, in order: folders(), then DIR
	(the imported ones, the builtin folder), so a script kept in a folder
	of one's own wins over an old copy imported"""
	return [f for f in folders() + [DIR] if f]

def scripts():
	"""[(name, path)] of the scripts, by name: those in the other folders
	and those imported (in DIR); the first one found of a name, in the
	order of searched(), is the one"""
	found = {}
	for d in searched():
		try:
			files = os.listdir(d)
		except OSError:
			continue
		for f in files:
			if f.lower().endswith(EXTS) and not f.startswith("."):
				name = os.path.splitext(f)[0]
				p = os.path.join(d, f)
				if name not in found and os.path.isfile(p):
					found[name] = p
	return sorted(found.items(), key=lambda x: x[0].lower())

def importedpath(name):
	"""the path of script name in DIR (imported), or None"""
	if DIR is None:
		return None
	for ext in EXTS:
		p = os.path.join(DIR, name + ext)
		if os.path.isfile(p):
			return p
	return None

def imported(name):
	"""whether script name was imported (is in DIR), and so can be removed;
	one of the other folders of the same name may be the one used"""
	return importedpath(name) is not None

def enabled():
	"""the names of the scripts that are on"""
	if _settings is None:
		return []
	v = _settings().value("indicators/on", [])
	if isinstance(v, str):
		v = [v] if v else []
	have = {n for n, _ in scripts()}
	return [n for n in (v or []) if n in have]

def setenabled(names):
	if _settings is not None:
		_settings().setValue("indicators/on", list(names))

# ---------------------------------------------------------------- the sets of time frames
# A time frame can have its own set: which scripts are on and their
# inputs, kept under indicators/tf/TF/ (TF in minutes); one with none
# uses the common set (indicators/on, indicators/inputs/NAME).

def tfkey(tf, *rest):
	return "/".join(["indicators/tf", str(int(tf)), *rest])

def hasown(tf):
	"""whether time frame tf (minutes) has a set of its own"""
	return _settings is not None and tf is not None and _settings().contains(tfkey(tf, "on"))

def ownsets():
	"""the time frames with a set of their own, sorted"""
	if _settings is None:
		return []
	s = _settings()
	s.beginGroup("indicators/tf")
	tfs = s.childGroups()
	s.endGroup()
	return sorted(int(t) for t in tfs if t.isdigit() and hasown(int(t)))

def tfenabled(tf):
	"""the scripts on for the charts of tf: its own, else the common ones"""
	if not hasown(tf):
		return enabled()
	v = _settings().value(tfkey(tf, "on"), [])
	if isinstance(v, str):
		v = [v] if v else []
	have = {n for n, _ in scripts()}
	return [n for n in (v or []) if n in have]

def settfenabled(tf, names):
	"""turn names on for tf: its own set if it has one, else the common one"""
	if hasown(tf):
		_settings().setValue(tfkey(tf, "on"), list(names))
	else:
		setenabled(names)

def assign(tf, names, values):
	"""make names on, with inputs values {name: {input: value}}, the set of
	time frame tf; None for all of them: the common set, and no time frame
	keeps one of its own"""
	if _settings is None:
		return
	s = _settings()
	if tf is None:
		s.remove("indicators/tf")
		setenabled(names)
		for n, _ in scripts():
			setinputs(n, values.get(n, {}))
		return
	s.remove(tfkey(tf))
	s.setValue(tfkey(tf, "on"), list(names))
	for n, v in values.items():
		if v:
			s.setValue(tfkey(tf, "inputs", n), json.dumps(v))

def drop(tf):
	"""time frame tf uses the common set again"""
	if _settings is not None:
		_settings().remove(tfkey(tf))

def setof(tf):
	"""(names on, {name: inputs}) of the charts of tf, as assign takes them"""
	return tfenabled(tf), {n: inputs(n, tf) for n, _ in scripts()}

BARSKEY, LONGKEY, LONGBARSKEY = "indicators/bars", "indicators/long", "indicators/longbars"
BARSRANGE = (1000, 40000)	# the bars a script can be run on (TradingView keeps 5000 to 40000, by plan)
LONG = ("NDOGs", "NWOGs")	# run on more bars by default: the gaps of weeks ago are still there
LONGBARS = 20000

CACHEKEY = "indcache"	# the setting saying whether runs are kept on disk (see usecache)

def usecache():
	"""whether the runs are kept in the journal and taken from there
	(Settings ▸ Indicators ▸ Use indicator cache, on by default)"""
	if _settings is None:
		return True
	return _settings().value(CACHEKEY, True) not in (False, "false", "0", 0)

def setusecache(on):
	if _settings is not None:
		_settings().setValue(CACHEKEY, bool(on))

def barsset(key, default):
	"""the number of bars of setting key, within BARSRANGE"""
	if _settings is None:
		return default
	try:
		n = int(_settings().value(key, default))
	except (TypeError, ValueError):
		return default
	return max(BARSRANGE[0], min(BARSRANGE[1], n))

def longnames():
	"""the scripts run on more bars than the others (see nbars)"""
	if _settings is None:
		return list(LONG)
	v = _settings().value(LONGKEY, list(LONG))
	if isinstance(v, str):
		v = [v] if v else []
	return [str(n) for n in (v or []) if n]

def nbars(name=None):
	"""the chart bars script name runs on, as set: more for those in
	longnames (LONGBARS by default), else pine.NBARS by default"""
	import pine
	if name is not None and name in longnames():
		return barsset(LONGBARSKEY, LONGBARS)
	return barsset(BARSKEY, pine.NBARS)

def setnbars(n, names=None, long=None):
	"""the bars the scripts run on, and the names of those run on long
	bars instead (left as they are when None)"""
	if _settings is None:
		return
	_settings().setValue(BARSKEY, int(n))
	if names is not None:
		_settings().setValue(LONGKEY, list(names))
	if long is not None:
		_settings().setValue(LONGBARSKEY, int(long))

def inputskey(name, tf=None):
	"""the setting of the inputs of script name on the charts of tf"""
	return tfkey(tf, "inputs", name) if hasown(tf) else "indicators/inputs/" + name

def inputs(name, tf=None):
	"""{input key: value} of script name, where not its default, on the
	charts of time frame tf (its own set, else the common one)"""
	if _settings is None:
		return {}
	v = _settings().value(inputskey(name, tf), "")
	try:
		d = json.loads(v) if v else {}
	except (ValueError, TypeError):
		return {}
	return tupled(d)

def tupled(d):
	"""inputs d ({input key: value}) as inputs gives them: lists as tuples"""
	return {k: tuple(x) if isinstance(x, list) else x for k, x in d.items()}

def setinputs(name, values, tf=None):
	if _settings is not None:
		k = inputskey(name, tf)
		if values:
			_settings().setValue(k, json.dumps(values))
		else:
			_settings().remove(k)

# ---------------------------------------------------------------- saved configurations of the inputs

CONFHEAD = "# DayJournal indicator configuration: input = value (JSON), those not at their defaults"

def confdir(name):
	"""where the configurations of script name are kept: one text file
	each, DIR/configs/name/conf.txt (see named.py)"""
	return os.path.join(DIR, "configs", named.safename(name))

def configs(name):
	"""the names of the configurations saved for script name, sorted"""
	return named.names(confdir(name))

def parseconf(text):
	"""{input key: value} of a configuration file's text: lines key = value,
	the value in JSON (the key may hold " = ": the first split leaving JSON wins)"""
	out = {}
	for line in text.splitlines():
		if not line.strip() or line.lstrip().startswith("#"):
			continue
		i = line.find(" = ")
		while i >= 0:
			try:
				v = json.loads(line[i + 3:])
			except ValueError:
				i = line.find(" = ", i + 1)
				continue
			out[line[:i]] = tuple(v) if isinstance(v, list) else v
			break
	return out

def loadconfig(name, conf):
	"""{input key: value} of configuration conf of script name ({} if none)"""
	return parseconf(named.read(confdir(name), conf) or "")

def saveconfig(name, conf, values):
	"""save values ({input key: value}) as configuration conf of script
	name, replacing one of that name: the name it was saved as"""
	lines = [CONFHEAD] + [f"{k} = {json.dumps(list(v) if isinstance(v, tuple) else v, ensure_ascii=False)}"
		for k, v in values.items()]
	return named.write(confdir(name), conf, "\n".join(lines) + "\n")

def delconfig(name, conf):
	named.remove(confdir(name), conf)

# ---------------------------------------------------------------- named sets: the ones on and their inputs

def setsdir():
	"""where the sets saved under a name are kept: DIR/sets/name.txt (see named.py)"""
	return os.path.join(DIR, "sets")

def settext(names, values):
	"""the text of a set: names on, with inputs values {name: {input: value}}
	(JSON), as saved and as dragged from a chart's title"""
	return json.dumps({"on": list(names), "inputs": values}, indent=1, ensure_ascii=False) + "\n"

def parseset(text):
	"""(names on, {name: inputs}) of the text of a set (see settext);
	ValueError when it isn't one"""
	try:
		got = json.loads(text)
		names = [str(n) for n in got["on"]]
		values = {str(n): tupled(dict(v)) for n, v in got["inputs"].items()}
	except (TypeError, KeyError, AttributeError) as x:
		raise ValueError(f"not a set of indicators ({x})") from None
	return names, values

def savedsets():
	"""the names of the sets saved, sorted"""
	return named.names(setsdir())

def loadset(name):
	"""(names on, {name: inputs}) of the set saved as name; ValueError when
	there is none or it can't be read"""
	text = named.read(setsdir(), name)
	if text is None:
		raise ValueError(f"there is no set {name}")
	return parseset(text)

def saveset(name, names, values):
	"""save the set as name, replacing one of that name: the name it was
	saved as; OSError or ValueError when it can't be"""
	return named.write(setsdir(), name, settext(names, values))

def importfiles(paths):
	"""copy the scripts at paths into DIR, turned on: [names]"""
	os.makedirs(DIR, exist_ok=True)
	names = []
	for p in paths:
		base = os.path.basename(p)
		if not base.lower().endswith(EXTS):
			base += ".txt"
		dest = os.path.join(DIR, base)
		if os.path.abspath(dest) != os.path.abspath(p):
			shutil.copyfile(p, dest)
		names.append(os.path.splitext(base)[0])
	setenabled(list(dict.fromkeys(enabled() + names)))
	return names

def remove(name):
	"""remove script name, if imported (the other folders are left alone,
	and their script of that name, if any, stays on)"""
	p = importedpath(name)
	if p is not None:
		os.remove(p)
	if name in dict(scripts()):	# one of another folder: still there
		return
	setenabled([n for n in enabled() if n != name])
	setinputs(name, {})

def lastend(g, tf):
	"""the UTC time (s) where the last candle shown on the chart of
	geometry g ends, or None"""
	return g.lastend()

class Job:
	"""the runs a chart needs: todo [(name, path, run key, inputs)]"""
	def __init__(self, chart, data, low, tf, upto, todo):
		self.chart, self.data, self.low, self.tf, self.upto, self.todo = chart, data, low, tf, upto, todo
		self.bars = {t[0]: nbars(t[0]) for t in todo}	# {name: the chart bars it runs on}
		self.stop = threading.Event()	# set by cancel()

def compute(job):
	"""make the runs of job (in any thread): {run key: Result}"""
	import pine
	import indworker
	from pine import feed as pfeed
	feed = pfeed.get(job.data, job.low, job.upto)	# shared by the scripts and runs on these candles
	out = {}
	for name, path, key, values in job.todo:
		if job.stop.is_set():
			break
		with _lock:
			if key in _cache:
				continue
		chart = feed.chart(job.tf, job.bars.get(name, pine.NBARS))	# built once for each number of bars
		kept = getattr(job.data, "dir", None) if usecache() else None	# the journal the runs are kept in
		r = indworker.readrun(kept, key)
		if r is not None:
			r.S = chart
			if r.strategy is not None:
				r.strategy.S = chart
		else:
			script = indworker.scriptof(name, path)
			r = pine.run(script, chart, feed, symbol=job.data.symbol or "NQ", inputs=values, stop=job.stop)
			if r.cancelled:
				break
			r.name = name
			indworker.keeprun(kept, key, r)
		with _lock:
			while len(_cache) >= KEEP:
				_cache.pop(next(iter(_cache)))
			_cache[key] = r
			_latest[(name, job.chart)] = r
		out[key] = r
	return out

_runner = None

def withbars(job, out):
	"""the runs of job made in a process, out, given back their chart's
	bars (indworker.run doesn't send them: the program has the same data)"""
	import pine
	from pine import feed as pfeed
	feed = pfeed.get(job.data, job.low, job.upto)
	for name, path, key, values in job.todo:
		r = out.get(key)
		if r is not None and r.S is None:
			r.S = feed.chart(job.tf, job.bars.get(name, pine.NBARS))
			if r.strategy is not None:
				r.strategy.S = r.S
	return out

def store(out):
	"""runs made (see compute) kept, as the last of their charts too"""
	with _lock:
		for key, r in out.items():
			while len(_cache) >= KEEP:
				_cache.pop(next(iter(_cache)))
			_cache[key] = r

def runner():
	"""the background runner: its done signal says some runs are done.
	Each script's run is made in one of NPROCS processes (indworker),
	kept while the program runs, so the scripts of a chart, and those of
	the charts shown, run at the same time, the slowest first, and each
	process keeps the data read; when those can't be started, or for
	data that isn't the journal's on disk, in a thread, one after the
	other"""
	global _runner
	if _runner is None:
		from PySide6.QtCore import QObject, Signal

		class Runner(QObject):
			done = Signal()

			def __init__(self):
				super().__init__()
				self.jobs = {}	# {chart key: Job}, the last asked for each chart, waiting
				self.current = None	# the Job being made in the thread
				self.quit = False	# set by shutdown
				self.cond = threading.Condition()
				self.pool, self.ctx, self.epoch, self.busy = None, None, None, {}	# busy: {chart key: Job} in the processes
				self.ahead = []	# the futures of the runs prefetched (see prefetch)
				try:
					if not PROCESSES:
						raise RuntimeError("no processes")
					import multiprocessing
					self.ctx = multiprocessing.get_context("spawn")
					self.epoch = self.ctx.Value("i", 0)
				except Exception:	# no processes: all in the thread
					self.ctx = None
				self.thread = threading.Thread(target=self.loop, daemon=True, name="indicators")
				self.thread.start()

			def processpool(self):
				"""the processes the runs are made in, started the first time"""
				if self.pool is None:
					from concurrent.futures import ProcessPoolExecutor
					import indworker
					self.pool = ProcessPoolExecutor(NPROCS, mp_context=self.ctx,
						initializer=indworker.init, initargs=(self.epoch, os.getpid()))
				return self.pool

			def submit(self, job):
				for f in self.ahead:	# the runs of the days around waiting give way
					f.cancel()
				self.ahead = []
				if self.ctx is not None and self.toprocess(job):
					return
				with self.cond:
					self.jobs.pop(job.chart, None)
					self.jobs[job.chart] = job
					self.cond.notify()

			def prefetch(self, job):
				"""make job in the processes when they have nothing else to
				make: the runs of a day around the one shown, kept for when it
				is (see submit)"""
				if self.ctx is None or self.busy or self.jobs or self.current is not None:
					return
				if self.toprocess(job):
					self.ahead = list(job.futures)

			def toprocess(self, job):
				"""make the runs of job in the processes, each script's on its
				own, the slowest first: whether they went there"""
				d = getattr(job.data, "dir", None)
				if not d or job.data.tf != 15 or (job.low is not None and not getattr(job.low, "dir", None)):
					return False
				old = self.busy.get(job.chart)
				if old is not None and (old.upto, [t[2] for t in old.todo]) == (job.upto, [t[2] for t in job.todo]):
					return True	# that one is being made already
				import indworker
				todo = sorted(job.todo, key=lambda t: -_seconds.get(t[0], 0))
				job.left = len(todo)
				try:
					fs = [self.processpool().submit(indworker.run, d, len(job.data), job.low.tf if job.low is not None else None,
						len(job.low) if job.low is not None else 0, job.tf, job.upto, [t], self.epoch.value, job.bars, usecache())
						for t in todo]
				except Exception:	# the processes are broken: the thread from now on
					self.ctx = None
					return False
				self.busy[job.chart] = job
				job.futures = fs
				for f in fs:
					f.add_done_callback(lambda f, job=job: self.processed(job, f))
				return True

			def processes(self):
				"""the processes running"""
				return list((self.pool._processes or {}).values()) if self.pool is not None else []

			def processed(self, job, f):
				"""the run of a script of job is over, in the processes (in a
				thread of the pool): kept and the chart drawn again"""
				with self.cond:
					job.left -= 1
					if job.left == 0 and self.busy.get(job.chart) is job:
						self.busy.pop(job.chart, None)
				if f.cancelled():	# a day around, given way to the chart shown
					return
				try:
					out = f.result()
				except Exception:	# a bug, or the pool broke: made in the thread
					import traceback
					traceback.print_exc()
					out = None
				if out is None:
					if not job.stop.is_set() and not self.quit:
						with self.cond:
							self.jobs.setdefault(job.chart, job)
							self.cond.notify()
					return
				store(withbars(job, out))
				with _lock:
					for name, path, key, values in job.todo:
						if key in out:
							_latest[(name, job.chart)] = out[key]
							_seconds[name] = out[key].seconds
				if not self.quit:
					self.done.emit()

			def loop(self):
				while True:
					with self.cond:
						while not self.jobs and not self.quit:
							self.cond.wait()
						if self.quit:
							return
						chart = next(iter(self.jobs))
						job = self.current = self.jobs[chart]
					try:
						compute(job)
					except Exception:	# a bug: the chart is left as it is
						import traceback
						traceback.print_exc()
					with self.cond:
						self.current = None
						if self.jobs.get(chart) is job:
							del self.jobs[chart]
					if not job.stop.is_set():
						self.done.emit()

			def cancel(self, data=None):
				"""drop the runs asked for, and stop the one being made; with
				data, only those of the charts of data (a window's: the others
				go on, see ofdata), whose runs in the processes not started
				yet are dropped, the others finish (kept)"""
				mine = lambda job: data is None or ofdata(job.chart, data)
				with self.cond:
					for job in [j for j in self.jobs.values() if mine(j)]:
						job.stop.set()
					self.jobs = {c: j for c, j in self.jobs.items() if not mine(j)}
					if self.current is not None and mine(self.current):
						self.current.stop.set()
				for job in [j for j in self.busy.values() if mine(j)]:
					job.stop.set()
					if data is not None:
						for f in getattr(job, "futures", ()):
							f.cancel()
				self.busy = {c: j for c, j in self.busy.items() if not mine(j)}
				if data is None and self.epoch is not None:
					with self.epoch.get_lock():
						self.epoch.value += 1

		_runner = Runner()
	return _runner

def candlesto(data, low, upto):
	"""what says the candles of data and low a run up to upto sees: how
	many start before it, and the changes of contract they were moved
	by; candles added after it change no run of a day before"""
	n = int(np.searchsorted(data.t, upto, "left"))
	nlow = int(np.searchsorted(low.t, upto, "left")) if low is not None else 0
	return n, nlow, tuple(tuple(r) for r in (getattr(data, "rolls", None) or ()))

def needed(data, low, g, tf, names=None):
	"""(chart key, upto, [(name, path, run key, inputs)]) of the scripts on
	for the chart of g: names, or those on (enabled)"""
	upto = lastend(g, tf)
	if upto is None:
		return None, None, []
	if getattr(g, "cut", None) is not None:	# up to a candle set by hand
		upto = min(upto, int(g.cut))
	chart = (id(data), g.kind, g.d, tf)
	paths = dict(scripts())
	todo = []
	for name in (tfenabled(tf) if names is None else names):
		p = paths.get(name)
		if p is None:
			continue
		try:
			st = os.stat(p)
		except OSError:
			continue
		values = inputs(name, tf)
		key = (p, st.st_mtime, st.st_size, tf, upto, candlesto(data, low, upto), data.symbol,
			json.dumps(values, sort_keys=True), nbars(name))
		todo.append((name, p, key, values))
	return chart, upto, todo

def prefetch(data, low, g, tf, names=None):
	"""run, when the processes are free, the scripts on for the chart of g
	not run yet, so they are there when it is shown (a day next to the
	one shown)"""
	import indworker
	if data is None or not len(data) or not getattr(data, "dir", None) or not usecache():
		return
	chart, upto, todo = needed(data, low, g, tf, names)
	with _lock:
		todo = [t for t in todo if t[2] not in _cache]
	todo = [t for t in todo if not os.path.exists(indworker.runfile(data.dir, t[2]))]
	if todo:
		runner().prefetch(Job(("prefetch",) + chart, data, low, tf, upto, todo))

def shutdown(timeout=2):
	"""stop the runs and the background thread, on quitting"""
	r = _runner
	if r is None:
		return
	try:
		r.cancel()
		with r.cond:
			r.quit = True
			r.cond.notify_all()
		r.thread.join(timeout)
	except Exception as e:	# the processes stopped all the same
		print("indicators: stopping their runs:", e, file=sys.stderr)
	try:
		procs = r.processes()
		if r.pool is not None:
			r.pool.shutdown(wait=False, cancel_futures=True)
		for p in procs:	# not left running after the program
			p.terminate()
	except Exception as e:
		print("indicators: stopping their processes:", e, file=sys.stderr)

def cancel(data=None):
	"""stop the runs in the background (the chart is being moved): those
	of the charts of data (a window's), or all of them"""
	if _runner is not None:
		_runner.cancel(data)

def ofdata(chart, data):
	"""whether chart (a Job's: see needed, prefetch) is one of data's"""
	return id(data) in chart[:2]

def reload(dir=None):
	"""forget the runs made, those kept on disk in journal dir too (its
	cache), so the scripts are read again from their files and run anew
	(the last runs stay on the charts until then)"""
	import indworker
	cancel()
	with _lock:
		_cache.clear()
	indworker.forget(dir)

def results(data, low, g, tf, wait=True, run=True, names=None):
	"""(the runs of the scripts that are on for the chart of geometry g,
	whether some are still to come): [pine.Result]. Without wait the
	missing ones are run in the background and the last ones of this chart
	are given meanwhile; without run nothing is run, and the last ones of
	the chart are given (while it is being moved). low is the data of the
	lowest time frame, or a function giving it (called only when needed)"""
	if not (enabled() if names is None else names) or data is None or not len(data):
		return [], False
	if callable(low):
		low = low()
	chart, upto, todo = needed(data, low, g, tf, names)
	if not todo:
		return [], False
	with _lock:
		missing = [t for t in todo if t[2] not in _cache]
	if missing and not run:
		pass
	elif missing:
		job = Job(chart, data, low, tf, upto, missing)
		if wait:
			compute(job)
		else:
			runner().submit(job)
	out = []
	with _lock:
		for name, p, key, values in todo:
			r = _cache.get(key)
			if r is None:
				r = _latest.get((name, chart))
			if r is not None:
				out.append(r)
		pending = run and any(key not in _cache for _, _, key, _ in todo)
	return out, pending

def painter(rs, tf):
	"""a function painting runs rs over a chart (fn(painter, geometry)), or None"""
	if not rs:
		return None
	from pine.draw import paint, reach
	from PySide6.QtCore import QRectF, Qt
	from PySide6.QtGui import QColor, QFont

	def fn(p, geom):
		for r in rs:
			paint(p, geom, r, tf)
		bad = [r for r in rs if r.error]
		if bad:
			p.save()
			f = QFont()
			f.setPixelSize(13)
			p.setFont(f)
			p.setPen(QColor(200, 30, 30))
			y = geom.T + geom.ph - 18 * len(bad) - 4
			for r in bad:
				p.drawText(QRectF(geom.L + 6, y, geom.pw - 12, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
					f"{r.title}: {r.error}")
				y += 18
			p.restore()
	far = [x for x in (reach(r, tf) for r in rs) if x is not None]
	fn.reach = max(far) if far else None	# the latest time drawn past the last bar (ms), for room there
	fn.last = max(int(r.S.t[-1]) for r in rs if r.S is not None and r.S.n) if any(r.S is not None and r.S.n for r in rs) else None
	return fn

def overlay(data, low, g, tf, wait=True, run=True, names=None):
	"""(a function painting the indicators that are on over the chart of
	geometry g in tf minutes, or None; whether runs are still to come;
	[error messages]); see results for run"""
	rs, pending = results(data, low, g, tf, wait, run, names)
	return painter(rs, tf), pending, [f"{r.title}: {r.error}" for r in rs if r.error]

def inputsof(name, data, low, g, tf):
	"""([pine.runtime.Input], title) of script name, from its last run
	(made now on the chart of g when there is none)"""
	with _lock:
		for (n, _), r in reversed(list(_latest.items())):
			if n == name and r.inputs:
				return r.inputs, r.title
	path = dict(scripts()).get(name)
	if path is None or g is None or data is None:
		return [], name
	if callable(low):
		low = low()
	chart, upto, todo = needed(data, low, g, tf)
	todo = [t for t in todo if t[0] == name] or [(name, path, ("inputs", path, upto), inputs(name, tf))]
	compute(Job(chart, data, low, tf, upto, todo))
	with _lock:
		r = _cache.get(todo[0][2])
	return (r.inputs, r.title) if r is not None else ([], name)

# ---------------------------------------------------------------- the inputs, as TradingView shows them

def inputsdialog(parent, name, specs, title, accept=None, preview=None, tf=None):
	"""ask for the inputs specs of script name on the charts of time frame
	tf (its set, see inputs): True when they changed.
	preview, when given, is called after the inputs are set while they are being
	edited, so the chart shows them; Cancel puts back the old ones.
	accept, for tests, is called with the dialog instead of showing it"""
	from PySide6.QtCore import QDateTime, QTimer, QTimeZone
	from PySide6.QtGui import QColor, QIcon, QPixmap
	from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDateTimeEdit, QDialog, QDialogButtonBox,
		QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMenu, QMessageBox, QPushButton,
		QScrollArea, QSpinBox, QVBoxLayout, QWidget)
	from pine import runtime as R

	values = inputs(name, tf)
	old = {k: list(v) if isinstance(v, tuple) else v for k, v in values.items()}
	dlg = QDialog(parent)
	dlg.setWindowTitle(f"{title} — Inputs")
	dlg.resize(600, 680)
	top = QVBoxLayout(dlg)
	area = QScrollArea()
	area.setWidgetResizable(True)
	inner = QWidget()
	form = QFormLayout(inner)
	form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.FieldsStayAtSizeHint)
	area.setWidget(inner)
	top.addWidget(area)
	ny = QTimeZone(b"America/New_York")
	editors = []	# (spec, get, put, widget)

	def qc(c):
		if c is None or R.isna(c):
			return QColor(0, 0, 0, 0)
		return QColor(int(c[0]), int(c[1]), int(c[2]), int(round(255 * (1 - c[3] / 100))))

	def swatch(c):
		pm = QPixmap(28, 16)
		pm.fill(qc(c))
		return QIcon(pm)

	def collect():
		out = {}
		for spec, get, put, w in editors:
			x = get()
			d = spec.defval
			same = x == d or (R.isna(x) and R.isna(d)) or (isinstance(d, (int, float)) and isinstance(x, (int, float))
				and not isinstance(d, bool) and not isinstance(x, bool) and abs(x - d) < 1e-9)
			if not same:
				out[spec.key] = list(x) if isinstance(x, tuple) else x
		return out

	shown = {"v": old, "ready": False}
	def show():
		# the chart runs the indicator with the inputs being edited
		out = collect()
		if preview is not None and out != shown["v"]:
			shown["v"] = out
			setinputs(name, out, tf)
			preview()
	timer = QTimer(dlg)
	timer.setSingleShot(True)
	timer.setInterval(250)
	timer.timeout.connect(show)
	def changed(*_):
		if shown["ready"] and preview is not None:
			timer.start()
	dlg.preview = show	# tests

	def editor(spec):
		v = values.get(spec.key, spec.defval)
		a = spec.args
		k = spec.kind
		opts = a.get("options")
		if opts and k not in ("bool", "color"):
			w = QComboBox()
			opts = list(opts)
			for o in opts:
				w.addItem(R.tostring(o))
			def get(w=w, opts=opts):
				return opts[w.currentIndex()]
			def put(x, w=w, opts=opts):
				w.setCurrentIndex(opts.index(x) if x in opts else 0)
			w.currentIndexChanged.connect(changed)
		elif k == "bool":
			w = QCheckBox(spec.title or "")
			get = w.isChecked
			def put(x, w=w):
				w.setChecked(bool(x))
			w.toggled.connect(changed)
		elif k == "int":
			w = QSpinBox()
			lo, hi = a.get("minval"), a.get("maxval")
			w.setRange(-10 ** 9 if lo is None or R.isna(lo) else int(lo), 10 ** 9 if hi is None or R.isna(hi) else int(hi))
			w.setSingleStep(int(a.get("step") or 1))
			get = w.value
			def put(x, w=w):
				w.setValue(0 if R.isna(x) else int(x))
			w.valueChanged.connect(changed)
		elif k == "float":
			w = QDoubleSpinBox()
			step = str(a.get("step") or "")
			w.setDecimals(min(4, max(2, len(step.split(".")[1].rstrip("0")) if "." in step else 2)))
			lo, hi = a.get("minval"), a.get("maxval")
			w.setRange(-1e12 if lo is None or R.isna(lo) else float(lo), 1e12 if hi is None or R.isna(hi) else float(hi))
			w.setSingleStep(float(a.get("step") or 0.1))
			get = w.value
			def put(x, w=w):
				w.setValue(0.0 if R.isna(x) else float(x))
			w.valueChanged.connect(changed)
		elif k == "color":
			w = QPushButton()
			state = {"c": v}
			def get(state=state):
				c = state["c"]
				return R.na if c is None or R.isna(c) else tuple(c)
			def put(x, w=w, state=state):
				state["c"] = x
				w.setIcon(swatch(x))
				w.setText("none" if x is None or R.isna(x) else R.tostring(x) + ("" if not x[3] else f" {100 - x[3]:.0f}%"))
				changed()
			def pick(_=False, w=w, state=state, put=put):
				q = QColorDialog.getColor(qc(state["c"]), dlg, spec.title or "Color",
					QColorDialog.ColorDialogOption.ShowAlphaChannel)
				if q.isValid():
					put((q.red(), q.green(), q.blue(), round((255 - q.alpha()) / 255 * 100, 2)))
			w.clicked.connect(pick)
		elif k == "time":
			w = QDateTimeEdit()
			w.setDisplayFormat("yyyy-MM-dd HH:mm")
			w.setTimeZone(ny)
			def get(w=w):
				return int(w.dateTime().toMSecsSinceEpoch())
			def put(x, w=w):
				if not R.isna(x):
					w.setDateTime(QDateTime.fromMSecsSinceEpoch(int(x), ny))
			w.dateTimeChanged.connect(changed)
		elif k == "source":
			w = QLabel("the chart's")
			w.setEnabled(False)
			get = None
			def put(x):
				pass
		else:
			w = QLineEdit()
			w.setMinimumWidth(180)
			get = w.text
			def put(x, w=w):
				w.setText("" if R.isna(x) else str(x))
			w.editingFinished.connect(changed)
		put(v)
		tip = a.get("tooltip")
		if tip and not R.isna(tip):
			w.setToolTip(str(tip))
		if get is not None:
			editors.append((spec, get, put, w))
		return w

	group = None
	row = None
	lastinline = None
	for spec in specs:
		g = spec.args.get("group") or ""
		if g != group:
			group = g
			if g:
				h = QLabel(f"<b>{g}</b>")
				h.setContentsMargins(0, 10, 0, 2)
				form.addRow(h)
			lastinline = None
		inline = spec.args.get("inline")
		w = editor(spec)
		label = "" if spec.kind == "bool" else (spec.title or "")
		if inline and inline == lastinline and row is not None:
			if label:
				row.insertWidget(row.count() - 1, QLabel(label))
			row.insertWidget(row.count() - 1, w)
			continue
		box = QWidget()
		row = QHBoxLayout(box)
		row.setContentsMargins(0, 0, 0, 0)
		if label and inline:
			row.addWidget(QLabel(label))
			label = ""
		row.addWidget(w)
		row.addStretch(1)
		lastinline = inline
		if label:
			form.addRow(QLabel(label), box)
		else:
			form.addRow(box)
	if not specs:
		form.addRow(QLabel("This indicator has no inputs."))

	buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
		| QDialogButtonBox.StandardButton.RestoreDefaults)
	buttons.accepted.connect(dlg.accept)
	buttons.rejected.connect(dlg.reject)
	buttons.button(QDialogButtonBox.StandardButton.RestoreDefaults).clicked.connect(
		lambda: [put(spec.defval) for spec, get, put, w in editors])
	# saved configurations: pick one to set its inputs, or save these under a name
	confbtn = QPushButton("Configurations")
	confmenu = QMenu(confbtn)
	confbtn.setMenu(confmenu)
	buttons.addButton(confbtn, QDialogButtonBox.ButtonRole.ResetRole)
	conf = {"name": ""}	# the last one used or saved

	def useconf(c):
		got = loadconfig(name, c)
		for spec, get, put, w in editors:
			put(got.get(spec.key, spec.defval))
		conf["name"] = c

	def saveconf(n):
		try:
			conf["name"] = saveconfig(name, n, collect())
		except (OSError, ValueError) as e:
			QMessageBox.warning(dlg, "Configurations", f"Can't save the configuration {n}: {e}")

	def delconf(c):
		if QMessageBox.question(dlg, "Configurations", f"Delete the configuration {c}?") \
				== QMessageBox.StandardButton.Yes:
			delconfig(name, c)

	def fillmenu():
		named.fillmenu(confmenu, configs(name), useconf, delconf, saveconf, conf["name"])
	confmenu.aboutToShow.connect(fillmenu)
	top.addWidget(buttons)
	dlg.editors = editors
	dlg.useconf, dlg.saveconf, dlg.fillconfs, dlg.confmenu = useconf, saveconf, fillmenu, confmenu	# tests
	shown["ready"] = True
	ok = accept(dlg) if accept is not None else dlg.exec() == QDialog.DialogCode.Accepted
	timer.stop()
	if not ok:
		if shown["v"] != old:	# the preview changed them
			setinputs(name, old, tf)
			preview()
		return False
	out = collect()
	setinputs(name, out, tf)
	if preview is not None and out != shown["v"]:
		shown["v"] = out
		preview()
		return False	# drawn already
	return out != old and preview is None

# ---------------------------------------------------------------- the other folders

def foldersdialog(parent):
	"""edit the other folders searched for indicators: True when they changed"""
	from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel, QListWidget,
		QPushButton, QVBoxLayout)
	dlg = QDialog(parent)
	dlg.setWindowTitle("Indicator Folders")
	lay = QVBoxLayout(dlg)
	note = QLabel("Indicators (.txt or .pine) are looked for in these folders first, in this order, "
		"then in the imported ones: the first one found of a name is the one used.")
	note.setWordWrap(True)
	lay.addWidget(note)
	row = QHBoxLayout()
	lst = QListWidget()
	lst.addItems(folders())
	row.addWidget(lst, 1)
	col = QVBoxLayout()
	def add():
		d = QFileDialog.getExistingDirectory(dlg, "Add Indicator Folder", os.path.expanduser("~"))
		if d and d not in [lst.item(i).text() for i in range(lst.count())]:
			lst.addItem(d)
			lst.setCurrentRow(lst.count() - 1)
	def drop():
		r = lst.currentRow()
		if r >= 0:
			lst.takeItem(r)
	def move(k):
		r = lst.currentRow()
		if 0 <= r + k < lst.count() and r >= 0:
			it = lst.takeItem(r)
			lst.insertItem(r + k, it)
			lst.setCurrentRow(r + k)
	for text, fn in (("Add…", add), ("Remove", drop), ("Up", lambda: move(-1)), ("Down", lambda: move(1))):
		b = QPushButton(text)
		b.clicked.connect(fn)
		col.addWidget(b)
	col.addStretch(1)
	row.addLayout(col)
	lay.addLayout(row)
	last = QLabel(f"Then: {DIR}  (imported)")
	last.setEnabled(False)
	lay.addWidget(last)
	bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
	bb.accepted.connect(dlg.accept)
	bb.rejected.connect(dlg.reject)
	lay.addWidget(bb)
	dlg.resize(560, 320)
	dlg.list = lst	# for the tests
	if parent is not None:
		parent.foldersdlg = dlg
	ok = dlg.exec()
	if parent is not None:
		parent.foldersdlg = None
	if not ok:
		return False
	new = [lst.item(i).text() for i in range(lst.count())]
	if new == folders():
		return False
	setfolders(new)
	return True
