#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_multitf.py
# The multi-TF view: six charts of the same moment, as View ▸ Multi-TF shows
# them and RoadBook asks for captures of them, through the local socket.
# With DJDIR, a DayJournal folder, it also draws one of its days.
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
cs = multitf.cells(*multitf.SIZE)
check([tf for tf, *_ in cs] == [240, 60, 15, 1, 5, 3], "h4 and h1 on the left, m15 and m1 in the middle, m5 and m3 on the right")
big = {tf: r for tf, _, _, r in cs}
check(big[15].width() > 2 * big[240].width() and big[15].left() == big[60].right() and big[1].top() == big[15].bottom(),
	"m15 and m1 the large ones, one over the other")

# each chart ends at the same time
n = days[-1]
wall = n * 86400 + 10 * 3600
end = wall - m15.nyoffset(wall + 5 * 3600)
img, out = multitf.render(data, low, end)
check(img.width() == multitf.SIZE[0] and all(g is not None for _, g, _ in out), "all six drawn")
for tf, g, r in out:
	wall0, *_ , zero = g.bars
	last = g.utcs[(g.utcs < end)].max()
	check(last + tf * 60 == end and abs(g.vt1 - (g.tx(last) + g.cw)) < 1e-6 and g.t1 > g.vt1,
		f"{m15.tfname(tf)}: its last candle the one up to the end, room right of it")
	tt = (g.bars[0] - g.bars[5]) / g.unit
	on = (tt >= g.t0) & (tt < g.vt1)
	check(on.sum() >= 20, f"{m15.tfname(tf)}: {on.sum()} candles shown")
g4 = out[0][1]
check(len(g4.segs) > 5, "h4 over the days before")
img2, out2 = multitf.render(data, None, end)
check([tf for tf, g, _ in out2 if g is None] == [1, 5, 3], "without m1 data, the low time frames are left empty")

# in a window: View ▸ Multi-TF, and a trade from RoadBook
mainwin.recentjournals = lambda: [J]
w = mainwin.MainWindow(J)
w.resize(1500, 900)
w.show()
app.processEvents()
w.setdatamode(True)
w.showdata(("d", m15.Data.daydate(n)), force=True)
check(w.datageom is not None, "one chart")
w.setmultitf(True)
app.processEvents()
check(w.multitf and w.datageom is None and w.view.hasimage() and w.multiend == multitf.dayend(data, m15.Data.daydate(n)),
	"the multi-TF view, up to the end of the day")
check("Multi-TF" in w.multitfact.iconText() and w.multitfact.isVisible(), "a button for it in the data view")
was = w.multiend
w.multistep(-1)
check(w.multiend == was - 300, "Earlier moves it back five minutes")
w.indcuts.clear()
w.setmultitf(False)
check(w.datageom is not None and not w.multitf, "and back to one chart")

srv = link.serve(app, lambda r: mainwin.gotorequest(r, w))
check(srv is not None, "DayJournal listens")
at = end - 3 * 3600
dest = os.path.join(tempfile.mkdtemp(), "cap.png")
base = {"instrument": "NASDAQ", "names": ["MNQ*"], "at": at, "exitat": at + 1800, "dir": 1, "trade": 4,
	"out": 10, "price": 1000.0, "exitprice": 1010.0, "multitf": True}
check(mainwin.gotorequest(link.parse(json.dumps(base)), w) and w.multitf and w.tradeshown is not None
	and w.multiend == at + 1800 + 60, "a trade sent for the multi-TF view: shown up to its exit")
from drawing import TextShape
from PySide6.QtCore import QPointF
w.view.additem(TextShape(QPointF(1700, 500), "my note", "#e53935", 30))
w.drawchanged()
check(w.multidraw.get((*w.datakey, w.multiend)), "what is drawn on it is kept")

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
check((q.width(), q.height()) == multitf.SIZE, "as big as the layout")
check(any(s.kind == "text" for s in w.view.shapes()), "with what was drawn on it still there")
q.save(os.path.join(tempfile.gettempdir(), "multitf-trade.png"))
from PySide6.QtWidgets import QMessageBox
QMessageBox.information = staticmethod(lambda *a, **k: None)
check(not mainwin.gotorequest(link.parse(json.dumps({**base, "names": ["*dax*"], "instrument": "DAX", "capture": dest})), w),
	"no capture of an instrument with no journal")

dj = os.environ.get("DJDIR")
if dj and os.path.isdir(dj):
	from datetime import datetime
	from zoneinfo import ZoneInfo
	D, L = m15.Data(dj), m15.Data(dj, 1)
	e = int(datetime(2026, 11, 30, 12, 7, tzinfo=ZoneInfo("Europe/Madrid")).timestamp())
	path = os.path.join(tempfile.gettempdir(), "multitf.png")
	img, out = multitf.render(D, L, e, path=path)
	check(all(g is not None for _, g, _ in out), f"a day of {dj} drawn: {path}")
w.close()
print("ALL OK")
