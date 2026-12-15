#
# The m1 candles of TradingView downloaded by themselves: for every journal
# open with auto-download set (jconf.py, on by default), when it is opened
# and then every hour, in a process of its own (dj.py --feed, so the window
# does not wait on its Python), as File ▸ Download m1 from TradingView… does
# (tvfeed.py): the candles missing are added to its data, and those that
# were still going at the last download are replaced by the whole ones,
# and the windows on it read it again (MainWindow.feeddone). TradingView
# sends the last three or four trading days of m1, so an hourly run keeps
# the data complete while the program is open. A continuous future comes
# back-adjusted, and at a change of contract in it the data kept before
# it is moved to join the new one (rollover.py).
#
# With Settings ▸ Download in the background on, the timer of the icon
# in the menu bar does it instead (bgfeed.py), for every recent journal,
# and these do nothing. A
# lock file (LOCKFILE, in ~/lib/dayjournal) lets only one download, of
# any process, write at a time.
#
import json
import os
import subprocess
import sys
import tempfile
import threading
import time

from PySide6.QtCore import QObject, QTimer, Signal

ENABLED = True			# the tests turn it off: no downloads from them
EVERY = 3600			# seconds between runs
AGAIN = 300				# a journal opened again is not downloaded again before this long
SETTINGS = None			# fn() -> DayJournal's settings (mainwin.settings)
CONF = None				# fn(dir) -> the journal's settings (jconf.load, with the old symbols kept)
LOCK = threading.Lock()	# one download at a time, by itself or asked for
APART = True			# downloads in a process of their own (the tests download in theirs)
FLAG = "--feed"			# dj.py FLAG dir tvsymbol symbol: the process of a download
TIMEOUT = 600
LOCKFILE = "download.lock"	# in ~/lib/dayjournal: held while a download writes
BGKEY = "bgfeed"			# DayJournal's setting: downloads made by bgfeed.py

class Feed(QObject):
	done = Signal(str, object, str)		# journal dir, [(tf, added, skipped)], error ("" if none)
	started = Signal(str, str)			# journal dir, TradingView symbol

	def __init__(self):
		super().__init__()
		self.last = {}		# dir -> time of its last run
		self.busy = set()
		self.timer = QTimer(self)
		self.timer.setInterval(EVERY * 1000)
		self.timer.timeout.connect(self.tick)

	def conf(self, dir):
		import jconf
		return (CONF or jconf.load)(dir)

	def watch(self, dir, force=False):
		"""journal dir opened (or its settings changed, force): downloaded
		now if it is to be, and every hour after"""
		if not ENABLED or not dir:
			return
		if background():	# bgfeed.py downloads it
			return
		if not self.timer.isActive():
			self.timer.start()
		if force or time.time() - self.last.get(dir, 0) > AGAIN:
			self.run(dir)

	def tick(self):
		"""every hour: the journals open"""
		from PySide6.QtWidgets import QApplication
		dirs = {w.journal.dir for w in QApplication.topLevelWidgets()
			if getattr(w, "journal", None) is not None and getattr(w, "host", 1) is None}
		for d in sorted(dirs):
			self.run(d)

	def run(self, dir):
		"""download the m1 of journal dir in a thread, if it is set to"""
		if not ENABLED or dir in self.busy or background():
			return False
		conf = self.conf(dir)
		if not conf.get("auto") or not conf.get("tvsymbol"):
			return False
		self.last[dir] = time.time()
		self.busy.add(dir)
		self.started.emit(dir, conf["tvsymbol"])
		threading.Thread(target=self.work, args=(dir, conf), daemon=True).start()
		return True

	def work(self, dir, conf):
		done, err = [], ""
		try:
			done = fetch(dir, conf["tvsymbol"], conf.get("symbol"))
		except Exception as x:	# the thread must always answer
			err = str(x) or type(x).__name__
		self.busy.discard(dir)
		self.done.emit(dir, done, err)

def fetch(dir, tvsym, symbol=None, wait=True):
	"""the last m1 candles of tvsym added to the data of journal dir, its
	files named after symbol when it has none yet: [(tf, added, skipped)].
	Without wait, raises BlockingIOError if another download is going on"""
	with locked(wait):
		if APART:
			return apart(dir, tvsym, symbol)
		return get(dir, tvsym, symbol)

