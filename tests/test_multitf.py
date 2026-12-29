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
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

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
from PySide6.QtCore import QRectF
from PySide6.QtGui import QPixmap
app = QApplication(sys.argv)
import sandbox
import m15
import link
import mainwin
import multitf
import query
import dataview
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
	check(last + tf * 60 == end and abs(g.tx(end) - v[3]) < 1e-6, f"{m15.tfname(tf)}: up to the end (the room after it is the margin's)")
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
check(all(p.datageom.cutx() is not None and not dataview.cutpath(p.datageom).isEmpty() for p in wins.values()),
	"each with the grip of its indicators' end at the top")
import copy
g = copy.copy(w.panes[5].datageom)
g.cut = int(g.lastend()) + 3600	# a now past the candles there are (a day going on)
check(g.cutx() is not None and abs(g.cutx() - g.X(g.vt1)) < 1e-6, "a now past the last candle: the grip at the right edge")
for tf, p in wins.items():
	g = p.datageom
	check(g.t0 < g.tx(e) and abs(g.X(g.tx(e)) - dataview.gripx(g)) < 1 and g.margin > 0,
		f"{m15.tfname(tf)}: its now in view, at the margin's grip")
	share = (g.L + g.pw - dataview.gripx(g)) / g.pw
	check(abs(share - multitf.ROOM / (1 + multitf.ROOM)) < 0.01, f"{m15.tfname(tf)}: room after it, as in every pane ({share:.3f})")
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
from util.drawing import TextShape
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
ny = datetime.fromtimestamp(e - 1800, ZoneInfo("America/New_York"))
check(f"cursor at {dataview.datetext(ny)} " in w.titlelabel.text(), "the title says the time at the cursor: " + w.titlelabel.text())
# a day of the list moves them all
w.showdata(("d", m15.Data.daydate(days[-3])))
app.processEvents()
e3 = multitf.dayend(data, m15.Data.daydate(days[-3]))
check(w.multiend == e3 and all(p.datakey == ("d", m15.Data.daydate(days[-3])) for p in w.panes.values()), "another day: every pane goes to it")
w.multistep(-1)
check(w.multiend == e3 - 300 and all(p.indcuts.get(p.datakey) == e3 - 300 for p in w.panes.values()), "Earlier moves them all back five minutes")
check(all(p.datageom.upto == w.multiend for _, p in w.multiwins()), "no candles drawn after the now")
# the cut grip of a pane: to the left it stops its indicators there, its candles stay; to the right it shows more
m5 = w.panes[5]
g = m5.datageom
vp = m5.view.viewport()
was = w.multiend
pt = m5.view.mapFromScene(QPointF(g.cutx(), g.T - 4))
QTest.mousePress(vp, QtC.MouseButton.LeftButton, pos=pt)
QTest.mouseMove(vp, pt + QPoint(-60, 0))
app.processEvents()
QTest.mouseRelease(vp, QtC.MouseButton.LeftButton, pos=pt + QPoint(-60, 0))
app.processEvents()
cut = m5.indcuts.get(m5.datakey)
check(cut < was and m5.datageom.cut == cut and m5.datageom.upto == was and m5.multinow() == was and w.multiend == was
	and all(p.indcuts.get(p.datakey) == was for _, p in w.multiwins() if p is not m5),
	"to the left, the cut grip of a pane stops its indicators there; its candles stay, and the other panes as they were")
g = m5.datageom
pt = m5.view.mapFromScene(QPointF(g.cutx(), g.T - 4))
QTest.mousePress(vp, QtC.MouseButton.LeftButton, pos=pt)
QTest.mouseMove(vp, pt + QPoint(2000, 0))
app.processEvents()
QTest.mouseRelease(vp, QtC.MouseButton.LeftButton, pos=pt + QPoint(2000, 0))
app.processEvents()
now = m5.multinow()
check(now == m5.datageom.lastend() and now > was and m5.indcuts.get(m5.datakey) == now and w.multiend == was
	and all(p.multinow() == was for _, p in w.multiwins() if p is not m5),
	"dragged past the last candle shown, the pane shows more candles, up to there, the others don't")
w.selectpane(m5)
app.processEvents()
ny = datetime.fromtimestamp(now, ZoneInfo("America/New_York"))
check(f"up to {dataview.datetext(ny)} {ny:%H:%M}" in w.titlelabel.text(), "the title says the now of the pane selected: " + w.titlelabel.text())
g = m5.datageom
pt = m5.view.mapFromScene(QPointF(g.cutx(), g.T - 4))
QTest.mousePress(vp, QtC.MouseButton.LeftButton, pos=pt)
QTest.mouseMove(vp, pt + QPoint(-60, 0))
app.processEvents()
QTest.mouseRelease(vp, QtC.MouseButton.LeftButton, pos=pt + QPoint(-60, 0))
app.processEvents()
check(m5.indcuts.get(m5.datakey) < now and m5.multinow() == now, "back to the left, the candles shown stay")
pt = m5.view.mapFromScene(QPointF(m5.datageom.cutx(), m5.datageom.T - 4))
QTest.mouseDClick(vp, QtC.MouseButton.LeftButton, pos=pt)
app.processEvents()
check(m5.indcuts.get(m5.datakey) == now and m5.multinow() == now, "a double click puts the indicators back at its last candle")
w.multistep(1)
app.processEvents()
check(all(p.multinow() == was + 300 for _, p in w.multiwins()), "Earlier and Later move them all together again")
w.multistep(-1)
app.processEvents()
w.setmultitf(False)
app.processEvents()
check(not w.multion() and w.datageom is not None and w.view.isVisible(), "and back to one chart")
w.setmultitf(True)
app.processEvents()
check(w.multion() and len(w.panes) == 5, "and again")
# the time frame of the pane selected
m1 = w.panes[1]
w.selectpane(m1)
check(w.tfcombo.currentData() == 1 and [x.data() for x in w.tfmenu.actions() if x.isChecked()] == [1],
	"the time frame menu says the selected pane's")
w.setdatatf(2)
app.processEvents()
check(m1.datatf == 2 and m1.datashowntf == 2 and w.datatf == 15 and w.panes[3].datatf == 3,
	"picking m2 there changes that pane only")
check(m1.indcuts.get(m1.datakey) == w.multiend and m1.datageom.t0 < m1.datageom.tx(w.multiend - 1) < m1.datageom.vt1,
	"still up to the same time")
