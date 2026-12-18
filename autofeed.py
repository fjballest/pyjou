#
# The m1 candles of TradingView downloaded by themselves: for every journal
# set to download by itself (jconf.py, on by default), every hour, in a
# process of its own (FLAG, so the program does not wait on its Python),
# as File ▸ Download m1 from TradingView… does (tvfeed.py): the candles
# missing are added to its data, and those that were still going at the
# last download are replaced by the whole ones, and the windows on it
# read it again (MainWindow.feeddone). TradingView sends the last three
# or four trading days of m1, so an hourly run keeps the data complete.
# A continuous future comes back-adjusted, and at a change of contract in
# it the data kept before it is moved to join the new one (rollover.py).
# Yahoo's m1 (yahoofeed.py, seven days, no login) fill the minutes the
# data lacks before TradingView's, or all of them when TradingView refuses
# (no login): a Mac off for a week loses none.
# The news calendars are read again (news.fetch) when the dates known run
# out within NEWSAHEAD days, or were read NEWSOLD days ago (newsdue).
#
# TradeBar, the app in the menu bar (tradebar.py), does it for the recent
# journals. DayJournal does it too, for the journals open, when opened and
# then every hour, only with Settings ▸ Downloads ▸ DayJournal downloads
# itself on (HEREKEY, here); it is off by default. A lock file (LOCKFILE,
# in ~/lib/dayjournal) lets only one download, of any process, write at a
# time, and the files are written whole (a new one put in place of the
# old), so a program reading them while another writes is safe.
#
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from datetime import date, timedelta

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
HEREKEY = "feedhere"		# DayJournal's setting: DayJournal downloads itself (here)
NEWSAHEAD = 7			# days before the news dates known end
NEWSOLD = 30			# days after which they are read again anyway
NEWSRETRY = 86400		# seconds between tries of the news calendars

class Feed(QObject):
	done = Signal(str, object, str)		# journal dir, [(tf, added, skipped)], error ("" if none)
	started = Signal(str, str)			# journal dir, TradingView symbol
	newsdone = Signal()					# the news dates read again

	def __init__(self):
		super().__init__()
		self.last = {}		# dir -> time of its last run
		self.busy = set()
		self.newstried = 0	# when the news calendars were last read
		self.timer = QTimer(self)
		self.timer.setInterval(EVERY * 1000)
		self.timer.timeout.connect(self.tick)

	def conf(self, dir):
		import jconf
		return (CONF or jconf.load)(dir)

	def watch(self, dir, force=False):
		"""journal dir opened (or its settings changed, force): downloaded
		now if it is to be, and every hour after"""
		if not ENABLED or not dir or not here():	# else TradeBar downloads it
			return
		if not self.timer.isActive():
			self.timer.start()
		self.news()
		if force or time.time() - self.last.get(dir, 0) > AGAIN:
			self.run(dir)

	def tick(self):
		"""every hour: the journals open, and the news when due"""
		from PySide6.QtWidgets import QApplication
		self.news()
		dirs = {w.journal.dir for w in QApplication.topLevelWidgets()
			if getattr(w, "journal", None) is not None and getattr(w, "host", 1) is None}
		for d in sorted(dirs):
			self.run(d)

	def run(self, dir):
		"""download the m1 of journal dir in a thread, if it is set to"""
		if not ENABLED or dir in self.busy or not here():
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

	def news(self):
		"""the news calendars read again in a thread, when it is due
		(newsdue) and they were not tried within NEWSRETRY: whether it started"""
		if not ENABLED or not here() or "news" in self.busy:
			return False
		if time.time() - self.newstried < NEWSRETRY or not newsdue():
			return False
		self.newstried = time.time()
		self.busy.add("news")
		threading.Thread(target=self.newswork, daemon=True).start()
		return True

	def newswork(self):
		updatenews()
		self.busy.discard("news")
		self.newsdone.emit()

def fetch(dir, tvsym, symbol=None, wait=True):
	"""the last m1 candles of tvsym added to the data of journal dir, its
	files named after symbol when it has none yet: [(tf, added, skipped)].
	Without wait, raises BlockingIOError if another download is going on"""
	with locked(wait):
		if APART:
			return apart(dir, tvsym, symbol)
		return get(dir, tvsym, symbol)

