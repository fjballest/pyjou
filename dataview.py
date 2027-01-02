#
# the data view: the weeks and days of the m15 data (m15.py) in a list,
# each with its profile, and a chart of the one picked drawn from the
# candles, with its sessions and its profile, shown in the window's image
# view instead of a capture.
#
import copy
import math
import os
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from PySide6.QtCore import QByteArray, QEvent, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
	QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPalette, QPen, QPolygonF
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
	QGraphicsPixmapItem, QStyleOptionGraphicsItem, QCheckBox, QHBoxLayout, QLabel, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QToolButton, QToolTip, QTreeWidget, QApplication, QLineEdit,
	QTreeWidgetItem, QVBoxLayout, QWidget, QMenu
)

import numpy as np

import m15
from journal import weekmonth
from rail import withrail
from util import look, phosphor
from util.drawing import extendside, fromdict, labelfont

EPOCH1 = date(1970, 1, 1).toordinal()

KEYROLE = Qt.ItemDataRole.UserRole + 10	# ("w" or "d", date) of a row

# the look of the candles, as DayJournal ▸ Settings sets it (settingswin.CANDLELOOK); these are its defaults
UP, DOWN = QColor("#2b9a4d"), QColor("#636363")	# the bodies: green up, grey down
EDGECOLOR, WICKCOLOR = QColor("black"), QColor("black")	# the bodies' edges and the wicks
EDGE = 1.0	# the width of the bodies' edges (pixels of the chart), 0 for none
WICK = 3.0	# the width of the candles' wicks
THINWICK = 3	# a thin candle's wick is at most its body over this
FRAME = True	# a thin line around the plot, drawn by ChartItem, so its edges are seen
MINEDGED = 4.0	# bodies narrower than this (pixels) have no edge, all fill
FRAMECOLOR = QColor("black")
EDGEBAND = 70	# pixels of the window by the edges of the plot where a scroll scales its axes

def edgebands(g, s):
	"""the widths (bx, by), in the chart's pixels, of the bands by the left
	and right, and top and bottom, edges of the plot of g where a scroll
	scales the prices or the times, when the window shows it at scale s"""
	return min(EDGEBAND / s, g.pw / 5), min(EDGEBAND / s, g.ph / 5)
PROFCOLOR = QColor("#26c6da")
NEWSCOLOR = QColor("#ff9800")	# the lines of the news releases
ROLLCOLOR = QColor("#7e57c2")	# the mark of a change of contract
DAYLINE = QColor(41, 100, 249)	# the days' and the week's lines, as in the week captures

DATEFMT = "%y-%m-%d"	# the dates of titles and of the crosshair: 26-12-30

def datetext(d, weekday=True):
	"""date d as titles and the crosshair say it: Wed 26-12-30"""
	return f"{d:%a} {d:{DATEFMT}}" if weekday else f"{d:{DATEFMT}}"

def trange(kind):
	"""the times a chart or profile of kind spans: hours of a day, days of a week"""
	return (m15.DAYSTART, m15.DAYEND) if kind == "d" else (-0.25, 4 + 17/24)

def nicestep(span, n):
	"""a round step to cut span in about n parts"""
	raw = span / max(1, n)
	p = 10 ** len(str(int(raw))) / 10 if raw >= 1 else 1
	for k in (1, 2, 2.5, 5, 10):
		if raw <= k * p:
			return k * p
	return 10 * p

SHOWSESSIONS = True	# the session rectangles of the days are drawn (View ▸ Session Rectangles)
SHOWPROFILE = True	# the profile lines are drawn, with the drawings (View ▸ Profile Lines)
MINW, MAXW = 1000, 4000	# the widths a chart can take to fill its window
MAXMARGIN = 0.25	# of the times shown, at most, kept right of the last candle for what indicators draw there
CONTN = {"d": 2, "w": 1}	# the days or weeks each way a continuous view has around its own
WEEKPER = 5	# the t (days) from one week to the next in the continuous view: no weekend gap
NIGHTCANDLES = 2	# the candles' width at most the times the market is closed (17:00 to 18:00, early closes) are drawn
CLOSEDHOURS = 1	# hours with no candles between two that are drawn so, as the market was closed
GAPCOLOR = QColor(235, 237, 240)	# the band over that hour, squeezed
SQUEEZEFIT = 40	# the halvings that find where a view starts for a time to be drawn so far across (see startat)
MAXSHARE = 0.6	# of the chart's width, at most, the margin set by hand (see marginshare)
FOLLOWSLOPE = 1 / 3	# a move in time with less of a move in price than this (as shares of the view) takes the prices along
LASTPAD = 0.04	# the share of the chart's height kept above and below the candles (see lastview, fitview)
SPANPX = 4	# the pixels a candle takes at least in the times the span button shows (see spanview)
SESSIONPARTS = ((-6, -1), (-1, 7), (7, 17))	# hours of a session from its day's midnight: evening, night and London, New York
ROLLSIZE = 15	# the side of the mark of a change of contract, pixels
GRIP = 11	# half the width of the margin's grip on the time axis, pixels

def marginof(share, span):
	"""the margin (in t) that takes share of the width of a chart whose
	times before it take span (in t, as drawn: see Geom.drawnspan)"""
	share = min(max(float(share), 0.0), MAXSHARE)
	return share * span / (1 - share)

def gripx(g):
	"""where the margin's grip is: x of the last time shown before the margin"""
	return g.X(g.vt1)

def squeezed(t, cuts):
	"""t less what the times cuts [(t0, t1, width)] before it lose of
	theirs, drawn width wide: where it is drawn (see Geom.squeezes); a
	number or an array"""
	if isinstance(t, (np.ndarray, list, tuple)):
		v = t
		for a, b, w in cuts:
			v = v - (np.clip(t, a, b) - a) * (1 - w / (b - a))
		return v
	v = t	# one number, as most are: no numpy, it costs much more on one (see paintchart)
	for a, b, w in cuts:	# sorted
		if t <= a:
			break
		v -= (min(t, b) - a) * (1 - w / (b - a))
	return v

def joinedtimes(spans):
	"""the times spans [(t0, t1)] as sorted ones apart, those that
	overlap or touch joined"""
	out = []
	for a, b in sorted(spans):
		if out and a <= out[-1][1] + 1e-9:
			out[-1] = (out[-1][0], max(out[-1][1], b))
		else:
			out.append((a, b))
	return out

def unsqueezed(v, cuts):
	"""the t drawn at v (see squeezed): the end of a time hidden there"""
	for a, b, w in cuts:
		if v < a:
			break
		if v < a + w:
			return a + (v - a) * (b - a) / w
		v += b - a - w
	return v