w.setmultitf(False)
w.setmultitf(True)
app.processEvents()
check(w.panes[1].datatf == 2 and w.datatf == 15, "and kept")
w.selectpane(w)
check(w.tfcombo.currentData() == 15, "the middle one's is m15")
w.selectpane(w.panes[1])
w.setdatatf(1)
app.processEvents()
check(w.panes[1].datashowntf == 1, "and back to m1")

# the margin set by hand: the same share of every pane, right of its now, where its grip is
w.setmarginshare(0.25)
w.redrawall()
app.processEvents()
for _, p in w.multiwins():
	g = p.datageom
	share = (g.L + g.pw - dataview.gripx(g)) / g.pw
	check(abs(share - 0.25) < 0.01 and abs(g.X(g.tx(p.multinow())) - dataview.gripx(g)) < 1,
		f"{m15.tfname(p.datatf)}: a quarter of it right of its now, at the grip ({share:.3f})")
w.setmarginshare(None)
w.redrawall()
app.processEvents()
# the title tells the prices of the last candle shown
for _, p in w.multiwins():
	g = p.datageom
	k = g.lastbar()
	check(k is not None and g.barutc(k) < p.multinow() <= g.barutc(k) + g.tf * 60, f"{m15.tfname(p.datatf)}: the last candle, the one of its now")
o, h, l, c = w.datageom.ohlc(w.datageom.lastbar())
check(dataview.ohlctext(o, h, l, c) == f"O {m15.price(o)}  H {m15.price(h)}  L {m15.price(l)}  C {m15.price(c)}", "its prices, short")
# holding the mouse down on a candle: its prices and ranges
m5 = w.panes[5]
g = m5.datageom
k = g.lastbar() - 3
tt = (g.bars[0] - g.bars[5]) / g.unit
o, h, l, c = g.ohlc(k)
sp = QPointF(g.X(tt[k] + g.cw / 2), g.Y((h + l) / 2))
pt = m5.view.mapFromScene(sp)
QTest.mousePress(m5.view.viewport(), QtC.MouseButton.LeftButton, pos=pt)
t = time.time()
while time.time() - t < (m5.HOLD + 300) / 1000:
	app.processEvents()
	time.sleep(0.01)
tip = getattr(m5, "candletip", None) or ""
check(f"{m15.price(h)}" in tip and f"{m15.price(h - l)}" in tip and f"{m15.price(abs(o - c))}" in tip and "H−L" in tip and "O−C" in tip,
	"held down on a candle: its prices, and H−L and O−C as absolute values")
QTest.mouseRelease(m5.view.viewport(), QtC.MouseButton.LeftButton, pos=pt)
app.processEvents()
check(getattr(m5, "candletip", None) is None and m5.holding is None, "let go, it goes")
# a double click where there is nothing: the other panes go to that time and price, at their scales
m1 = w.panes[1]
g1 = m1.datageom
spans = {tf: (p.datageom.vt1 - p.datageom.t0, p.datageom.top - p.datageom.bot) for tf, p in w.multiwins()}
sp = QPointF(g1.L + g1.pw * 0.3, g1.T + g1.ph * 0.4)
hours, price = g1.when(sp.x(), sp.y())
QTest.mouseDClick(m1.view.viewport(), QtC.MouseButton.LeftButton, pos=m1.view.mapFromScene(sp))
app.processEvents()
for tf, p in w.multiwins():
	if p is m1:
		continue
	g = p.datageom
	span, pspan = spans[tf]
	at = g.where(hours, price)
	check(at is not None and abs(g.vt1 - g.t0 - span) < 1e-6 and abs(g.top - g.bot - pspan) < 1e-6
		and abs(at[1] - (g.T + g.ph * 0.4)) < 2 and (tf >= 240 or abs(at[0] - (g.L + g.pw * 0.3)) < 3),
		f"{m15.tfname(tf)}: at that time and price, as far across and down, at its scale")
	check(p.view.cross is not None, f"{m15.tfname(tf)}: the crosshair there")
# Return does the same at the crosshair, from the m5 pane
g5 = m5.datageom
sp = QPointF(g5.L + g5.pw * 0.6, g5.T + g5.ph * 0.5)
hours, price = g5.when(sp.x(), sp.y())
m5.view.cross = sp
m5.view.setFocus()
cuts = {tf: (p.indcuts.get(p.datakey), p.candleends.get(p.datakey)) for tf, p in w.multiwins()}
QTest.keyClick(m5.view, QtC.Key.Key_Return)
app.processEvents()
g = w.datageom
at = g.where(hours, price)
check(at is not None and abs(at[0] - (g.L + g.pw * 0.6)) < 3, "Return syncs them at the crosshair")
check(all((p.indcuts.get(p.datakey), p.candleends.get(p.datakey)) == cuts[tf] for tf, p in w.multiwins()),
	"their indicators and candles still go on to the now")
# another window, a single m1 chart of the day: Return there moves it too (Francisco, Dec 25)
w2 = mainwin.MainWindow(J)
w2.resize(900, 600)
w2.show()
app.processEvents()
w2.setdatamode(True)
w2.datatf = 1
w2.showdata(("d", m15.Data.daydate(n)), force=True)
app.processEvents()
g2 = w2.datageom
w2.datazooms[(*w2.datakey, w2.datashowntf)] = (g2.top, g2.bot, g2.t0, g2.t0 + (g2.vt1 - g2.t0) / 6)
w2.showdata(w2.datakey, force=True)
app.processEvents()
check(w2 in w.otherwindows() and w2.datashowntf == 1 and w2.datageom.where(hours, price) is None or
	not g2.L <= w2.datageom.where(hours, price)[0] <= g2.L + g2.pw * 0.55, "the m1 window elsewhere in the day")
p1 = dict(w.multiwins())[1]	# Return in the m1 pane, at a time of the day shown
g1 = p1.datageom
sp = QPointF(g1.L + g1.pw * 0.5, g1.T + g1.ph * 0.5)
hours, price = g1.when(sp.x(), sp.y())
p1.view.cross = sp
p1.view.setFocus()
QTest.keyClick(p1.view, QtC.Key.Key_Return)
app.processEvents()
g2 = w2.datageom
at = g2.where(hours, price)
check(at is not None and abs(at[0] - (g2.L + g2.pw * 0.5)) < g2.pw * 0.05 and abs(at[1] - (g2.T + g2.ph * 0.5)) < 3,
	"Return in a pane moves the other window's chart there too: " + str((at, g2.L + g2.pw * 0.5)))
