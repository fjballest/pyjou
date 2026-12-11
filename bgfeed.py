#
# The downloads in the background: with Settings ▸ Download in the
# background on, DayJournal starts itself again as a helper with no
# window (dj.py --bg), named DayJournal Helper and kept out of the Dock
# (see uielement), an icon in the menu bar (the system tray out of
# macOS) whose menu opens DayJournal or RoadBook, downloads the m1 or
# updates the news dates now, and quits. The helper keeps running when
# DayJournal quits; DayJournal starts it when it opens with the setting
# on, and asks it to quit when the setting is turned off.
#
# Every hour it downloads the m1 of the recent journals set to download
# by themselves (jconf.py), as autofeed.py does in DayJournal, which then
# does not. It reads the news calendars again (news.fetch) when the dates
# known for a report run out within NEWSAHEAD days, or when they were last
# read more than NEWSOLD days ago, trying at most once a day. Only one
# download writes at a time (autofeed.locked). The DayJournal running is
# told when they are done, to read the data or news again
# (util/applink.py: data and news; it answers show by coming to the front).
#
# It listens on its own socket (SERVER) for feed, news and quit, so there
# is only one helper and DayJournal can ask it.
#
import os
import sys
import threading
import time
from datetime import date, timedelta

FLAG = "--bg"
SERVER = "dayjournal3bg"	# the helper's socket
NAME = "DayJournal Helper"	# what macOS calls the helper (Activity Monitor, Force Quit)
EVERY = 3600				# seconds between m1 downloads
KEEP = 5					# seconds between checks that it is still out of the Dock
NEWSAHEAD = 7				# days before the news dates known end
NEWSOLD = 30				# days after which they are read again anyway
NEWSRETRY = 86400			# seconds between tries of the news calendars

def command():
	"""how to start the helper: this program with FLAG"""
	if getattr(sys, "frozen", False):
		return [sys.executable, FLAG]
	return [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "dj.py"), FLAG]

def running():
	from util import applink
	return applink.up(SERVER)

def ensure():
	"""start the helper unless it is running: whether it was started"""
	import subprocess
	if running():
		return False
	try:
		subprocess.Popen(command(), close_fds=True, start_new_session=True,
			stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
	except OSError as e:
		print("dj: can't start the background helper:", e, file=sys.stderr)
		return False
	return True

def stop():
	"""ask the helper running to quit"""
	from util import applink
	return applink.ask(SERVER, "quit", None, 3000)

def settings():
	"""DayJournal's settings, as written last (DayJournal writes them)"""
	import autofeed
	if autofeed.SETTINGS is not None:	# in DayJournal, and the tests
		s = autofeed.SETTINGS()
	else:
		from util import appconf
		s = appconf.djsettings()
	s.sync()
	return s

def journals():
	"""the recent journals of DayJournal set to download by themselves:
	[(dir, conf)]"""
	import jconf
	from util.upath import uniqpaths
	s = settings()
	v = s.value("recent", [])
	v = [v] if isinstance(v, str) else list(v or [])
	out = []
	for d in uniqpaths(p for p in v if p and os.path.isdir(p)):
		c = jconf.load(d, lambda sym: str(s.value("tvsymbol/" + sym, "") or ""))
		if c.get("auto") and c.get("tvsymbol"):
			out.append((d, c))
	return out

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

def objc():
	"""send(obj, selector, *ints): objc_msgSend with ctypes (macOS), for
	the few calls to AppKit made here; class(name)"""
	import ctypes
	import ctypes.util
	lib = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
	lib.objc_getClass.restype = ctypes.c_void_p
	lib.objc_getClass.argtypes = [ctypes.c_char_p]
	lib.sel_registerName.restype = ctypes.c_void_p
	lib.sel_registerName.argtypes = [ctypes.c_char_p]
	addr = ctypes.cast(lib.objc_msgSend, ctypes.c_void_p).value
	fns = {}
	def send(obj, sel, *args):
		n = len(args)
		if n not in fns:
			fns[n] = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
				*[ctypes.c_long] * n)(addr)
		return fns[n](obj, lib.sel_registerName(sel), *args)
	def cls(name):
		return lib.objc_getClass(name)
	return send, cls

