#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_bgfeed.py
# the downloads in the background (bgfeed.py): one download at a time
# among processes (autofeed.locked), when the news are due, the journals
# downloaded, the menu bar's menu, DayJournal not downloading by itself
# with the setting on, staying with no windows, and quitting.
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
import bgfeed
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
end = bgfeed.newsend(n)
check(end >= date(2027, 11, 1), f"the dates built in reach the end of 2027 ({end})")
fetched = os.path.join(sandbox.DIR, "news-fetched.txt")
open(fetched, "w").write("# none\n")
check(not bgfeed.newsdue(date(2027, 6, 1), n, fetched), "not due while they reach far and were read lately")
check(bgfeed.newsdue(end - timedelta(days=bgfeed.NEWSAHEAD - 1), n, fetched),
	"due a week before they run out")
old = time.time() - (bgfeed.NEWSOLD + 1) * 86400
os.utime(fetched, (old, old))
check(bgfeed.newsdue(date(2027, 6, 1), n, fetched), "due when last read a month ago")
check(bgfeed.newsdue(date(2027, 6, 1), n, os.path.join(sandbox.DIR, "none.txt")), "due when never read")

# ---- the journals it downloads
J1, J2, J3 = (tempfile.mkdtemp(prefix=f"DayJournal{x}") for x in ("NQ", "ES", "DAX"))
jconf.save(J1, {"name": "NQ", "symbol": "MNQ", "tvsymbol": "CME_MINI:MNQ1!", "auto": True})
jconf.save(J2, {"name": "ES", "symbol": "MES", "tvsymbol": "CME_MINI:MES1!", "auto": False})
jconf.save(J3, {"name": "DAX", "symbol": "DAX", "tvsymbol": "PEPPERSTONE:GER40", "auto": True})
mainwin.settings().setValue("recent", [J1, J2, J3, J1 + "-gone"])
got = bgfeed.journals()
check([d for d, _ in got] == [J1, J3], "the recent journals set to download by themselves, that exist")

# ---- the icon in the menu bar
fetched, told, quits = [], [], []
autofeed.fetch = lambda d, sym, symbol=None, wait=True: fetched.append((d, sym)) or [(1, 5 if d == J1 else 0, 0), (15, 1, 0)]
news.fetch = lambda path=None: {"FOMC": 8, "CPI": 12}
h = bgfeed.Helper(app, lambda verb, args: told.append((verb, args)), lambda: quits.append(1), tray=False)
texts = [a.text() for a in h.menu.actions() if a.text()]
for t in ("Open DayJournal", "Open RoadBook", "Download m1 Data", "Update News", "Quit DayJournal"):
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
check([v for v, _ in told] == ["data", "data"] and told[0][1]["dir"] == J1, "and tells DayJournal to read the data again")
check(h.news(True), "Update News starts")
wait(lambda: "news" not in h.busy)
check(told[-1][0] == "news" and h.newsline.text().startswith("News: dates known up to"), "it reads them and tells DayJournal")
check(not h.news(False), "not again by itself within a day")
acts = {a.text(): a for a in h.menu.actions()}
told.clear()
acts["Open DayJournal"].trigger()
app.processEvents()
check(told == [("show", {})], "Open DayJournal: a window to the front")
acts["Quit DayJournal"].trigger()
check(quits == [1], "Quit DayJournal quits it")
h.close()

# ---- DayJournal with the setting on
autofeed.ENABLED = True
mainwin.settings().setValue(autofeed.BGKEY, True)
check(autofeed.background(), "the setting is read")
f = autofeed.Feed()
f.watch(J1)
check(not f.busy and not f.timer.isActive(), "DayJournal doesn't download the journals open by itself")
check(not f.run(J1), "nor on its hourly tick")
mainwin.settings().setValue(autofeed.BGKEY, False)
check(not autofeed.background(), "the setting off")
autofeed.ENABLED = False

# ---- what the downloads tell the windows
w = mainwin.MainWindow(None)
check(w.journal is None, "a window with no journal opens none of the user's")
calls = []
w.newsread = lambda: calls.append("news")
mainwin.bgrequest("news", {})
check(calls == ["news"], "news: the windows read the news dates again")
w.close()

# ---- on and off: DayJournal stays with no windows while on
fetched.clear()
b = bgfeed.start(app, lambda verb, args: None, lambda: None)
check(not app.quitOnLastWindowClosed() and bgfeed.start(app, None, None) is b, "on: it stays with no windows, one timer")
wait(lambda: "m1" not in b.busy)
check(b.timer.isActive() and [d for d, _ in fetched] == [J1, J3], "and downloads now and every hour")
bgfeed.stop(app)
check(app.quitOnLastWindowClosed() and not b.timer.isActive(), "off: it quits with the last window again")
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
