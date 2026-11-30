#
# The multi time frame view of the data: six charts of the same moment, as
# a TradingView layout of six panes. m15 and m1 take the middle, large,
# one over the other; h4 and h1 are stacked on the left and m5 and m3 on
# the right. Each pane is a data chart of its own (a MainWindow embedded in
# the one with the list, see MainWindow.mkpanes), put to end at the same
# time (the "now" of the view: the exit of a trade shown, the cut of the
# indicators, or the last candle of the day) and to show as much before it
# as suits its time frame, with some room to the right. View ▸ Multi-TF
# View shows it, and RoadBook asks for it to make the captures of the
# trades it imports.
#
import math

import numpy as np

import m15
from dataview import Geom

# (time frame in minutes, hours shown before the end, trading days its
# continuous chart has each way), by column (left, middle, right), top to
# bottom
LAYOUT = [
	[(240, 240, 12), (60, 72, 4)],
	[(15, 30, 2), (1, 3.5, 1)],
	[(5, 7, 1), (3, 3.5, 1)],
]
COLS = (22, 56, 22)	# the widths of the columns, as parts of the whole
ROOM = 0.12			# of the times shown, the room right of the last candle

def tfs():
	"""the time frames of the layout, in its order"""
	return [tf for col in LAYOUT for tf, _, _ in col]

def spec(tf):
	"""(hours, days) of tf: those of LAYOUT, or, for a time frame picked
	for a pane (View ▸ Time Frame), as many candles as the nearest one of
	LAYOUT shows, and the days they take"""
	for col in LAYOUT:
		for t, h, n in col:
			if t == tf:
				return h, n
	t, h, n = min((x for col in LAYOUT for x in col), key=lambda x: abs(math.log(x[0] / tf)))
	h = h * tf / t
	return h, max(1, math.ceil(h / 20))

AFTER = (15 * 60, 60 * 60)	# the least and most time shown after the exit of a trade

def after(at, ex, tf=1):
	"""the seconds shown after the exit (at UTC time ex) of a trade that
	entered at at, in the pane of tf: a tenth of the hours it shows (and
	at least three of its candles), and up to an hour in the lowest time
	frames; less when its entry would leave the pane, and at least a
	quarter of an hour"""
	hours = spec(tf)[0]
	room = hours * 3600 * 0.9 - (ex + 60 - at)
	want = max(AFTER[1], hours * 3600 * 0.1, 3 * tf * 60)
	return int(min(max(room, AFTER[0]), want))

def dayend(data, d):
	"""the UTC time (s) where the last candle of trading day d ends, or None"""
	g = Geom(data, "d", d, 15)
	return g.lastend() if g.ok else None

def view(data, low, tf, end, trade=None):
	"""((kind, day), view) of the chart of tf that ends at UTC time end:
	the continuous day chart of the trading day of end, showing the hours
	of tf in LAYOUT before it and ROOM after, and the prices of the candles
	in it (and of trade, a trade shown ({at, exitat, price, exitprice, sl,
	tp}), when it is in view); None without candles"""
	if tf < 15 and (low is None or tf % low.tf):
		return None
	hours, days = spec(tf)
	d = m15.dayof(end - 1)
	g = Geom(data, "d", d, tf, low if tf < 15 else None, cont=True, contn=days)
	if not g.ok or g.utcs is None:
		return None
	tt = (g.bars[0] - g.bars[5]) / g.unit
	k = int(np.searchsorted(g.utcs, end - 1, "right")) - 1	# the candle of the end
	if k < 0:
		return None
	t1 = tt[k] + g.cw
	t0 = max(g.lim[0], t1 - hours)
	on = (tt + g.cw > t0) & (tt < t1)
	wall, o, h, l, c, zero = g.bars
	hi, lo = float(h[on].max()), float(l[on].min())
	if trade is not None:	# its prices, when it is in view
		ts = [trade.get("at"), trade.get("exitat")]
		if any(x is not None and t0 <= g.tx(x / 1000) <= t1 for x in ts):
			ps = [trade.get(x) for x in ("price", "exitprice", "sl", "tp")]
			ps = [p for p in ps if p is not None]
			hi, lo = max([hi] + ps), min([lo] + ps)
	pad = (hi - lo) * 0.06 or 1
	return ("d", d), (hi + pad, lo - pad, t0, t1 + ROOM * (t1 - t0))