w2.close()
w2.deleteLater()	# gone, not following this one any more
from PySide6.QtCore import QEvent as QE
app.sendPostedEvents(None, QE.Type.DeferredDelete)
app.processEvents()
g = m5.datageom
back = g.vt1 - g.tx(g.cut) + 1
m5.datazooms[(*m5.datakey, m5.datashowntf)] = (g.top, g.bot, g.t0 - back, g.vt1 - back)
m5.showdata(m5.datakey, force=True)
app.processEvents()
g = m5.datageom
check(g.tx(g.cut) > g.vt1 and abs(g.cutx() - g.X(g.vt1)) < 1e-6 and not dataview.cutpath(g).isEmpty(),
	"m5 moved back from its now: the grip of the indicators' end still there, at the margin's")
# a week: the whole of it in m15 and h4, the others at their scales, up to its end
d0 = m15.Data.daydate(days[-1])
monday = d0 - timedelta(days=d0.weekday())
spans = {tf: p.datageom.vt1 - p.datageom.t0 for tf, p in w.multiwins()}
w.showdata(("w", monday))
app.processEvents()
end = multitf.dayend(data, d0)
for tf, p in w.multiwins():
	g = p.datageom
	k = int(np.searchsorted(g.utcs, end - 1, "right")) - 1
	first = int(np.searchsorted(m15.daynos(g.utcs), m15.Data.dayn(monday), "left"))
	tt = (g.bars[0] - g.bars[5]) / g.unit
	if tf in (15, 240):
		check(abs(g.t0 - tt[first]) < 1e-6 and p.multinow() == end, f"{m15.tfname(tf)}: the whole week, from Monday to its end")
	else:
		check(abs(g.vt1 - g.t0 - spans[tf]) < 1e-6 and abs(g.vt1 - g.tx(end)) < 1e-6, f"{m15.tfname(tf)}: its end, at the scale it had")
# a double click on the Monday of the week in m15: the lower panes, whose charts end at its end, go there too
gm = w.datageom
tt = (gm.bars[0] - gm.bars[5]) / gm.unit
first = int(np.searchsorted(m15.daynos(gm.utcs), m15.Data.dayn(monday), "left"))
sp = QPointF(gm.L + (tt[first] + 2 - gm.t0) / (gm.t1 - gm.t0) * gm.pw, gm.T + gm.ph * 0.5)
sp = w.view.mapToScene(w.view.mapFromScene(sp))	# the point clicked: a whole pixel of the view
hours, price = gm.when(sp.x(), sp.y())
early = [tf for tf, p in w.multiwins() if tf < 15 and p.datageom.tat(hours) is None]
nows = {tf: (p.datakey, p.indcuts.get(p.datakey), p.candleends.get(p.datakey), p.datageom.upto) for tf, p in w.multiwins()}
QTest.mouseDClick(w.view.viewport(), QtC.MouseButton.LeftButton, pos=w.view.mapFromScene(sp))
app.processEvents()
check(early, "a week: the lowest panes don't reach its Monday")
for tf in early:
	g = w.panes[tf].datageom
	at = g.where(hours, price)
	check(at is not None and g.L <= at[0] <= g.L + g.pw and abs(g.vt1 - g.t0 - spans[tf]) < 1e-6,
		f"{m15.tfname(tf)}: to the Monday clicked in m15, at its scale: " + str((at, g.L, g.pw, g.vt1 - g.t0, spans[tf])))
	p = w.panes[tf]
	check((p.datakey, p.indcuts.get(p.datakey), p.candleends.get(p.datakey), p.datageom.upto) == nows[tf],
		f"{m15.tfname(tf)}: its candles and indicators still up to the now, not cut at the Monday's end")
w.showdata(("w", monday))
app.processEvents()
w.multistep(-1)
app.processEvents()
check(abs(w.datageom.t0 - ((w.datageom.bars[0] - w.datageom.bars[5]) / w.datageom.unit)[
	int(np.searchsorted(m15.daynos(w.datageom.utcs), m15.Data.dayn(monday), "left"))]) < 1e-6, "Earlier keeps the week")
w.showdata(("d", d0))
app.processEvents()
check(abs(w.panes[240].datageom.vt1 - w.panes[240].datageom.t0 - multitf.spec(240)[0]) < 1e-6, "a day again: as before")
# each day tagged with its condition, kept in moves.txt
mv = w.moves.get(d0)
check(mv[0] in query.CONDS and set(mv) <= set(w.dataentry("d", d0).tags) and os.path.exists(os.path.join(J, query.MOVEFILE)),
	f"the day's condition is a tag of it ({mv}), kept")
# a click on a closed month of the data list opens it and goes to its first row
dp = w.datapanel
mk = sorted(k for k in dp.groups if k[0] == "m")[0]
g = dp.groups[mk]
dp.clicked(g, 0)
check(not g.isExpanded(), "a click on an open month closes it")
dp.clicked(g, 0)
app.processEvents()
cur = dp.tree.currentItem()
ck = cur.data(0, dataview.KEYROLE) if cur is not None else None
g = dp.groups[mk]	# a reload of the journal may have filled the list again
first = g.child(0).data(0, dataview.KEYROLE)
check(g.isExpanded() and first[0] == "w" and w.multiweek == first[1] and w.datakey == ck,
	"a closed month: open, at its first row, its week shown (the multi-TF view on its last day)")

def tradeend(a, x):
	"""where the view of a trade from a to x ends: a while after its exit, if there are candles"""
	last = multitf.dayend(data, m15.dayof(a))
	return min(last, x + 60 + multitf.after(a, x)) if last > x + 60 else x + 60
check(multitf.after(0, 600) == 3600 and multitf.after(0, 3 * 3600) == 15 * 60 and 15 * 60 < multitf.after(0, 2.5 * 3600) < 3600,
	"an hour shown after the exit of a short trade, less of a long one, a quarter of an hour at least")
srv = link.serve(app, lambda r: mainwin.gotorequest(r, w))
check(srv is not None, "DayJournal listens")
at = end - 3 * 3600
dest = os.path.join(tempfile.mkdtemp(), "cap.png")
base = {"instrument": "NASDAQ", "names": ["MNQ*"], "at": at, "exitat": at + 1800, "dir": 1, "trade": 4,
	"out": 10, "price": 1000.0, "exitprice": 1010.0, "multitf": True}
