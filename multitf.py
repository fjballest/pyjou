#
# The multi time frame view of the data: six charts of the same moment, as
# a TradingView layout of six panes. m15 and m1 take the middle, large,
# one over the other; h4 and h1 are stacked on the left and m5 and m3 on
# the right. Each chart ends at the same time (the "now" of the view: the
# exit of a trade shown, the cut of the indicators, or the last candle of
# the day) and shows as much before it as suits its time frame, with some
# room to the right. View ▸ Multi-TF shows it in the data view, and
# RoadBook asks for it to make the captures of the trades it imports.
#
import numpy as np

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen

import m15
import dataview
from dataview import Geom, paintchart

# (time frame in minutes, hours shown before the end, trading days loaded
# before it), by column (left, middle, right), top to bottom
LAYOUT = [
	[(240, 240, 12), (60, 72, 4)],
	[(15, 30, 2), (1, 3.5, 1)],
	[(5, 7, 1), (3, 3.5, 1)],
]
COLS = (0.22, 0.56, 0.22)	# the widths of the columns, as shares of the whole
ROOM = 0.12			# of the times shown, the room right of the last candle
SIZE = (3300, 1150)		# the size of a capture, pixels
FRAME = QColor(120, 123, 134)

def tfs():
	"""the time frames of the layout, in its order"""
	return [tf for col in LAYOUT for tf, _, _ in col]

def cells(W, H):
	"""[(tf, hours, days, QRectF)] of the charts of a W×H image"""
	out = []
	x = 0.0
	for k, col in enumerate(LAYOUT):
		w = W * COLS[k] if k < len(LAYOUT) - 1 else W - x
		h = H / len(col)
		for j, (tf, hours, days) in enumerate(col):
			out.append((tf, hours, days, QRectF(x, j * h, w, h)))
		x += w
	return out

def dayend(data, d):
	"""the UTC time (s) where the last candle of trading day d ends, or None"""
	g = Geom(data, "d", d, 15)
	return g.lastend() if g.ok else None

def geom(data, low, tf, hours, days, end, rect, trade=None):
	"""the Geom of the chart of tf in rect, its candles up to UTC time end
	(those after it are not shown) and hours before it; None without
	candles. trade, a trade shown ({at, exitat, price, exitprice, sl,
	tp}), keeps its prices in view"""
	if tf < 15 and (low is None or tf % low.tf):
		return None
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
	view = (hi + pad, lo - pad, t0, t1)
	g = Geom(data, "d", d, tf, low if tf < 15 else None, view, ROOM * (t1 - t0), None, True, days)
	g.W, g.H = int(rect.width()), int(rect.height())
	g.pw, g.ph = g.W - g.L - g.R, g.H - g.T - g.B
	g.cut = end
	return g

def render(data, low, end, size=SIZE, path=None, news=None, overlay=None, trade=None):
	"""the multi time frame image (QImage) of the charts up to UTC time
	end, of size (W, H), saved at path when given. low is the data of the
	lowest time frame under m15 (or None: those charts are left empty),
	overlay(geom, tf) a painter(p, g) for a chart (the indicators and the
	trade), or None; trade as for geom. Returns (image, [(tf, Geom or
	None, rect)])"""
	W, H = size
	img = QImage(W, H, QImage.Format.Format_RGB32)
	img.fill(QColor("white"))
	p = QPainter(img)
	out = []
	for tf, hours, days, r in cells(W, H):
		g = geom(data, low, tf, hours, days, end, r, trade)
		out.append((tf, g, r))
		p.save()
		p.translate(r.topLeft())
		p.setClipRect(QRectF(0, 0, r.width(), r.height()))
		if g is None:
			f = QFont()
			f.setPixelSize(18)
			p.setFont(f)
			p.setPen(FRAME)
			p.drawText(QRectF(0, 0, r.width(), r.height()), Qt.AlignmentFlag.AlignCenter,
				f"{m15.tfname(tf)}: no data" + ("" if tf >= 15 else " (File ▸ Import Data… with m1 candles)"))
		else:
			ov = overlay(g, tf) if overlay is not None else None
			was = dataview.SHOWSESSIONS
			dataview.SHOWSESSIONS = was and tf < 60	# too small to tell in h1 and h4
			try:
				paintchart(p, g, data, "d", g.d, tf, False, news, overlay=ov, grips=False)
			finally:
				dataview.SHOWSESSIONS = was
			at = g.X(g.tx(end))	# now
			p.setPen(QPen(QColor(37, 125, 224, 140), 1, Qt.PenStyle.DashLine))
			p.drawLine(QPointF(at, g.T), QPointF(at, g.T + g.ph))
		p.restore()
	p.setPen(QPen(FRAME, 2))
	for _, _, r in out:
		p.drawRect(r.adjusted(1, 1, -1, -1))
	p.end()
	if path:
		img.save(path)
	return img, out