def get(dir, tvsym, symbol=None):
	"""fetch, in this process, with the lock already held: TradingView's
	candles, which replace those there; and Yahoo's (yahoofeed.py), when
	it has the symbol, for the minutes the data lacks: older than
	TradingView's (it sends seven days, TradingView three or four), or
	all when TradingView refuses (no login). TradingView's error is told
	when neither sends any"""
	import m15
	import tvfeed
	now = time.time()
	data = m15.Data(dir)
	name = data.symbol or symbol or tvsym.split(":")[-1].removesuffix("1!")
	try:
		rows, tverr = tvrows(dir, tvsym, now), None
	except OSError as e:
		rows, tverr = [], e
	first = rows[0][0] if rows else now
	fill = [r for r in yahoorows(dir, tvsym, now) if r[0] < first]
	if not rows and not fill:
		if tverr:
			raise tverr
		raise OSError(f"no candles of {tvsym} sent")
	done = {}
	if fill:
		add(done, importrows(dir, name, fill, data, replace=False))	# only where none are
	if rows:
		add(done, importrows(dir, name, rows, m15.Data(dir), replace=True))	# TradingView's are right
	return sorted((tf, *n) for tf, n in done.items())

def add(done, res):
	"""add the counts res of importfile to done: {tf: [added, skipped]}"""
	for tf, a, k in res:
		n = done.setdefault(tf, [0, 0])
		n[0] += a
		n[1] += k

def importrows(dir, name, rows, data, replace):
	"""import the candles rows into journal dir, as m15.importfile does
	with a file of them"""
	import m15
	import tvfeed
	tmp = tempfile.mkdtemp(prefix="djtv")
	path = os.path.join(tmp, f"{name}.m1.csv")
	try:
		tvfeed.writecsv(path, rows)
		return m15.importfile(dir, path, data, replace=replace)
	finally:
		try:
			os.remove(path)
			os.rmdir(tmp)
		except OSError:
			pass

def yahoorows(dir, tvsym, now):
	"""Yahoo's m1 of tvsym closed by time now, [] if it hasn't the symbol
	or fails: moved by the changes of contract journal dir was
	back-adjusted at after each candle, as TradingView's are (Yahoo's
	are not back-adjusted)"""
	import m15
	import tvfeed
	import yahoofeed
	ysym = yahoofeed.symbolof(tvsym)
	if not ysym:
		return []
	try:
		rows = tvfeed.closed(yahoofeed.bars(ysym), 1, now)
	except OSError:
		return []
	rolls = m15.readrolls(dir)
	out = []
	for r in rows:
		d = sum(delta for t, delta in rolls if t > r[0])
		out.append((r[0], r[1] + d, r[2] + d, r[3] + d, r[4] + d, r[5]))
	return out

def tvrows(dir, tvsym, now):
	"""the m1 candles of tvsym closed by time now from TradingView,
	back-adjusted; a change of contract in them moves the data of journal
	dir before it to join the new one (rollover.py)"""
	import rollover
	import tvfeed
	rows = tvfeed.closed(tvfeed.bars(tvsym, 1, backadjust=True), 1, now)
	if rows and tvfeed.iscontinuous(tvsym):
		raw = tvfeed.closed(tvfeed.bars(tvsym, 1), 1, now)
		for t, delta in tvfeed.rollsof(raw, rows):
			rollover.backadjust(dir, t, delta)
	return rows

def here():
	"""whether DayJournal downloads itself, else TradeBar does (tradebar.py)"""
	if not ENABLED:
		return False
	if SETTINGS is not None:
		s = SETTINGS()
	else:
		from util import appconf
		s = appconf.djsettings()
	s.sync()	# set by another process maybe
	return s.value(HEREKEY, False) in (True, "true", "1")

def updatenews():
	"""read the news calendars again (news.fetch), as a download (locked):
	{report: dates read, or why not}"""
	import news
	try:
		with locked():
			return news.fetch()
	except Exception as x:	# said as a report not read
		return {"news": str(x) or type(x).__name__}

def newsend(n=None):
	"""the last day the news dates known reach for every report: the
	earliest of the last dates of each one (news.TIMES)"""
	import news
	n = n or news.News()
	last = {}
	for d, got in n.days.items():
		for name in got:
			if name in news.TIMES and d > last.get(name, date.min):
				last[name] = d
	return min(last.values()) if last else date.min

def newsdue(today=None, n=None, fetched=None):
	"""whether the news calendars are to be read again: the dates known
	end within NEWSAHEAD days, or they were read NEWSOLD days ago"""
	import news
	today = today or date.today()
	if newsend(n) - today <= timedelta(days=NEWSAHEAD):
		return True
	path = fetched or news.FETCHED
	try:
		age = time.time() - os.path.getmtime(path)
	except (OSError, TypeError):
		return True
	return age > NEWSOLD * 86400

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