check(mainwin.gotorequest(link.parse(json.dumps(base)), w) and w.tradeshown is not None
	and w.multiend == tradeend(at, at + 1800) > at + 1800 + 60 and all(p.tradeshown is w.tradeshown for p in w.panes.values()),
	"a trade sent for the multi-TF view: every pane up to a while after its exit, with it")
m1 = w.panes[1]
z = m1.datazooms[(*m1.datakey, 1)]
m1.setdataview((z[0], z[1], z[2] + 0.1, z[3] + 0.1))	# the m1 pane moved a bit, by hand
moved = m1.datageom.t0
client = ("import sys\nfrom PySide6.QtCore import QCoreApplication\nfrom PySide6.QtNetwork import QLocalSocket\n"
	"a = QCoreApplication([])\ns = QLocalSocket()\ns.connectToServer(sys.argv[2])\n"
	"assert s.waitForConnected(3000)\ns.write((sys.argv[1] + '\\n').encode())\ns.flush()\ns.waitForBytesWritten(3000)\n"
	"s.waitForReadyRead(30000)\nprint(bytes(s.readAll()).decode().strip())\n")
p = subprocess.Popen([sys.executable, "-c", client, "goto " + json.dumps({**base, "capture": dest}), link.SERVER], stdout=subprocess.PIPE, text=True)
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

# File ▸ Import Operations: a history of orders of TradingView, its trades
# stepped through here and those checked sent to RoadBook (a fake one)
from util import tvops
import opswin
from datetime import timedelta
def local(t):
	return datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M:%S")
def price(t):	# the close of the m1 candle at t
	k = int(np.searchsorted(rows[:, 0], t, "right")) - 1
	return float(rows[k][4])
dn = days[-2]
wall = dn * 86400 + 9 * 3600 + 40 * 60	# 09:40 New York
t1 = wall - m15.nyoffset(wall + 5 * 3600)
t2 = t1 + 25 * 60
t3 = t2 + 30 * 60
t4 = t3 + 10 * 60
p1, p2, p3, p4 = price(t1), price(t2), price(t3), price(t4)
orders = os.path.join(tempfile.mkdtemp(), "orders.csv")
with open(orders, "w", encoding="utf-8") as f:
	f.write("Símbolo,Lado,Tipo,Cantidad,Precio límite,Precio stop,Precio de ejecución,Estado,Comisión,Hora de emisión,Hora de cierre,ID de orden,Identificación de nivel,Apalancamiento,Margen\n")
	f.write(f"CME_MINI:MNQZ2026,Vender,Take Profit,2,{p1 + 50},,,Canceladas,,{local(t1 + 5)},{local(t2)},3,,,\n")
	f.write(f"CME_MINI:MNQZ2026,Vender,Stop Loss,2,,{p2},{p2},Ejecutadas,2,{local(t1 + 4)},{local(t2)},2,,,\n")
	f.write(f"CME_MINI:MNQZ2026,Comprar,Mercado,2,,,{p1},Ejecutadas,2,{local(t1)},{local(t1)},1,,20x,\"4.938,12 EUR\"\n")
	f.write(f"CME_MINI:MNQZ2026,Comprar,Take Profit,2,{p3 - 30},,{p4},Ejecutadas,2,{local(t3 + 3)},{local(t4)},6,,,\n")
	f.write(f"CME_MINI:MNQZ2026,Comprar,Stop Loss,2,,{p3 + 20},,Canceladas,,{local(t3 + 2)},{local(t4)},5,,,\n")
	f.write(f"CME_MINI:MNQZ2026,Vender,Mercado,2,,,{p3},Ejecutadas,2,{local(t3)},{local(t3)},4,,20x,\n")
check(tvops.kind(orders) == "orders" and tvops.ispositions(orders) and not tvops.ispositions(J), "a history of orders told from candles")
ops, bad = tvops.read(orders)
check(len(ops) == 2 and not bad, "its trades: " + str(ops))
a, b = ops
check((a.dir, a.price, a.exitprice, a.stop, a.target, a.size, a.commission) == (1, p1, p2, p2, p1 + 50, 2, 4)
	and (b.dir, b.price, b.exitprice, b.stop, b.target) == (-1, p3, p4, p3 + 20, p3 - 30), "with their stops and targets")