def perioddate(g, t):
	"""the date of the candle at t of chart g of days, weeks or months, as
	the crosshair says it: Mon 24-10-14, Wk 24-10-14, 24-10"""
	n = len(g.starts)
	if not n:
		return ""
	k = int(min(max(t // 1, 0), n - 1))
	s = int(g.starts[k]) + 7 * 3600	# into its first trading day, New York's
	d = datetime.fromtimestamp(s, ZoneInfo("America/New_York")).date()
	if g.tf == m15.MONTHLY:
		return f"{d:%y-%m}"
	if g.tf == m15.WEEKLY:
		return "Wk " + datetext(d - timedelta(days=d.weekday()), False)
	return datetext(d)

def firstday(g):
	"""the first trading day of the candles shown in chart g of days, weeks
	or months, or None"""
	n = len(g.starts)
	if not g.periods or not n:
		return None
	k = int(min(max(np.ceil(g.t0 - 1e-9), 0), n - 1))	# the first candle in view
	s = int(g.starts[k]) + 7 * 3600
	return datetime.fromtimestamp(s, ZoneInfo("America/New_York")).date()

def title(data, kind, d, tf=15):
	"""the title of the chart of day or week d (kind) in tf; its time frame
	is the key after it (see painttfkey)"""
	if kind == "h":
		first, last = data.first(), data.last()
		tf = tf if tf in m15.PERIODS else m15.WEEKLY
		if not first:
			return data.symbol
		return f"{data.symbol} · all the data, {datetext(first, False)} – {datetext(last, False)}"
	if tf in m15.PERIODS:
		end = d + timedelta(days=4) if kind == "w" else d
		return f"{data.symbol} · to {datetext(end)}"
	if kind == "w":
		return f"{data.symbol} · Week {weektext(d)}"
	return f"{data.symbol} · {datetext(d)}"

def weektext(d):
	"""the week of Monday d as titles say it: by its first day, 26-12-07"""
	return datetext(d, False)

def source(data, low, tf):
	"""the data a chart in tf is made from: the lower time frame low when tf is under m15"""
	return low if m15.needslow(tf) and low is not None and tf % low.tf == 0 else data

class Geom:
	"""where the chart of day or week d in time frame tf puts times and
	prices: the same size in every time frame (the lower ones are seen
	zooming in, on the image or its time axis)"""
	def __init__(self, data, kind, d, tf=15, low=None, view=None, margin=0, width=None, cont=False, contn=None, height=None):
		"""view, when given, is the (top, bottom, t0, t1) shown instead of
		the whole day or week (see zoomed); margin, in t, is room right of
		t1 for what indicators draw past the last candle: t1 moves right
		by it, and the candles, profile and sessions end at vt1. width, in
		pixels, makes the chart that wide (to fill a window) instead of
		its own width (what drawings are kept in: see mapped). cont, for
		the continuous view, adds the candles of the days or weeks around
		it, CONTN each way, right before and after its own (see segs), so
		the view can move on over them; contn, how many each way instead
		of CONTN's; height, in pixels, makes it that tall instead of its own
		height (and lets it be narrower, for a pane of the multi-TF view)"""
		if kind == "h" and tf not in m15.PERIODS:	# all the data: in candles of days, weeks or months
			tf = m15.WEEKLY
		self.kind, self.d, self.tf = kind, d, tf
		self.contn = contn or CONTN.get(kind, 1)
		self.segs = []	# with cont: [(k, date, shift)], the k-th day or week from d, its candles' wall times moved by shift (s)
		self.periods = tf in m15.PERIODS	# candles of days, weeks or months, up to d: t counts them
		window = None	# with cont, or kind "h": all the candles, and the part shown at first
		if self.periods:
			if (cont or kind == "h") and data.last() is not None:	# all of them, to scroll over
				st, o, h, l, c, en = data.periodbars("d", data.last(), tf, n=len(data))
				if kind != "h":	# at first, as many as a page shows, up to the one of d
					end = m15.dayend(np.array([m15.Data.dayn(d) + (4 if kind == "w" else 0)]))[0]
					k = int(np.searchsorted(st, end, "left"))	# those starting before d's end
					window = (max(0, k - m15.PERIODS[tf]), k)
					self.ownlast = k - 1
			else:
				st, o, h, l, c, en = data.periodbars(kind, d, tf)
			self.starts, self.ends = st, en	# UTC seconds
			self.bars = (np.arange(len(st), dtype=float), o, h, l, c, 0)
			self.unit, self.cw = 1, 1
		else:
			src = source(data, low, tf)
			self.bars = src.bars(kind, d, tf)
			self.unit = 3600 if kind == "d" else 86400
			self.cw = tf * 60 / self.unit	# a candle's width in t
		own = self.bars
		if not hasattr(self, "ownlast"):	# the last candle of its own day, week or period
			self.ownlast = len(own[0]) - 1
		self.utcs = None	# the UTC starts of the candles, when their wall times were moved
		if cont and not self.periods and len(own[0]):
			self.addsegs(data, src, own)
		wall, o, h, l, c, zero = own
		self.ok = len(wall) > 0
		self.W, self.H = (2000, 1000) if self.periods else (1800, 1000) if kind == "d" else (2400, 1100)
		self.W0, self.H0 = self.W, self.H	# its own size
		if width:
			self.W = int(min(max(int(width), MINW if not height else 300), MAXW))
		if height:
			self.H = int(min(max(int(height), 300), 2000))
		self.L, self.R, self.T, self.B = PLOTMARGINS
		self.pw, self.ph = self.W - self.L - self.R, self.H - self.T - self.B
		self.t0, self.t1 = (-0.5, len(wall) + 2.5) if self.periods else trange(kind)
		self.lim = (self.t0, self.t1)	# the times the view can move over
		if self.segs:
			r0, r1 = trange(kind)
			ks = [k for k, _, _ in self.segs]
			self.lim = (r0 + min(ks) * self.per(), r1 + max(ks) * self.per())
		if window is not None and window[1] > window[0]:
			a, b = window
			self.t0, self.t1 = a - 0.5, b + 2.5
			h, l = h[a:b], l[a:b]
		hi, lo = (float(h.max()), float(l.min())) if self.ok else (1, 0)
		pad = (hi - lo) * 0.04 or 1
		self.top, self.bot = hi + pad, lo - pad
		self.whole = (self.top, self.bot, self.t0, self.t1)
		if view:
			self.top, self.bot, self.t0, self.t1 = view
		self.margin = 0
		self.vt1 = self.t1
		self.cut = None	# the UTC time (s) the indicators run up to, set by hand (None: the last candle shown)
		self.hides = []	# the times not drawn, as cut out of the chart: [(t0, t1)], sorted and apart (see shown)
		self.gaps = []	# the times drawn narrower: [(t0, t1, width in t)], sorted and apart (see squeezenights)
		if margin > 0:
			self.margin = min(float(margin), marginof(MAXSHARE, self.t1 - self.t0))
			self.t1 = self.vt1 + self.margin

	def squeezenights(self):
		"""draw the times the market is closed NIGHTCANDLES candles wide at
		most: the hour from 17:00 to 18:00 between two trading days, and
		any other CLOSEDHOURS or more with no candles between two of them
		(an early close, a holiday); only on screen, as drawings are kept
		on the whole chart without it"""
		if self.periods or self.kind not in ("d", "w"):
			return
		hour = 1 if self.kind == "d" else 1 / 24	# t an hour
		ks = sorted(k for k, _, _ in self.segs) or [0]
		days = [k * 24 for k in ks] if self.kind == "d" else [k * WEEKPER + j for k in ks for j in range(5)]
		a, b = m15.DAYEND * hour, (m15.DAYSTART + 24) * hour	# 17:00 and 18:00 from a day's start
		nights = [(n + a, n + b) for n in days[:-1]]
		keep = NIGHTCANDLES * self.cw
		closed = joinedtimes(nights + self.closedtimes(CLOSEDHOURS * hour))
		self.gaps = [(a, b, keep) for a, b in closed if b - a > keep]
		if self.margin > 0:	# as wide as asked for, a night in it or not
			self.margin = min(self.margin, marginof(MAXSHARE, self.drawnspan()))
			self.t1 = self.unshown(self.shown(self.vt1) + self.margin)

	def closedtimes(self, least):
		"""the times, least long or more (in t), from the end of a candle
		to the start of the next one: [(t0, t1)]"""
		wall, zero = self.bars[0], self.bars[5]
		if len(wall) < 2:
			return []
		t = (wall - zero) / self.unit
		ends = t[:-1] + self.cw
		i = np.flatnonzero(t[1:] - ends >= least - 1e-9)
		return list(zip(ends[i].tolist(), t[1:][i].tolist()))

	def startat(self, t, fx, full):
		"""the start of a view full long (in t) where time t is drawn fx
		across it: t - fx * full, or, with times squeezed in it, where
		it is so as drawn"""
		if not self.squeezes() or not 0 <= fx <= 1:
			return t - fx * full
		lo, hi = t - full, t	# how far across t is falls as the start moves right: halve till it is fx
		st = self.shown(t)
		for _ in range(SQUEEZEFIT):
			t0 = (lo + hi) / 2
			s0 = self.shown(t0)
			if st - s0 > fx * (self.shown(t0 + full) - s0):
				lo = t0
			else:
				hi = t0
		return (lo + hi) / 2

	def drawnby(self, dv):
		"""the dt that moves the view dv as drawn (in t): over a squeezed
		night as fast as over the candles"""
		return self.unshown(self.shown(self.t0) + dv) - self.t0

	def drawnspan(self):
		"""the t from t0 to vt1 as drawn: less the times hidden or squeezed"""
		return self.shown(self.vt1) - self.shown(self.t0)

	def per(self):
		"""the t from one day or week to the next in the continuous view: a
		day, or the five days of a week, with no gaps for nights or
		weekends (the next one's Sunday evening right after a Friday)"""
		return 24 if self.kind == "d" else WEEKPER

	def addsegs(self, data, src, own):
		"""put the candles of the days or weeks around d next to its own"""
		ns = getattr(data, "_daynos", None)
		if ns is None or len(ns) != getattr(data, "_daynosof", -1):
			ns = np.unique(data.dayno)
			ns = ns[(ns + 3) % 7 < 5]	# Monday to Friday
			data._daynos, data._daynosof = ns, len(ns)
		n = m15.Data.dayn(self.d)
		if self.kind == "w":
			ns = np.unique(ns - (ns + 3) % 7)	# their Mondays
		i = int(np.searchsorted(ns, n))
		zero = own[5]
		parts = []
		n = self.contn
		for k in range(-n, n + 1):
			if not 0 <= i + k < len(ns):
				continue
			dd = self.d if k == 0 else m15.Data.daydate(int(ns[i + k]))
			b = own if k == 0 else src.bars(self.kind, dd, self.tf)
			if not len(b[0]):
				continue
			if k == 0:
				self.ownlast = sum(len(bb[0]) for bb, _ in parts) + len(own[0]) - 1
			shift = k * self.per() * self.unit - (b[5] - zero)
			self.segs.append((k, dd, int(shift)))
			parts.append((b, shift))
		walls = np.concatenate([b[0] + sh for b, sh in parts])
		realwall = np.concatenate([b[0] for b, sh in parts])
		self.shifts = walls - realwall
		self.utcs = (realwall - m15.nyoffsets(realwall + 5 * 3600)).astype(np.int64)
		self.bars = (walls, *(np.concatenate([b[j] for b, _ in parts]) for j in range(1, 5)), zero)
		self.ownbars = own

	def segof(self, t):
		"""the segment (k, date, shift) of time t of a continuous view"""
		r0 = trange(self.kind)[0]
		k = int((t - r0) // self.per())
		best = min(self.segs, key=lambda sg: abs(sg[0] - k))
		return best

	def dayat(self, t):
		"""the date of time t of a week's chart, in the week around it of a
		continuous view"""
		d, k = self.d, 0
		if self.segs:
			k, d, _ = self.segof(t)
		return d + timedelta(days=int((t - k * self.per()) // 1))

	def view(self):
		"""the prices and times shown: None for the whole day or week"""
		v = (self.top, self.bot, self.t0, self.vt1)
		return None if v == self.whole else v

	def mapped(self):
		"""whether its points aren't those of the whole day or week"""
		return (self.view() is not None or self.margin > 0 or self.W != self.W0 or self.H != self.H0
			or bool(self.hides) or bool(self.gaps))

	def when(self, x, y):
		"""the time (hours since day 1, New York clock) and price at point x, y"""
		return self.hoursat(self.t(x)), self.price(y)

	def hoursat(self, t):
		"""the time (see when) at t"""
		if self.periods:
			s = self.utc(t)
			return EPOCH1 * 24 + (s + m15.nyoffset(s)) / 3600
		d = self.d
		if self.segs:
			k, d, _ = self.segof(t)
			t -= k * self.per()
		return d.toordinal() * 24 + (t if self.kind == "d" else t * 24)

	def utcat(self, t):
		"""the UTC time (s) at t: the inverse of tx"""
		return int(round(self.utcof(t)))

	def utcof(self, t):
		"""the UTC time (s) at t, not rounded"""
		if self.periods:
			return self.utc(t)
		shift = self.segof(t)[2] if self.segs else 0
		wall = self.bars[5] + t * self.unit - shift
		return float(wall - m15.nyoffset(wall + 5 * 3600))

	def utc(self, t):
		"""the UTC time (s) at t of a chart of periods"""
		n = len(self.starts)
		k = int(min(max(t // 1, 0), n - 1))
		return int(self.starts[k] + (t - k) * (self.ends[k] - self.starts[k]))

	def tx(self, s):
		"""the t of UTC time s (seconds), where candles start at their time"""
		if not self.periods:
			if self.segs:	# in the segment of the candles around s
				i = int(np.searchsorted(self.utcs, s, "right")) - 1
				i = min(max(i, 0), len(self.utcs) - 1)
				shift = self.shifts[i]
				return (s + m15.nyoffset(s) + shift - self.bars[5]) / self.unit
			return (s + m15.nyoffset(s) - self.bars[5]) / self.unit
		st, en = self.starts, self.ends
		n = len(st)
		if not n:
			return 0
		k = int(np.searchsorted(st, s, "right")) - 1
		if k < 0:
			return (s - st[0]) / max(1, en[0] - st[0])
		if k == n - 1 and s >= en[-1]:	# past the last: a period a candle
			return k + 1 + (s - en[-1]) / {m15.DAILY: 86400, m15.WEEKLY: 7 * 86400}.get(self.tf, 30.4 * 86400)
		return k + min(1.0, (s - st[k]) / max(1, en[k] - st[k]))

	def candlet(self, s):
		"""the t of the middle of the candle UTC time s is in (where a line
		at it is drawn on the candle), else that of s"""
		t = self.tx(s)
		if self.periods or not len(self.bars[0]):
			return t
		tt = (self.bars[0] - self.bars[5]) / self.unit
		k = int(np.searchsorted(tt, t + 1e-9, "right")) - 1
		if 0 <= k and t < tt[k] + self.cw:
			return float(tt[k] + self.cw / 2)
		return t

	def roomx(self):
		"""the x where the room right of the last candle in view starts (the
		margin, or the chart past its data, scrolled back), the plot's right
		edge when candles go on to it"""
		right = min(self.L + self.pw, self.X(self.vt1))	# the margin: no candles drawn past vt1
		n = self.shownbars()
		t = (self.bars[0][:n] - self.bars[5]) / self.unit
		k = int(np.searchsorted(t, self.vt1, "left")) - 1
		if k < 0:
			return right
		return min(right, self.X(float(t[k]) + self.cw))

	def lastend(self):
		"""the UTC time (s) where the last candle shown ends, or None"""
		wall = self.bars[0]
		if not len(wall):
			return None
		t = (wall - self.bars[5]) / self.unit
		k = int(np.searchsorted(t, self.vt1, "left")) - 1	# the last starting before the right edge
		return self.endof(k) if k >= 0 else None

	def endof(self, k):
		"""the UTC time (s) where candle k ends"""
		wall = self.bars[0]
		if self.periods:
			return int(self.ends[k])
		if self.utcs is not None:
			return int(self.utcs[k]) + self.tf * 60
		start = int(wall[k])
		return start - m15.nyoffset(start + 5 * 3600) + self.tf * 60

	def shownbars(self):
		"""how many of the candles are drawn: all, or those before the now
		of the multi-TF view (upto)"""
		n = len(self.bars[0])
		upto = getattr(self, "upto", None)
		if upto is not None and self.utcs is not None:
			n = int(np.searchsorted(self.utcs, upto, "left"))
		return n

	def barat(self, x):
		"""the index of the candle drawn at x (within half a candle of it), or None"""
		n = self.shownbars()
		if not n:
			return None
		tt = (self.bars[0][:n] - self.bars[5]) / self.unit
		t = self.t(x)
		k = int(np.searchsorted(tt, t, "right")) - 1
		if 0 <= k < n and t < tt[k] + self.cw:
			return k
		return None

	def middleat(self, x):
		"""the x of the middle of the candle drawn at x, None with none there"""
		k = self.barat(x)
		if k is None:
			return None
		return self.X(float(self.bars[0][k] - self.bars[5]) / self.unit + self.cw / 2)

	def snap(self, x, y, low=None):
		"""(x, y) of the open, high, low or close nearest to y of the candle
		drawn nearest to x, for the magnet of the drawings; None with no
		candle within a candle's width of x, or x out of the plot. x is
		the middle of the candle, or, given the data of a lower time frame
		low, that of its first candle making that price (see finest), so
		the point is there on the charts of that time frame too"""
		n = self.shownbars()
		if not n or not self.ok or not self.L <= x <= self.L + self.pw:
			return None
		mid = (self.bars[0][:n] - self.bars[5]) / self.unit + self.cw / 2
		t = self.t(x)
		k = int(np.argmin(np.abs(mid - t)))
		if abs(mid[k] - t) > self.cw:
			return None
		prices = self.ohlc(k)
		which = min(range(4), key=lambda i: abs(self.Y(prices[i]) - y))
		at = self.finest(k, which, low)
		x = self.X(self.tx(at)) if at is not None else self.X(float(mid[k]))
		return (x, self.Y(prices[which]))

	def finest(self, k, which, low):
		"""the UTC time (s) of the middle of the first candle of data low
		in candle k making its open, high, low or close (which: 0 to 3):
		its first, the first at its highest, its lowest, its last. None
		with no such data, of a time frame not lower"""
		if low is None or self.periods or low.tf >= self.tf or not len(low):
			return None
		u0 = self.barutc(k)
		i, j = np.searchsorted(low.t, [u0, u0 + self.tf * 60], "left")
		if j <= i:
			return None
		m = (0, int(np.argmax(low.h[i:j])), int(np.argmin(low.l[i:j])), j - i - 1)[which]
		return int(low.t[i + m]) + low.tf * 30

	def barof(self, s):
		"""the index of the candle drawn that UTC time s (seconds) is in, or
		None"""
		n = self.shownbars()
		if not n or self.periods:
			return None
		tt = (self.bars[0][:n] - self.bars[5]) / self.unit
		t = self.tx(s)
		k = int(np.searchsorted(tt, t + 1e-9, "right")) - 1
		if 0 <= k and t < tt[k] + self.cw:
			return k
		return None

	def swingat(self, s, price, bodies=False):
		"""whether price at UTC time s is a swing of this chart: "high" when
		the highest candle of that one and the SWINGSIDE each side of it
		(a point put a candle off still finds it) is a swing high, its high
		not under those of the SWINGSIDE candles each side of it, and price
		is at that high (see SWINGNEAR); "low" the same way down, else None.
		With bodies, the same by the tops and bottoms of the candles'
		bodies (as fibs of a PO3 are drawn), not their wicks. Candles not
		there yet (the last ones of a day going on) don't count against it"""
		k = self.barof(s)
		if k is None:
			return None
		n = self.shownbars()
		o, h, l, c = (self.bars[j][:n] for j in (1, 2, 3, 4))
		hi, lo = (np.maximum(o, c), np.minimum(o, c)) if bodies else (h, l)
		def around(j):
			return slice(max(0, j - SWINGSIDE), min(n, j + SWINGSIDE + 1))
		near = around(k)
		top = near.start + int(np.argmax(hi[near]))
		if hi[top] >= hi[around(top)].max() and abs(price - hi[top]) <= SWINGNEAR * (h[top] - l[top]) + 1e-9 * abs(price):
			return "high"
		bot = near.start + int(np.argmin(lo[near]))
		if lo[bot] <= lo[around(bot)].min() and abs(price - lo[bot]) <= SWINGNEAR * (h[bot] - l[bot]) + 1e-9 * abs(price):
			return "low"
		return None

	def candleprices(self, u0, u1):
		"""the opens, highs, lows and closes of the candles drawn from UTC
		time u0 (the one it is in too) to u1 (s, inf: to the last one),
		as one array"""
		n = self.shownbars()
		if not n or self.periods:
			return np.zeros(0)
		tt = (self.bars[0][:n] - self.bars[5]) / self.unit
		a = max(0, int(np.searchsorted(tt, self.tx(u0), "right")) - 1)
		b = n if math.isinf(u1) else int(np.searchsorted(tt, self.tx(u1), "right"))
		return np.concatenate([self.bars[j][a:b] for j in (1, 2, 3, 4)])

	def pricesin(self, t0, t1):
		"""(top, bottom) that show the candles between times t0 and t1, with
		some room; None with none there"""
		n = self.shownbars()	# those drawn: a pane's end at its now
		wall, o, h, l, c, zero = self.bars
		tt = (wall[:n] - zero) / self.unit
		on = (tt + self.cw > t0) & (tt < t1)
		h, l = h[:n], l[:n]
		if not on.any():
			return None
		hi, lo = float(h[on].max()), float(l[on].min())
		pad = (hi - lo) * 0.04 or 1
		return hi + pad, lo - pad

	def lastbar(self):
		"""the index of the last candle drawn in view, or None"""
		n = self.shownbars()
		if not n:
			return None
		tt = (self.bars[0][:n] - self.bars[5]) / self.unit
		k = int(np.searchsorted(tt, self.vt1, "left")) - 1
		return k if k >= 0 and tt[k] + self.cw > self.t0 else None

	def barutc(self, k):
		"""the UTC time (s) candle k starts at"""
		if self.periods:
			return int(self.starts[k])
		if self.utcs is not None:
			return int(self.utcs[k])
		wall = int(self.bars[0][k])
		return wall - m15.nyoffset(wall + 5 * 3600)

	def barspan(self, k):
		"""the UTC times (s) candle k starts and ends at"""
		if self.periods:
			return int(self.starts[k]), int(self.ends[k])
		s = self.barutc(k)
		return s, s + int(self.tf) * 60

	def spanrect(self, s0, s1):
		"""the part of the plot (x, y, w, h) the UTC times s0 to s1 are
		drawn on, None when out of it"""
		x0 = max(self.X(self.tx(s0)), self.L)
		x1 = min(self.X(self.tx(s1)), self.L + self.pw)
		if x1 <= x0:
			return None
		return x0, self.T, x1 - x0, self.ph

	def ohlc(self, k):
		"""(open, high, low, close) of candle k"""
		return tuple(float(self.bars[j][k]) for j in (1, 2, 3, 4))

	def tat(self, hours):
		"""the t of time hours (see when), whether in view or not; None out
		of the days or weeks of the chart"""
		if self.periods:
			wall = (hours - EPOCH1 * 24) * 3600
			return self.tx(wall - m15.nyoffset(wall + 5 * 3600))
		r0, r1 = trange(self.kind)
		for k, d, _ in (self.segs or [(0, self.d, 0)]):
			u = hours - d.toordinal() * 24
			if self.kind == "w":
				u /= 24
			if r0 <= u <= r1:
				return u + k * self.per()
		return None

	def tof(self, hours):
		"""the t of time hours as tat, or, for a time with none (a closed
		hour, a weekend), the t at the edge of that closed time; None out
		of the times the view can move over (lim)"""
		t = self.tat(hours)
		if t is not None or self.periods:
			return t
		a, b = self.lim
		if not self.hoursat(a) <= hours <= self.hoursat(b):
			return None
		for _ in range(40):	# hoursat grows with t
			m = (a + b) / 2
			if self.hoursat(m) < hours:
				a = m
			else:
				b = m
		return b

	def where(self, hours, price):
		"""the point of time hours (see when) and price, or None off the chart"""
		if self.periods:
			wall = (hours - EPOCH1 * 24) * 3600
			t = self.tx(wall - m15.nyoffset(wall + 5 * 3600))
			if not self.t0 <= t <= self.t1:
				return None
			return self.X(t), self.Y(price)
		t = None
		for k, d, _ in (self.segs or [(0, self.d, 0)]):
			u = hours - d.toordinal() * 24
			if self.kind == "w":
				u /= 24
			r0, r1 = trange(self.kind)
			if r0 <= u <= r1 or not self.segs:
				t = u + k * self.per()
				break
		if t is None or not self.t0 <= t <= self.t1:
			return None
		return self.X(t), self.Y(price)

	def inlim(self, v):
		"""view v (see view) cut to the times the chart can move over (lim),
		its prices fit to the candles left: a view kept from the continuous
		view, shown in pages. None when none are left"""
		top, bot, t0, t1 = v
		a, b = max(t0, self.lim[0]), min(t1, self.lim[1])
		if (a, b) == (t0, t1):
			return v
		if b <= a:
			return None
		p = self.pricesin(a, b)
		return None if p is None else (*p, a, b)

	def unzoomed(self):
		"""this geometry for the whole day or week"""
		g = copy.copy(self)
		g.top, g.bot, g.t0, g.t1 = self.whole
		g.vt1, g.margin = g.t1, 0
		g.W, g.H = g.W0, g.H0
		g.hides, g.gaps = [], []
		g.pw, g.ph = g.W - g.L - g.R, g.H - g.T - g.B
		return g

	def zoomed(self, axis, at, factor):
		"""the view with the prices (axis "p") or the times ("t") scaled by
		factor around at, a price or a time: under 1 shows less of them"""
		top, bot, t0, t1 = self.top, self.bot, self.t0, self.vt1
		if axis == "p":
			span = (top - bot) * factor
			if span < 1 or span > 20 * (self.whole[0] - self.whole[1]):
				return self.view()
			k = (top - at) / (top - bot)
			top = at + k * span
			bot = top - span
		else:
			span = (t1 - t0) * factor
			w0, w1 = self.lim
			least = 10 if self.periods else (0.5 if self.kind == "d" else 2 / 24)	# ten candles, half an hour, two hours
			span = max(least, min(span, w1 - w0))
			k = (self.shown(at) - self.shown(t0)) / (self.shown(t1) - self.shown(t0))	# as far across as drawn
			t0 = self.startat(at, k, span)
			t0 = min(max(t0, w0), w1 - span)
			t1 = t0 + span
		v = (top, bot, t0, t1)
		return None if all(abs(a - b) < 1e-9 for a, b in zip(v, self.whole)) else v

	def zoomedat(self, at, price, factor):
		"""the view scaled by factor on both axes around time at and price"""
		v = self.zoomed("t", at, factor)
		g = copy.copy(self)
		g.top, g.bot, g.t0, g.vt1 = v or self.whole
		return g.zoomed("p", price, factor)

	def lastview(self):
		"""the view moved, at the same scale, to end at the last candle of
		its own day, week or period (or of the multi-TF view's now), its
		prices on the last candles that fit: None with no candles, or when
		it shows them so already"""
		k = min(self.ownlast, self.shownbars() - 1)
		if k < 0:
			return None
		wall, o, h, l, c, zero = self.bars
		tt = (wall - zero) / self.unit
		span = self.vt1 - self.t0
		w0, w1 = self.lim
		t1 = max(float(tt[k]) + self.cw, w0 + span)
		t0 = min(max(t1 - span, w0), w1 - span)
		room = (self.top - self.bot) * (1 - 2 * LASTPAD)
		hi, lo = float(h[k]), float(l[k])
		for i in range(k - 1, -1, -1):	# back while they fit
			if tt[i] + self.cw <= t0:
				break
			a, b = max(hi, float(h[i])), min(lo, float(l[i]))
			if a - b > room:
				break
			hi, lo = a, b
		dp = (hi + lo) / 2 - (self.top + self.bot) / 2
		v = (self.top + dp, self.bot + dp, t0, t0 + span)
		if all(abs(a - b) < 1e-9 for a, b in zip(v, (self.top, self.bot, self.t0, self.vt1))):
			return None
		return v

	def fitview(self):
		"""the view moved up or down, at the same scale, to show the candles
		in it, or with the last of them in the middle when they don't fit;
		None with none, or when it shows them so already"""
		n = self.shownbars()
		if not n:
			return None
		wall, o, h, l, c, zero = self.bars
		tt = (wall[:n] - zero) / self.unit
		on = np.flatnonzero((tt + self.cw > self.t0) & (tt < self.vt1))
		if not len(on):
			return None
		hi, lo = float(h[on].max()), float(l[on].min())
		mid = (hi + lo) / 2
		if hi - lo > (self.top - self.bot) * (1 - 2 * LASTPAD):
			mid = float(c[on[-1]])
		dp = mid - (self.top + self.bot) / 2
		if abs(dp) < 1e-9:
			return None
		return (self.top + dp, self.bot + dp, self.t0, self.vt1)

	def inview(self):
		"""the indices of the candles drawn in view: in its times, before
		the now of the multi-TF view, not hidden"""
		n = self.shownbars()
		tt = (self.bars[0][:n] - self.bars[5]) / self.unit
		on = (tt + self.cw > self.t0) & (tt < self.vt1)
		for a, b in self.hides:
			on &= (tt + self.cw <= a) | (tt >= b)
		return np.flatnonzero(on)

	def scaleview(self):
		"""the view with its prices scaled to the candles in it, LASTPAD of
		its height above and below them, times kept; None with none, or
		when it shows them so already"""
		on = self.inview()
		if not len(on):
			return None
		hi, lo = float(self.bars[2][on].max()), float(self.bars[3][on].min())
		pad = (hi - lo) * LASTPAD / (1 - 2 * LASTPAD) or 1
		v = (hi + pad, lo - pad, self.t0, self.vt1)
		if all(abs(a - b) < 1e-9 for a, b in zip(v, (self.top, self.bot, self.t0, self.vt1))):
			return None
		return v

	def spans(self, t):
		"""the times (t0, t1) the span button can show around time t, longest
		first: the week of t with the Friday before it, the session of t
		with the one before it, the session of t, its part (SESSIONPARTS)
		with t. A session is a trading day, 18:00 to 17:00; on a chart of
		periods, a page of them"""
		if self.periods:
			k = int(min(max(t // 1, 0), len(self.starts) - 1))
			return [(k + 1 - m15.PERIODS[self.tf] - 0.5, k + 1.5)]
		hour = 1 if self.kind == "d" else 1 / 24	# t an hour
		day = 24 * hour	# t a session apart
		r0, r1 = m15.DAYSTART * hour, m15.DAYEND * hour
		n = int((t - r0) // day)	# the session of t, counted from the chart's first
		if self.kind == "w":	# Monday to Friday, five sessions a week
			wd = n % WEEKPER
		else:	# a day a session: its date says which
			wd = (self.segof(t)[1] if self.segs else self.d).weekday()
		def around(a, b):	# sessions a to b
			return (r0 + a * day, r1 + b * day)
		at = t - n * day	# t in its session's day
		part = next(((n * day + a * hour, n * day + b * hour) for a, b in SESSIONPARTS
			if a * hour <= at < b * hour), around(n, n))
		return [around(n - wd - 1, n - wd + 4), around(n - 1, n), around(n, n), part]

	def spanview(self):
		"""the view with its times on the week, the two sessions, the
		session or the part of it (see spans) of the candle in the middle
		of those in view, up to the last candle, the longest whose candles are at least SPANPX
		wide, prices kept; None with no candles, or when it shows them so
		already"""
		on = self.inview()
		if not len(on):
			return None
		tt = (self.bars[0] - self.bars[5]) / self.unit
		at = float(tt[on[len(on) // 2]]) + self.cw / 2
		w0, w1 = self.lim
		w1 = min(w1, float(tt[self.shownbars() - 1]) + self.cw)	# a week or day going on: up to its now
		cut = []
		for a, b in self.spans(at):
			a, b = max(a, w0), min(b, w1)
			if b > a and (a, b) not in cut:
				cut.append((a, b))
		if not cut:
			return None
		pick = cut[-1]
		for a, b in cut:
			if self.cw * self.pw / (self.shown(b) - self.shown(a)) >= SPANPX:
				pick = (a, b)
				break
		v = (self.top, self.bot, *pick)
		if all(abs(a - b) < 1e-9 for a, b in zip(v, (self.top, self.bot, self.t0, self.vt1))):
			return None
		return v

	def panned(self, dt, dp):
		"""the view moved dt in time and dp in price: the times stay in
		the day or week"""
		top, bot, t0, t1 = self.top + dp, self.bot + dp, self.t0 + dt, self.vt1 + dt
		w0, w1 = self.lim
		span = t1 - t0
		t0 = min(max(t0, w0), w1 - span)
		if abs(dp) / (top - bot) < FOLLOWSLOPE * abs(dt) / span:	# moved in time: the prices go with the candles
			top, bot = self.withcandles(top, bot, t0, t0 + span)
		v = (top, bot, t0, t0 + span)
		return None if all(abs(a - b) < 1e-9 for a, b in zip(v, self.whole)) else v

	def withcandles(self, top, bot, t0, t1):
		"""prices top to bot moved, as far apart, to show the candles from
		t0 to t1: all of them when they fit, else filling the chart with
		them; as they were when there are none there"""
		p = self.pricesin(t0, t1)
		if p is None:
			return top, bot
		hi, lo = p
		if hi - lo <= top - bot:	# the least move that has them all
			shift = max(0, hi - top) + min(0, lo - bot)
		else:	# the least that has no room above or below them
			shift = min(0, hi - top) + max(0, lo - bot)
		return top + shift, bot + shift

	def atedge(self, dt):
		"""whether the view can't move dt in time: at the start of its day or
		week for a dt to the left, at its end for one to the right"""
		w0, w1 = self.lim
		return (dt < 0 and self.t0 <= w0 + 1e-6) or (dt > 0 and self.vt1 >= w1 - 1e-6)

	def cutx(self):
		"""where the grip of the indicators' last candle is: at the
		margin's grip (the last time shown) when it is past it, never
		right of it (it is always there, to be dragged)"""
		if self.cut is None:
			return self.X(self.vt1)
		return self.X(min(self.tx(self.cut), self.vt1))

	def cutat(self, x):
		"""the UTC time (s) where the candle at x ends, for the indicators
		to run up to: None at or past the last one shown"""
		wall = self.bars[0]
		if not len(wall):
			return None
		t = min(max(self.t(x), self.t0), self.vt1)
		if self.periods:
			k = int(min(max(t // 1, 0), len(self.starts) - 1))
			end = int(self.ends[k])
		else:
			tt = (wall - self.bars[5]) / self.unit
			k = max(0, int(np.searchsorted(tt, t, "right")) - 1)
			if self.utcs is not None:
				end = int(self.utcs[k]) + self.tf * 60
			else:
				start = int(wall[k])
				end = start - m15.nyoffset(start + 5 * 3600) + self.tf * 60
		last = self.lastend()
		return None if last is None or end >= last else end

	def inplot(self, x, y):
		"""where scene point x, y is: "p" over the price axis, "t" over the
		time axis, "c" in the chart, None elsewhere"""
		if self.T <= y <= self.T + self.ph and x > self.L + self.pw:
			return "p"
		if self.L <= x <= self.L + self.pw and y > self.T + self.ph:
			return "t"
		if self.L <= x <= self.L + self.pw and self.T <= y <= self.T + self.ph:
			return "c"
		return None

	def squeezes(self):
		"""the times drawn narrower than others: [(t0, t1, width in t)],
		sorted and apart; those hidden (see hides) 0 wide, and the gaps
		(see squeezenights) not in them"""
		of = getattr(self, "_squeezeof", None)	# the lists they were made of: made again when either is another
		if of is None or of[0] is not self.hides or of[1] is not self.gaps:
			hs = [(a, b, 0) for a, b in self.hides]
			gs = [gp for gp in self.gaps if not any(a < gp[1] and gp[0] < b for a, b in self.hides)]
			self._squeezed = sorted(hs + gs)
			self._squeezeof = (self.hides, self.gaps)
		return self._squeezed

	def shown(self, t):
		"""t less the hidden times before it and what the gaps lose of
		theirs (see squeezes): where it is drawn, as if the hidden times
		were cut out and the times after them put right after those before;
		a number or an array"""
		return squeezed(t, self.squeezes())

	def unshown(self, v):
		"""the t drawn at v (see shown): the end of a time hidden there"""
		return unsqueezed(v, self.squeezes())

	def ishidden(self, t):
		"""whether time t is not drawn (see hides)"""
		return any(a <= t < b for a, b in self.hides)

	def slot(self):
		"""the pixels a candle takes"""
		return self.cw / (self.shown(self.t1) - self.shown(self.t0)) * self.pw

	def X(self, t):
		cuts = self.squeezes()
		if cuts:
			v0, v1 = self.shownview(cuts)
			return self.L + (squeezed(t, cuts) - v0) / (v1 - v0) * self.pw
		return self.L + (t - self.t0) / (self.t1 - self.t0) * self.pw

	def shownview(self, cuts):
		"""where t0 and t1 are drawn with cuts (see shown), kept till
		either or the cuts are others: X is called for every point painted"""
		of = getattr(self, "_shownof", None)
		if of is None or of[0] != self.t0 or of[1] != self.t1 or of[2] is not cuts:
			self._shownof = (self.t0, self.t1, cuts, squeezed(self.t0, cuts), squeezed(self.t1, cuts))
		return self._shownof[3:]

	def Y(self, p):
		return self.T + (self.top - p) / (self.top - self.bot) * self.ph

	def t(self, x):
		if self.squeezes():
			v0 = self.shown(self.t0)
			return self.unshown(v0 + (x - self.L) / self.pw * (self.shown(self.t1) - v0))
		return self.t0 + (x - self.L) / self.pw * (self.t1 - self.t0)

	def price(self, y):
		return self.top - (y - self.T) / self.ph * (self.top - self.bot)

	def topx(self, pts):
		"""profile [(t, price)] as points [x, y] of the image"""
		return [[self.X(t), self.Y(p)] for t, p in pts]

	def frompx(self, px):
		return [(round(self.t(x), 4), round(self.price(y), 2)) for x, y in px]

def edgeview(data, kind, d, tf, low, tspan, pspan, end):
	"""the view of day or week d showing tspan of its times, at its end
	(end) or at its start, and pspan of prices around the candles there:
	where a chart scrolled past the start of the next one (or the end of
	the one before) goes. None without candles"""
	g = Geom(data, kind, d, tf, low)
	if not g.ok or g.periods:
		return None
	w0, w1 = g.whole[2], g.whole[3]
	tspan = min(tspan, w1 - w0)
	t0 = w1 - tspan if end else w0
	wall, o, h, l, c, zero = g.bars
	t = (wall - zero) / g.unit
	on = (t + g.cw >= t0) & (t <= t0 + tspan)
	if not on.any():
		on = np.ones(len(t), dtype=bool)
	mid = (float(h[on].max()) + float(l[on].min())) / 2
	v = (mid + pspan / 2, mid - pspan / 2, t0, t0 + tspan)
	return None if all(abs(a - b) < 1e-9 for a, b in zip(v, g.whole)) else v

def wickwidth(slot, bw):
	"""The width of the wicks of candles slot pixels apart, bw wide:
	a thin candle's wick a third of its body, so both show."""
	if slot >= 6:
		return WICK
	return max(1.0, min(WICK, float(round(bw / THINWICK))))	# whole pixels: all alike


def render(data, kind, d, path=None, tf=15, low=None, view=None, profile=True, news=None, overlay=None, margin=0, width=None, cut=None, cont=False, contn=None, height=None, sessions=True, upto=None,
		geom=None, dpr=1):
	"""the chart of day d or week d (its Monday) in time frame tf (from
	low, the data of a lower time frame, under m15) as a QImage, saved at
	path when given; None without candles. view is the part shown (see
	Geom), profile whether its profile is drawn, news a news.News whose
	releases are marked, overlay a function painting more on it (painter,
	geometry), margin room right of the last candle, width the image's
	(see Geom), cont and contn the continuous view, height the image's,
	sessions whether the session boxes are drawn (as SHOWSESSIONS says),
	upto a UTC time (s) the candles starting at or after it are left out at
	(the "now" of the multi-TF view), geom the caller's Geom of the same
	chart, told where the title has the prices (ohlcbox, see ohlctag),
	whose times hidden are not drawn (see Geom.hides) and gaps drawn
	narrower (see Geom.squeezenights), dpr the pixels of the screen
	per pixel of the chart, so it is drawn with those of the screen"""
	g = Geom(data, kind, d, tf, low, view, margin, width, cont, contn, height)
	if not g.ok:
		return None
	if geom is not None:
		for k in TITLEBOXES:
			setattr(geom, k, None)
		g.hides = geom.hides	# its times hidden, and its nights drawn narrower as there
		if geom.gaps:
			g.squeezenights()
	g.cut = cut
	g.sessions = sessions
	g.upto = upto
	img = QImage(round(g.W * dpr), round(g.H * dpr), QImage.Format.Format_RGB32)
	img.setDevicePixelRatio(dpr)
	img.fill(QColor("white"))
	p = QPainter(img)
	paintchart(p, g, data, kind, d, tf, profile, news, overlay=overlay)
	p.end()
	if geom is not None:	# where the title has the prices (for ohlctag) and the key of the indicators
		for k in TITLEBOXES:
			setattr(geom, k, getattr(g, k, None))
	if path:
		img.save(path)
	return img

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

def periodaxis(p, g, grid, axis):
	"""the time axis of a chart of days, weeks or months: their months, or years"""
	n = len(g.starts)
	if not n:
		return
	days = m15.daynos(g.starts + 7 * 3600)	# the trading day each starts
	dd = days.astype("datetime64[D]")
	months = dd.astype("datetime64[M]").astype(np.int64)
	px = g.slot()	# pixels a candle
	every = next((k for k in (1, 3, 6, 12, 24, 60) if 30 / (g.tf / 1440) * k * px >= 70 or k == 60), 12)
	if g.tf == m15.DAILY and 7 * px >= 70:	# weeks, when there is room
		marks = [(k, f"{dd[k].astype(object):%d}" if months[k] == months[k - 1] else MONTHS[months[k] % 12])
			for k in range(1, n) if (days[k] - 4) // 7 != (days[k - 1] - 4) // 7]
	else:
		marks = []
		for k in range(1, n):
			if months[k] != months[k - 1] and months[k] % every == 0:
				m = int(months[k])
				marks.append((k, str(1970 + m // 12) if m % 12 == 0 else MONTHS[m % 12]))
	for k, label in marks:
		x = g.X(k)
		if x < g.L + 20 or x > g.L + g.pw:
			continue
		year = label.isdigit()
		p.setPen(QPen(grid.darker(108) if year else grid, 1))
		p.drawLine(QPointF(x, g.T), QPointF(x, g.T + g.ph))
		p.setPen(axis)
		f = p.font()
		f.setBold(year)
		p.setFont(f)
		p.drawText(QRectF(x - 40, g.T + g.ph + 6, 80, 20), Qt.AlignmentFlag.AlignCenter, label)
	f = p.font()
	f.setBold(False)
	p.setFont(f)

AXISPX = 13	# pixels of the labels of the axes
PRICEAXISW = 76	# pixels right of the plot: its price labels, and the crosshair's tag on them (88888.88)
PLOTMARGINS = (16, PRICEAXISW, 44, 40)	# pixels left, right, over and under the plot: its axes and title
PRICELEVELS = 24	# the price levels on the price axis, about
TIMELABELS, TIMELABELW = 40, 50	# the labels on the time axis at most, and the pixels of chart each needs
TIMESTEPS = (1 / 60, 5 / 60, 0.25, 0.5, 1, 2, 3, 4, 6, 12, 24, 48, 72)	# hours between labels on the time axis
DAYNAMEPAD = 24	# pixels kept free of hours around the name of a day

def daynames(g, X, kind, d, hours):
	"""[(rect, text)]: the names of the days of a week chart showing more
	than 60 hours, in the middle of what shows of each (the rect on the
	time axis, as wide as the name); the hours go between them"""
	if kind != "w" or hours <= 60 or g.periods:
		return []
	fm = QFontMetricsF(axisfont())
	out = []
	for sk, sd, _ in g.segs or [(0, d, 0)]:
		o = sk * g.per()
		for k in range(5):
			a, b = max(X(o + k), g.L), min(X(o + k + 0.7), g.L + g.pw)
			if b - a <= 30:
				continue
			text = f"{sd + timedelta(days=k):%a %d}"
			w = fm.horizontalAdvance(text) + DAYNAMEPAD
			c = (a + b) / 2
			out.append((QRectF(c - w / 2, g.T + g.ph, w, 20), text))
	return out

def axisfont():
	f = QFont()
	f.setPixelSize(AXISPX)
	return f

def paintchart(p, g, data, kind, d, tf=15, profile=True, news=None, clip=None, overlay=None):
	"""paint the chart of geometry g with painter p, in its coordinates
	(the image's pixels); clip, a QRectF, leaves out the candles off it;
	overlay(p, g), when given, paints over the candles (the indicators)"""
	p.setRenderHint(QPainter.RenderHint.Antialiasing)
	wall, bo, bh, bl, bc, zero = g.bars
	L, R, T, B, pw, ph = g.L, g.R, g.T, g.B, g.pw, g.ph
	t0, t1, top, bot = g.t0, g.t1, g.top, g.bot
	X, Y = g.X, g.Y
	unit = g.unit
	slot = g.slot()	# pixels per candle

	f = QFont()
	f.setPixelSize(AXISPX)
	p.setFont(f)
	grid = QColor(235, 237, 240)
	axis = QColor(120, 123, 134)

	# price levels
	step = nicestep(top - bot, PRICELEVELS)
	v = (bot // step + 1) * step
	while v < top:
		y = Y(v)
		p.setPen(QPen(grid, 1))
		p.drawLine(QPointF(L, y), QPointF(L + pw, y))
		p.setPen(axis)
		p.drawText(QRectF(L + pw + 6, y - 10, R - 10, 20), Qt.AlignmentFlag.AlignVCenter, m15.price(v))
		v += step

	# time: the hours of a day, the days of a week, or their hours when zoomed in
	p.save()
	p.setClipRect(QRectF(L, T, pw, ph + B))
	hours = (t1 - t0) * (1 if kind == "d" else 24)	# hours shown
	most = max(3, min(TIMELABELS, int(pw / TIMELABELW)))	# labels on the time axis, fewer on a narrow chart
	step = next((h for h in TIMESTEPS if hours / h <= most), 96)
	names = daynames(g, X, kind, d, hours)	# the days of a week, named in the middle of each
	if g.periods:
		periodaxis(p, g, grid, axis)
	elif kind == "d" or hours <= 60 or step < 24:
		perh = 1 if kind == "d" else 1 / 24	# chart units an hour
		h = (t0 / perh // step) * step
		while h * perh <= t1:
			x = X(h * perh)
			at = QRectF(x - 20, T + ph, 40, 20)
			if names and (h % 24 == 0 or any(r.intersects(at) for r, _ in names)):	# its day's name is there
				pass
			elif x >= L + 20 and not g.ishidden(h * perh):	# a label cut by the left edge, or hidden, isn't drawn
				p.setPen(QPen(grid, 1))
				p.drawLine(QPointF(x, T), QPointF(x, T + ph))
				p.setPen(axis)
				hh = h % 24
				label = f"{int(hh):02d}:{int(round(hh % 1 * 60)):02d}"
				if kind == "d" and step >= 24 and g.segs:	# days apart: their dates
					sd = next((sd for sk, sd, _ in g.segs if sk == int(h // 24)), None)
					label = f"{sd:%a %d}" if sd is not None else ""
				if kind == "w" and hh == 0:
					label = f"{g.dayat(h / 24):%a %d}"
				if X((h + step) * perh) - x < TIMELABELW * 0.8:	# the next one right after it, past a gap: that one
					label = ""
				p.drawText(QRectF(x - 40, T + ph + 6, 80, 20), Qt.AlignmentFlag.AlignCenter, label)
			h += step
	for a, b, _ in g.gaps:	# the hours closed, squeezed: a band
		p.fillRect(QRectF(QPointF(X(a), T), QPointF(X(b), T + ph)), GAPCOLOR)
	if g.periods:
		pass
	elif kind == "d":
		for sk, sd, _ in (g.segs or [(0, d, 0)]):
			x0 = X(sk * 24)
			if tf <= 60:	# above h1 the days are a few candles: no lines between them
				p.setPen(QPen(DAYLINE, 2, Qt.PenStyle.DotLine))
				p.drawLine(QPointF(x0, T), QPointF(x0, T + ph))
			if g.segs and X(24) - X(0) > 130:	# which day each one is, when there is room for it
				p.setPen(axis)
				p.drawText(QRectF(x0 + 4, T + 2, 120, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, f"{sd:%a %d %b}")
	else:
		for sk, sd, _ in g.segs or [(0, d, 0)]:
			o = sk * g.per()
			p.setPen(QPen(DAYLINE, 2, Qt.PenStyle.DashLine))
			p.drawLine(QPointF(X(o - 0.25), T), QPointF(X(o - 0.25), T + ph))
			for k in range(5):
				p.setPen(QPen(DAYLINE, 2, Qt.PenStyle.DotLine))
				p.drawLine(QPointF(X(o + k), T), QPointF(X(o + k), T + ph))
	p.setPen(axis)
	for r, text in names:
		p.drawText(r.adjusted(0, 6, 0, 6), Qt.AlignmentFlag.AlignCenter, text)
	p.restore()
	f.setPixelSize(15)	# the rest as before
	p.setFont(f)

	p.save()
	right = X(g.vt1)
	if getattr(g, "upto", None) is not None and g.utcs is not None:	# nothing after the now of the multi-TF view
		right = min(right, X(g.tx(g.upto)))
	p.setClipRect(QRectF(L, T, max(0.0, min(pw, right - L)), ph))	# levels of the m15 data may be off a lower time frame's; none in the margin
	# the sessions of a day, as boxes from their high to their low
	if kind == "d" and SHOWSESSIONS and getattr(g, "sessions", True) and not g.periods:
		for name, a, b, sh, sl, _, _, color in [(n, a + sk * 24, b + sk * 24, *rest)
				for sk, sd, _ in (g.segs or [(0, d, 0)]) for n, a, b, *rest in data.sessions(sd)]:
			c = QColor(color)
			fill = QColor(c)
			fill.setAlpha(38)
			edge = QColor(c)
			edge.setAlpha(150)
			r = QRectF(QPointF(X(a), Y(sh)), QPointF(X(b), Y(sl)))
			p.setPen(QPen(edge, 1))
			p.setBrush(fill)
			p.drawRect(r)
			p.setPen(edge)
			p.drawText(QRectF(r.left() + 4, r.top() - 20, 200, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom, name)
		p.setBrush(Qt.BrushStyle.NoBrush)

	# the candles, not antialiased: sharp edges
	p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
	bw = max(1.0, slot * 0.7)
	edge = QPen(EDGECOLOR, EDGE)
	edge.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
	xlo, xhi = (clip.left() - slot, clip.right() + slot) if clip is not None else (-1e9, 1e9)
	upto = getattr(g, "upto", None)
	n = len(wall)
	if upto is not None and g.utcs is not None:	# none after the now of the multi-TF view
		n = int(np.searchsorted(g.utcs, upto, "left"))
	wick = wickwidth(slot, bw)
	for t, o, h, l, c in zip(((wall[:n] - zero) / unit).tolist(), bo[:n].tolist(), bh[:n].tolist(), bl[:n].tolist(), bc[:n].tolist()):
		if g.hides and g.ishidden(t):
			continue
		x = X(t) + slot / 2
		if not xlo <= x <= xhi:
			continue
		p.setPen(QPen(WICKCOLOR, wick))
		p.drawLine(QPointF(x, Y(h)), QPointF(x, Y(l)))
		y0, y1 = Y(max(o, c)), Y(min(o, c))
		body = QRectF(x - bw / 2, y0, bw, max(1.0, y1 - y0))
		p.fillRect(body, UP if c >= o else DOWN)
		if bw >= MINEDGED and EDGE > 0:
			p.setPen(edge)
			p.drawRect(body)
	p.setRenderHint(QPainter.RenderHint.Antialiasing)

	# the news: a line at the time of each release
	if news is not None and not g.periods:
		f.setPixelSize(14)
		f.setBold(True)
		p.setFont(f)
		days = [(d, 0)] if kind == "d" else [(d + timedelta(days=k), k) for k in range(5)]
		for day, k in days:
			for n, (h, name) in enumerate(news.chart(day)):
				x = X(h if kind == "d" else k + h / 24)
				p.setPen(QPen(NEWSCOLOR, 2, Qt.PenStyle.DashLine))
				p.drawLine(QPointF(x, T), QPointF(x, T + ph))
				p.setPen(NEWSCOLOR.darker(120))
				p.drawText(QRectF(x + 4, T + 2 + 18 * n, 120, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, name)
		f.setBold(False)
		f.setPixelSize(15)
		p.setFont(f)

	# the profile
	pts = data.profile(kind, d, prices=True) if profile and not g.periods else None
	if pts:
		line = QPolygonF([QPointF(X(t), Y(v)) for t, v in pts])
		p.setPen(QPen(PROFCOLOR, 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
		p.drawPolyline(line)
		p.setBrush(QColor("white"))
		p.setPen(QPen(PROFCOLOR.darker(130), 2))
		for q in list(line)[1:-1]:
			p.drawEllipse(q, 6, 6)
		p.setBrush(Qt.BrushStyle.NoBrush)

	p.restore()
	if overlay is not None:
		overlay(p, g)
	# the title
	paintheader(p, g)
	f.setPixelSize(20)
	f.setBold(True)
	p.setFont(f)
	p.setPen(QColor(40, 40, 40))
	hol = ""
	if news is not None and hasattr(news, "holiday") and not g.periods:
		days = [d] if kind == "d" else [d + timedelta(days=k) for k in range(5)]
		hs = [(day, news.holiday(day)) for day in days if news.holiday(day)]
		hol = "   · " + ", ".join(h if kind == "d" else f"{day:%a} {h}" for day, h in hs) if hs else ""
	paintitle(p, g, title(data, kind, d, tf), "   EST" + hol)
	paintmargin(p, g)
	paintcut(p, g)
	painthidden(p, g)
	paintrolls(p, g, data)
	for name in GRIPLOOKS:
		paintgrip(p, g, name)

def ohlctext(o, h, l, c):
	"""the prices of a candle, short"""
	return f"O {m15.price(o)}  H {m15.price(h)}  L {m15.price(l)}  C {m15.price(c)}"

def candletext(g, k):
	"""what the popup of candle k of chart g says, as HTML: its time, its
	prices, and its ranges high to low and open to close (absolute)"""
	o, h, l, c = g.ohlc(k)
	ny = datetime.fromtimestamp(g.barutc(k), ZoneInfo("America/New_York"))
	when = datetext(ny) if g.periods else f"{datetext(ny)} {ny:%H:%M}"
	rows = [("O", o), ("H", h), ("L", l), ("C", c), ("H−L", h - l), ("O−C", abs(o - c))]
	cells = "".join(f"<tr><td><b>{n}</b></td><td align=right>&nbsp;{m15.price(v)}</td></tr>"
		+ ("<tr><td colspan=2><hr></td></tr>" if n == "C" else "") for n, v in rows)
	return f"<b>{when}</b> &nbsp;{m15.tfname(g.tf)}<table cellspacing=0>{cells}</table>"

def paintitle(p, g, text, more):
	"""the title of the chart, bold, and after it, smaller, the prices of
	its last candle in view (more, what follows the title, left out when
	there is no room for both)"""
	f = p.font()
	k = g.lastbar() if g.ok else None
	o = ohlctext(*g.ohlc(k)) if k is not None else ""
	small = QFont(f)
	small.setPixelSize(14)
	small.setBold(False)
	room = g.pw
	fm, sm = QFontMetricsF(f), QFontMetricsF(small)
	tfw = tfkeywidth(g)
	keys = INDKEYGAP + tfw + KEYGAP + BUTTONSIDE
	if o and fm.horizontalAdvance(text + more) + keys + 18 + sm.horizontalAdvance(o) > room:
		more = ""
	head = text + more
	p.drawText(QRectF(g.L, TITLETOP, room, TITLEH), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, head)
	x = g.L + fm.horizontalAdvance(head) + INDKEYGAP
	y = TITLETOP + (TITLEH - BUTTONSIDE) / 2
	g.tfkey = QRectF(x, y, tfw, BUTTONSIDE)	# painted with the grips
	x += tfw + KEYGAP
	g.indkey = QRectF(x, y, BUTTONSIDE, BUTTONSIDE)
	if not o:
		return
	x += BUTTONSIDE + 18
	w = sm.horizontalAdvance(o)
	p.setFont(small)
	p.setPen(OHLCPEN)
	if x + w > g.L + room:	# no room after it: under it, in the chart
		r = QRectF(g.L + 2, g.T + 2, min(room - 4, w + 8), 18)
		p.fillRect(r, QColor(255, 255, 255, 210))
		p.drawText(r.adjusted(4, 0, 0, 0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, o)
		g.ohlcbox = (r, True)
	else:	# just the room of its text, above the grip of the indicators' cut
		h = sm.height()
		r = QRectF(x, TITLETOP + (TITLEH - h) / 2, w + 2, h)
		p.drawText(r, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, o)
		g.ohlcbox = (r, False)
	p.setFont(f)

TITLEBOXES = ("ohlcbox", "tfkey", "indkey")	# what paintitle leaves in its Geom: the prices' box, the keys
INDKEYGAP = 10	# pixels from the end of the title to the keys of its time frame and indicators
KEYGAP = 4	# pixels between those two keys
TFKEYPAD = 5	# pixels round the time frame's name in its key (see painttfkey)
TFKEYPX = 15	# the pixels of the font of that name
TITLETOP, TITLEH = 1, 24	# the line of the title, over the grip at the top of the chart
HEADH = TITLETOP + TITLEH + 1	# the header strip behind it (see paintheader)

OHLCPEN = QColor(90, 94, 105)	# the prices in the title

def ohlctag(g, x):
	"""the prices of the candle at x in the title, where those of the last
	candle are, for the crosshair at x (see ImageView.crossfn): [(rect,
	text, font, fg, bg)], none when no candle is there"""
	box = getattr(g, "ohlcbox", None)
	k = g.barat(x) if box is not None and g.ok and g.L <= x <= g.L + g.pw else None
	if k is None:
		return []
	r, inchart = box
	f = QFont()
	f.setPixelSize(14)
	o = ohlctext(*g.ohlc(k))
	w = QFontMetricsF(f).horizontalAdvance(o)
	if inchart:	# its box, wider when it has to be
		r = QRectF(r.left(), r.top(), max(r.width(), min(g.pw - 4, w + 8)), r.height())
		return [(r, "", f, OHLCPEN, QColor("white")), (r.adjusted(4, 0, 0, 0), o, f, OHLCPEN, None)]
	r = QRectF(r.left(), r.top(), max(r.width(), min(g.L + g.pw - r.left(), w + 2)), r.height())	# over the last one's, no more
	return [(r, o, f, OHLCPEN, QColor(look.HEAD))]	# on the header

def cutpath(g):
	"""the grip at the top of chart g that sets the indicators' last candle"""
	x, y = g.cutx(), g.T
	if x is None:
		return QPainterPath()
	return gripath(x, y - 2, -1)

def marginpath(g):
	"""the grip on the time axis of chart g that sets the room right of the
	last candle"""
	return gripath(gripx(g), g.T + g.ph + 2, 1)

BUTTONSIDE, BUTTONGAP = 17, 3	# the side of a button in a corner by the price axis, and its room from the plot, pixels
BUTTONCELLS = {"fit": (0, 0), "scale": (1, 0), "span": (0, 1), "last": (1, 1)}	# (column, row): prices above the price axis, times below

def buttonrect(g, name):
	"""the square of button name (see BUTTONS) of chart g, in the corners
	right of the plot, over the price labels: two in a row above the
	price axis (row 0), two under it, by the time axis (row 1); the two
	of a row touch, as keys of one box (see BUTTONPAIRS)"""
	col, row = BUTTONCELLS[name]
	x = g.L + g.pw + GRIPW + 2 * BUTTONGAP + col * BUTTONSIDE	# clear of the grips at the plot's right edge
	y = HEADH + 1 if row == 0 else g.T + g.ph + 2 * BUTTONGAP	# under the header, over the plot
	return QRectF(x, y, BUTTONSIDE, BUTTONSIDE)

def buttonglyph(g, name):
	"""the middle (x, y) and half side r of the glyph of button name of chart g"""
	c = buttonrect(g, name).center()
	return c.x(), c.y(), BUTTONSIDE * 0.34

def lastpath(g):
	"""the button that moves the view of chart g to its last candle (see
	Geom.lastview): an arrow to a bar"""
	x, y, r = buttonglyph(g, "last")
	path = QPainterPath()
	path.moveTo(x - r, y - r)
	path.lineTo(x + r * 0.4, y)
	path.lineTo(x - r, y + r)
	path.closeSubpath()
	path.addRect(QRectF(x + r * 0.6, y - r, r * 0.4, 2 * r))
	return path

def fitpath(g):
	"""the button that moves the view of chart g up or down to the candles
	shown (see Geom.fitview): an arrow up and one down"""
	x, y, r = buttonglyph(g, "fit")
	path = QPainterPath()
	for d in (-1, 1):
		path.moveTo(x, y + d * r)
		path.lineTo(x - r * 0.8, y + d * r * 0.15)
		path.lineTo(x + r * 0.8, y + d * r * 0.15)
		path.closeSubpath()
	return path

def betweenpath(x, y, r, across):
	"""a glyph: two bars and arrows from the middle out to them, the bars
	above and below x, y, or left and right of it with across"""
	def at(u, v):	# u along the arrows, v across them
		return QPointF(x + u, y + v) if across else QPointF(x + v, y + u)
	path = QPainterPath()
	for d in (-1, 1):
		path.addRect(QRectF(at(d * r, -r), at(d * r * 0.7, r)).normalized())
		path.moveTo(at(d * r * 0.55, 0))
		path.lineTo(at(d * r * 0.05, -r * 0.55))
		path.lineTo(at(d * r * 0.05, r * 0.55))
		path.closeSubpath()
	return path

def scalepath(g):
	"""the button that scales the prices of chart g to the candles shown
	(see Geom.scaleview): bars above and below"""
	return betweenpath(*buttonglyph(g, "scale"), False)

def spanpath(g):
	"""the button that shows a week, two sessions, one or a part of it in
	chart g (see Geom.spanview): bars left and right"""
	return betweenpath(*buttonglyph(g, "span"), True)

def tfkeyfont(f):
	"""the font of the time frame's key, from font f"""
	f = QFont(f)
	f.setPixelSize(TFKEYPX)
	f.setBold(True)
	return f

def tfkeywidth(g):
	"""the width of the key of the time frame of chart g"""
	fm = QFontMetricsF(tfkeyfont(QFont()))
	return max(BUTTONSIDE, fm.horizontalAdvance(m15.tfname(g.tf)) + 2 * TFKEYPAD)

def tfkeyrect(g):
	"""the key of the time frame of chart g, after its title (see
	paintitle), or None before the title is drawn"""
	return getattr(g, "tfkey", None)

def tfkeypath(g):
	"""the key of the time frame of chart g, as a path"""
	path = QPainterPath()
	r = tfkeyrect(g)
	if r is not None:
		path.addRect(r)
	return path

def painttfkey(p, g, hot=False):
	"""the key of the time frame in the title of chart g: its name in a
	key, in the accent when hot (a click picks another)"""
	r = tfkeyrect(g)
	if r is None:
		return
	look.paintkeys(p, [r], 0 if hot else None)
	p.save()
	p.setFont(tfkeyfont(p.font()))
	p.setPen(look.keyink(0, 0 if hot else None))
	p.drawText(r, Qt.AlignmentFlag.AlignCenter, m15.tfname(g.tf))
	p.restore()

def indkeyrect(g):
	"""the key of the indicators of chart g, after its title (see
	paintitle), or None before the title is drawn"""
	return getattr(g, "indkey", None)

def indkeypath(g):
	"""the key of the indicators of chart g, as a path"""
	path = QPainterPath()
	r = indkeyrect(g)
	if r is not None:
		path.addRect(r)
	return path

def paintindkey(p, g, hot=False):
	"""the key of the indicators in the title of chart g: a key of a white
	box with the indicators' glyph, in the accent when hot"""
	r = indkeyrect(g)
	if r is None:
		return
	look.paintkeys(p, [r], 0 if hot else None)
	svg = phosphor.svg("ind", look.keyink(0, 0 if hot else None).name())
	m = 1	# the glyph has room of its own round it
	QSvgRenderer(QByteArray(svg.encode())).render(p, r.adjusted(m, m, -m, -m))

GRIPW, GRIPH = 7, 10	# half the width and the height of a grip's triangle as drawn (GRIP is its reach for the mouse)

def gripath(x, y, dir):
	"""a grip: a triangle pointing at x, y, from below (dir 1) or above (-1)"""
	path = QPainterPath()
	path.moveTo(x, y)
	path.lineTo(x - GRIPW, y + dir * GRIPH)
	path.lineTo(x + GRIPW, y + dir * GRIPH)
	path.closeSubpath()
	return path

GRIPLOOKS = {	# grip: its path; shown darker under the mouse
	"cut": cutpath,	# the indicators' last candle
	"margin": marginpath,	# the room right of the last candle
	"fit": fitpath,	# up or down to the candles shown (a click)
	"scale": scalepath,	# the prices to the candles shown (a click)
	"span": spanpath,	# the times to a week, two sessions or one (a click)
	"last": lastpath,	# to the last candle (a click)
	"ind": indkeypath,	# the indicators, in the title (a click shows them, a drag takes them: see paintindkey)
	"tf": tfkeypath,	# the time frame, in the title (a click picks another: see painttfkey)
}
TITLEKEYS = {"tf": painttfkey, "ind": paintindkey}	# the grips that are keys in the title: how each is painted
# the grips that are buttons: the Geom method of the view they go to
BUTTONS = {"fit": "fitview", "scale": "scaleview", "span": "spanview", "last": "lastview"}
BUTTONPAIRS = (("fit", "scale"), ("span", "last"))	# the buttons of a box
GRIPTIPS = {	# what each grip says under the mouse
	"cut": "drag: the last candle the indicators run on; double click: the last one again",
	"margin": "drag: the room right of the last candle; double click: as the indicators need",
	"fit": "up or down to the candles shown",
	"scale": "the prices to the candles shown",
	"span": "the times to a week, two sessions or one",
	"last": "to the last candle, at the same scale",
	"ind": "the indicators of this chart: click to show or hide them; drag to another chart or window "
		"to show the same ones there, with the same settings",
	"tf": "the time frame of this chart: click to pick another",
}
HOTGROW = 1.3	# how much bigger a grip is drawn under the mouse
def paintgrip(p, g, name, hot=False):
	"""grip name of chart g (see GRIPLOOKS), hot when under the mouse: a
	button is a key of a white box with its pair (BUTTONPAIRS), a grip a
	triangle in the accent, darker and HOTGROW bigger when hot"""
	if name in TITLEKEYS:
		TITLEKEYS[name](p, g, hot)
		return
	path = GRIPLOOKS[name](g)
	p.save()
	p.setRenderHint(QPainter.RenderHint.Antialiasing)
	if name in BUTTONS:
		pair = next(x for x in BUTTONPAIRS if name in x)
		i = pair.index(name) if hot else None
		look.paintkeys(p, [buttonrect(g, n) for n in pair], i)
		p.setPen(Qt.PenStyle.NoPen)
		for k, n in enumerate(pair):
			p.setBrush(look.keyink(k, i))
			p.drawPath(GRIPLOOKS[n](g))
	else:
		if hot:
			c = path.boundingRect().center()
			p.translate(c)
			p.scale(HOTGROW, HOTGROW)
			p.translate(-c)
		pen = QPen(QColor("white"), 1.0)	# light, to show over the crosshair's dark tags
		pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
		p.setPen(pen)
		p.setBrush(QColor(look.ACCENTDARK if hot else look.ACCENT))
		p.drawPath(path)
	p.restore()

def paintheader(p, g):
	"""the header strip of chart g, where its title goes"""
	p.fillRect(QRectF(0, 0, g.W, HEADH), QColor(look.HEAD))
	p.setPen(QPen(QColor(look.DIVIDER), 1))
	p.drawLine(QPointF(0, HEADH - 0.5), QPointF(g.W, HEADH - 0.5))

def paintcut(p, g):
	"""a line down the chart at the indicators' last candle when it is not
	the last one"""
	x = g.cutx() if g.cut is not None else None
	if x is not None:
		p.setPen(QPen(QColor(255, 152, 0, 170), 1, Qt.PenStyle.DashLine))
		p.drawLine(QPointF(x, g.T), QPointF(x, g.T + g.ph))

def paintmargin(p, g):
	"""a line down the chart where the room right of the last candle starts"""
	if g.margin > 0:
		x = gripx(g)
		p.setPen(QPen(QColor(120, 130, 145, 150), 1, Qt.PenStyle.DotLine))
		p.drawLine(QPointF(x, g.T), QPointF(x, g.T + g.ph))

def paintrolls(p, g, data):
	"""a small R at the bottom of chart g where the contract changed (see
	rollover.py): the candles before it were moved to join the new one"""
	f = QFont()
	f.setPixelSize(11)
	f.setBold(True)
	p.save()
	p.setFont(f)
	for t, _ in getattr(data, "rolls", []):
		tt = g.tx(t)
		if not g.t0 <= tt <= g.vt1 or g.ishidden(tt):
			continue
		r = QRectF(g.X(tt) - ROLLSIZE / 2, g.T + g.ph - ROLLSIZE - 3, ROLLSIZE, ROLLSIZE)
		p.setPen(Qt.PenStyle.NoPen)
		p.setBrush(ROLLCOLOR)
		p.drawRoundedRect(r, 3, 3)
		p.setPen(QColor("white"))
		p.drawText(r, Qt.AlignmentFlag.AlignCenter, "R")
	p.restore()

HIDECOLOR = QColor(84, 110, 122)	# the lines and handles of the times hidden
HIDESHADE = QColor(84, 110, 122, 40)	# over the times that can be hidden, or are being picked

def painthidden(p, g):
	"""a dashed line down chart g where each of its hidden times was cut out"""
	p.setPen(QPen(HIDECOLOR, 1.5, Qt.PenStyle.DashLine))
	for a, _ in g.hides:
		x = g.X(a)
		p.drawLine(QPointF(x, g.T), QPointF(x, g.T + g.ph))

def hidehandle(g, x):
	"""the handle, on the time axis, of the time hidden at x of chart g"""
	r = GRIP * 0.8
	return QRectF(x - r, g.T + g.ph + 3, 2 * r, 2 * r)

def painthides(p, g, cuts, pick):
	"""the handles of the times of chart g that are hidden or can be,
	cuts [(t0, t1, hidden)]: those shown are shaded, with lines at their
	ends; pick, (x0, x1) or None, the part shaded while the end of one is
	picked"""
	p.setRenderHint(QPainter.RenderHint.Antialiasing)
	for a, b, hidden in cuts:
		x = g.X(a)
		if not hidden:
			p.fillRect(QRectF(QPointF(x, g.T), QPointF(g.X(b), g.T + g.ph)), HIDESHADE)
			p.setPen(QPen(HIDECOLOR, 1, Qt.PenStyle.DashLine))
			for xx in (x, g.X(b)):
				p.drawLine(QPointF(xx, g.T), QPointF(xx, g.T + g.ph))
		p.setPen(QPen(HIDECOLOR, 1.5))
		p.setBrush(HIDECOLOR if hidden else QColor("white"))
		p.drawEllipse(hidehandle(g, x))
		p.setBrush(Qt.BrushStyle.NoBrush)
	if pick is not None:
		x0, x1 = sorted(pick)
		p.fillRect(QRectF(QPointF(max(x0, g.L), g.T), QPointF(min(x1, g.L + g.pw), g.T + g.ph)), HIDESHADE)

class ChartItem(QGraphicsPixmapItem):
	"""the image of a data chart in the view, drawn with the pixels of the
	view (see render), and over it the edges of its plot, its parts
	hidden and the grip under the mouse"""
	def __init__(self, pixmap, args):
		super().__init__(pixmap)
		self.args = args	# for paintchart: (geom, data, kind, d, tf, profile, news)
		self.overlay = None	# and its overlay
		self.hot = None	# the grip under the mouse (see GRIPLOOKS), shown so
		self.cuts = []	# the times hidden, or that can be, and the part being picked (see painthides)
		self.pick = None
		self.setTransformationMode(Qt.TransformationMode.SmoothTransformation)

	def sethot(self, name):
		if name != self.hot:
			self.hot = name
			self.update()

	def paint(self, painter, option, widget=None):
		super().paint(painter, option, widget)
		if FRAME and self.args is not None:	# the edges of the plot
			g = self.args[0]
			painter.save()
			painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
			pen = QPen(FRAMECOLOR, 0)	# a pixel of the window, whatever the scale
			painter.setPen(pen)
			painter.setBrush(Qt.BrushStyle.NoBrush)
			painter.drawRect(QRectF(g.L, g.T, g.pw, g.ph))
			painter.restore()
		if (self.cuts or self.pick) and self.args is not None:
			painter.save()
			painthides(painter, self.args[0], self.cuts, self.pick)
			painter.restore()
		if self.hot is not None and self.args is not None:
			painter.save()
			painter.setRenderHint(QPainter.RenderHint.Antialiasing)
			paintgrip(painter, self.args[0], self.hot, True)
			painter.restore()

def oldwidth(kind, tf):
	"""the width of the charts of the lower time frames before they were all
	the same size: what is drawn on them is moved from it (see fitted)"""
	W, L, R = (1800 if kind == "d" else 2400), 16, 100
	n = (m15.DAYEND - m15.DAYSTART) * 60 / tf * (1 if kind == "d" else 5)
	return int(min(9000, max(W, L + R + n * (4 if kind == "d" else 2))))

TIMEPRICE = "tp"	# the space of a drawing kept with its points in (UTC seconds, price), not pixels (see keptas)

def istimeprice(data):
	"""whether drawing data is kept in times and prices (see keptas)"""
	return bool(data) and data.get("space") == TIMEPRICE

def keptas(data, g):
	"""drawing data on the chart of g (in its pixels, as zoomed or not) as
	kept: its points in times and prices (UTC seconds, price), so it shows
	at the same times and prices on any chart (see onchart): of another
	width, of a day that went on, of another time frame. As it is when it
	is kept so already"""
	if not data or istimeprice(data):
		return data
	out = movedrawing(data, lambda q: [g.utcof(g.t(q[0])), float(g.price(q[1]))])
	out = {k: v for k, v in out.items() if k not in ("width", "frame")}
	return {**out, "space": TIMEPRICE}

def onchart(data, g):
	"""drawing data as kept (see keptas) in the pixels of the chart of g"""
	if not data or not istimeprice(data):
		return data
	out = movedrawing(data, lambda q: [g.X(g.tx(q[0])), g.Y(q[1])])
	return {k: v for k, v in out.items() if k != "space"}

def framed(data, g, tf):
	"""the whole chart drawing data of chart g in time frame tf was kept
	on, as before drawings were kept in times and prices: one wider
	before (see oldwidth) when it doesn't say its width, its prices and
	times those of its frame when it says it"""
	old = copy.copy(g)
	if "width" not in data:
		old.W = oldwidth(g.kind, tf)
	old.W0, old.H0 = old.W, old.H
	old.pw = old.W - g.L - g.R
	frame = data.get("frame")
	if frame and len(frame) == 4 and frame[0] > frame[1] and frame[3] > frame[2]:
		old.top, old.bot, old.t0, old.t1 = (float(v) for v in frame)
		old.vt1, old.margin = old.t1, 0
	old.hides, old.gaps = [], []
	return old

def fitted(data, g, tf):
	"""drawing data of the chart of g in time frame tf, as read, kept in
	times and prices (see keptas): one kept in pixels, before, is moved
	from the chart it was kept on (see framed)"""
	if not data or istimeprice(data):
		return data
	return keptas(data, framed(data, g.unzoomed(), tf))

def movedrawing(data, mp):
	"""drawing data (see viewer.drawingdata) with each point [x, y] moved
	to mp([x, y]); a picture pasted (kind "image") moves only its top
	left corner, its width and height kept, in pixels: pinned there, as
	large at any zoom"""
	if not data or not data.get("shapes"):
		return data
	shapes = []
	for sh in data["shapes"]:
		sh = dict(sh)
		for k in ("p1", "p2", "pos"):
			if k in sh:
				sh[k] = mp(sh[k])
		for k in ("points", "stops"):
			if k in sh:
				sh[k] = [mp(q) for q in sh[k]]
		if "rect" in sh and sh.get("kind") == "image":
			x, y, w, h = sh["rect"]
			sh["rect"] = [*mp((x, y)), w, h]
		elif "rect" in sh:
			x, y, w, h = sh["rect"]
			a, b = mp((x, y)), mp((x + w, y + h))
			sh["rect"] = [min(a[0], b[0]), min(a[1], b[1]), abs(b[0] - a[0]), abs(b[1] - a[1])]
		if "right" in sh:
			sh["right"] = mp((sh["right"], 0))[0]
		shapes.append(sh)
	return {**data, "shapes": shapes}

def mapdrawing(data, g1, g2):
	"""drawing data (see viewer.drawingdata) on the chart of geometry g1
	moved to the same prices and times on that of g2"""
	return movedrawing(data, lambda q: [round(g2.X(g1.t(q[0])), 1), round(g2.Y(g1.price(q[1])), 1)])

def sharedrawing(data, g1, g2):
	"""drawing data on chart g1 moved to the same prices and moments on
	chart g2, of another day, week or time frame"""
	return movedrawing(data, lambda q: [round(g2.X(g2.tx(g1.utcat(g1.t(q[0])))), 1), round(g2.Y(g1.price(q[1])), 1)])

def drawpts(painter, box, kind, pts, pal, selected=False, upto=None):
	"""draw profile pts of kind in box: the midnights faint behind it, and
	the sessions of a day; the part before upto (a match) in red"""
	t0, t1 = trange(kind)
	x = lambda t: box.left() + (t - t0) / (t1 - t0) * box.width()
	y = lambda v: box.bottom() - v * box.height()
	painter.save()
	painter.setRenderHint(QPainter.RenderHint.Antialiasing)
	if kind == "d":
		for name, a, b, color in m15.SESSIONS:
			c = QColor(color)
			c.setAlpha(45)
			painter.fillRect(QRectF(x(a), box.top(), x(b) - x(a), box.height()), c)
	painter.setPen(QPen(pal.color(QPalette.ColorRole.Mid), 0.5, Qt.PenStyle.DotLine))
	for t in ([0] if kind == "d" else range(6)):
		painter.drawLine(QPointF(x(t), box.top()), QPointF(x(t), box.bottom()))
	line = QPolygonF([QPointF(x(t), y(v)) for t, v in pts])
	painter.setPen(QPen(pal.color(QPalette.ColorRole.HighlightedText if selected else QPalette.ColorRole.Highlight), 1.5))
	if upto is None:
		painter.drawPolyline(line)
	else:	# the rest, then the part matched over it in red
		painter.save()
		painter.setClipRect(QRectF(x(upto), box.top() - 2, box.right() - x(upto) + 4, box.height() + 4))
		painter.drawPolyline(line)
		painter.restore()
		painter.setClipRect(QRectF(box.left() - 4, box.top() - 2, x(upto) - box.left() + 4, box.height() + 4))
		painter.setPen(QPen(QColor("#e53935"), 2))
		painter.drawPolyline(line)
	painter.restore()

STUDIESKEY = "datastudies"	# the setting: the studies of the rows shown (the Studies box)
HOLDMS = 600	# the mouse held this long on a chip edits its label
STUDIESMARK = "✎"	# the mark of a row drawn on: a click shows or hides its studies
CHIPPAD, CHIPGAP = 5, 4	# pixels of a study's chip: around its label, between two
ALLCHIP = "all"	# the chip of all the drawings of a chart
NOSTUDY = ""	# the study of the drawings of no study: shown alone, no study's are (its chip NONECHIP)
NONECHIP = "none"
GLOBALSTUDY = "global"	# the global study drawn in at first: what is drawn on m15 and above (GLOBALTF)
GLOBALTF = 15	# the time frame from which drawings go in a global study, shown with every study
GLOBALWEEK = "gw"	# the key of a week's global drawings, (GLOBALWEEK, its Monday), one file a time frame
GLOBALMONTH = "g"	# and of a month's, (GLOBALMONTH, its first day): where a global study is kept, not how far it shows
GLOBALKINDS = (GLOBALWEEK, GLOBALMONTH)
DESTCOLOR = QColor(41, 98, 255, 45)	# the chip of the study drawn in: as the NY AM session in the profiles (m15.SESSIONS)

def studyof(sh):
	"""the study of shape (or part hidden) sh: NOSTUDY when it has none"""
	return sh.get("study") or NOSTUDY

def studylabels(study):
	"""the labels of the studies shown as study (see instudy), as a tuple"""
	return study if isinstance(study, tuple) else (study,)

def instudy(sh, study):
	"""whether shape sh shows when the chart shows study (None: all its
	drawings, NOSTUDY: those of none, a tuple of labels: those of any)"""
	return study is None or studyof(sh) in studylabels(study)

TRADELINES = ("IN", "OUT", "in", "out")	# the labels of the lines a trade's marks draw (trades.marktrade)
BOTHWAYS = {1, 2, 3, 4, 5}	# the time frames whose drawings all show on each other's (m1 to m5); higher, only some (see goesup)
TEXTREACH = 2	# a text box shows on time frames up to this many times its own (m1's on m2, not m5: too big there)
NOTEKINDS = ("text", "line", "rect")	# the shapes that can be a note for others (see labels.py)

def isnote(sh):
	"""whether shape sh is a note: a text box, line or box for something
	(its targets, see labels.shownote)"""
	return sh.get("kind") in NOTEKINDS and bool(sh.get("note"))

def isshared(sh):
	"""whether shape sh shows on the charts that share its own: not the
	marks of a trade, drawn on each chart (see trades.marktrade)"""
	return sh.get("kind") != "trade" and not (sh.get("kind") == "line" and sh.get("label") in TRADELINES)

def sharedcharts(kind, d, tf, tfsof):
	"""the charts whose drawings show on that of day or week d in tf
	too: those of d, of the week of day d or of the days of week d, in
	any time frame under a day's (those below tf give only some of
	their drawings, see goesup), with something drawn (tfsof((kind,
	date)): the time frames drawn on that chart): [((kind, date), tf)]"""
	if kind not in ("d", "w") or tf >= m15.DAILY:
		return []
	if kind == "d":
		keys = [("d", d), ("w", d - timedelta(days=d.weekday()))]
	else:
		keys = [("w", d)] + [("d", d + timedelta(days=k)) for k in range(5)]
	got = []
	for k in keys:
		got += [(k, t) for t in sorted(tfsof(k)) if t < m15.DAILY and (k, t) != ((kind, d), tf)]
	return got

def nearesttf(tf, tfs):
	"""the time frame of tfs nearest to tf, as a ratio (m3 is nearer m5
	than m1); the lower one of two as near"""
	return min(sorted(tfs), key=lambda t: abs(math.log(t / tf)))

def monthkey(d):
	"""the key of the global drawings of the month of day d"""
	return (GLOBALMONTH, date(d.year, d.month, 1))

def weekkey(d):
	"""the key of the global drawings of the week of day d"""
	return (GLOBALWEEK, d - timedelta(days=d.weekday()))

def isglobal(k):
	"""whether k is the key of global drawings (of a week or a month)"""
	return k[0] in GLOBALKINDS

def isglobalname(n):
	"""whether n is the pending name of global drawings (prefix:kind:date:tf, see chartdraw.drawnname)"""
	return n is not None and n.count(":") == 3 and n.split(":")[1] in GLOBALKINDS

def globalcharts(u0, u1, kept, reachof):
	"""the global drawings that show on a chart from UTC time u0 to u1:
	of any month (the month only says where they are kept), of any time
	frame (those below the chart's give only some, see goesup), whose
	times reach it (reachof(key, t): the times
	its drawings cover, see reach); kept: the (key, t) there are.
	[(key, t)]"""
	got = []
	for k, t in sorted(kept):
		a, b = reachof(k, t)
		if a <= u1 and b >= u0:
			got.append((k, t))
	return got

def reach(drawing):
	"""the UTC times the shapes of drawing (kept in times and prices)
	cover, together (see timespan); (inf, -inf) with none"""
	spans = [timespan(sh) for sh in (drawing or {}).get("shapes", [])]
	return (min((a for a, _ in spans), default=math.inf), max((b for _, b in spans), default=-math.inf))

def anchortimes(sh):
	"""the times (x in the chart, for a shape as drawn there) of the
	points shape sh is drawn by, not how far it extends"""
	ts = [q[0] for k in ("p1", "p2", "pos") if k in sh for q in [sh[k]]]
	ts += [q[0] for q in sh.get("points", [])]
	if "rect" in sh:
		ts += [sh["rect"][0], sh["rect"][0] + sh["rect"][2]]
	return ts

def anchorpoints(sh):
	"""the points (x, y: time and price, or as drawn) shape sh is drawn by"""
	pts = [tuple(sh[k][:2]) for k in ("p1", "p2", "pos") if k in sh]
	pts += [tuple(q[:2]) for q in sh.get("points", [])]
	if "rect" in sh:
		x, y, w, h = sh["rect"][:4]
		pts += [(x, y), (x + w, y + h)]
	return pts

def firsttime(sh):
	"""the first time shape sh is drawn at (see anchortimes), or None:
	where a global drawing is kept, not where its extension starts"""
	return min(anchortimes(sh), default=None)

def drawnday(sh, d):
	"""the trading day shape sh (kept in times and prices) is drawn on:
	that of its first time (see firsttime), else day d"""
	a = firsttime(sh)
	return m15.dayof(a) if a is not None else d

def timespan(sh):
	"""the UTC times shape sh (kept in times and prices) covers: (from,
	to), going on to the past or the future as it extends, up to its
	stops (see LineShape)"""
	ts = anchortimes(sh)
	if not ts:
		return (-math.inf, math.inf)
	a, b = min(ts), max(ts)
	ext = extendside(sh.get("extend")) if sh.get("kind") == "line" else ""
	if sh.get("kind") == "fib" and sh.get("extend"):
		ext = "after"
	if sh.get("kind") == "rect" and sh.get("extend"):	# to the right edge
		ext = "after"
	if ext and a == b and sh.get("kind") == "line":	# vertical: up or down, not in time
		ext = ""
	stops = [q[0] for q in sh.get("stops", [])] if ext else []
	if ext in ("before", "across"):
		a = min([t for t in stops if t < a], default=-math.inf)
	if ext in ("after", "across"):
		b = max([t for t in stops if t > b], default=math.inf)
	return a, b

def sharedshapes(data, k, t, src, gu, study, low, keep=None):
	"""the shapes of drawing src (as read) of the chart of key k in t
	that show on the chart of geometry gu with study (see sharedcharts),
	moved onto it, and the geometry of chart k, src kept in times and
	prices and the shapes of it shown, in the same order: (shapes, g,
	src, shown), None when none. low gives the data of
	the lowest time frame; keep(shape), if given, those taken at all
	(see allpanes)"""
	if not src or not src.get("shapes"):
		return None
	if isglobal(k):	# kept in times and prices, shown with every study: those whose times reach the chart
		g = None
		u0, u1 = gu.utcof(gu.lim[0]), gu.utcof(gu.lim[1])
		mine = [sh for sh in src["shapes"] if timespan(sh)[0] <= u1 and timespan(sh)[1] >= u0]
		study = None
	else:
		g = Geom(data, *k, t, low() if m15.needslow(t) else None)
		if not g.ok:
			return None
		src = fitted(src, g, t)	# in times and prices: put on this chart as they are
		mine = src["shapes"]
	mine = [sh for sh in mine if isshared(sh) and instudy(sh, study) and reaches(sh, t, gu.tf)
		and goesup(sh, t, gu.tf) and (keep is None or keep(sh))]
	if not mine:
		return None
	shapes = onchart({**src, "shapes": mine}, gu)["shapes"]
	if t < gu.tf:	# from a lower time frame: fibs, lines and boxes only when big enough here (see goesup)
		both = [(sh, m) for sh, m in zip(shapes, mine) if shownupto(m) or (bigenough(sh, gu)
			and labelfits(sh) and onswings(m, gu) and onprices(m, gu))]
		shapes, mine = [sh for sh, _ in both], [m for _, m in both]
		if not shapes:
			return None
	return shapes, g, src, mine

SWINGSIDE = 1	# the candles each side of a swing high (low) that are not over (under) it, as in a 3-candle swing
SWINGNEAR = 0.1	# of its candle's range, how near its high (low) a price is taken as at it

def isswing(g, s, price, side):
	"""whether price at UTC time s (seconds) is still a swing of side
	("high" or "low") on the chart of geometry g (see Geom.swingat)"""
	return g.swingat(s, price) == side

MINCANDLES = 3	# the candles a fib, line or box of a lower time frame takes at least to show on a higher one
MINGAP = 4	# and the pixels between a fib's levels there
LABELSHARE = 0.5	# and of the length of a line (the width of a box) its label takes at most there
BOXTICKS = 4	# and the ticks (m15.TICK) a box's top and bottom are at most from a price of a candle there

def bigenough(sh, g):
	"""whether shape sh (in the pixels of the chart of g), of a chart of
	a lower time frame, shows on it (see BOTHWAYS): a fib, line or box
	only across MINCANDLES of its candles at least (an extended one, the
	part drawn), a fib's levels MINGAP pixels apart"""
	kind = sh.get("kind")
	if kind not in ("fib", "line", "rect"):
		return True
	if kind == "rect":
		return sh["rect"][2] >= MINCANDLES * g.slot()
	(x1, y1), (x2, y2) = sh["p1"], sh["p2"]
	if abs(x2 - x1) < MINCANDLES * g.slot():
		return False
	if kind == "fib":
		levels = sorted(set(sh.get("levels", [])))
		gaps = [b - a for a, b in zip(levels, levels[1:])]
		if gaps and min(gaps) * abs(y2 - y1) < MINGAP:
			return False
	return True

def labelfits(sh):
	"""whether the label of line or box sh (in the pixels of a chart), of
	a chart of a lower time frame, fits on it: LABELSHARE of the length
	of the line (the width of the box) at most, the part drawn of an
	extended one; the other shapes always do"""
	kind = sh.get("kind")
	if kind not in ("line", "rect") or not sh.get("label"):
		return True
	it = fromdict(sh)
	if it is None:
		return True
	w = QFontMetricsF(labelfont(it)).horizontalAdvance(sh["label"])
	if kind == "rect":
		room = sh["rect"][2]
	else:
		(x1, y1), (x2, y2) = sh["p1"], sh["p2"]
		room = math.hypot(x2 - x1, y2 - y1)
	return w <= LABELSHARE * room

def goesup(sh, t, tf):
	"""whether shape sh of a chart in t can show on one in tf (see
	sharedshapes): any of tf and below, and of BOTHWAYS each other's;
	from further down only those with rules for when they hide there:
	fibs, lines and boxes (bigenough, labelfits, onswings, onprices)
	and notes (labels.shownote). One shown up to a time frame (see
	shownupto) shows there and below, whatever it is, and not above"""
	if tf <= t:
		return True
	if shownupto(sh):
		return tf <= shownupto(sh)
	if {t, tf} <= BOTHWAYS:
		return True
	return sh.get("kind") in ("fib", "line", "rect") or isnote(sh)

def shownupto(sh):
	"""the time frame (minutes) shape sh shows up to, set by hand (its
	Show up to): there and below, with none of the rules for when it
	hides (see goesup); None when it goes by them"""
	return sh.get("upto") or None

def allpanes(sh):
	"""whether shape sh (kept in times and prices) shows on every pane
	of the multi-TF view (up to its time frame, see shownupto), not just
	on that of its time frame or the nearest one: an extended vertical
	line shown up to a time frame"""
	if sh.get("kind") != "line" or not sh.get("extend") or not shownupto(sh):
		return False
	return sh["p1"][0] == sh["p2"][0]

def onswings(sh, g):
	"""whether shape sh (kept in times and prices), of a chart of a lower
	time frame, still has its points on swings on the chart of g: a fib
	only when its points 1 and 2 are each a swing high or low there, of
	the wicks or of the bodies (a fib drawn on bodies, see Geom.swingat);
	the others always do"""
	if sh.get("kind") != "fib":
		return True
	def held(q):
		return g.swingat(*q) is not None or g.swingat(*q, bodies=True) is not None
	return all(held(sh[k]) for k in ("p1", "p2"))

def onprices(sh, g):
	"""whether shape sh (kept in times and prices), of a chart of a lower
	time frame, still has its edges on prices of the candles of the chart
	of g: a box only when its top and bottom are each BOXTICKS at most
	from an open, high, low or close of a candle there across its times
	(see Geom.candleprices); the others always do"""
	if sh.get("kind") != "rect":
		return True
	u, p, du, dp = sh["rect"]
	near = BOXTICKS * m15.TICK + 1e-9
	prices = g.candleprices(u, math.inf if sh.get("extend") else u + du)
	if not len(prices):
		return False
	return all(np.abs(prices - y).min() <= near for y in (p, p + dp))

def reaches(sh, t, tf):
	"""whether shape sh of a chart in t shows on one in tf: a text box
	only up to TEXTREACH times t, unless it is a note (see labels.py,
	which says when those show) or shown up to a time frame (shownupto)"""
	if shownupto(sh):
		return tf <= max(t, shownupto(sh))
	return sh.get("kind") != "text" or bool(sh.get("note")) or tf <= TEXTREACH * t

def studykey(label):
	"""to sort labels as people do: trade2 before trade10"""
	return [(0, int(p), "") if p.isdigit() else (1, 0, p.lower()) for p in re.split(r"(\d+)", label) if p]

def isstudy(label):
	"""whether study label is one of a chart's own (not all, nor none)"""
	return bool(label)

def profilewidth(kind, r):
	"""the pixels the profile takes at the right of a row of rect r, with its margins"""
	return 0 if kind == "h" else min(110, r.width() // 2) + 8

def chiptexts(r, fm, kind, labels):
	"""the texts of the chips of the studies labels of a row of rect r
	(see studychips): the labels when they all fit, else letters, a, b,
	c… (the label is in the chip's tooltip)"""
	right = r.right() - profilewidth(kind, r) - (r.left() + 4)
	def width(texts):
		return sum(fm.horizontalAdvance(x) + 2 * CHIPPAD for x in texts) + CHIPGAP * (len(texts) - 1)
	names = list(labels)
	if width(names) <= right:
		return names
	return [chipletter(i) for i in range(len(labels))]

def chipletter(i):
	"""the short text of the i-th study's chip: a to z, then 27, 28…"""
	return chr(ord("a") + i) if i < 26 else str(i + 1)

def studychips(r, fm, kind, labels):
	"""[(label, QRectF)] of the chips of the studies labels of a row of
	rect r (font metrics fm, kind its key's), on its second line: those
	that fit, left of its profile, with the texts of chiptexts; none
	without labels (all the drawings and none are in the Study menu)"""
	if not labels:
		return []
	h = fm.height() + 2
	y = r.top() + r.height() / 2 + 1
	x, right = r.left() + 4, r.right() - profilewidth(kind, r)
	got = []
	for label, text in zip(labels, chiptexts(r, fm, kind, labels)):
		w = fm.horizontalAdvance(text) + 2 * CHIPPAD
		if x + w > right:
			break
		got.append((label, QRectF(x, y, w, h)))
		x += w + CHIPGAP
	return got

def globalchips(r, fm, kind, labels, x):
	"""[(label, QRectF)] of the chips of the global studies labels of a
	week's row (kind "w", on its second line, after its studies' chips,
	left of its profile) or a month's ("m", in its middle, after its
	text) of rect r, from x on: those that fit"""
	h = fm.height() + 2
	y = r.top() + r.height() / 2 + 1 if kind == "w" else r.top() + (r.height() - h) / 2
	right = r.right() - (profilewidth(kind, r) if kind == "w" else 6)
	got = []
	for label in labels:
		w = fm.horizontalAdvance(label) + 2 * CHIPPAD
		if x + w > right:
			break
		got.append((label, QRectF(x, y, w, h)))
		x += w + CHIPGAP
	return got

class DataDelegate(QStyledItemDelegate):
	"""a row of the data list, with its profile at the right"""
	def __init__(self, panel):
		super().__init__(panel.tree)
		self.panel = panel

	def sizeHint(self, option, index):
		s = super().sizeHint(option, index)
		s.setHeight(max(s.height(), 2 * option.fontMetrics.height() + 4))
		return s

	def initStyleOption(self, opt, index):
		super().initStyleOption(opt, index)
		key = index.data(KEYROLE)
		win = self.panel.win
		import mainwin
		if key and hasattr(win, "isdataunsaved"):
			mainwin.unsavedlabel(opt, win.isdataunsaved(*key))
		mainwin.closedlabel(opt, index, self.panel.tree)
		if self.panel.twolines(index):	# its label on the first line, the chips on the second
			opt.displayAlignment = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop

	def paint(self, painter, option, index):
		super().paint(painter, option, index)
		win = self.panel.win
		import mainwin
		if hasattr(win, "isdataunsaved") and mainwin.holds(index, lambda i: bool(i.data(KEYROLE)) and win.isdataunsaved(*i.data(KEYROLE))):
			opt = QStyleOptionViewItem(option)
			self.initStyleOption(opt, index)
			if self.panel.twolines(index):	# by the label, on the first line
				opt.rect = QRect(opt.rect.left(), opt.rect.top(), opt.rect.width(), opt.fontMetrics.height() + 4)
			mainwin.unsaveddot(painter, opt)
		key = index.data(KEYROLE)
		data = self.panel.data
		self.paintglobals(painter, option, index)
		if not key or data is None:
			return
		self.paintchips(painter, option, key)
		kind, d = key
		if kind == "h":	# all the data: no profile
			return
		pts = data.profile(kind, d)
		r = option.rect
		w = profilewidth(kind, r) - 8
		box = QRectF(r.right() - w - 4, r.top() + 3, w, r.height() - 6)
		if pts and box.height() >= 6:
			drawpts(painter, box, kind, pts, option.palette, bool(option.state & QStyle.StateFlag.State_Selected))

	def paintglobals(self, painter, option, index):
		"""the chips of the global studies kept in the week or month of a
		row (see globalchips): framed when shown, grey when hidden, light
		blue the one drawn in, the one dragged or combined framed thick"""
		gk, chips = self.panel.globalchipsof(index, QRectF(option.rect), option.fontMetrics)
		if not chips:
			return
		win = self.panel.win
		host = getattr(win, "host", None) or win
		pal = option.palette
		picked = self.panel.globaldown[:2] if self.panel.globaldown else host.combining
		painter.save()
		painter.setRenderHint(QPainter.RenderHint.Antialiasing)
		for label, box in chips:
			shown = host.globalshows(gk, label)
			edge = pal.color(QPalette.ColorRole.Highlight if (gk, label) == picked else QPalette.ColorRole.Mid)
			painter.setPen(QPen(edge, 2 if (gk, label) == picked else 1, Qt.PenStyle.SolidLine if shown else Qt.PenStyle.DashLine))
			painter.setBrush(DESTCOLOR if label == host.globaldest else Qt.BrushStyle.NoBrush)
			painter.drawRoundedRect(box.adjusted(0.5, 0.5, -0.5, -0.5), 4, 4)
			painter.setPen(pal.color(QPalette.ColorRole.Text if shown else QPalette.ColorRole.Mid))
			painter.drawText(box, Qt.AlignmentFlag.AlignCenter, label)
		painter.restore()

	def paintchips(self, painter, option, key):
		"""the chips of the studies of row key (see studychips), the one shown filled"""
		labels = self.panel.chipsof(key)
		chips = studychips(QRectF(option.rect), option.fontMetrics, key[0], labels)
		if not chips:
			return
		texts = chiptexts(QRectF(option.rect), option.fontMetrics, key[0], labels)
		drop = self.panel.dragto if self.panel.chipdown and self.panel.chipdown[0] == key else None
		pal = option.palette
		cur = self.panel.studyat(key)
		dest = self.panel.destat(key)
		painter.save()
		painter.setRenderHint(QPainter.RenderHint.Antialiasing)
		for (label, box), text in zip(chips, texts):
			on = cur is not None and cur[0] is not None and label in studylabels(cur[0])
			edge = pal.color(QPalette.ColorRole.Highlight if on else QPalette.ColorRole.Mid)
			if label == dest:	# where drawings go: light, framed as shown or not
				painter.setPen(QPen(edge, 2 if on else 1))
				painter.setBrush(DESTCOLOR)
			else:
				painter.setPen(QPen(edge, 1))
				painter.setBrush(pal.color(QPalette.ColorRole.Highlight) if on else Qt.BrushStyle.NoBrush)
			painter.drawRoundedRect(box.adjusted(0.5, 0.5, -0.5, -0.5), 4, 4)
			lit = on and label != dest
			painter.setPen(pal.color(QPalette.ColorRole.HighlightedText if lit else QPalette.ColorRole.Text))
			painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
		if drop is not None:	# where the chip dragged goes
			rest = [b for l, b in chips if l != self.panel.chipdown[1]]
			x = rest[drop].left() - CHIPGAP / 2 if drop < len(rest) else (rest[-1].right() + CHIPGAP / 2 if rest else chips[0][1].left())
			painter.setPen(QPen(pal.color(QPalette.ColorRole.Highlight), 2))
			painter.drawLine(QPointF(x, chips[0][1].top()), QPointF(x, chips[0][1].bottom()))
		painter.restore()

def isshown(it):
	"""whether tree item it is shown: all the groups holding it open"""
	p = it.parent()
	while p is not None:
		if not p.isExpanded():
			return False
		p = p.parent()
	return True

GROUPROLE = Qt.ItemDataRole.UserRole + 11	# ("y", year), ("m", year, month) or ("w", monday) of a group

class DataPanel(QWidget):
	"""the weeks of the data, each with its days, in year and month
	groups, and their profiles; the Weeks and Days boxes leave out either, and the
	groups open and close as in the list of captures"""
	picked = Signal(str, object, object)	# kind, date, study (None: all the drawings)

	def __init__(self, win):
		super().__init__()
		self.win = win
		self.data = None
		self.rows = {}	# (kind, date) -> its row
		self.groups = {}	# ("y", y), ("m", y, m) and ("w", date) -> the item that holds others
		self.expanded = None	# keys of the groups open; None: the last ones
		self.match = None	# fn(kind, date) of the rows the search shows; None: all
		self.chipdown = None	# (key, study, where) of a press on a chip, till let go
		self.globaldown = None	# (key, label, where) of a press on a global study's chip (see globalchips)
		self.globaldrag = False	# whether that chip is being dragged to another row
		self.dragto = None	# the place a chip dragged goes to among the others, while dragged
		self.eatmouse = False	# the release after the mouse held on a chip is eaten
		self.chipeditor = None	# the box editing a study's label, while it is edited
		self.chipsflipped = set()	# the rows whose chips are not as the Studies box says (a click on their ✎)
		self.holdtimer = QTimer(self)
		self.holdtimer.setSingleShot(True)
		self.holdtimer.setInterval(HOLDMS)
		self.holdtimer.timeout.connect(self.held)
		lay = QVBoxLayout(self)
		lay.setContentsMargins(0, 0, 0, 0)
		self.info = QLabel()
		self.info.setWordWrap(True)
		lay.addWidget(self.info)
		kinds = QHBoxLayout()
		self.allbtn = QToolButton()
		self.allbtn.setAutoRaise(True)
		self.allbtn.clicked.connect(self.toggleall)
		kinds.addWidget(self.allbtn)
		for text, level, tip in (("m", "m", "collapse to months, showing the weeks of the last month and the days of its last week"),
				("w", "w", "collapse to weeks, showing the days of the last week")):
			b = QToolButton()
			b.setText(text)
			b.setAutoRaise(True)
			b.setToolTip(tip)
			b.clicked.connect(lambda _=False, l=level: self.collapseto(l))
			kinds.addWidget(b)
		self.daysbox = QCheckBox("Days")
		self.weeksbox = QCheckBox("Weeks")
		for b in (self.daysbox, self.weeksbox):
			b.setChecked(True)
			b.toggled.connect(lambda _=False: self.refill())
			kinds.addWidget(b)
		import mainwin
		self.studiesbox = QCheckBox("Studies")
		self.studiesbox.setToolTip("the studies of the rows shown under them, or hidden (a click on a row's ✎ "
			"shows or hides those of that row only)")
		self.studiesbox.setChecked(mainwin.settings().value(STUDIESKEY, True) not in (False, "false"))
		self.studiesbox.toggled.connect(self.setstudiesshown)
		kinds.addWidget(self.studiesbox)
		kinds.addStretch()
		lay.addLayout(kinds)
		self.tree = QTreeWidget()
		self.tree.setHeaderHidden(True)
		self.tree.setIndentation(14)
		self.tree.setUniformRowHeights(True)
		self.tree.setItemDelegate(DataDelegate(self))
		self.tree.currentItemChanged.connect(self.changed)
		self.tree.itemClicked.connect(self.clicked)
		self.tree.itemExpanded.connect(lambda it: self.groupopen(it, True))
		self.tree.itemCollapsed.connect(lambda it: self.groupopen(it, False))
		self.tree.viewport().installEventFilter(self)
		self.tree.installEventFilter(self)
		self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
		self.tree.customContextMenuRequested.connect(self.rowmenu)
		lay.addWidget(withrail(self.tree), 1)
		self.updateallbtn()

	def refill(self):
		cur = self.tree.currentItem()
		key = cur.data(0, KEYROLE) if cur is not None else None
		self.fill(self.data)
		if key in self.rows:
			self.select(key)

	def groupkey(self, it):
		return it.data(0, GROUPROLE) if it is not None else None

	def groupopen(self, it, open):
		k = self.groupkey(it)
		if k is None or self.expanded is None:
			return
		(self.expanded.add if open else self.expanded.discard)(k)
		self.updateallbtn()

	def fill(self, data):
		"""the weeks and days of data in year and month groups"""
		self.data = data
		self.tree.blockSignals(True)
		self.tree.clear()
		self.rows = {}
		self.groups = {}
		bold = QFont(self.tree.font())
		bold.setBold(True)
		weeks, days = self.weeksbox.isChecked(), self.daysbox.isChecked()
		if data is None or not len(data):
			self.info.setText("No m15 data in this journal. Import a CSV exported from TradingView "
				"(time, open, high, low, close), or a zip with it.")
		else:
			allweeks = data.weeks()
			self.info.setText(f"<b>{data.symbol}</b> m15, {data.first():%d %b %Y} – {data.last():%d %b %Y}, "
				f"{len(allweeks)} weeks, {len(data.days())} days")
			def group(key, parent):
				g = self.groups.get(key)
				if g is None:
					g = QTreeWidgetItem([""])
					g.setFont(0, bold)
					g.setData(0, GROUPROLE, key)
					g.setFlags(g.flags() & ~Qt.ItemFlag.ItemIsSelectable)
					if parent is None:
						self.tree.addTopLevelItem(g)
					else:
						parent.addChild(g)
					self.groups[key] = g
				return g
			month = lambda ym: group(("m", *ym), group(("y", ym[0]), None))
			ok = lambda kind, d: self.match is None or self.match(kind, d)
			if ok("h", data.first()):	# all the data, in one chart of weeks (or days, months), first
				hi = QTreeWidgetItem([""])
				hi.setFont(0, bold)
				hi.setData(0, KEYROLE, ("h", data.first()))
				hi.setToolTip(0, "all the data in one chart, of weeks (or days or months: View ▸ Time Frame), "
					"for the captures of high time frames")
				self.tree.addTopLevelItem(hi)
				self.rows[("h", data.first())] = hi
			found = set()	# the groups with something found, opened
			for w in allweeks:
				parent = None
				ym = weekmonth(data.daysof(w)) or (w.year, w.month)	# one month for a week across two
				wdays = [d for d in data.daysof(w) if ok("d", d)] if days else []
				if self.match is not None:
					if not (weeks and ok("w", w)) and not wdays:
						continue
					found.update({("y", ym[0]), ("m", *ym), ("w", w)})
				if weeks:
					wi = QTreeWidgetItem([""])
					wi.setFont(0, bold)
					wi.setData(0, KEYROLE, ("w", w))
					month(ym).addChild(wi)
					self.rows[("w", w)] = wi
					if days:
						wi.setData(0, GROUPROLE, ("w", w))
						self.groups[("w", w)] = wi
						parent = wi
				if days:
					for d in wdays:
						di = QTreeWidgetItem([""])
						di.setData(0, KEYROLE, ("d", d))
						(parent or month(ym)).addChild(di)
						self.rows[("d", d)] = di
			if self.expanded is None:	# the last month and its last week open
				self.expanded = set()
				self.lastopen("m")
			self.expanded |= found
			for k, g in self.groups.items():
				g.setExpanded(k in self.expanded)
		self.tree.blockSignals(False)
		self.mark()
		self.updateallbtn()

	def lastopen(self, level):
		"""open the last year, its last month, and its last week"""
		weeks = self.data.weeks() if self.data is not None and len(self.data) else []
		if not weeks:	# no data, or only a weekend's (crypto, a journal started on Saturday)
			return
		w = weeks[-1]
		ym = weekmonth(self.data.daysof(w)) or (w.year, w.month)
		self.expanded.update({("y", ym[0]), ("m", *ym)})
		self.expanded.add(("w", w))

	def setopen(self, keys):
		self.expanded = set(keys)
		self.tree.blockSignals(True)
		for k, g in self.groups.items():
			g.setExpanded(k in self.expanded)
		self.tree.blockSignals(False)
		self.updateallbtn()
		cur = self.tree.currentItem()
		if cur is not None and isshown(cur):	# a scroll to a row hidden would open its groups
			self.tree.scrollToItem(cur)

	def collapseto(self, level):
		"""collapse to months ("m") or weeks ("w"), the years open and
		the last ones open"""
		keep = {k for k in self.groups if k[0] == "y" or (level == "w" and k[0] == "m")}
		self.expanded = keep
		self.lastopen(level)
		self.setopen(self.expanded)

	def allcollapsed(self):
		return not any(g.isExpanded() for g in self.groups.values())

	def toggleall(self):
		self.setopen(set(self.groups) if self.allcollapsed() else set())

	def updateallbtn(self):
		self.allbtn.setText("+" if self.allcollapsed() else "−")
		self.allbtn.setToolTip("expand all the groups" if self.allcollapsed() else "collapse all the groups")

	def mark(self):
		"""the labels of the rows, with their news, ✎ on those drawn on and
		¶ on those with notes (a closed group shows those in it, see
		mainwin.closedlabel)"""
		import mainwin
		for (kind, d), it in self.rows.items():
			text = f"Week {d:%d %b %Y}" if kind == "w" else f"{d:%a %d}"
			if kind == "h":
				text = f"HTF · {self.data.first():%b %Y} – {self.data.last():%b %Y}"
			if kind == "d" and not self.weeksbox.isChecked():
				text = f"{d:%a %d %b}"
			news = self.newsof(kind, d)
			notes = os.path.exists(self.data.notespath(kind, d))
			marks = ("✎" if self.data.drawn(kind, d) else "") + ("¶" if notes else "")
			it.setData(0, mainwin.MARKSROLE, marks)
			it.setText(0, text + (f"  · {news}" if news else "") + "".join(f"  {c}" for c in marks))
		kind = "w" if self.weeksbox.isChecked() else "d"
		def count(it):
			k = it.data(0, KEYROLE)
			return (1 if k and k[0] == kind else 0) + sum(count(it.child(n)) for n in range(it.childCount()))
		for k, g in self.groups.items():
			if k[0] == "y":
				g.setText(0, f"{k[1]}   ({count(g)})")
			elif k[0] == "m":
				g.setText(0, f"{date(k[1], k[2], 1):%B}   ({count(g)})")

	def newsof(self, kind, d):
		"""the names of the news of day d, or of the week of d, and their holidays abbreviated"""
		n = getattr(getattr(self.win, "journal", None), "news", None)
		if n is None or kind == "h":
			return ""
		return n.marks(d, kind == "w")

	def keys(self):
		"""the rows in order, as the list shows them"""
		out = []
		def walk(it):
			k = it.data(0, KEYROLE)
			if k:
				out.append(k)
			for n in range(it.childCount()):
				walk(it.child(n))
		for n in range(self.tree.topLevelItemCount()):
			walk(self.tree.topLevelItem(n))
		return out

	def studiesof(self, key):
		"""the labels of the studies of the charts of row key"""
		if not key or key[0] not in ("d", "w", "h") or self.data is None or not hasattr(self.win, "chartstudies"):
			return []
		return self.win.chartstudies(*key)

	def chipsof(self, key):
		"""the labels of the chips of row key: its studies, unless hidden"""
		return self.studiesof(key) if self.chipsshown(key) else []

	def chipsshown(self, key):
		"""whether the chips of row key are shown: as the Studies box says, unless flipped"""
		return self.studiesbox.isChecked() != (key in self.chipsflipped)

	def setstudiesshown(self, on):
		"""the Studies box: the chips of every row shown (on) or hidden, kept for next time"""
		self.chipsflipped = set()
		import mainwin
		mainwin.settings().setValue(STUDIESKEY, bool(on))
		self.tree.viewport().update()

	def studyat(self, key):
		"""(study,) the window shows of row key (study None: all, a tuple:
		several, see instudy), or None when it isn't shown"""
		win = self.win
		if key is None or getattr(win, "datakey", None) != key or not hasattr(win, "studiesshown"):
			return None
		return (win.studiesshown(),)

	def destat(self, key):
		"""the study what is drawn on row key goes in (see drawstudy), or
		None when it isn't shown or that isn't known yet"""
		win = self.win
		if key is None or getattr(win, "datakey", None) != key or not hasattr(win, "drawstudy"):
			return None
		return win.drawstudy()

	def twolines(self, idx):
		"""whether row idx has chips on its second line: of its studies, or
		a week's of its global studies"""
		key = idx.data(KEYROLE)
		if self.chipsof(key):
			return True
		win = self.win
		return bool(key and key[0] == "w" and self.data is not None and hasattr(win, "globallabels")
			and win.globallabels((GLOBALWEEK, key[1])))

	def globalchipsof(self, idx, r, fm):
		"""(key, [(label, QRectF)]) of the chips of the global studies of
		the week or month of row idx of rect r (see globalchips), or
		(None, []) for other rows"""
		win = self.win
		gk = win.globalof(idx) if hasattr(win, "globalof") else None
		if gk is None or self.data is None:
			return None, []
		if gk[0] == GLOBALWEEK:	# after the chips of its studies
			key = idx.data(KEYROLE)
			chips = studychips(r, fm, key[0], self.chipsof(key))
			x = chips[-1][1].right() + 3 * CHIPGAP if chips else r.left() + 4
			return gk, globalchips(r, fm, "w", win.globallabels(gk), x)
		x = r.left() + fm.horizontalAdvance(idx.data(Qt.ItemDataRole.DisplayRole) or "") + 6 * CHIPGAP
		return gk, globalchips(r, fm, "m", win.globallabels(gk), x)

	def globalat(self, pos):
		"""(key, label) of the chip of a global study at viewport point pos, or None"""
		idx = self.tree.indexAt(pos)
		if not idx.isValid():
			return None
		gk, chips = self.globalchipsof(idx, QRectF(self.tree.visualRect(idx)), QFontMetricsF(self.tree.font()))
		for label, box in chips:
			if box.contains(QPointF(pos)):
				return gk, label
		return None

	def globalmenu(self, gk, label, pos):
		"""the right button on the chip of global study label of key gk"""
		win = self.win
		other = GLOBALMONTH if gk[0] == GLOBALWEEK else GLOBALWEEK
		m = QMenu(self.tree)
		shows = win.globalshows(gk, label)
		m.addAction(f"Hide {label}" if shows else f"Show {label}", lambda: win.clickglobal(gk, label, True))
		a = m.addAction("Draw In It", lambda: win.drawinglobal(label))
		a.setCheckable(True)
		a.setChecked(label == win.globaldest)
		m.addAction("Rename…", lambda: win.askrenameglobal(gk, label))
		m.addAction("Combine With…", lambda: win.startcombine(gk, label))
		m.addAction(f"Keep by {'Month' if other == GLOBALMONTH else 'Week'}", lambda: win.rescopeglobal(gk, label,
			win.globalmonth(gk[1]) if other == GLOBALMONTH else (GLOBALWEEK, gk[1])))
		m.addAction(f"Remove {label}", lambda: win.removeglobal(gk, label))
		m.addAction("Browse Objects…", lambda: win.browseobjects(gk, label))
		m.addSeparator()
		m.addAction("New Global Study…", win.newglobal)
		self.popup(m, self.tree.viewport().mapToGlobal(pos))
		m.deleteLater()

	def chipat(self, pos):
		"""(key, study) of the chip of a study at viewport point pos, or None"""
		idx = self.tree.indexAt(pos)
		key = idx.data(KEYROLE) if idx.isValid() else None
		if not key:
			return None
		r = QRectF(self.tree.visualRect(idx))
		for label, box in studychips(r, QFontMetricsF(self.tree.font()), key[0], self.chipsof(key)):
			if box.contains(QPointF(pos)):
				return key, label
		return None

	def markat(self, pos):
		"""the key of the row whose ✎ (drawn on, with studies) is at viewport point pos, or None"""
		idx = self.tree.indexAt(pos)
		key = idx.data(KEYROLE) if idx.isValid() else None
		if not key or not self.studiesof(key):
			return None
		opt = QStyleOptionViewItem()
		opt.initFrom(self.tree)
		opt.rect = self.tree.visualRect(idx)
		self.tree.itemDelegate().initStyleOption(opt, idx)
		st = self.tree.style()
		r = st.subElementRect(QStyle.SubElement.SE_ItemViewItemText, opt, self.tree)
		i = opt.text.find(STUDIESMARK)
		if i < 0:
			return None
		fm = QFontMetricsF(opt.font)
		x0 = r.left() + fm.horizontalAdvance(opt.text[:i]) + 2	# the text's margin
		x1 = x0 + fm.horizontalAdvance(STUDIESMARK)
		return key if x0 - 3 <= pos.x() <= x1 + 3 and pos.y() <= r.top() + fm.height() + 4 else None

	def rowmenu(self, pos):
		"""the right button on a row: New Study… there; on a study's chip,
		show, rename or remove it, or put it into another"""
		ghit = self.globalat(pos)
		if ghit is not None:
			self.globalmenu(*ghit, pos)
			return
		idx = self.tree.indexAt(pos)
		key = idx.data(KEYROLE) if idx.isValid() else None
		if not key or key[0] not in ("d", "w", "h") or not hasattr(self.win, "newstudy"):
			return
		hit = self.chipat(pos)
		label = hit[1] if hit is not None else None
		m = QMenu(self.tree)
		if isstudy(label):
			m.addAction(f"Show {label}", lambda: (self.select(key), self.picked.emit(key[0], key[1], label)))
			m.addAction("Rename…", lambda: self.editchip(key, label))
			m.addAction(f"Remove {label}", lambda: self.win.removestudy(key, label))
			m.addAction("Browse Objects…", lambda: self.win.browseobjects(key, label))
			self.win.intomenu(m, key, label)
			m.addSeparator()
		m.addAction("New Study…", lambda: self.win.newstudy(key))
		if self.studiesof(key):
			m.addAction("Hide Studies" if self.chipsshown(key) else "Show Studies", lambda: self.togglestudies(key))
		self.popup(m, self.tree.viewport().mapToGlobal(pos))
		m.deleteLater()

	def popup(self, m, at):
		"""menu m shown at global point at, till something is picked (the tests put their own)"""
		m.exec(at)

	def togglestudies(self, key):
		"""show or hide the chips of the studies of row key"""
		(self.chipsflipped.discard if key in self.chipsflipped else self.chipsflipped.add)(key)
		self.tree.viewport().update()

	def eventFilter(self, obj, ev):
		"""on a study's chip: a click shows its row with that study, a drag
		moves it among the others, the mouse held there renames it, the
		mouse kept over it says its study; a click
		on the ✎ of a row with studies shows or hides its chips; Del on the
		list removes the study shown"""
		t = ev.type()
		E = QEvent.Type
		if obj is self.chipeditor:
			if t == E.KeyPress and ev.key() == Qt.Key.Key_Escape:
				obj.escape()
				return True
			return super().eventFilter(obj, ev)
		if obj is self.tree.viewport() and t == E.ToolTip and self.globalat(ev.pos()) is not None:
			gk, label = self.globalat(ev.pos())
			by = "week" if gk[0] == GLOBALWEEK else "month"
			QToolTip.showText(ev.globalPos(), f"global study {label}, kept by {by}: click to show only it, "
				"shift-click to show or hide it, drag to a " + ("month" if by == "week" else "week") + " row", self.tree.viewport())
			return True
		if obj is self.tree.viewport() and t == E.ToolTip:	# a chip says its study
			hit = self.chipat(ev.pos())
			if hit is not None:
				tip = {None: "all the drawings", NOSTUDY: "the drawings of no study"}.get(hit[1], hit[1])
				QToolTip.showText(ev.globalPos(), tip, self.tree.viewport())
				return True
		if obj is self.tree:
			if t in (E.ShortcutOverride, E.KeyPress) and ev.key() == Qt.Key.Key_Escape and getattr(self.win, "combining", None):
				ev.accept()
				if t == E.KeyPress:
					self.win.cancelcombine()
					self.tree.viewport().update()
				return True
			if t in (E.ShortcutOverride, E.KeyPress) and ev.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
				cur = self.tree.currentItem()
				key = cur.data(0, KEYROLE) if cur is not None else None
				shown = self.studyat(key)
				if shown is not None and isinstance(shown[0], str) and isstudy(shown[0]):
					ev.accept()
					if t == E.KeyPress:
						self.win.removestudy(key, shown[0])
					return True
			return super().eventFilter(obj, ev)
		if t == E.MouseButtonPress and ev.button() == Qt.MouseButton.LeftButton:
			pos = ev.position().toPoint()
			mk = self.markat(pos)
			if mk is not None:
				self.togglestudies(mk)
				return True
			ghit = self.globalat(pos)
			if ghit is not None:
				self.globaldown = (*ghit, pos)
				self.globaldrag = False
				return True
			hit = self.chipat(pos)
			if hit is not None:
				self.chipdown = (hit[0], hit[1], pos)
				self.dragto = None
				if isstudy(hit[1]):
					self.holdtimer.start()
				return True
		elif t == E.MouseMove and self.globaldown:
			if (ev.position().toPoint() - self.globaldown[2]).manhattanLength() >= QApplication.startDragDistance():
				self.globaldrag = True
				self.tree.viewport().setCursor(Qt.CursorShape.DragMoveCursor)
				self.tree.viewport().update()
			return True
		elif t == E.MouseButtonRelease and self.globaldown:
			gk, label, _ = self.globaldown
			self.globaldown = None
			self.tree.viewport().unsetCursor()
			if self.globaldrag:
				self.globaldrag = False
				self.dropglobal(gk, label, ev.position().toPoint())
			else:
				self.win.clickglobal(gk, label, bool(ev.modifiers() & Qt.KeyboardModifier.ShiftModifier))
			self.tree.viewport().update()
			return True
		elif t == E.MouseMove and self.chipdown:
			key, label, at = self.chipdown
			pos = ev.position().toPoint()
			if self.dragto is None and isstudy(label) and (pos - at).manhattanLength() >= QApplication.startDragDistance():
				self.holdtimer.stop()
				self.dragto = 0
			if self.dragto is not None:
				self.dragto = self.dropindex(key, pos.x())
				if self.todayat(key, pos) is not None:	# a week's or day's study onto a day: into it
					self.tree.viewport().setCursor(Qt.CursorShape.DragMoveCursor)
				else:
					self.tree.viewport().unsetCursor()
				self.tree.viewport().update()
			return True
		elif t == E.MouseButtonRelease and self.chipdown:
			self.holdtimer.stop()
			key, label, _ = self.chipdown
			self.chipdown = None
			day = self.todayat(key, ev.position().toPoint())
			if self.dragto is not None and day is not None:
				self.dragto = None
				self.tree.viewport().unsetCursor()
				self.win.studytoday(key, label, day)
			elif self.dragto is not None:
				at, self.dragto = self.dragto, None
				self.win.movestudy(key, label, at)
			else:
				self.select(key)
				self.win.clickstudy(key, label, bool(ev.modifiers() & Qt.KeyboardModifier.ShiftModifier))
			return True
		elif t in (E.MouseButtonRelease, E.MouseButtonDblClick) and self.eatmouse:
			self.eatmouse = t != E.MouseButtonRelease
			return True
		return super().eventFilter(obj, ev)

	def dropglobal(self, gk, label, pos):
		"""the chip of global study label of key gk let go at viewport
		point pos: on a month's row, from a week, kept by that month; on a
		week's, from a month, by the weeks of its drawings; on a day's, its
		drawings of that day made a study of the day"""
		day = self.dayat(pos)
		if day is not None:
			self.win.globaltoday(gk, label, day)
			return
		idx = self.tree.indexAt(pos)
		into = self.win.globalof(idx) if idx.isValid() else None
		if into is not None and into[0] != gk[0]:
			self.win.rescopeglobal(gk, label, into)

	def dayat(self, pos):
		"""the day of the day's row at viewport point pos, or None"""
		idx = self.tree.indexAt(pos)
		key = idx.data(KEYROLE) if idx.isValid() else None
		return key[1] if key and key[0] == "d" else None

	def todayat(self, key, pos):
		"""the day a study of row key dragged to viewport point pos goes
		into: that of the row of another day there, of a week's or a
		day's study; else None (the chip moves among its row's)"""
		day = self.dayat(pos)
		return day if key[0] in ("w", "d") and day is not None and ("d", day) != key else None

	def dropindex(self, key, x):
		"""the place among the studies of row key (not counting the one
		dragged) for a chip let go at viewport x"""
		chips = studychips(QRectF(self.tree.visualRect(self.tree.indexFromItem(self.rows[key]))),
			QFontMetricsF(self.tree.font()), key[0], self.chipsof(key))
		dragged = self.chipdown[1] if self.chipdown else None
		return sum(1 for label, box in chips if isstudy(label) and label != dragged and box.center().x() < x)

	def held(self):
		"""the mouse held on a chip: its label edited there"""
		if not self.chipdown or self.chipdown[1] is None:
			return
		key, label, _ = self.chipdown
		self.chipdown = None
		self.eatmouse = True
		self.editchip(key, label)

	def editchip(self, key, label):
		"""edit the label of study label of row key on its chip: Return renames it, Esc leaves it"""
		box = next((b for l, b in studychips(QRectF(self.tree.visualRect(self.tree.indexFromItem(self.rows[key]))),
			QFontMetricsF(self.tree.font()), key[0], self.chipsof(key)) if l == label), None)
		if box is None:
			return
		ed = QLineEdit(label, self.tree.viewport())
		ed.setFrame(True)
		ed.setGeometry(box.adjusted(-2, -2, 60, 2).toRect())
		ed.selectAll()
		self.chipeditor = ed
		done = []
		def finish(keep):
			if done:
				return
			done.append(True)
			text = ed.text()
			self.chipeditor = None
			ed.deleteLater()
			if keep and text.strip() and text.strip() != label:
				self.win.renamestudy(key, label, text)
			self.tree.setFocus()
		ed.returnPressed.connect(lambda: finish(True))
		ed.editingFinished.connect(lambda: finish(True))
		ed.installEventFilter(self)
		ed.escape = lambda: finish(False)
		ed.show()
		ed.setFocus()

	def select(self, key):
		self.tree.viewport().update()	# its chips
		it = self.rows.get(key)
		self.tree.blockSignals(True)
		if it is None:
			self.tree.setCurrentItem(None)
		else:
			p = it.parent()
			while p is not None:
				p.setExpanded(True)
				k = self.groupkey(p)
				if k is not None and self.expanded is not None:
					self.expanded.add(k)
				p = p.parent()
			self.tree.setCurrentItem(it)
			self.tree.scrollToItem(it)
		self.tree.blockSignals(False)
		self.updateallbtn()

	def clicked(self, it, _col):
		"""a click on a closed year, month or week opens it and goes to its
		first row (the week, for a week), as if it had been open; on an
		open year or month it closes it"""
		key = it.data(0, KEYROLE) if it is not None else None
		if key and self.studyat(key) not in (None, (None,)):
			self.picked.emit(*key, None)	# the row shown with a study: all its drawings
			return
		if it is None or not it.childCount():
			return
		if it.isExpanded():
			if it.data(0, KEYROLE) is None:
				it.setExpanded(False)
			return
		it.setExpanded(True)
		first = it
		while first is not None and not first.data(0, KEYROLE):
			first = first.child(0) if first.childCount() else None
			if first is not None and not first.data(0, KEYROLE):
				first.setExpanded(True)
		if first is not None and first is not self.tree.currentItem():
			self.tree.setCurrentItem(first)	# picked by changed
			self.tree.scrollToItem(first)

	def changed(self, it, _prev):
		key = it.data(0, KEYROLE) if it is not None else None
		if key:
			self.picked.emit(*key, None)
