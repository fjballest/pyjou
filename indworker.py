"""The processes the indicators run in (indicators.runner), one per time
frame, kept while the program runs: each reads the journal's data
itself, once (processes share no objects: the data read is kept here,
and the bars built from it in pine.feed, for all the scripts and charts
run in this process), and runs the scripts of a chart up to its time,
so the charts of the multi-TF view (and windows) run at the same time
instead of one after the other. No Qt here: only m15 and pine."""

import hashlib
import os
import pickle
import threading
import time

CACHEDIR = "indcache"	# in the journal: the runs made, kept on disk (see readrun)
CACHEFILES = 600	# the runs kept there, the latest used
_code = None	# what says the code runs are made with (see codekey)
_data = {}		# {(dir, tf): m15.Data}, read once in this process
_epoch = None	# multiprocessing.Value: changed by indicators.cancel, so the runs going on stop
ORPHANSECS = 2	# how often a process looks whether the program that started it is gone

def init(epoch, parent=None):
	"""the start of a process: epoch says when runs stop; it ends when
	the program parent (its pid) is gone, however that ended"""
	global _epoch
	_epoch = epoch
	if parent is not None:
		threading.Thread(target=watchparent, args=(parent,), daemon=True, name="orphan").start()

def isalive(pid):
	"""whether process pid is running"""
	try:
		os.kill(pid, 0)
	except ProcessLookupError:
		return False
	except PermissionError:	# someone else's: the pid was taken again
		return False
	return True

def watchparent(parent):
	"""end this process when parent is gone or it was left to another
	(Francisco, Dec 29: a quit left ten of them running)"""
	while os.getppid() == parent and isalive(parent):
		time.sleep(ORPHANSECS)
	os._exit(0)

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

def codekey():
	"""what says the code runs are made with: the Pine runtime's files, or
	the program's when it is built (as an app), so a run kept by another
	is made again"""
	global _code
	if _code is None:
		import sys
		import pine
		d = os.path.dirname(os.path.abspath(pine.__file__))
		h = hashlib.sha1()
		names = sorted(n for n in os.listdir(d) if n.endswith(".py")) if os.path.isdir(d) else []
		for n in names:
			with open(os.path.join(d, n), "rb") as f:
				h.update(f.read())
		if not names:
			st = os.stat(sys.executable)
			h.update(f"{sys.executable} {st.st_mtime} {st.st_size}".encode("utf-8"))
		_code = h.hexdigest()
	return _code

def runfile(dir, key):
	"""the file the run of key is kept in, in journal dir"""
	name = hashlib.sha1(repr((codekey(), key)).encode("utf-8")).hexdigest()
	return os.path.join(dir, CACHEDIR, name + ".pickle")

def readrun(dir, key):
	"""the run of key kept in journal dir (see keeprun), without its bars,
	or None: the same script (file, time, size), inputs, time frame, cut,
	bars and candles up to it give the same run, so it isn't made again"""
	if not dir:
		return None
	path = runfile(dir, key)
	try:
		with open(path, "rb") as f:
			got, r = pickle.load(f)
	except FileNotFoundError:
		return None
	except Exception:	# another version's, or cut short: made again
		return None
	if got != (codekey(), key):
		return None
	os.utime(path)	# used: kept longer
	return r

def keeprun(dir, key, r):
	"""keep run r of key in journal dir, without its bars, the oldest used
	dropped past CACHEFILES; nothing when it can't be written"""
	if not dir:
		return
	path = runfile(dir, key)
	S = r.S
	st = r.strategy.S if r.strategy is not None else None
	r.S = None
	if r.strategy is not None:
		r.strategy.S = None
	try:
		os.makedirs(os.path.dirname(path), exist_ok=True)
		tmp = path + ".tmp"
		with open(tmp, "wb") as f:
			pickle.dump(((codekey(), key), r), f, pickle.HIGHEST_PROTOCOL)
		os.replace(tmp, path)
		trim(os.path.dirname(path))
	except OSError:
		pass
	finally:
		r.S = S
		if r.strategy is not None:
			r.strategy.S = st

def forget(dir):
	"""drop the runs kept in journal dir (see keeprun)"""
	d = os.path.join(dir, CACHEDIR) if dir else None
	if d is None or not os.path.isdir(d):
		return
	for n in os.listdir(d):
		try:
			os.remove(os.path.join(d, n))
		except OSError:
			pass

def trim(d):
	"""the runs kept in d cut to CACHEFILES, the latest used"""
	names = [n for n in os.listdir(d) if n.endswith(".pickle")]
	if len(names) <= CACHEFILES:
		return
	paths = sorted((os.path.join(d, n) for n in names), key=os.path.getmtime)
	for p in paths[:len(paths) - CACHEFILES]:
		try:
			os.remove(p)
		except OSError:
			pass

def run(dir, n, lowtf, nlow, tf, upto, todo, at, bars=None, cache=True):
	"""the runs of todo [(name, path, run key, inputs)] on the chart of tf up
	to upto, on bars[name] chart bars (pine.NBARS when not), with the data of
	dir (n candles) and of its time frame lowtf (nlow candles): {run key:
	pine.Result, without its bars (S)}, or None when the data on disk isn't the one asked for
	(it is run in the program then); with cache, runs kept in dir are
	taken, and those made kept (see readrun)"""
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
		r = readrun(dir, key) if cache else None
		if r is not None:
			out[key] = r
			continue
		chart = feed.chart(tf, (bars or {}).get(name, pine.NBARS))	# built once for each number of bars
		script = scriptof(name, path)
		r = pine.run(script, chart, feed, symbol=data.symbol or "NQ", inputs=values, stop=stop)
		if r.cancelled:
			break
		r.name = name
		if cache:
			keeprun(dir, key, r)
		r.S = None	# not sent back: the program has the same bars (indicators.withbars)
		if r.strategy is not None:
			r.strategy.S = None
		out[key] = r
	return out