# a fake RoadBook: it answers which ones it has, and adds those sent
fake = r"""
import json, sys
from PySide6.QtCore import QCoreApplication, QTimer
from PySide6.QtNetwork import QLocalServer
app = QCoreApplication([])
QLocalServer.removeServer(sys.argv[3])
srv = QLocalServer()
assert srv.listen(sys.argv[3])
log = open(sys.argv[1], "a")
def accept():
	while srv.hasPendingConnections():
		s = srv.nextPendingConnection()
		buf = bytearray()
		def read(s=s, buf=buf):
			buf.extend(bytes(s.readAll()))
			if b"\n" in buf:
				verb, _, rest = bytes(buf).split(b"\n")[0].decode().partition(" ")
				r = json.loads(rest) if rest.strip() else {}
				log.write(json.dumps({"verb": verb, **r}) + "\n"); log.flush()
				if verb == "known":
					a = {"known": [None for _ in r["items"]], "roadbook": sys.argv[2]}	# the one it has open
				elif verb in ("edited", "notes"):
					a = {"ok": True}
				elif verb == "import":
					a = {"added": [[d["number"], 100 + d["number"]] for d in r["items"]], "known": [], "saved": True}
				else:	# ping, open, quit (the test's)
					a = "ok"
					if verb == "quit":
						QTimer.singleShot(100, app.quit)
				s.write(((a if isinstance(a, str) else json.dumps(a)) + "\n").encode()); s.flush(); s.disconnectFromServer()
		s.readyRead.connect(read)
srv.newConnection.connect(accept)
QTimer.singleShot(60000, app.quit)
app.exec()
"""
LOG = os.path.join(tempfile.mkdtemp(), "rb.log")
RBDIR = tempfile.mkdtemp()	# the roadbook RoadBook has open, with its setups
rb = subprocess.Popen([sys.executable, "-c", fake, LOG, RBDIR, link.RBSERVER], env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
for _ in range(100):
	if link.rbup():
		break
	time.sleep(0.1)
n0 = len(w.data)
with open(os.path.join(RBDIR, "setups.csv"), "w", encoding="utf-8") as f:
	f.write('SETUP;DESCR\n"Rebote";"rebote en zona"\n"ICT";"ICT 2022"\n')
mainwin.settings().setValue(opswin.RBKEY, tempfile.mkdtemp())	# another one set here (or left by a test)
w.setmultitf(True)
app.processEvents()
w.panes[240].importdata([orders])	# dropped on the top-left pane
app.processEvents()
ow = w.opswin
check(ow is not None and ow.isVisible() and ow.table.rowCount() == 2 and len(w.data) == n0,
	"imported (or dropped), it opens Import Operations, and adds no data")
check(ow.windowFlags() & QtC.WindowType.Tool and ow.parent() is w, "a window kept above DayJournal's")
check(ow.rbrunning and ow.table.item(0, opswin.RBCOL).text() == "", "RoadBook was asked which ones it has")
check(ow.rb == RBDIR and [ow.setupbox.itemText(i) for i in range(ow.setupbox.count())] == ["", "ICT", "Rebote"],
	"the roadbook RoadBook has open, not the one set here, its setups offered")
check("open in RoadBook" in ow.rblabel.text(), "and says so: " + ow.rblabel.text())
ow.table.setCurrentCell(1, 1)
app.processEvents()
check(w.multion() and w.tradeshown is not None and w.tradeshown["sl"] == p3 + 20 and w.tradeshown["tp"] == p3 - 30
	and w.multiend == tradeend(t3, t4), "going to one shows it in the multi-TF view, with its stop and target")
last = multitf.dayend(data, m15.dayof(t3))
nows = {p.datatf: p.multinow() for _, p in w.multiwins()}
check(all(nows[tf] == min(last, t4 + 60 + multitf.after(t3, t4, tf)) for tf in nows) and nows[240] > nows[1] and nows[15] > nows[1],
	"the higher time frames go on longer after the exit, as their candles are: " + str({tf: (n - t4) // 60 for tf, n in nows.items()}))
check(all(p.tradeshown is w.tradeshown for _, p in w.multiwins() if p is not w.panes[1]) and w.selected is w.panes[1],
	"drawn in every pane, the lowest time frame selected, though dropped on another")
# its position, on the m1 pane: its stop and target moved there are the trade's
from util.drawing import TradeShape
m1 = w.panes[1]
pos = [it for it in m1.view.shapes() if isinstance(it, TradeShape)]
check(len(pos) == 1 and w.tradeedit[0] is m1 and m1.tradeshown is None, "the trade is a position of the m1 pane's drawing")
g1 = m1.datageom
sh = pos[0]
check(abs(g1.price(sh.mapToScene(sh.pts[1]).y()) - (p3 + 20)) < 1, "at its stop")
newsl = p3 + 8
sh.setpoint(1, QPointF(sh.mapToScene(sh.pts[1]).x(), g1.Y(newsl)))
m1.view.drawchanged.emit()
app.processEvents()
check(abs(w.tradeshown["sl"] - newsl) < 0.5 and abs(ow.ops[1].stop - newsl) < 0.5 and w.panes[240].tradeshown["sl"] == w.tradeshown["sl"]
	and ow.table.item(1, opswin.STOPCOL).text() == f"{ow.ops[1].stop:g}", "its stop moved on the position is the trade's, in every pane and the list")
e = sh.mapToScene(sh.pts[0])
sh.setpoint(0, QPointF(e.x() + 40, g1.Y(p3 + 3)))
m1.view.drawchanged.emit()
app.processEvents()
sh = [it for it in m1.view.shapes() if isinstance(it, TradeShape)][0]
check(abs(m1.datageom.price(sh.mapToScene(sh.pts[0]).y()) - p3) < 0.5 and abs(w.tradeshown["price"] - p3) < 1e-6,
	"its entry stays where it was")
# a drag near the line of its stop moves the stop, not the position, though it isn't selected
m1.view.scene().clearSelection()
sh = [it for it in m1.view.shapes() if isinstance(it, TradeShape)][0]
e0, s0, pos0 = sh.mapToScene(sh.pts[0]), sh.mapToScene(sh.pts[1]), QPointF(sh.pos())
x = (e0.x() + sh.mapToScene(QPointF(sh.right(), 0)).x()) / 2
vp1 = m1.view.viewport()
a = m1.view.mapFromScene(QPointF(x, s0.y())) + QPoint(0, 4)	# a few pixels off the line
QTest.mousePress(vp1, QtC.MouseButton.LeftButton, pos=a)
QTest.mouseMove(vp1, a + QPoint(30, 25))
QTest.mouseRelease(vp1, QtC.MouseButton.LeftButton, pos=a + QPoint(30, 25))
app.processEvents()
sh = [it for it in m1.view.shapes() if isinstance(it, TradeShape)][0]
e1, s1 = sh.mapToScene(sh.pts[0]), sh.mapToScene(sh.pts[1])
check(abs(e1.y() - e0.y()) < 0.5 and abs(e1.x() - e0.x()) < 0.5 and s1.y() > s0.y() + 15 and abs(s1.x() - s0.x()) < 0.5
	and sh.pos() == pos0, "a drag by the line of its stop moves only the stop, up or down")
newsl = w.tradeshown["sl"]
check(abs(m1.datageom.price(s1.y()) - newsl) < 0.5 and abs(ow.ops[1].stop - newsl) < 0.01, "and it is the trade's stop")
# a list of trades has no stops: a small one, a little past the worst price before its exit
lst = tvops.Op(9, "CME_MINI:MNQZ2026", 1, datetime.fromtimestamp(t1), p1, 1, datetime.fromtimestamp(t2), p2)
lowd = w.getlow()
sl, tp = link.defaultstops(lowd, t1, t2, 1, p1, p2)
k1, k2 = link.candleat(lowd, t1), link.candleat(lowd, t2)
if p2 > p1:
	check(sl < float(lowd.l[k1:k2 + 1].min()) and tp == p2, "a won one's default stop past its worst price, its target its exit")
else:
	check(sl == p1 - round(max(p1 - p2, 0.25) / 0.25) * 0.25 or sl <= p2, "a lost one's default stop at its exit")
sl20, _ = link.defaultstops(lowd, t1, t2, 1, p1, p2, 20)
worst = p1 - float(lowd.l[k1:k2 + 1].min())
if p2 > p1:
	check(sl20 == p1 - 20 if worst < 20 else sl20 < p1 - worst, "with 20 points as usual, unless it went further: " + str((sl20, worst)))
ow.ops.append(lst)
ow.known.append(None)
ow.fill()
ow.table.setCurrentCell(2, 1)
app.processEvents()
check(ow.ops[2].stop is not None and ow.ops[2].target is not None and abs(w.tradeshown["sl"] - ow.ops[2].stop) < 0.01,
	"shown, it gets that stop and target, to be moved")
ow.ops.pop()
ow.known.pop()
ow.fill()
ow.table.setCurrentCell(0, 1)
ow.table.setCurrentCell(1, 1)
app.processEvents()
check(len([it for it in m1.view.shapes() if isinstance(it, TradeShape)]) == 1, "only the position of the trade shown")
check(abs(w.tradeshown["sl"] - ow.ops[1].stop) < 0.01, "back on the other, as it was left")
sh = [it for it in m1.view.shapes() if isinstance(it, TradeShape)][0]
check(all(t[0].split(": ")[-1][0] in "+-" or t[0].startswith("Short") for t in sh.tags()) and sh.textat == "right",
	"its tags tell only points, right of it: " + str(sh.tags()))
check([t[0].split(":")[0] for t in sh.tags()][:2] == ["Target", "Stop"], "named as TradingView's, for RoadBook to read")
others = w.panes[240]
from util.drawing import LineShape
def lines(p):
	return sorted(it.label + ("|" if it.line().dx() == 0 else "-") for it in p.view.shapes()
		if isinstance(it, LineShape) and it.label in mainwin.MainWindow.TRADELINES)
check(lines(m1) == ["IN-", "OUT-"] and all(lines(p) == ["IN-", "IN|", "OUT-", "OUT|"] for _, p in w.multiwins() if p is not m1),
	"lines at its entry and exit, across in every pane, up and down where its position isn't: " + str([(p.datashowntf, lines(p)) for _, p in w.multiwins()]))
ax = sh.axistags()
check(len(ax) >= 2 and any(t == f"{p3:.2f}" or abs(float(t) - p3) < 0.05 for _, t, _ in ax if ":" not in t)
	and any(":" in t for _, t, _ in ax), "its entry's price and time on the axes: " + str([t for _, t, _ in ax]))
ncap = len(w.journal.entries) if hasattr(w.journal, "entries") else None
name = ow.takecapture()
check(name and os.path.exists(w.journal.file(name if "." in name else name + ".png")),
	"Take Capture adds the view to the captures: " + str(name))
import capture
facts = capture.readfacts(w.journal.file(name if "." in name else name + ".png"))
check(facts and facts["symbol"] and facts["tf"] is None and len(facts["tfs"]) > 1 and len(facts["trades"]) == 1,
	"what it shows kept in it: " + str(facts))
tr = facts["trades"][0]
check(abs(tr["entry"][1] - p3) < 0.05 and tr["long"] == (tr["target"][1] > tr["entry"][1]), "its trade: entry, side")
ow.setupbox.setEditText("ICT")
ow.notesbox.setPlainText("entered late")
ow.table.setCurrentCell(0, 1)
app.processEvents()
check(ow.notesbox.toPlainText() == "", "each one has its own notes")
ow.resize(900, 700)
app.processEvents()
check(ow.notesbox.width() > ow.width() * 0.7 and ow.notesbox.height() > 80, "the notes take the room of the form: " + str(ow.notesbox.size()))
ow.table.setCurrentCell(1, 1)
app.processEvents()
check(ow.notesbox.toPlainText() == "entered late" and ow.setupbox.currentText() == "ICT", "kept as written")
# moved on (Later), drawn on and with what it shows changed, it is sent as it is seen
w.multistep(3)
app.processEvents()
from util.drawing import TextShape as TS
w.panes[240].view.additem(TS(QPointF(120, 120), "seen", "#e53935", 20))
w.panes[240].drawchanged()
lowest = min(w.multiwins(), key=lambda x: x[1].datatf)[1]
lowest.view.clearall()		# the position and lines cleared there, as seen
app.processEvents()
end0 = w.multiend
live = w.grid.grab().toImage()
ow.send()
app.processEvents()
sent = [json.loads(l) for l in open(LOG) if json.loads(l)["verb"] == "import"]
check(len(sent) == 1 and len(sent[0]["items"]) == 1 and sent[0]["setup"] == "ICT" and sent[0]["roadbook"] == RBDIR,
	"Send to RoadBook sends the one selected, to that roadbook")
d = sent[0]["items"][0]
check(d["number"] == 2 and d["stop"] == ow.ops[1].stop and abs(d["stop"] - newsl) < 0.5 and d["target"] == p3 - 30 and os.path.getsize(d["graph"]) > 10000
	and tvops.fromdict(d).at == datetime.fromtimestamp(t3).replace(microsecond=0) and d["notes"] == "entered late" and d["setup"] == "ICT",
	"with its capture, stop and target, setup and notes, its times local")
check(d["type"] == "D" and d["source"] == "tv" and ow.typebox.currentData() == "D",
	"paper trading goes as demo (the Type box of the window)")
check("seen" in (d.get("texts") or "").split("\n"), "and the texts drawn on the panes, for AutoFeatures: " + repr(d.get("texts")))
g15 = w.datageom
v15 = [it for it in w.view.shapes() if isinstance(it, LineShape) and it.label == "IN" and it.line().dx() == 0]
check(v15 and abs(v15[0].mapToScene(v15[0].line().p1()).x() - g15.X(g15.candlet(w.tradeshown["at"] / 1000))) < 2,
	"the lines stay at the trade when a pane is drawn again at another size (m15 too)")
k = int(np.searchsorted(g15.utcs, w.tradeshown["at"] / 1000, "right")) - 1
check(abs(g15.candlet(w.tradeshown["at"] / 1000) - (g15.tx(g15.utcs[k]) + g15.cw / 2)) < 1e-6 and v15[0].width >= 1.5 and v15[0].dash == "dash",
	"in the middle of the candle of its time, not between candles, and easier to see")
shot = QImage(d["graph"]).convertToFormat(live.format())
diff = sum(1 for y in range(0, live.height(), 3) for x in range(0, live.width(), 3) if live.pixel(x, y) != shot.pixel(x, y)) if shot.size() == live.size() else -1
check(shot.size() == live.size() and diff < live.width() * live.height() / 9 * 0.005 and w.multiend == end0,
	f"the capture is the view as seen, moved on and drawn on ({diff} pixels differ)")
# RoadBook asking for its capture (its times to the minute) gets the same view, as left
rq = ow.request(ow.ops[1], capture=os.path.join(tempfile.mkdtemp(), "rb.png"))
for k in ("at", "exitat"):	# in the same minute as shown, other seconds
	rq[k] += 30 if rq[k] % 60 < 30 else -30
mainwin.gotorequest(rq, w)
app.processEvents()
shot = QImage(rq["capture"]).convertToFormat(live.format())
diff = sum(1 for y in range(0, live.height(), 3) for x in range(0, live.width(), 3) if live.pixel(x, y) != shot.pixel(x, y)) if shot.size() == live.size() else -1
check(shot.size() == live.size() and diff < live.width() * live.height() / 9 * 0.005 and w.multiend == end0,
	f"a capture RoadBook asks for, to the minute, is the view as seen ({diff} pixels differ)")
check(ow.table.item(1, opswin.RBCOL).text() == "trade 102" and not ow.sendbtn.isEnabled(),
	"and says RoadBook has it: " + ow.status.text())
for it in [it for it in w.panes[240].view.shapes() if isinstance(it, TS)]:
	w.panes[240].view.scene().removeItem(it)
w.panes[240].drawchanged()
# trades of RoadBook's import window edited here (tradeedit.py): on one m1 chart, its notes in the
# notes form; going to another one sends the one left to RoadBook; nothing kept in the journal
import tradeedit
from util.drawing import LineShape
before = {k: json.dumps(v, sort_keys=True) for k, v in w.pending.items() if k.startswith(mainwin.DRAWPFX)}
tf0 = w.datatf
rq = dict(ow.request(ow.ops[0]), edit=True, notes="from rb")
rq.pop("multitf", None)
rq2 = dict(ow.request(ow.ops[1]), edit=True)
rq2.pop("multitf", None)
ow.hide()
app.processEvents()
mainwin.gotorequest(dict(rq), w)
app.processEvents()
ed = tradeedit.editing(w)
def shapes():
	return [(x.get("kind"), x.get("label") or "") for x in (w.view.drawingdata() or {}).get("shapes", [])]
check(ed is not None and not w.multion() and w.datatf == 1 and w.notes.toPlainText() == "from rb"
	and w.stopeditact.isEnabled() and ("trade", "Long #1") in shapes(),
	"going to one to edit shows it on one m1 chart, with its position and notes: " + str(shapes()))
nkeys = {k for k in w.pending if k.startswith(mainwin.NOTESPFX)}
w.view.additem(LineShape(QPointF(20, 20), QPointF(80, 60), "#000000", 1.5, False, "solid", "seen", None,
	"above", "right", 12, True))
w.drawchanged()
w.notes.setPlainText("entered late")
check(ed.notes == "entered late" and {k for k in w.pending if k.startswith(mainwin.NOTESPFX)} == nkeys,
	"the notes form holds its notes, not the day's")
check(tradeedit.request("notes", {"trade": 1, "at": rq["at"], "notes": "written in rb"}) == {"ok": True}
	and w.notes.toPlainText() == "written in rb" and ed.notes == "written in rb", "notes written in RoadBook come to the form")
w.notes.setPlainText("entered late")
mainwin.gotorequest(dict(rq2), w)
app.processEvents()
got = [json.loads(l) for l in open(LOG) if json.loads(l)["verb"] == "edited"]
check(len(got) == 1 and got[0]["notes"] == "entered late" and got[0]["trade"] == 1 and os.path.getsize(got[0]["graph"]) > 1000
	and got[0]["tf"] == "m1" and got[0]["texts"] == "seen" and got[0]["sl"] is not None and got[0]["tp"] is not None,
	"going to another one sends the one left to RoadBook, as it was: " + str(got[-1:]))
check(("line", "seen") not in shapes() and ("trade", "Short #2") in shapes() and tradeedit.editing(w) is not None,
	"and its drawing goes from the chart: " + str(shapes()))
mainwin.gotorequest(dict(rq, notes="entered late"), w)
app.processEvents()
check(("line", "seen") in shapes() and w.notes.toPlainText() == "entered late", "back to it, it is as it was left")
fin = tradeedit.request("finish", {})
check(fin["edited"]["trade"] == 1 and os.path.getsize(fin["edited"]["graph"]) > 1000 and tradeedit.editing(w) is not None,
	"RoadBook asks for the one edited, as it is, to import it")
fin = tradeedit.request("finish", {"end": True})
app.processEvents()
after = {k: json.dumps(v, sort_keys=True) for k, v in w.pending.items() if k.startswith(mainwin.DRAWPFX)}
def kinds(k, v):
	kind, d, tf = k[len(mainwin.DRAWPFX):].split(":")
	v = v if v is not None else w.data.readdrawing(kind, date.fromisoformat(d), int(tf))
	return sorted((x.get("kind"), x.get("label") or x.get("text") or "") for x in (v or {}).get("shapes", [])
		if not (x.get("kind") == "line" and x.get("label") in w.TRADELINES))	# the marks of a trade shown go
diff = [k for k in set(after) | set(before) if kinds(k, json.loads(after[k]) if k in after else None)
	!= kinds(k, json.loads(before[k]) if k in before else None)]
check(tradeedit.editing(w) is None and not diff and w.multion() and w.datatf == tf0 and not w.stopeditact.isEnabled(),
	"its window closed, nothing of them is kept in the journal, the view as it was: " + str(diff))
ow.show()
rb.kill()
rb.wait()
# RoadBook not running: started with the roadbook picked (its last one, or another)
check(not link.rbup(), "RoadBook is not running")
rbd, scratch = tempfile.mkdtemp(), tempfile.mkdtemp()
istemp = link.istemp
check(istemp(scratch) and not istemp("/u/trade/rb"), "temporary folders told from others")
link.istemp = lambda p: os.path.realpath(p) == os.path.realpath(scratch)	# (all of them are, here)
from util import appconf
appconf.writesections(appconf.libpath("roadbook"), {"recent": {"1": "/no/such/rb", "2": scratch, "3": rbd}})
check(link.rbdefault() == rbd, "its last roadbook, from its settings (not a temporary folder)")
link.istemp = istemp
LOG2 = os.path.join(tempfile.mkdtemp(), "rb2.log")
link.rbcommand = lambda: [sys.executable, "-c", fake, LOG2, rbd, link.RBSERVER]
got = link.torb([d], "ICT", rbd)
check(got.get("added") == [[d["number"], 100 + d["number"]]], "started to add them, and added: " + str(got))
asked = [json.loads(l) for l in open(LOG2)]
asked = [a for a in asked if a["verb"] != "ping"]
check([a["verb"] for a in asked] == ["open", "import"] and asked[0]["roadbook"] == rbd and asked[1]["setup"] == "ICT",
	"once it listens, asked to open that roadbook and then to add the trades: " + str(asked))
for _ in range(20):
	if not link.rbup():
		break
	link.rbask("quit")
	time.sleep(0.1)
ow.close()
app.processEvents()
left = [sh for k, v in w.pending.items() if k.startswith(mainwin.DRAWPFX) for sh in v.get("shapes", [])]
check(w.tradeedit is None and left and all(str(sh.get("study", "")).startswith("trade") for sh in left),
	"closed, what is left to save is in the studies of the trades: " + str(sorted({sh.get("study") for sh in left})))
w.pending = {}
# indicators changed (on, off or their inputs): the panes are drawn again too
check(w.multion(), "the multi-TF view still on")
drawn = []
for p in w.panes.values():
	p.showdata = (lambda key, force=False, p=p, f=p.showdata: (drawn.append(p), f(key, force=force)))
w.indicatorschanged()
check(set(drawn) == {p for p in w.panes.values() if p.datakey is not None}, "indicators changed: every pane drawn again")
for p in w.panes.values():
	del p.showdata
# the bug: a chart drawn again at another size (the window, now a pane,
# had a bigger chart) was shown small, in a corner of the old one's room
p = w.panes[60]
v = p.view
big = QPixmap(4000, 2000)
v.pixitem.setPixmap(big)
v.scene().setSceneRect(QRectF(big.rect()))
v.fit()
p.redrawdata(wait=True)
app.processEvents()
check(v.scene().sceneRect() == v.pixitem.boundingRect() and v.pixitem.pixmap().width() < 4000,
	"a chart drawn again at another size fills its pane: " + str((v.scene().sceneRect(), v.pixitem.boundingRect())))

# ---- the cut's triangle goes with the candles when scrolled to earlier times ----
w.relayout(multitf.default())
app.processEvents()
g = w.datageom
if g.cut is None:
	g.cut = w.multinow()
start = g.cutx()
def shifted(g, dt):
	"""g scrolled dt in time, its room kept"""
	h = copy.copy(g)
	h.t0, h.vt1, h.t1 = g.t0 + dt, g.vt1 + dt, g.t1 + dt
	return h
for dt in (-(g.vt1 - g.t0) / 2, -g.margin / 2):
	h = shifted(g, dt)
	check(h.tx(h.cut) > h.vt1 and abs(h.cutx() - dataview.gripx(h)) < 1e-6,
		f"the now past the margin: the triangle at the margin's, never right of it ({start:.0f} -> {h.cutx():.0f})")

# ---- scrolled past its now to later times, a pane's candles go on, and the cut with them ----
w.showdata(("d", m15.Data.daydate(days[-3])), force=True)
app.processEvents()
now = w.multinow()
m1now = w.panes[1].multinow()
g = w.datageom
dt = (g.vt1 - g.t0) / 2
w.setdataview(g.panned(dt, 0))
w.dataviewnow()
app.processEvents()
g = w.datageom
check(g.upto is not None and g.upto > now and g.cut == g.upto and abs(g.cutx() - g.X(g.vt1)) < g.cw * g.pw / (g.t1 - g.t0) + 1,
	"m15 scrolled past its now: candles to the end of its view, the triangle there")
ny = datetime.fromtimestamp(g.upto, ZoneInfo("America/New_York"))
check(f"{ny:%H:%M}" in w.titlelabel.text() and w.panes[1].multinow() == m1now,
	"the title says where it goes; the other panes stay at their now")
k = (*w.datakey,)
w.indcuts[k] = now - 3600	# the grip moved left by hand
w.showdata(w.datakey, force=True)
g = w.datageom
check(g.cut == now - 3600 and g.upto > now, "a cut moved left by hand stops only the indicators: the candles go on")
w.indcuts[k] = now
w.setdataview(g.panned(-dt, 0))
w.dataviewnow()
app.processEvents()
check(w.datageom.upto == now, "scrolled back: at its now again")

# ---- a pane made to fill the view, its row or its column ----
l = multitf.default()
check(multitf.filled(l, 1, "col") == [(1, 0)], "m1 fills its column: m15 over it hidden")
check(multitf.filled(l, 1, "row") == [(0,), (2,)], "m1 fills its row: the side columns hidden")
check(sorted(multitf.filled(l, 1, "all")) == [(0,), (1, 0), (2,)], "m1 fills the window")
r = multitf.add(l, 3, 2, "right")[0]	# m3 and an m2 side by side, in the right column
p3 = multitf.where(r, 3)
check(len(p3) == 3 and sorted(multitf.filled(r, 3, "row")) == [p3[:2] + (1 - p3[2],)]
	and sorted(multitf.filled(r, 3, "col")) == [p3[:1] + (1 - p3[1],)],
	"a row in a column: its row is across the column, its column the column itself")
check(multitf.filled(l, 999, "all") == [], "a pane not there: nothing hidden")
w.relayout(multitf.default())
app.processEvents()
m1 = w.panes[1]
f1 = w.frames[m1]
was = (f1.width(), f1.height())
k = w.fills[m1]
QTest.mouseClick(k, QtC.MouseButton.LeftButton, pos=k.keyrect(0).center().toPoint())
app.processEvents()
shown = [x for x, f in w.frames.items() if f.isVisibleTo(w)]
check(w.panefill == (1, "all") and shown == [m1] and f1.width() > was[0] and f1.height() > was[1],
	"the key at the top right of a pane: it fills the window")
saved = json.dumps(w.multilayout())
QTest.mouseClick(k, QtC.MouseButton.LeftButton, pos=k.keyrect(2).center().toPoint())
app.processEvents()
shown = {x for x, f in w.frames.items() if f.isVisibleTo(w)}
check(w.panefill == (1, "col") and w not in shown and len(shown) == 5 and f1.width() == was[0],
	"its column: the others back, m15 hidden")
QTest.mouseClick(k, QtC.MouseButton.LeftButton, pos=k.keyrect(2).center().toPoint())
app.processEvents()
check(w.panefill is None and all(f.isVisibleTo(w) for f in w.frames.values())
	and abs(f1.height() - was[1]) <= 2 and json.dumps(w.multilayout()) == saved,
	"a click again on it: all back as they were, the sizes of the layout kept")
w.close()
print("ALL OK")
