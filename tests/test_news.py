#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_news.py
# the news days (news.py), as tags and on the data charts, and the data
# charts scaled on their axes, with what is drawn on them, in the window.
#
import os
import time
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()
from datetime import date, datetime, timezone

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

import news
n = news.News()
check(n.of(date(2024, 6, 12)) == [(8.5, "CPI"), (14.0, "FOMC")], "CPI and FOMC the same day, by time")
check(n.chart(date(2024, 6, 12)) == [(8.5, "CPI"), (14.0, "FOMC"), (14.5, "FOMC conf")]
	and n.names(date(2024, 6, 12)) == ["CPI", "FOMC"], "the charts mark the FOMC press conference too, not a tag")
check(n.names(date(2026, 11, 13)) == ["PPI"] and n.names(date(2026, 11, 16)) == [], "PPI days, and days without news")
d = tempfile.mkdtemp()
with open(os.path.join(d, news.NEWSFILE), "w") as f:
	f.write("# mine\n2026-11-16 NFP 08:30\n-2026-11-13 PPI\n2026-11-17 cpi\nnonsense\n")
n = news.News(d)
check(n.names(date(2026, 11, 16)) == ["NFP"] and n.names(date(2026, 11, 13)) == [] and n.of(date(2026, 11, 17)) == [(8.5, "CPI")],
	"news added and taken away in the journal's file")
check(n.bad == ["nonsense"], "lines not understood kept apart")
check([x[2] for x in news.News().inweek(date(2026, 11, 9))] == ["CPI", "PPI"], "the news of a week")

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPixmap, QWheelEvent
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])

import journal
import mainwin
import sandbox
import m15
import dataview
from util import ocrworker
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

# a journal with a capture on a CPI day, and m15 data for that week
j = tempfile.mkdtemp()
img = QImage(800, 450, QImage.Format.Format_RGB32)
img.fill(QColor(240, 240, 230))
img.save(os.path.join(j, "day261110.png"))
img.save(os.path.join(j, "day261109.png"))
jj = journal.Journal(j)
check(jj.find("day261110.png").tags == ["CPI"] and jj.find("day261109.png").tags == [], "the news of its day a tag of a capture")
jj.settext(jj.find("day261110.png"), [["MNQ", 0.9], ["cpi", 0.9]])
check(jj.find("day261110.png").tags == ["CPI", "MNQ"], "with the tags read, once")

start = int(datetime(2026, 11, 8, 23, 0, tzinfo=timezone.utc).timestamp())	# Sunday 8 Nov 18:00 New York
src = tempfile.mkdtemp()
with open(os.path.join(src, "MNQ.m15.csv"), "w") as f:
	f.write("time,open,high,low,close\n")
	for k in range(96 * 5):
		p = 1000 + (k % 40)
		f.write(f"{start + 900 * k},{p},{p + 2},{p - 2},{p + 1}\n")
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))
data = m15.Data(j)

g = dataview.Geom(data, "d", date(2026, 11, 10))
check(g.view() is None and g.inplot(g.L + g.pw + 10, g.T + 50) == "p" and g.inplot(g.L + 50, g.T + g.ph + 10) == "t"
	and g.inplot(g.L + 50, g.T + 50) == "c", "where the axes are")
v = g.zoomed("p", 1020, 0.5)
check(abs((v[0] - v[1]) - (g.top - g.bot) / 2) < 1e-6 and v[2:] == (g.t0, g.t1), "the prices zoomed in")
z = dataview.Geom(data, "d", date(2026, 11, 10), view=v)
check(abs(z.Y(1020) - g.Y(1020)) < 1e-6, "around the price under the mouse")
t = g.zoomed("t", 9.5, 0.25)
check(abs((t[3] - t[2]) - (g.t1 - g.t0) / 4) < 1e-6, "the times zoomed in")
check(g.zoomed("t", 0, 4) is None, "no more than the whole day")
drw = {"version": 1, "shapes": [{"kind": "line", "p1": [g.X(2), g.Y(1010)], "p2": [g.X(9), g.Y(1030)]},
	{"kind": "rect", "rect": [g.X(3), g.Y(1035), g.X(5) - g.X(3), g.Y(1015) - g.Y(1035)]}]}
