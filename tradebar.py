#
# TradeBar: a small app in the menu bar (the system tray out of macOS),
# with no window nor Dock icon, that opens DayJournal and RoadBook and
# keeps DayJournal's data up to date while it runs:
#
#	python3 tradebar.py		(tradebar.app, built with dj.spec on macOS)
#	python3 tradebar.py --icon tradebar.icns	(its icon, writeicon)
#
# Every hour it downloads the m1 of the recent journals of DayJournal set
# to download by themselves (jconf.py), as autofeed.py does, and it reads
# the news calendars again (news.fetch) when they are due
# (autofeed.newsdue), trying at most once a day. Only one download writes
# at a time (autofeed.locked), and the files are replaced whole, so the
# DayJournal running reads them safely; it is told on its socket when
# they are done, to read the data or news again (tell, mainwin.bgrequest).
# When TradingView wants a login it has none of, or the one kept expired,
# it asks, once, for the cookie of the browser's session (TradingView
# refuses passwords sent by programs) and keeps it in the system keychain
# (tvfeed.savelogin, read by tvfeed.session); TradingView Login… in its
# menu asks for it at any time.
# DayJournal downloads by itself only with Settings ▸ Downloads ▸
# DayJournal downloads itself on (autofeed.here); off, the default, it
# starts TradeBar when it opens (ensure). TradeBar is a program of its
# own, with its own bundle id, so macOS never takes it for DayJournal
# (the helper of DayJournal 4.0-4.3 was its same app, and showed in the
# Dock as a second one).
#
import os
import sys
import threading
import time
from datetime import date

EVERY = 3600		# seconds between m1 downloads
SERVER = "tradebar"	# its socket (util/applink.py): one TradeBar running
APP = "tradebar"	# its program, tradebar.app on macOS
ICONFLAG = "--icon"	# tradebar.py ICONFLAG file.icns: writes the app's icon
# in the errors of a download that wants a login (tvfeed.errmsg, token):
# none, a browser's session expired, a password refused
LOGINWANTED = ("without a login", "not signed in", "login failed")

def main():
	import autofeed
	if autofeed.FLAG in sys.argv:	# a download in a process of its own (autofeed.apart)
		autofeed.serve(sys.argv)
		return
	from PySide6.QtWidgets import QApplication
	from util import applink
	app = QApplication(sys.argv)
	if ICONFLAG in sys.argv:	# the app's icon written, no app
		writeicon(sys.argv[sys.argv.index(ICONFLAG) + 1])
		return
	app.setApplicationName("TradeBar")
	app.setOrganizationName("pyjou")
	app.setQuitOnLastWindowClosed(False)
	h = None
	verbs = {"feed": lambda: h.feed(), "news": lambda: h.news(True), "quit": app.quit}
	srv = applink.serve(SERVER, app, lambda verb, args: verbs[verb]() if verb in verbs else "failed")
	if srv is None:
		print("tradebar: already running", file=sys.stderr)
		return
	h = Helper(app, tell, app.quit)
	h.start()
	code = app.exec()
	os._exit(code)

def tell(verb, args=None):
	"""tell the DayJournal running, if any: data (the m1 of args' dir
	downloaded) or news (the news dates read again), mainwin.bgrequest"""
	import link
	from util import applink
	applink.ask(link.SERVER, verb, args or {}, 3000)

def ensure():
	"""TradeBar started, in the background, when it is installed and not
	running: whether it runs now or was started"""
	from util import applink
	if applink.up(SERVER):
		return True
	cmd = applink.command(APP)
	if not cmd:
		return False
	if cmd[0] == "open":	# not to the front: DayJournal is
		cmd.insert(1, "-g")
	return launch(cmd) is True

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

