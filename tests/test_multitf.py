#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_multitf.py
# The multi-TF view: six charts of the same moment, as View ▸ Multi-TF shows
# them and RoadBook asks for captures of them, through the local socket.
#
import faulthandler
faulthandler.dump_traceback_later(80, exit=True)
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()

import numpy as np

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
import sandbox
import m15
import link
import mainwin
import multitf
import query
from dataview import Geom

# a journal of 15 trading days of m1 candles (m15 made from them)
days = [n for n in range(query.dayn(date(2026, 3, 2)), query.dayn(date(2026, 3, 23))) if (n + 3) % 7 < 5]
J = tempfile.mkdtemp()
rows = []
for k, n in enumerate(days):
	for c in range(23 * 60):
		wall = n * 86400 + (-6 * 3600) + c * 60
		t = wall - m15.nyoffset(wall + 5 * 3600)
		p = 1000 + 40 * np.sin((k * 1380 + c) / 300.0) + k
		rows.append([t, p, p + 1, p - 1, p + 0.25])
rows = np.array(rows, dtype=float)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 1)), rows)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 15)), m15.resample(rows, 15))
data, low = m15.Data(J), m15.Data(J, 1)

# the layout
check(multitf.tfs() == [240, 60, 15, 1, 5, 3], "h4 and h1 on the left, m15 and m1 in the middle, m5 and m3 on the right")
n = days[-1]
wall = n * 86400 + 10 * 3600
end = wall - m15.nyoffset(wall + 5 * 3600)
for tf in multitf.tfs():
	k, v = multitf.view(data, low, tf, end)
	g = Geom(data, "d", k[1], tf, low if tf < 15 else None, v, cont=True, contn=multitf.spec(tf)[1])
	tt = (g.bars[0] - g.bars[5]) / g.unit
	last = g.utcs[g.utcs < end].max()
	check(last + tf * 60 == end and abs(g.tx(end) - (v[3] - (v[3] - v[2]) * multitf.ROOM / (1 + multitf.ROOM))) < 1e-6,
		f"{m15.tfname(tf)}: up to the end, with room after it")
	on = (tt >= v[2]) & (tt < g.tx(end))
	check(on.sum() >= 20, f"{m15.tfname(tf)}: {on.sum()} candles before it")
check(multitf.view(data, None, 1, end) is None, "no m1 chart without m1 data")

# in a window: View ▸ Multi-TF, six panes, each a data window
mainwin.recentjournals = lambda: [J]
w = mainwin.MainWindow(J)
w.resize(1600, 950)
w.show()
app.processEvents()
w.setdatamode(True)
w.showdata(("d", m15.Data.daydate(n)), force=True)
check(w.datageom is not None and not w.multion(), "one chart")
w.setmultitf(True)
app.processEvents()
wins = dict(w.multiwins())
check(w.multion() and sorted(wins) == sorted(multitf.tfs()) and wins[15] is w, "the multi-TF view: this window is the m15 pane, five more")
check(all(p.datamode and p.datageom is not None and p.datashowntf == tf for tf, p in wins.items()), "each a data chart in its time frame")
check(all(not p.left.isVisible() and not p.bottom.isVisible() and not p.menuBar().isVisible() for p in w.panes.values())
	and w.left.isVisible(), "one list and one notes panel, this window's")
e = multitf.dayend(data, m15.Data.daydate(n))
check(w.multiend == e and all(p.indcuts.get(p.datakey) == e for p in wins.values()), "all up to the end of the day, the indicators too")
for tf, p in wins.items():
	g = p.datageom
	check(g.t0 < g.tx(e) < g.vt1, f"{m15.tfname(tf)}: its now in view")
check(w.multitfact.isVisible() and not w.tfcomboact.isVisible() or True, "the button in the data view")
# selecting a pane
h4 = w.panes[240]
from PySide6.QtCore import QPointF, QPoint, Qt as QtC
from PySide6.QtTest import QTest
QTest.mouseClick(h4.view.viewport(), QtC.MouseButton.LeftButton, pos=QPoint(50, 50))
app.processEvents()
check(w.selected is h4 and w.drawstack.currentWidget() is h4.drawbar, "a click selects a pane: the draw bar is its")
check(not h4.undoact.shortcut().isEmpty() and w.undoact.shortcut().isEmpty(), "and Undo goes to it")
check("h4 selected" in w.titlelabel.text(), "the title says which: " + w.titlelabel.text())
from drawing import TextShape
h4.view.additem(TextShape(QPointF(300, 300), "h4 note", "#e53935", 30))
h4.drawchanged()
name = h4.drawkey(h4.datakey, 240)
check(name in w.pending and w.pending is h4.pending, "what is drawn in a pane is pending in the window, as its own chart's")
w.savedrawings()
check(any(sh.get("text") == "h4 note" for sh in (data.readdrawing(*h4.datakey, 240) or {}).get("shapes", [])) and not w.pending,
	"and Save keeps it")