def get(dir, tvsym, symbol=None):
	"""fetch, in this process, with the lock already held"""
	import m15
	import rollover
	import tvfeed
	now = time.time()
	rows = tvfeed.closed(tvfeed.bars(tvsym, 1, backadjust=True), 1, now)
	if not rows:
		raise OSError(f"TradingView sent no candles of {tvsym}")
	if tvfeed.iscontinuous(tvsym):	# a change of contract in them: the data before it moved to join it
		raw = tvfeed.closed(tvfeed.bars(tvsym, 1), 1, now)
		for t, delta in tvfeed.rollsof(raw, rows):
			rollover.backadjust(dir, t, delta)
	tmp = tempfile.mkdtemp(prefix="djtv")
	data = m15.Data(dir)
	name = data.symbol or symbol or tvsym.split(":")[-1].removesuffix("1!")
	path = os.path.join(tmp, f"{name}.m1.csv")
	try:
		tvfeed.writecsv(path, rows)
		return m15.importfile(dir, path, data, replace=True)	# TradingView's are right
	finally:
		try:
			os.remove(path)
			os.rmdir(tmp)
		except OSError:
			pass

def background():
	"""whether the downloads are made in the background (bgfeed.py)"""
	if not ENABLED:
		return False
	if SETTINGS is not None:
		s = SETTINGS()
	else:
		from util import appconf
		s = appconf.djsettings()
	s.sync()	# set by another process maybe
	return s.value(BGKEY, False) in (True, "true", "1")

def lockpath():
	from util import appconf
	return os.path.join(appconf.datadir("dayjournal"), LOCKFILE)

class locked:
	"""with locked(wait): one download (or news update) at a time, in this
	process (LOCK) and among all (LOCKFILE); without wait, raises
	BlockingIOError if another one holds it"""
	def __init__(self, wait=True):
		self.wait = wait
		self.f = None

	def __enter__(self):
		busy = BlockingIOError("another download is going on")
		if not LOCK.acquire(blocking=self.wait):
			raise busy
		try:
			self.f = open(lockpath(), "a+")
			if not flock(self.f, self.wait):
				raise busy
		except BaseException:
			if self.f is not None:
				self.f.close()
			LOCK.release()
			raise
		return self

	def __exit__(self, *exc):
		try:
			flock(self.f, None)
			self.f.close()
		finally:
			LOCK.release()

def flock(f, wait):
	"""lock file f (wait: blocking), or unlock it (wait None): whether it is locked"""
	if sys.platform == "win32":
		import msvcrt
		f.seek(0)
		if wait is None:
			msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
			return False
		while True:
			try:
				msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
				return True
			except OSError:
				if not wait:
					return False
				time.sleep(0.5)
	import fcntl
	if wait is None:
		fcntl.flock(f, fcntl.LOCK_UN)
		return False
	try:
		fcntl.flock(f, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
		return True
	except BlockingIOError:
		return False

def command():
	"""how to start this program for a download (serve)"""
	if getattr(sys, "frozen", False):
		return [sys.executable, FLAG]
	return [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "dj.py"), FLAG]

def apart(dir, tvsym, symbol):
	"""fetch, done in a process of its own"""
	try:
		p = subprocess.run(command() + [dir, tvsym, symbol or ""], capture_output=True, text=True, timeout=TIMEOUT)
	except subprocess.TimeoutExpired:
		raise OSError("the download took too long")
	lines = [x for x in p.stdout.splitlines() if x.startswith("{")]
	try:
		got = json.loads(lines[-1])
	except (IndexError, ValueError):
		raise OSError((p.stderr.strip().splitlines() or ["the download process failed"])[-1])
	if "error" in got:
		raise OSError(got["error"])
	return [tuple(x) for x in got["done"]]

def serve(argv):
	"""the process of a download (dj.py FLAG dir tvsymbol symbol): its result
	as a line of JSON"""
	k = argv.index(FLAG)
	dir, tvsym, symbol = (argv[k + 1:k + 4] + ["", "", ""])[:3]
	try:
		out = {"done": get(dir, tvsym, symbol or None)}	# its parent holds the lock
	except Exception as x:
		out = {"error": str(x) or type(x).__name__}
	print(json.dumps(out), flush=True)

_feed = None

def feed():
	"""the one Feed of the program"""
	global _feed
	if _feed is None:
		_feed = Feed()
	return _feed