def drawglyph(p, k, color, body=None, arrow=None):
	"""the icon of the menu bar, an up candle and an arrow down, as
	DayJournal's candles, with painter p, k pixels a unit of its 16x16 box:
	drawn in color, the candle's body filled with body (else hollow) and
	the arrow in arrow when given"""
	from PySide6.QtCore import QPointF, QRectF, Qt
	from PySide6.QtGui import QColor, QPen
	pen = QPen(QColor(color), 1.4 * k)
	pen.setCapStyle(Qt.PenCapStyle.FlatCap)
	pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
	p.setPen(pen)
	p.drawLine(QPointF(5 * k, 0.5 * k), QPointF(5 * k, 15.5 * k))	# the wicks
	p.setBrush(QColor(body) if body is not None else QColor(Qt.GlobalColor.transparent))
	if body is None:	# hollow: the wick not through it
		p.setCompositionMode(p.CompositionMode.CompositionMode_Clear)
		p.fillRect(QRectF(2.5 * k, 5 * k, 5 * k, 6 * k), Qt.GlobalColor.transparent)
		p.setCompositionMode(p.CompositionMode.CompositionMode_SourceOver)
	pen.setWidthF(k)	# a thinner outline, as DayJournal's candles
	p.setPen(pen)
	p.drawRect(QRectF(2.5 * k, 5 * k, 5 * k, 6 * k))	# the body
	pen.setWidthF(1.4 * k)
	pen.setCapStyle(Qt.PenCapStyle.RoundCap)
	pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
	if arrow is not None:
		pen.setColor(QColor(arrow))
	p.setPen(pen)
	p.drawLine(QPointF(11.5 * k, 2.5 * k), QPointF(11.5 * k, 13 * k))
	p.drawLine(QPointF(8.75 * k, 10.25 * k), QPointF(11.5 * k, 13 * k))
	p.drawLine(QPointF(14.25 * k, 10.25 * k), QPointF(11.5 * k, 13 * k))

def trayicon():
	"""the icon of the menu bar, drawn in black as a mask (macOS draws it
	in the menu bar's color)"""
	from PySide6.QtCore import Qt
	from PySide6.QtGui import QIcon, QPainter, QPixmap
	icon = QIcon()
	for size in (16, 32, 44):
		pm = QPixmap(size, size)
		pm.fill(Qt.GlobalColor.transparent)
		p = QPainter(pm)
		p.setRenderHint(QPainter.RenderHint.Antialiasing)
		drawglyph(p, size / 16, Qt.GlobalColor.black)
		p.end()
		icon.addPixmap(pm)
	icon.setIsMask(True)
	return icon

ICONBG = "#eef0fb"		# the app's icon, as DayJournal's: its background,
ICONFRAME = "#3b4760"	# frame,
ICONINK = "#1e1e1e"		# the candle's outline and wicks,
ICONUP = "#2e9b47"		# its body (an up candle)
ICONARROW = "#3b4760"	# and the arrow

def appimage(size):
	"""the app's icon, size pixels: the menu bar's candle and arrow, in
	DayJournal's colors, on a light rounded square with the margin macOS
	icons have"""
	from PySide6.QtCore import QRectF, Qt
	from PySide6.QtGui import QColor, QImage, QPainter, QPen
	img = QImage(size, size, QImage.Format.Format_ARGB32)
	img.fill(Qt.GlobalColor.transparent)
	p = QPainter(img)
	p.setRenderHint(QPainter.RenderHint.Antialiasing)
	m, w = size * 0.1, size * 0.025
	p.setPen(QPen(QColor(ICONFRAME), w))
	p.setBrush(QColor(ICONBG))
	r = QRectF(m, m, size - 2 * m, size - 2 * m).adjusted(w / 2, w / 2, -w / 2, -w / 2)
	p.drawRoundedRect(r, size * 0.17, size * 0.17)
	g = size * 0.56		# the glyph's box, centered
	p.translate((size - g) / 2, (size - g) / 2)
	drawglyph(p, g / 16, ICONINK, ICONUP, ICONARROW)
	p.end()
	return img

def writeicon(path):
	"""the app's icon as an .icns (Pillow writes it), for dj.spec:
	python3 tradebar.py --icon tradebar.icns"""
	import io
	from PIL import Image
	from PySide6.QtCore import QBuffer, QIODevice
	buf = QBuffer()
	buf.open(QIODevice.OpenModeFlag.WriteOnly)
	appimage(1024).save(buf, "PNG")
	Image.open(io.BytesIO(bytes(buf.data()))).save(path)

def openapp(app, server, name):
	"""app to the front, started when not running: True, or why not"""
	from util import applink
	if sys.platform != "darwin" and applink.ask(server, "show", None, 3000) is not None:
		return True	# open -a, on macOS, brings it to the front too
	cmd = applink.command(app)
	if not cmd:
		return f"{name} is not installed where it can be started from here."
	return launch(cmd)