m = dataview.mapdrawing(drw, g, z)
check(abs(m["shapes"][0]["p1"][1] - z.Y(1010)) < 0.1 and abs(m["shapes"][1]["rect"][1] - z.Y(1035)) < 0.1, "drawings moved with the prices")
back = dataview.mapdrawing(m, z, z.unzoomed())
check(all(abs(a - b) < 0.2 for a, b in zip(back["shapes"][0]["p1"] + back["shapes"][0]["p2"], drw["shapes"][0]["p1"] + drw["shapes"][0]["p2"])), "and back")
check(dataview.render(data, "d", date(2026, 11, 10), None, 15, None, t, False, jj.news) is not None, "a day drawn zoomed, with its news, without its profile")
check(dataview.render(data, "w", date(2026, 11, 9), None, 15, None, dataview.Geom(data, "w", date(2026, 11, 9)).zoomed("t", 1.5, 0.2), True, jj.news) is not None,
	"a week zoomed in to its hours")

# in the window
w = mainwin.MainWindow(j)
w.show()
app.processEvents()
w.setdatamode(True)
w.showdata(("d", date(2026, 11, 10)), force=True)
app.processEvents()
check("CPI" in w.datapanel.rows[("d", date(2026, 11, 10))].text(0), "the news in the data list")
check("CPI" in w.tagslabel.text() and "Tue 10 08:30 CPI" in w.tagslabel.text(), "and as a tag and in the summary")
g = w.datageom
d0 = {"version": 1, "shapes": [{"kind": "line", "p1": [g.X(2), g.Y(1010)], "p2": [g.X(9), g.Y(1030)], "color": "#e53935", "width": 3}]}
w.view.setimage(w.datapath, d0, None, QPixmap.fromImage(w.dataimage))
w.view.loading = False
w.drawchanged()
key = w.drawkey(w.datakey, 15)
check(key in w.pending, "drawn on the chart")
def wheel(x, y, dy):
	end = time.time() + 0.05	# a moment after the last one: drawn at once
	while time.time() < end:
		app.processEvents()
	pos = QPointF(w.view.mapFromScene(QPointF(x, y)))
	ev = QWheelEvent(pos, QPointF(w.view.viewport().mapToGlobal(pos.toPoint())), QPoint(0, 0), QPoint(0, dy),
		Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
	return app.sendEvent(w.view.viewport(), ev)	# as Qt sends it: the gestures first (util/gesture.py)
check(wheel(g.L + g.pw + 20, g.Y(1020), 120), "a scroll on the price axis taken")
z = w.datageom
check(z.view() is not None and z.top - z.bot < g.top - g.bot, "the prices zoomed in")
line = w.view.drawingdata()["shapes"][0]
check(abs(line["p1"][1] - z.Y(1010)) < 0.5, "the drawing at the same prices")
check(abs(w.pending[key]["shapes"][0]["p1"][1] - 1010) < 0.05, "and kept at that price")
check(wheel(g.L + g.pw * 0.22, g.T + g.ph * 0.22, 120) and w.datageom.view()[2:] == (z.t0, z.t1)
	and abs((w.datageom.top - w.datageom.bot) - (z.top - z.bot)) < 1e-6 and w.datageom.top > z.top, "a scroll on the chart moves its prices")
check(wheel(g.L + 300, g.T + g.ph + 15, -120) and w.datageom.view()[2:] == (z.t0, z.t1), "zooming out the times no wider than the day")
w.view.setdrawingsshown(False)
app.processEvents()
check(w.view.hidden and w.datageom is not None, "the profile hidden with the drawings")
w.view.setdrawingsshown(True)
w.savedrawings()
check(abs(data.readdrawing("d", date(2026, 11, 10))["shapes"][0]["p1"][1] - 1010) < 0.05, "saved at that price")
w.pending.clear()

# scrolling on past the start of a day goes to the day before, as zoomed
def hwheel(x, y, dx):
	end = time.time() + 0.05
	while time.time() < end:
		app.processEvents()
	pos = QPointF(w.view.mapFromScene(QPointF(x, y)))
	ev = QWheelEvent(pos, QPointF(w.view.viewport().mapToGlobal(pos.toPoint())), QPoint(0, 0), QPoint(dx, 0),
		Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
	return app.sendEvent(w.view.viewport(), ev)	# as Qt sends it: the gestures first (util/gesture.py)
g = w.datageom
w0, w1 = g.whole[2], g.whole[3]
span, pspan = (w1 - w0) * 0.3, (g.whole[0] - g.whole[1]) * 0.5
w.datazooms[(*w.datakey, w.datashowntf)] = (g.whole[0], g.whole[0] - pspan, w0, w0 + span)
w.showdata(w.datakey, force=True)
hwheel(g.L + g.pw * 0.22, g.T + g.ph * 0.22, 300)
check(w.datakey == ("d", date(2026, 11, 10)), "a little past the start stays")
for _ in range(3):
	hwheel(g.L + g.pw * 0.22, g.T + g.ph * 0.22, 300)
n = w.datageom
check(w.datakey == ("d", date(2026, 11, 9)), "insisting goes to the day before")
check(abs((n.vt1 - n.t0) - span) < 1e-6 and abs(n.vt1 - n.whole[3]) < 1e-6 and abs((n.top - n.bot) - pspan) < 1e-6,
	"at its end, as much of it shown")
w.edgequiet = 0
hwheel(g.L + g.pw * 0.22, g.T + g.ph * 0.22, -300)
check(w.datakey == ("d", date(2026, 11, 9)), "a little back, it stays")
hwheel(g.L + g.pw * 0.22, g.T + g.ph * 0.22, -300)
check(w.datakey == ("d", date(2026, 11, 10)) and abs(w.datageom.t0 - w0) < 1e-6, "insisting, to the day after, at its start")

# continuous: the chart moves on over the candles of the days around it
w.contact.setChecked(True)
w.togglecont()
check(mainwin.MainWindow.continuous(w) and w.contact.iconText() == "Continuous", "continuous, from its button")
w.edgequiet = 0
w.datazooms.clear()
w.datazooms[(*w.datakey, w.datashowntf)] = (g.whole[0], g.whole[0] - pspan, w0, w0 + span)
w.showdata(w.datakey, force=True)
g = w.datageom
check(len(g.segs) > 1 and g.lim[0] < w0, "with the days around it")
lefts = [g.when(g.L, g.T)[0]]
for _ in range(30):
	hwheel(g.L + g.pw * 0.22, g.T + g.ph * 0.22, 300)
	lefts.append(w.datageom.when(w.datageom.L, w.datageom.T)[0])
check(w.datakey == ("d", date(2026, 11, 9)), "scrolling back moves on into the day before")
check(all(b < a for a, b in zip(lefts, lefts[1:])) and max(a - b for a, b in zip(lefts, lefts[1:])) < 2,
	"little by little, with no jumps")
n = w.datageom
check(abs((n.vt1 - n.t0) - span) < 1e-6, "as zoomed")
q = n.where(*n.when(n.L + 50, n.T + 50))
check(q is not None and abs(q[0] - n.L - 50) < 0.5, "times and points agree there")
w.contact.setChecked(False)
w.togglecont()

# NFP, and the calendars fetched again
check(news.News().names(date(2026, 12, 4)) == ["NFP"], "NFP days")
pages = {
	news.SOURCES["FOMC"]: "<h4>2027 FOMC Meetings</h4><div><strong>January</strong></div><div>26-27</div>"
		"<div><strong>Apr/May</strong></div><div>30-1*</div><p>Last Update: November 18, 2026</p>"
		"<p>January 25-26 (tentative)</p>",
	news.SOURCES["CPI"]: "<p>Last Modified Date: Nov. 18, 2026</p><table><tr><td>December 2027</td><td>Jan. 12, 2028</td><td>08:30 AM</td></tr></table>",
	news.SOURCES["NFP"]: "<table><tr><td>December 2027</td><td>Jan. 07, 2028</td><td>08:30&nbsp;AM</td></tr></table>",
}
def fake(url):
	if url not in pages:
		raise OSError("refused")
	return pages[url]
fetched = os.path.join(tempfile.mkdtemp(), "news.txt")
res = news.fetch(fetched, fake)
check(res["FOMC"] == 2 and res["CPI"] == 1 and res["NFP"] == 1 and res["PPI"] == "refused", "the calendars read, and the one that failed")
news.FETCHED = fetched
n = news.News()
check(n.names(date(2027, 5, 1)) == ["FOMC"] and n.of(date(2028, 1, 12)) == [(8.5, "CPI")] and n.names(date(2028, 1, 7)) == ["NFP"],
	"their dates used, the FOMC on the last day of the meeting")
check(n.names(date(2026, 11, 18)) == [] and n.names(date(2027, 1, 26)) == [], "and not the dates of the pages themselves, nor a meeting twice")

# a new window: the image almost all of it, and synced on the data
w.setdatamode(True)
w.showdata(("d", date(2026, 11, 10)), force=True)
w2 = w.newwindow()
app.processEvents()
check(not w2.left.isVisible() and not w2.bottom.isVisible() and w.left.isVisible(), "a new window without the list and notes")
check(mainwin.settings().value("showlist", True) not in (False, "false"), "and that is not the default for the next ones")
check(w2.syncact.isChecked() and w2.syncact.isVisible() and not w.syncact.isVisible(), "synced, on the data")
w.showdata(("d", date(2026, 11, 11)))
app.processEvents()
check(w2.datakey == ("d", date(2026, 11, 11)), "moving with the main window")
w2.showdata(("w", date(2026, 11, 9)))
w.showdata(("d", date(2026, 11, 12)))
check(w2.datakey == ("w", date(2026, 11, 9)), "on a week, it stays on the week of the day")
w2.syncact.setChecked(False)
w.showdata(("d", date(2026, 11, 13)))
check(w2.datakey == ("w", date(2026, 11, 9)), "the unsynced stays")
w2.showdata(("d", date(2026, 11, 12)))
w2.syncact.trigger()
check(w2.syncact.isChecked() and w2.datakey == ("d", date(2026, 11, 13)), "synced again, it goes to the main window's day")

# the crosshair on the other windows, at the same time and price
g, g2 = w.datageom, w2.datageom
w.view.cross = QPointF(g.X(9.5), g.Y(1015))
w.sendcross()
c = w2.view.cross
check(c is not None and abs(c.x() - g2.X(9.5)) < 0.5 and abs(c.y() - g2.Y(1015)) < 0.5, "the crosshair in the synced window")
w2.showdata(("w", date(2026, 11, 9)))
w.sendcross()
g2 = w2.datageom
c = w2.view.cross
check(c is not None and abs(c.x() - g2.X(4 + 9.5 / 24)) < 0.5, "on its week, at that time of the day")
w.view.cross = None
w.sendcross()
check(w2.view.cross is None, "and gone with the mouse")
# the other window in the multi-TF view: the crosshair in its panes too
w2.showdata(("d", date(2026, 11, 13)))
w2.setmultitf(True)
for _ in range(20):	# and the charts following the last scroll of w (see followtime) drawn
	app.processEvents()
	time.sleep(0.02)
g = w.datageom
w.view.cross = QPointF(g.X(9.5), g.Y(1015))
w.sendcross()
panes = [p for p in w2.panes.values() if p.datageom is not None and p.view.hasimage()]
check(panes and all(p.view.cross is not None for p in panes), "and in the panes of its multi-TF view")
w.view.cross = None
w.sendcross()
w2.setmultitf(False)
for _ in range(20):
	app.processEvents()

# the chart drawn again when zoomed in
it = w.view.pixitem
check(isinstance(it, dataview.ChartItem) and it.args is not None, "the chart image can paint itself")
from PySide6.QtGui import QPainter, QTransform
from PySide6.QtWidgets import QStyleOptionGraphicsItem
big = QImage(800, 600, QImage.Format.Format_RGB32)
pt = QPainter(big)
pt.setTransform(QTransform.fromScale(4, 4))
opt = QStyleOptionGraphicsItem()
opt.exposedRect = it.boundingRect().adjusted(300, 200, -1200, -600)
it.paint(pt, opt)
pt.end()
check(len({big.pixel(x, y) for x in range(0, 800, 7) for y in range(0, 600, 7)}) > 3, "sharp, zoomed in")
w2.close()

# the time frame on the toolbar and in the View menu
check(w.tfcomboact.isVisible() and w.tfmenu.isEnabled(), "the time frame on the toolbar, in the data view")
check(w.importdataact in w.journaltb.actions() and w.importdataact.iconText() == "Import",
	"Import Data on the toolbar")
from PySide6.QtWidgets import QToolButton
check(all(b.text() not in ("Import…", "Capture", "Captures") for b in w.datapanel.findChildren(QToolButton)),
	"and no Import, Capture or Captures buttons in the list of the data")
next(a for a in w.tfmenu.actions() if a.text() == "h1").trigger()
check(w.datatf == 60 and w.tfcombo.currentText() == "h1" and w.datashowntf == 60, "picked in the menu")
w.tfcombo.activated.emit(w.tfcombo.findData(15))
check(w.datatf == 15 and [a.text() for a in w.tfmenu.actions() if a.isChecked()] == ["m15"], "and on the toolbar")
# dragging a zoomed chart moves it over its data
from PySide6.QtGui import QMouseEvent
import time
w.view.fit()
g = w.datageom
wheel(g.L + g.pw + 20, g.Y((g.top + g.bot) / 2), 360)
wheel(g.L + g.pw / 2, g.T + g.ph + 15, 360)
w.view.fit()
app.processEvents()
z = w.datageom
check(z.view() is not None and z.t1 - z.t0 < z.whole[3] - z.whole[2], "zoomed on both axes")
def mouse(kind, x, y, buttons):
	pos = QPointF(w.view.mapFromScene(QPointF(x, y)))
	ev = QMouseEvent(kind, pos, QPointF(w.view.viewport().mapToGlobal(pos.toPoint())), Qt.MouseButton.LeftButton, buttons,
		Qt.KeyboardModifier.NoModifier)
	return app.sendEvent(w.view.viewport(), ev)	# as Qt sends it: the gestures first (util/gesture.py)
x0, y0 = z.L + z.pw / 2, z.T + z.ph / 2
mouse(QEvent.Type.MouseButtonPress, x0, y0, Qt.MouseButton.LeftButton)
check(mouse(QEvent.Type.MouseMove, x0 + 200, y0 + 100, Qt.MouseButton.LeftButton), "a drag on the chart taken")
t = time.time()
while time.time() - t < 0.3:
	app.processEvents()
n = w.datageom
check(n.t0 < z.t0 and n.top > z.top, "the chart moved to earlier times and higher prices")
mouse(QEvent.Type.MouseButtonRelease, x0 + 200, y0 + 100, Qt.MouseButton.NoButton)
check(w.panning is None, "until released")
w.setdatamode(False)
check(not w.tfcomboact.isVisible() and not w.tfmenu.isEnabled(), "not with the captures")
print("ALL OK")
sys.stdout.flush()
os._exit(0)