def uielement():
	"""on macOS, before Qt starts: the helper is a UI element (LSUIElement)
	named NAME in the information of the bundle it runs from, in memory
	only (the app on disk is DayJournal's), so it is never in the Dock or
	the app switcher, not even as it starts, and is told apart from
	DayJournal, with CoreFoundation through ctypes"""
	if sys.platform != "darwin":
		return
	try:
		import ctypes
		import ctypes.util
		cf = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreFoundation"))
		cf.CFBundleGetMainBundle.restype = ctypes.c_void_p
		cf.CFBundleGetInfoDictionary.restype = ctypes.c_void_p
		cf.CFBundleGetInfoDictionary.argtypes = [ctypes.c_void_p]
		cf.CFStringCreateWithCString.restype = ctypes.c_void_p
		cf.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
		cf.CFDictionarySetValue.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
		info = cf.CFBundleGetInfoDictionary(cf.CFBundleGetMainBundle())
		if not info:
			return
		utf8 = 0x08000100	# kCFStringEncodingUTF8
		for k, v in (("LSUIElement", "1"), ("CFBundleName", NAME), ("CFBundleDisplayName", NAME)):
			cf.CFDictionarySetValue(info, cf.CFStringCreateWithCString(None, k.encode(), utf8),
				cf.CFStringCreateWithCString(None, v.encode(), utf8))
	except Exception as e:
		print("dj: the helper keeps DayJournal's name:", e, file=sys.stderr)

ACCESSORY = 1	# NSApplicationActivationPolicyAccessory

def nodock():
	"""on macOS, no icon in the Dock nor the app switcher, nor a menu bar
	of its own: an accessory app, with ctypes; again when something made
	it a regular one (it happens hours later, see Helper.keep)"""
	if sys.platform != "darwin":
		return
	try:
		send, cls = objc()
		app = send(cls(b"NSApplication"), b"sharedApplication")
		if send(app, b"activationPolicy") != ACCESSORY:
			send(app, b"setActivationPolicy:", ACCESSORY)
	except Exception as e:
		print("dj: the helper stays in the Dock:", e, file=sys.stderr)

def activate(pid):
	"""on macOS, make the app of process pid the active one, its windows
	in front: an app in the background can't bring itself to the front
	(macOS 14), but the active one (the helper, when the Dock was clicked)
	can hand it over"""
	if sys.platform != "darwin" or not isinstance(pid, int):
		return
	try:
		send, cls = objc()
		app = send(cls(b"NSRunningApplication"), b"runningApplicationWithProcessIdentifier:", pid)
		if app:
			send(app, b"activateWithOptions:", 3)	# all windows, ignoring other apps
	except Exception as e:
		print("dj: can't bring DayJournal to the front:", e, file=sys.stderr)

def trayicon():
	"""the icon of the menu bar: a calendar with an arrow down, drawn in
	black as a mask (macOS draws it in the menu bar's color)"""
	from PySide6.QtCore import QPointF, QRectF, Qt
	from PySide6.QtGui import QIcon, QPainter, QPen, QPixmap
	icon = QIcon()
	for size in (16, 32, 44):
		pm = QPixmap(size, size)
		pm.fill(Qt.GlobalColor.transparent)
		p = QPainter(pm)
		p.setRenderHint(QPainter.RenderHint.Antialiasing)
		k = size / 16
		pen = QPen(Qt.GlobalColor.black, 1.3 * k)
		pen.setCapStyle(Qt.PenCapStyle.RoundCap)
		pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
		p.setPen(pen)
		p.drawRoundedRect(QRectF(1.5 * k, 3 * k, 13 * k, 11.5 * k), 1.5 * k, 1.5 * k)
		p.drawLine(QPointF(1.5 * k, 6 * k), QPointF(14.5 * k, 6 * k))
		for x in (4.5, 11.5):
			p.drawLine(QPointF(x * k, 1.5 * k), QPointF(x * k, 4 * k))
		p.drawLine(QPointF(8 * k, 7.5 * k), QPointF(8 * k, 12.5 * k))
		p.drawLine(QPointF(6 * k, 10.5 * k), QPointF(8 * k, 12.5 * k))
		p.drawLine(QPointF(10 * k, 10.5 * k), QPointF(8 * k, 12.5 * k))
		p.end()
		icon.addPixmap(pm)
	icon.setIsMask(True)
	return icon

def opendj():
	"""DayJournal to the front, started when not running (a new instance:
	on macOS the helper is the same app)"""
	import subprocess
	from util import applink
	got = applink.ask(applink.DJ, "show", None, 3000)
	if got is not None:
		if isinstance(got, dict):
			activate(got.get("pid"))
		return True
	if getattr(sys, "frozen", False) and sys.platform == "darwin":
		app = sys.executable.split(".app/")[0] + ".app"
		cmd = ["open", "-n", app]
	elif getattr(sys, "frozen", False):
		cmd = [sys.executable]
	else:
		cmd = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "dj.py")]
	try:
		subprocess.Popen(cmd, close_fds=True, start_new_session=True)
	except OSError as e:
		return str(e)
	return True