def launch(cmd):
	"""start program cmd, not waiting on it: True, or why not"""
	import subprocess
	try:
		subprocess.Popen(cmd, close_fds=True, start_new_session=True)
	except OSError as e:
		return str(e)
	return True

def askcookie():
	"""the cookie of the browser's session on TradingView pasted in a
	dialog, or None if cancelled"""
	from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QLineEdit, QVBoxLayout
	d = QDialog()
	d.setWindowTitle("TradingView Login")
	v = QVBoxLayout(d)
	text = QLabel("TradingView sends m1 candles only to an account, and refuses a password typed "
		"by a program (it wants a captcha), so TradeBar uses your browser's session. In the browser "
		"signed in to tradingview.com, open the developer tools (Safari: Develop ▸ Show Web "
		"Inspector ▸ Storage; Chrome: View ▸ Developer ▸ Developer Tools ▸ Application) ▸ Cookies "
		"▸ www.tradingview.com, and paste the value of sessionid here (or "
		"sessionid=...; sessionid_sign=...). It is kept in the keychain, for TradeBar and "
		"DayJournal; when it expires TradeBar asks again.")
	text.setWordWrap(True)
	v.addWidget(text)
	cookie = QLineEdit()
	cookie.setEchoMode(QLineEdit.EchoMode.Password)
	cookie.setPlaceholderText("sessionid")
	v.addWidget(cookie)
	bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
	bb.accepted.connect(d.accept)
	bb.rejected.connect(d.reject)
	v.addWidget(bb)
	d.resize(520, d.sizeHint().height())
	d.show()
	d.raise_()
	d.activateWindow()	# TradeBar is never the app in front by itself
	if d.exec() != QDialog.DialogCode.Accepted or not cookie.text().strip():
		return None
	return cookie.text().strip()

def hhmm(t):
	return time.strftime("%H:%M", time.localtime(t))

