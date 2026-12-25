#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_tradebar.py
# TradeBar, the app in the menu bar (tradebar.py): one download at a time
# among processes (autofeed.locked), when the news are due, the journals
# downloaded, its menu, DayJournal downloading itself only with its
# setting on (news too), what TradeBar tells DayJournal on its socket,
# and File ▸ Quit.
#
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()
from datetime import date, timedelta

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
import sandbox
import autofeed
import tradebar
import jconf
import mainwin
import news

# ---- the lock
with autofeed.locked(False):
	try:
		with autofeed.locked(False):
			pass
		check(False, "a second download in the process waits")
	except BlockingIOError:
		check(True, "a second download in the process is refused without waiting")
lock = autofeed.lockpath()
check(lock.startswith(sandbox.DIR) and os.path.basename(lock) == "download.lock", "the lock file is in ~/lib/dayjournal")
if sys.platform != "win32":	# fcntl, as the process holding it locks
	holder = subprocess.Popen([sys.executable, "-c", "import fcntl,sys,time\nf=open(sys.argv[1],'a+')\n"
		"fcntl.flock(f, fcntl.LOCK_EX)\nprint('in', flush=True)\ntime.sleep(30)", lock], stdout=subprocess.PIPE, text=True)
	check(holder.stdout.readline().strip() == "in", "another process holds the lock")
	try:
		with autofeed.locked(False):
			pass
		check(False, "refused while another process holds it")
	except BlockingIOError:
		check(True, "a download is refused while another process writes")
	holder.kill()
	holder.wait()
	with autofeed.locked(False):
		check(True, "and taken once it is gone")

# ---- when the news are read again
n = news.News()
end = autofeed.newsend(n)
check(end >= date(2027, 11, 1), f"the dates built in reach the end of 2027 ({end})")
fetched = os.path.join(sandbox.DIR, "news-fetched.txt")
open(fetched, "w").write("# none\n")
check(not autofeed.newsdue(date(2027, 6, 1), n, fetched), "not due while they reach far and were read lately")
check(autofeed.newsdue(end - timedelta(days=autofeed.NEWSAHEAD - 1), n, fetched),
	"due a week before they run out")
old = time.time() - (autofeed.NEWSOLD + 1) * 86400
os.utime(fetched, (old, old))
check(autofeed.newsdue(date(2027, 6, 1), n, fetched), "due when last read a month ago")
check(autofeed.newsdue(date(2027, 6, 1), n, os.path.join(sandbox.DIR, "none.txt")), "due when never read")

# ---- no hourly m1 at night, on weekends, on holidays the markets close
from datetime import datetime
check(tradebar.isquiet(datetime(2026, 12, 22, 12, 0)) is None, "a Tuesday at noon: downloaded")
check(tradebar.isquiet(datetime(2026, 12, 22, 23, 0)) == "night", "at 23:00: night")
check(tradebar.isquiet(datetime(2026, 12, 23, 6, 59)) == "night", "at 06:59: night")
check(tradebar.isquiet(datetime(2026, 12, 23, 7, 0)) is None, "at 07:00: downloaded")
check(tradebar.isquiet(datetime(2026, 12, 26, 12, 0)) == "weekend", "a Saturday: weekend")
check(tradebar.isquiet(datetime(2026, 12, 25, 12, 0)) == "holiday", "Christmas: holiday")
check(tradebar.isquiet(datetime(2026, 11, 27, 12, 0)) is None, "Black Friday (early close): downloaded")
check(tradebar.isquiet(datetime(2027, 1, 18, 12, 0)) == "holiday", "MLK day: holiday")

# ---- the journals it downloads
J1, J2, J3 = (tempfile.mkdtemp(prefix=f"DayJournal{x}") for x in ("NQ", "ES", "DAX"))
jconf.save(J1, {"name": "NQ", "symbol": "MNQ", "tvsymbol": "CME_MINI:MNQ1!", "auto": True})
jconf.save(J2, {"name": "ES", "symbol": "MES", "tvsymbol": "CME_MINI:MES1!", "auto": False})
jconf.save(J3, {"name": "DAX", "symbol": "DAX", "tvsymbol": "PEPPERSTONE:GER40", "auto": True})
mainwin.settings().setValue("recent", [J1, J2, J3, J1 + "-gone"])
got = tradebar.journals()
check([d for d, _ in got] == [J1, J3], "the recent journals set to download by themselves, that exist")

# ---- the icon in the menu bar
fetched, told, quits = [], [], []
autofeed.fetch = lambda d, sym, symbol=None, wait=True: fetched.append((d, sym)) or [(1, 5 if d == J1 else 0, 0), (15, 1, 0)]
news.fetch = lambda path=None: {"FOMC": 8, "CPI": 12}
opened = []
tradebar.openapp = lambda app, server, name: opened.append(name) or True
h = tradebar.Helper(app, lambda verb, args: told.append((verb, args)), lambda: quits.append(1), tray=False)
texts = [a.text() for a in h.menu.actions() if a.text()]
for t in ("Open DayJournal", "Open RoadBook", "Download m1 Data", "Update News", "Quit TradeBar"):
	check(t in texts, f"its menu has {t}")
check(h.feed(), "Download m1 Data starts")

def wait(cond):
	t = time.time()
	while not cond() and time.time() - t < 10:
		app.processEvents()
		time.sleep(0.02)
wait(lambda: "m1" not in h.busy)
check([d for d, _ in fetched] == [J1, J3], "it downloads the journals set to")
check(h.m1line.text().startswith("m1 ") and "NQ +6" in h.m1line.text() and "DAX +1" in h.m1line.text(),
	f"and says what it added ({h.m1line.text()})")
