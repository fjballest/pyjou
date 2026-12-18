#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_newjournal.py
# File ▸ New Journal…, the settings kept in a journal (jconf.py) and the m1
# downloaded from TradingView by itself (autofeed.py), with no network:
# tvfeed.bars made up.
#
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
import sandbox
import autofeed
import jconf
import m15
import mainwin
import newjournal
import tvfeed

# the settings of a journal without them: from its folder and data
base = tempfile.mkdtemp()
nq = os.path.join(base, "DayJournalNQ")
os.makedirs(nq)
check(jconf.load(nq) == {"name": "NQ", "symbol": "MNQ", "tvsymbol": "CME_MINI:MNQ1!", "auto": True}, "NQ: MNQ, auto by default")
mainwin.settings().setValue("tvsymbol/MNQ", "CME_MINI:NQ1!")
check(mainwin.journalconf(nq)["tvsymbol"] == "CME_MINI:NQ1!", "the symbol used before is kept")
dax = os.path.join(base, "DayJournalDAX")
os.makedirs(dax)
check(jconf.load(dax)["tvsymbol"] == "PEPPERSTONE:GER40", "DAX: its CFD")
check(all(tvfeed.guess(p[1]) == p[2] for p in jconf.PRESETS), "the guesses agree with the list")

# New Journal
dlg = newjournal.NewJournalDialog(None, base)
dlg.preset.setCurrentIndex(dlg.preset.findData("ES"))
check(dlg.name.text() == "ES" and dlg.symbol.text() == "MES" and dlg.tv.text() == "CME_MINI:MES1!"
	and dlg.dir.text() == os.path.join(base, "DayJournalES") and dlg.auto.isChecked(), "an instrument of the list")
dlg.accept()
es = os.path.join(base, "DayJournalES")
check(dlg.made == es and jconf.read(es) == {"name": "ES", "symbol": "MES", "tvsymbol": "CME_MINI:MES1!", "auto": True},
	"made, with its settings")
import link
check(link.symbolof(es) == "MES", "RoadBook finds it by its symbol before it has data")
dlg = newjournal.NewJournalDialog(None, base)
dlg.preset.setCurrentIndex(dlg.preset.findData(""))
dlg.name.setText("BTC")
dlg.tv.setText("coinbase:btcusd")
check(dlg.dir.text().endswith("DayJournalBTC") and dlg.conf() == {"name": "BTC", "symbol": "BTC", "tvsymbol": "COINBASE:BTCUSD", "auto": True},
	"or another")

# downloaded by itself, into the new journal (by DayJournal, with its setting on)
mainwin.settings().setValue(autofeed.HEREKEY, True)
autofeed.newsdue = lambda: False
t0 = (int(time.time()) // 86400 - 3) * 86400 + 14 * 3600
tvfeed.bars = lambda sym, minutes=1, n=5000, extended=False, backadjust=False: [(t0 + 60 * k, 100 + k, 101 + k, 99 + k, 100.5 + k, 1) for k in range(120)]
autofeed.ENABLED = True
w = mainwin.MainWindow(es)
app.processEvents()
for _ in range(100):
	app.processEvents()
	if w.data is not None and len(w.data):
		break
	time.sleep(0.05)
check(w.data is not None and len(w.data) == 8 and w.data.symbol == "MES" and m15.lowtfs(es) == [1],
	"at the start: its m1 downloaded, and m15 made of it, named after its symbol")
autofeed.ENABLED = False

# a journal with candles of a weekend only (crypto) has no weeks yet
sat = tempfile.mkdtemp()
csv = os.path.join(tempfile.mkdtemp(), "BTC.m15.csv")
with open(csv, "w", encoding="utf-8") as f:
	f.write("time,open,high,low,close\n")
	t = 1797681600	# Saturday 19 Dec 2026, 12:00 UTC
	f.writelines(f"{t + 900 * k},100,101,99,100.5\n" for k in range(8))
sd = m15.Data(sat)
sd.add(csv)
w.datapanel.expanded = None
w.datapanel.fill(sd)
check(len(sd) == 8 and sd.weeks() == [] and list(w.datapanel.rows) == [("h", sd.first())],
	"candles of a weekend only: the list shows just its HTF row")
w.close()

# the downloads are made in a process of their own (dj.py --feed), which answers in JSON
autofeed.command = lambda: [sys.executable, "-c", "import json, sys; print(json.dumps({'done': [[1, 3, 0]]} if sys.argv[2] == 'OK:X' else {'error': 'no such symbol'}))"]
check(autofeed.apart(es, "OK:X", "") == [(1, 3, 0)], "a download in a process of its own: what it added")
try:
	autofeed.apart(es, "BAD:X", "")
	check(False, "its error")
except OSError as x:
	check(str(x) == "no such symbol", "and its error")
print("ALL OK")