class Helper:
	"""the icon in the menu bar, the timer and the downloads"""
	def __init__(self, app, tell, quit, tray=True):
		from PySide6.QtCore import QObject, QTimer, Signal
		from PySide6.QtWidgets import QMenu, QSystemTrayIcon
		import link
		import news
		from util import appconf, applink

		class Relay(QObject):
			done = Signal(str, str)		# what ("m1" or "news"), the text for its menu line
			told = Signal(str, object)	# what to tell DayJournal: verb, args (from the threads)
		self.app = app
		self.relay = Relay()
		self.relay.done.connect(self.finished)
		self.relay.told.connect(tell)
		news.FETCHED = news.FETCHED or os.path.join(appconf.datadir("dayjournal"), "news.txt")
		self.busy = set()	# "m1", "news" going on
		self.bad = {}		# what -> the last failure told
		self.newstried = 0
		self.asked = False	# the login was asked for when TradingView wanted one
		self.menu = QMenu()
		self.m1line = self.menu.addAction("m1: not downloaded yet")
		self.newsline = self.menu.addAction("News: " + self.newsstate())
		for a in (self.m1line, self.newsline):
			a.setEnabled(False)
		self.menu.addSeparator()
		self.menu.addAction("Open DayJournal", lambda: self.opened(openapp(applink.DJ, link.SERVER, "DayJournal")))
		self.menu.addAction("Open RoadBook", lambda: self.opened(openapp(applink.RB, link.RBSERVER, "RoadBook")))
		self.menu.addSeparator()
		self.menu.addAction("Download m1 Data", self.feed)
		self.menu.addAction("Update News", lambda: self.news(True))
		self.menu.addAction("TradingView Login…", self.login)
		self.errorsact = self.menu.addAction("Show Errors…", self.showerrors)
		self.errorsact.setEnabled(False)
		self.menu.addSeparator()
		if sys.platform == "darwin":
			self.menu.addAction("Add Share Menu Shortcuts", self.addshare)
			self.menu.addSeparator()
		self.menu.addAction("Quit TradeBar", quit)
		self.tray = None
		if tray and QSystemTrayIcon.isSystemTrayAvailable():
			self.tray = QSystemTrayIcon(trayicon())
			self.tray.setToolTip("TradeBar: DayJournal and RoadBook, m1 and news downloads")
			self.tray.setContextMenu(self.menu)
			self.tray.show()
		self.timer = QTimer()
		self.timer.setInterval(EVERY * 1000)
		self.timer.timeout.connect(self.tick)

	def start(self):
		self.timer.start()
		self.tick()

	def tick(self):
		"""every hour: the downloads due"""
		self.feed()
		self.news(False)

	def close(self):
		self.timer.stop()
		if self.tray is not None:
			self.tray.hide()
			self.tray = None

	def tell(self, verb, args=None):
		"""tell DayJournal, from any thread"""
		self.relay.told.emit(verb, args or {})

	def opened(self, got):
		if got is not True:
			self.notify(f"Can't open it: {got}")

	def addshare(self):
		"""DayJournal and RoadBook in the Share menu (util/sharemenu.py):
		Shortcuts asks to add each one"""
		from util import applink, sharemenu
		bad = [f"{t}: {e}" for a, t in ((applink.DJ, "DayJournal"), (applink.RB, "RoadBook"))
			if (e := sharemenu.add(a, t)) is not None]
		if bad:
			self.notify("Can't add the Share menu shortcuts. " + "; ".join(bad))

	def notify(self, text):
		"""text told in a window of its own, in front, not waited on: macOS
		may have TradeBar's notifications off, and then they are never seen"""
		print("tradebar:", text, file=sys.stderr)
		if self.tray is None:	# the tests
			return
		from PySide6.QtCore import Qt
		from PySide6.QtWidgets import QMessageBox
		mb = QMessageBox(QMessageBox.Icon.Warning, "TradeBar", text)
		mb.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
		mb.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
		mb.show()
		mb.raise_()
		mb.activateWindow()

	def newsstate(self):
		import autofeed
		end = autofeed.newsend()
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
				said.append(f"{name} failed")
				bad.append(f"{name}: {x}")
				continue
			added = sum(a for _, a, _ in done)
			said.append(f"{name} +{added}" if added else f"{name} up to date")
			self.tell("data", {"dir": d, "done": [list(x) for x in done], "tvsymbol": c["tvsymbol"]})
		self.relay.done.emit("m1", f"m1 {hhmm(time.time())}: " + ", ".join(said) + "\n" + "\n".join(bad))

	def news(self, now):
		"""read the news calendars again now, or when it is due"""
		if "news" in self.busy:
			return False
		import autofeed
		if not now and (time.time() - self.newstried < autofeed.NEWSRETRY or not autofeed.newsdue()):
			return False
		self.newstried = time.time()
		self.busy.add("news")
		self.newsline.setText("News: reading the calendars…")
		threading.Thread(target=self.newswork, daemon=True).start()
		return True

	def newswork(self):
		import autofeed
		res = autofeed.updatenews()
		bad = [f"{n}: {r}" for n, r in res.items() if not isinstance(r, int)]
		self.tell("news")
		failed = f", {len(bad)} failed" if bad else ""
		self.relay.done.emit("news", "News: " + self.newsstate() + failed + "\n" + "\n".join(bad))

	def login(self):
		"""ask the browser's session on TradingView, check it signs in and
		keep it in the keychain (tvfeed.session reads it); then download
		again"""
		import tvfeed
		cookie = askcookie()
		if cookie is None:
			return False
		try:
			tvfeed.sessiontoken(cookie)
		except OSError as x:
			self.notify(f"That session doesn't sign in to TradingView: {x}")
			return False
		why = tvfeed.savelogin(tvfeed.SESSIONUSER, cookie)
		if why is not None:
			self.notify(f"Can't keep the TradingView session in the keychain: {why}")
			return False
		self.feed()
		return True

	def finished(self, what, text):
		self.busy.discard(what)
		line, _, bad = text.partition("\n")
		(self.m1line if what == "m1" else self.newsline).setText(line)
		told, self.bad[what] = self.bad.get(what), bad
		self.errorsact.setEnabled(any(self.bad.values()))
		if what == "m1" and any(w in bad for w in LOGINWANTED) and not self.asked:	# asked once, not every hour
			self.asked = True
			self.login()
			return
		if bad and bad != told:	# once, not every hour
			self.showerrors()

	def showerrors(self):
		"""the errors of the last downloads, whole: the menu says only
		which failed, to keep it narrow"""
		heads = {"m1": "Can't read the m1:", "news": "Can't read the news calendars:"}
		text = "\n\n".join(f"{heads[w]}\n{b}" for w, b in self.bad.items() if b)
		self.notify(text or "No errors in the last downloads.")

if __name__ == "__main__":
	main()