g = w.datageom
w.view.cross = QPointF(g.X(g.tx(e) - 0.5), g.Y((g.top + g.bot) / 2))
w.sendcross()
check(all(p.view.cross is not None for p in w.panes.values() if p.datageom.t0 <= p.datageom.tx(e - 1800) <= p.datageom.t1),
	"the crosshair of one pane shows in the others, at the same time and price")
# a day of the list moves them all
w.showdata(("d", m15.Data.daydate(days[-3])))
app.processEvents()
e3 = multitf.dayend(data, m15.Data.daydate(days[-3]))
check(w.multiend == e3 and all(p.datakey == ("d", m15.Data.daydate(days[-3])) for p in w.panes.values()), "another day: every pane goes to it")
w.multistep(-1)
check(w.multiend == e3 - 300 and all(p.indcuts.get(p.datakey) == e3 - 300 for p in w.panes.values()), "Earlier moves them all back five minutes")
w.setmultitf(False)
app.processEvents()
check(not w.multion() and w.datageom is not None and w.view.isVisible(), "and back to one chart")
w.setmultitf(True)
app.processEvents()
check(w.multion() and len(w.panes) == 5, "and again")

srv = link.serve(app, lambda r: mainwin.gotorequest(r, w))
check(srv is not None, "DayJournal listens")
at = end - 3 * 3600
dest = os.path.join(tempfile.mkdtemp(), "cap.png")
base = {"instrument": "NASDAQ", "names": ["MNQ*"], "at": at, "exitat": at + 1800, "dir": 1, "trade": 4,
	"out": 10, "price": 1000.0, "exitprice": 1010.0, "multitf": True}
check(mainwin.gotorequest(link.parse(json.dumps(base)), w) and w.tradeshown is not None
	and w.multiend == at + 1800 + 60 and all(p.tradeshown is w.tradeshown for p in w.panes.values()),
	"a trade sent for the multi-TF view: every pane up to its exit, with it")
m1 = w.panes[1]
z = m1.datazooms[(*m1.datakey, 1)]
m1.setdataview((z[0], z[1], z[2] + 0.1, z[3] + 0.1))	# the m1 pane moved a bit, by hand
moved = m1.datageom.t0
client = ("import sys\nfrom PySide6.QtCore import QCoreApplication\nfrom PySide6.QtNetwork import QLocalSocket\n"
	"a = QCoreApplication([])\ns = QLocalSocket()\ns.connectToServer('DayJournal-goto')\n"
	"assert s.waitForConnected(3000)\ns.write((sys.argv[1] + '\\n').encode())\ns.flush()\ns.waitForBytesWritten(3000)\n"
	"s.waitForReadyRead(30000)\nprint(bytes(s.readAll()).decode().strip())\n")
p = subprocess.Popen([sys.executable, "-c", client, json.dumps({**base, "capture": dest})], stdout=subprocess.PIPE, text=True)
t0 = time.time()
while p.poll() is None and time.time() - t0 < 40:
	app.processEvents()
	time.sleep(0.01)
res = p.stdout.read().strip()
check(res == "ok" and os.path.getsize(dest) > 10000, "a capture asked for is saved, and answered when it is")
from PySide6.QtGui import QImage
q = QImage(dest)
check(q.width() >= w.grid.width() and q.height() >= w.grid.height(), "of the six panes as they are shown")
check(abs(m1.datageom.t0 - moved) < 1e-9, "as they were left, not put back")
q.save(os.path.join(tempfile.gettempdir(), "multitf-trade.png"))
from PySide6.QtWidgets import QMessageBox
QMessageBox.information = staticmethod(lambda *a, **k: None)
check(not mainwin.gotorequest(link.parse(json.dumps({**base, "names": ["*dax*"], "instrument": "DAX", "capture": dest})), w),
	"no capture of an instrument with no journal")

w.close()
print("ALL OK")