def openrb():
	"""RoadBook to the front, started when not running"""
	import subprocess
	from util import applink
	if sys.platform == "darwin":
		cmd = applink.command(applink.RB)	# open -a: to the front too
	elif applink.ask(applink.RB, "show", None, 3000) is not None:
		return True
	else:
		cmd = applink.command(applink.RB)
	if not cmd:
		return "RoadBook is not installed where it can be started from here."
	try:
		subprocess.Popen(cmd, close_fds=True, start_new_session=True)
	except OSError as e:
		return str(e)
	return True

def tell(verb, args=None):
	"""tell the DayJournal running, if any"""
	from util import applink
	applink.ask(applink.DJ, verb, args, 5000)

def hhmm(t):
	return time.strftime("%H:%M", time.localtime(t))

class Helper:
	"""the helper: its icon in the menu bar, the timer and the downloads"""
	def __init__(self, app, tray=True):
		from PySide6.QtCore import QObject, QTimer, Signal
		from PySide6.QtWidgets import QMenu, QSystemTrayIcon
		import autofeed
		import news
		from util import appconf

		class Relay(QObject):
			done = Signal(str, str)		# what ("m1" or "news"), the text for its menu line
		self.app = app
		self.started = time.time()
		self.relay = Relay()
		self.relay.done.connect(self.finished)
		news.FETCHED = news.FETCHED or os.path.join(appconf.datadir("dayjournal"), "news.txt")
		autofeed.APART = True
		self.busy = set()	# "m1", "news" going on
		self.bad = {}		# what -> the last failure told
		self.newstried = 0
		self.menu = QMenu()
		self.m1line = self.menu.addAction("m1: not downloaded yet")
		self.newsline = self.menu.addAction("News: " + self.newsstate())
		for a in (self.m1line, self.newsline):
			a.setEnabled(False)
		self.menu.addSeparator()
		self.menu.addAction("Open DayJournal", lambda: self.opened(opendj()))
		self.menu.addAction("Open RoadBook", lambda: self.opened(openrb()))
		self.menu.addSeparator()
		self.menu.addAction("Download m1 Data", self.feed)
		self.menu.addAction("Update News", lambda: self.news(True))
		self.menu.addSeparator()
		if sys.platform == "darwin":
			self.menu.addAction("Add Share Menu Shortcuts", self.addshare)
			self.menu.addSeparator()
		self.menu.addAction("Quit", self.quit)
		self.tray = None
		if tray and QSystemTrayIcon.isSystemTrayAvailable():
			self.tray = QSystemTrayIcon(trayicon())
			self.tray.setToolTip("DayJournal: m1 and news downloads")
			self.tray.setContextMenu(self.menu)
			self.tray.show()
		self.timer = QTimer()
		self.timer.setInterval(EVERY * 1000)
		self.timer.timeout.connect(self.tick)
		# macOS (or Qt) turns the helper into a regular app at times, in the
		# Dock and the app switcher (seen hours after it started, with
		# nothing logged): it is put back as soon as it is seen, and when
		# it is made active
		self.keep = QTimer()
		self.keep.setInterval(KEEP * 1000)
		self.keep.timeout.connect(nodock)
		app.applicationStateChanged.connect(lambda _: nodock())

	def start(self):
		self.timer.start()
		if sys.platform == "darwin":
			self.keep.start()
		self.tick()

	def tick(self):
		"""every hour: quit if the setting was turned off, else download"""
		import autofeed
		if settings().value(autofeed.BGKEY, False) not in (True, "true", "1"):
			return self.quit()
		self.feed()
		self.news(False)

	def dockclick(self):
		"""the helper made active: on macOS it is the same app as
		DayJournal, so a click on DayJournal's Dock icon, or one made
		while only the helper runs, may come here: DayJournal to the
		front (started when not running)"""
		if time.time() - self.started < 3:	# not as it starts
			return
		self.opened(opendj())

	def openfiles(self, paths):
		"""files macOS asked the app to open (Open With, the Share menu)
		that came to the helper: to DayJournal, started if needed"""
		from util import applink
		got = opendj()
		if got is not True:
			return self.opened(got)
		for _ in range(40):	# a DayJournal just started takes a while to listen
			if applink.ask(applink.DJ, "files", {"paths": paths}, 3000) is not None:
				return
			time.sleep(0.5)
		self.notify("DayJournal did not take the files.")

	def opened(self, got):
		if got is not True:
			self.notify(f"Can't open it: {got}")

	def addshare(self):
		"""DayJournal and RoadBook in the Share menu (util/sharemenu.py):
		Shortcuts asks to add each one"""
		from util import applink, sharemenu
		dj = applink.DJ
		if getattr(sys, "frozen", False):
			dj = os.path.basename(sys.executable.split(".app/")[0])
		bad = [f"{t}: {e}" for a, t in ((dj, "DayJournal"), (applink.RB, "RoadBook"))
			if (e := sharemenu.add(a, t)) is not None]
		if bad:
			self.notify("Can't add the Share menu shortcuts. " + "; ".join(bad))

	def notify(self, text):
		if self.tray is not None:
			from PySide6.QtWidgets import QSystemTrayIcon
			self.tray.showMessage("DayJournal", text, QSystemTrayIcon.MessageIcon.Warning, 8000)
		else:
			print("dj --bg:", text, file=sys.stderr)

	def newsstate(self):
		end = newsend()
		return f"dates known up to {end.isoformat()}" if end != date.min else "no dates known"

	def feed(self):
		"""download the m1 of the journals now, in a thread"""
		if "m1" in self.busy:
			return False
		todo = journals()
		if not todo:
			self.m1line.setText("m1: no journal set to download by itself")
			return False
		self.busy.add("m1")
		self.m1line.setText("m1: downloading…")
		threading.Thread(target=self.feedwork, args=(todo,), daemon=True).start()
		return True

	def feedwork(self, todo):
		import autofeed
		said, bad = [], []
		for d, c in todo:
			name = c.get("name") or os.path.basename(d)
			try:
				done = autofeed.fetch(d, c["tvsymbol"], c.get("symbol"))
			except Exception as x:	# the thread must always answer
				bad.append(f"{name}: {x}")
				continue
			added = sum(a for _, a, _ in done)
			said.append(f"{name} +{added}" if added else f"{name} up to date")
			tell("data", {"dir": d, "done": [list(x) for x in done], "tvsymbol": c["tvsymbol"]})
		text = f"m1 {hhmm(time.time())}: " + ", ".join(said + bad)
		self.relay.done.emit("m1", text + ("\n" + "; ".join(bad) if bad else ""))

	def news(self, now):
		"""read the news calendars again now, or when it is due"""
		if "news" in self.busy:
			return False
		if not now and (time.time() - self.newstried < NEWSRETRY or not newsdue()):
			return False
		self.newstried = time.time()
		self.busy.add("news")
		self.newsline.setText("News: reading the calendars…")
		threading.Thread(target=self.newswork, daemon=True).start()
		return True

	def newswork(self):
		import autofeed
		import news
		try:
			with autofeed.locked():
				res = news.fetch()
		except Exception as x:
			res = {"news": str(x) or type(x).__name__}
		bad = [f"{n}: {r}" for n, r in res.items() if not isinstance(r, int)]
		tell("news")
		self.relay.done.emit("news", "News: " + self.newsstate() + ("\n" + "; ".join(bad) if bad else ""))

	def finished(self, what, text):
		self.busy.discard(what)
		line, _, bad = text.partition("\n")
		(self.m1line if what == "m1" else self.newsline).setText(line)
		told, self.bad[what] = self.bad.get(what), bad
		if bad and bad != told:	# once, not every hour
			self.notify(f"Can't read {'the news calendars' if what == 'news' else 'the m1'}: {bad}")

	def answer(self, verb, args):
		from PySide6.QtCore import QTimer
		if verb == "feed":
			QTimer.singleShot(0, self.feed)
			return None
		if verb == "news":
			QTimer.singleShot(0, lambda: self.news(True))
			return None
		if verb == "quit":
			QTimer.singleShot(0, self.quit)
			return None
		return "failed"

	def quit(self):
		if self.tray is not None:
			self.tray.hide()
		self.app.quit()

def main(argv):
	"""dj.py --bg: the helper, unless one is running"""
	from PySide6.QtWidgets import QApplication
	from util import applink
	uielement()
	app = QApplication(argv)
	app.setApplicationName("DayJournal")
	app.setOrganizationName("pyjou")
	app.setQuitOnLastWindowClosed(False)
	nodock()	# in case the bundle's information could not say so
	h = Helper(app)
	srv = applink.serve(SERVER, app, h.answer)
	if srv is None:	# another one runs
		return 0
	from util.fileopen import Opener
	app.opener = Opener(app, h.openfiles, h.dockclick)	# what went to DayJournal's Dock icon
	from PySide6.QtCore import QTimer
	QTimer.singleShot(0, h.start)	# its quit needs the loop running
	return app.exec()