check(tradebar.m1state() == h.m1line.text(), "and keeps it, for the menu after a restart")
was = tradebar.barsettings().value(tradebar.M1LAST)
tradebar.barsettings().setValue(tradebar.M1LAST, time.time() - 3 * 86400)
check(len(tradebar.m1state().split(":")[0].split()) > 2, f"a download of days before says its day ({tradebar.m1state()})")
tradebar.barsettings().setValue(tradebar.M1LAST, was)
check([v for v, _ in told] == ["data", "data"] and told[0][1]["dir"] == J1, "and tells DayJournal to read the data again")
check(h.news(True), "Update News starts")
wait(lambda: "news" not in h.busy)
check(told[-1][0] == "news" and h.newsline.text().startswith("News: dates known up to"), "it reads them and tells DayJournal")
check(not h.news(False), "not again by itself within a day")

# ---- TradingView wants a login: the browser's session asked once, checked,
# kept in the keychain, downloaded again
import tvfeed
asked, kept, tried = [], [], []
tradebar.askcookie = lambda: asked.append(1) or "abc"
tvfeed.savelogin = lambda user, pw: kept.append((user, pw))
tvfeed.sessiontoken = lambda cookie: tried.append(cookie) or "token"
was = autofeed.fetch
def nologin(d, sym, symbol=None, wait=True):
	raise OSError(f"TradingView: {sym}: {tvfeed.NOLOGIN} it sends only daily candles")
autofeed.fetch = nologin
check(h.feed(), "a download with no login")
wait(lambda: asked)
autofeed.fetch = was
wait(lambda: "m1" not in h.busy)
check(asked == [1] and tried == ["abc"] and kept == [(tvfeed.SESSIONUSER, "abc")],
	"the session asked for, checked and kept in the keychain")
check(fetched[-2:] == [(J1, "CME_MINI:MNQ1!"), (J3, "PEPPERSTONE:GER40")], "and downloaded again with it")
autofeed.fetch = nologin
h.feed()
wait(lambda: "m1" not in h.busy)
autofeed.fetch = was
check(asked == [1], "asked once, not every hour")
check("NQ failed" in h.m1line.text() and "daily candles" not in h.m1line.text(),
	f"the menu says only what failed ({h.m1line.text()})")
check(h.errorsact.isEnabled(), "and Show Errors… is on")
shown = []
h.showbox = lambda text: shown.append(text)
h.errorsact.trigger()
check("daily candles" in shown[-1] and "PEPPERSTONE:GER40" in shown[-1], "Show Errors… shows them whole")
h.feed()
wait(lambda: "m1" not in h.busy)
check(not h.errorsact.isEnabled(), "a download that works: no errors")
def expired(cookie):
	raise OSError("TradingView: the browser's session is not signed in (expired?)")
tvfeed.sessiontoken = expired
h.asked = False
told_ = []
h.notify = lambda text: told_.append(text)
check(not h.login() and not kept[1:] and "doesn't sign in" in told_[-1], "a session that doesn't sign in is not kept")
check(any(w in "TradingView: the browser's session is not signed in (expired?)" for w in tradebar.LOGINWANTED),
	"an expired session asks again")
acts = {a.text(): a for a in h.menu.actions()}
check("TradingView Login…" in acts, "its menu has TradingView Login…")
acts["Open DayJournal"].trigger()
acts["Open RoadBook"].trigger()
check(opened == ["DayJournal", "RoadBook"], "Open DayJournal and Open RoadBook start them or bring them to the front")
acts["Quit TradeBar"].trigger()
check(quits == [1], "Quit TradeBar quits it")
h.close()

# ---- DayJournal downloads itself only with the setting on (off by default)
autofeed.ENABLED = True
check(not autofeed.here(), "off by default: TradeBar downloads")
f = autofeed.Feed()
f.watch(J1)
check(not f.busy and not f.timer.isActive(), "DayJournal doesn't download the journals open")
check(not f.run(J1) and not f.news(), "nor on its hourly tick, nor the news")
mainwin.settings().setValue(autofeed.HEREKEY, True)
check(autofeed.here(), "the setting is read")
fetched.clear()
newsread = []
f.newsdone.connect(lambda: newsread.append(1))
f.newstried = 0
autofeed.newsdue = lambda: True
f.watch(J1)
wait(lambda: not f.busy and newsread)
check(f.timer.isActive() and [d for d, _ in fetched] == [J1], "on: it downloads the journal opened, and every hour")
check(newsread == [1], "and the news when due")
check(not f.news(), "not again within a day")
f.timer.stop()
mainwin.settings().setValue(autofeed.HEREKEY, False)
autofeed.ENABLED = False

# ---- what TradeBar tells DayJournal, on its socket
import link
w = mainwin.MainWindow(None)
check(w.journal is None, "a window with no journal opens none of the user's")
calls = []
w.newsread = lambda: calls.append("news")
srv = link.serve(app, lambda r: None, mainwin.bgrequest)
check(srv is not None, "DayJournal listens")
tradebar.tell("news")
wait(lambda: calls)
check(calls == ["news"], "news: the windows read the news dates again")
srv.close()
w.close()

w = mainwin.MainWindow(None)
w.show()
app.setQuitOnLastWindowClosed(False)
ended = []
was = QApplication.quit
QApplication.quit = lambda: ended.append(1)
mainwin.quitall()
check(ended == [1] and not w.isVisible(), "File ▸ Quit closes the windows and ends it")
QApplication.quit = was

print("ALL OK")
