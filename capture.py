#
# adding a capture to the journal: guess its date from the dates written in
# the image (read with the OCR), in its file name and the file's own date,
# let the user confirm or change it, and copy it with the right name.
#
import json
import os
from util.busy import Busy
from util.upath import showpath
import sys
import re
import shutil
from collections import Counter
from datetime import date, datetime, timedelta

import numpy as np

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
	QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QVBoxLayout
)

from journal import capturename, htfstem, parsename
import dataview
import m15
from util.ocrworker import OCRWorker

IMAGEEXTS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff")
MONTHS = {"ene": 1, "jan": 1, "feb": 2, "mar": 3, "abr": 4, "apr": 4, "may": 5, "jun": 6,
	"jul": 7, "ago": 8, "aug": 8, "sep": 9, "set": 9, "oct": 10, "nov": 11, "dic": 12, "dec": 12}
MON = "(" + "|".join(MONTHS) + r")[a-z]*\.?"
YMD = re.compile(r"(?<!\d)(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)")	# 2026-10-14
YYMMDD = re.compile(r"(?<!\d)(\d{2})-(\d{2})-(\d{2})(?!\d)")		# 26-10-14, as in the charts
DMY = re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})(?!\d)")	# 14/10/2026
DMONY = re.compile(r"(?<!\d)(\d{1,2})\s+(?:de\s+)?" + MON + r"(?:\s+(?:de\s+)?(\d{4}))?", re.IGNORECASE)	# 14 oct 2026
# Oct 14, 2026; not "mar", which is also Tuesday in Spanish (mar 26-10-13)
MONDY = re.compile(r"\b" + MON.replace("|mar|", "|") + r"\s+(\d{1,2})(?:,?\s+(\d{4}))?(?![\d.,-])", re.IGNORECASE)

def isimage(path):
	return path.lower().endswith(IMAGEEXTS)

def mkdate(y, m, d):
	y = int(y)
	if y < 100:
		y += 2000
	try:
		x = date(y, int(m), int(d))
	except ValueError:
		return None
	return x if 2000 <= x.year <= 2099 else None

def datesin(texts, year=None):
	"""the dates written in texts, with how many times each one is there,
	in the order they are first found. year is used for dates written
	without one."""
	year = year or date.today().year
	found = Counter()
	for t in texts:
		ds = []	# (where in t, date)
		for m in YMD.finditer(t):
			ds.append((m.start(), mkdate(*m.groups())))
		for m in YYMMDD.finditer(t):
			ds.append((m.start(), mkdate(*m.groups())))
		for m in DMY.finditer(t):
			ds.append((m.start(), mkdate(m.group(3), m.group(2), m.group(1))))
		for m in DMONY.finditer(t):
			ds.append((m.start(), mkdate(m.group(3) or year, MONTHS[m.group(2).lower()[:3]], m.group(1))))
		for m in MONDY.finditer(t):
			ds.append((m.start(), mkdate(m.group(3) or year, MONTHS[m.group(1).lower()[:3]], m.group(2))))
		found.update(d for _, d in sorted(ds, key=lambda x: x[0]) if d is not None)
	return found

def filedate(path):
	"""the day the file was last changed"""
	return datetime.fromtimestamp(os.stat(path).st_mtime).date()

def kindof(d):
	"""the date and kind for a capture of day d: a weekend day is for a week
	profile, named on its Sunday; any other day is for that day"""
	if d.weekday() >= 5:
		return weekname(d), True
	return d, False

def guess(path, raw=None):
	"""the date and kind (week profile or not) of the capture at path, and the
	dates that were considered: [(date, where)...], best first. raw is what
	the OCR read in the image, [[text, confidence]...], None if not read yet.

	Charts show the days before the one they are about too, so the guess is
	the last date in the image that isn't after the day the file was last
	changed, or that day when there is none. But when the image has a Sunday
	and the Friday after it, it is a week profile and the Sunday is the
	guess. A weekend day is a week profile, named on its Sunday. One of
	DayJournal's own images says its day (see readfacts)."""
	facts = readfacts(path) or {}
	if facts.get("kind") in ("d", "w") and facts.get("day"):
		d = date.fromisoformat(facts["day"])
		where = "DayJournal's chart"
		return (weekname(d), True, [(weekname(d), where)]) if facts["kind"] == "w" else (*kindof(d), [(d, where)])
	fd = filedate(path)
	inimage = datesin([t for t, _ in raw or []], fd.year)
	cands = [(d, f"in the image ({n} time{'s' if n > 1 else ''})") for d, n in inimage.items()]
	sundays = [d for d in inimage if d.weekday() == 6 and d + timedelta(days=5) in inimage]
	before = [d for d in inimage if d <= fd]
	if sundays:
		best = max(sundays)
	elif before:
		best = max(before)
	else:
		best = fd
	if fd not in inimage:
		cands.append((fd, "the day the file was changed"))
	cands.sort(key=lambda c: c[0] != best)	# the guess first, the others as found
	best, week = kindof(best)
	return best, week, cands

HTFTF = re.compile(r"(?<![\w.])(1D|1W|2W|1M|3M|6M|12M)(?![\w.])")	# the time frames TradingView names in its header
YEAR = re.compile(r"(?<![\w.,:/-])(20\d\d)(?![\w.,:/-])")	# a year alone, as on the time axis of a chart of weeks

def htfguess(path, raw=None):
	"""whether the capture at path looks like one of high time frames (days,
	weeks or months), and the date it would be named on, the first day in
	it: (htf, date). raw is what the OCR read, as for guess. It is when
	its header names such a time frame (1D, 1W, 1M...), when its time axis
	has two years or more, or when the dates in it are two months or more
	apart; the date is the first one found, else the first of January of
	the first year, else the day the file was changed"""
	texts = [t for t, _ in raw or []]
	fd = filedate(path)
	ds = sorted(datesin(texts, fd.year))
	years = sorted({int(y) for t in texts for y in YEAR.findall(t)})
	tf = any(HTFTF.search(t) for t in texts)
	htf = tf or len(years) >= 2 or (len(ds) >= 2 and (ds[-1] - ds[0]).days >= 60)
	if ds:
		first = ds[0]
	elif years:
		first = date(years[0], 1, 1)
	else:
		first = fd
	return htf, first

TFTEXT = re.compile(r"(?:^|[·.•-]\s*)(\d{1,3})([hH]?)(?:\s*[·.•-]|$)")	# the time frame in TradingView's header: · 2 ·, 1h
AXISTIME = re.compile(r"^(\d{1,2})[:.;,*](\d{2})$")	# a time on the time axis, as the OCR reads it: 01:30, 01.30
DJTF = re.compile(r"[mMhH]\d{1,3}|[DWM]")	# the time frame as DayJournal's title key writes it: m1, h4, D (read M1 too)
EXCHANGE = re.compile(r"^[A-Z]{2,6}$")	# the exchange after the time frame in the header: CME
HEADER = 0.08	# TradingView's header (symbol · time frame · exchange) is above this share of a capture's height
PRICETEXT = re.compile(r"^(\d{1,3}(?:[.,]\d{3})+|\d+)(?:[.,](\d{1,2}))?$")	# 27.560,00 27,560.00 27560.5
PRICEAXIS = 0.8	# the price axis is right of this share of a capture's width
TIMEAXIS = 0.8	# and the time axis under this share of its height
STRIPZOOM = 3	# the header strip with the time frame is read again this much larger (a lone 1 is missed)
INK = 40	# a pixel this far (in any of r, g, b) from the colour most seen around it in its row is drawn on (a candle)
INKBLOCK = 200	# the colour around a pixel: that most seen in its row in blocks this wide
INKGAP = 2	# pixels of a candle's run that may be missing (a wick's antialiasing)
MATCHED = 0.5	# the share of candle ends that must fit the price scale found, for it to be taken
MATCHPX = 2	# how far (pixels) an end may be off the scale and still fit it

def tfin(texts, tfs):
	"""the time frame in minutes, one of tfs, written in texts [[text,
	confidence]], alone (2) or in a title (Futures · 2 · CME), or as
	DayJournal's key (m1, h4), the surest; not the decimals of a price
	(C 26367.5); None"""
	best, tf = 0.0, None
	for t, conf in texts:
		t = t.strip()
		words = [x.strip("()[]{}|") for x in t.split()]
		got = [m15.parsetf(x if x in "DWM" else x.lower()) for x in words if DJTF.fullmatch(x)]
		for m in TFTEXT.finditer(t):
			if m.start() > 0 and t[m.start() - 1].isdigit():	# after a digit and a point: a price's decimals
				continue
			got.append(int(m.group(1)) * (60 if m.group(2) else 1))
		for n in got:
			if n in tfs and conf > best:
				best, tf = conf, n
	return tf

def titleof(raw, boxes, h):
	"""the box of the title of the header of a capture h pixels high (the
	text on its top line with the most letters: not the prices of the last
	candle, longer), or None"""
	up = [(sum(c.isalpha() for c in t), b) for (t, _), b in zip(raw or [], boxes or []) if (b[1] + b[3]) / 2 <= HEADER * h]
	if not up:
		return None
	top = min(up, key=lambda x: x[1][1])[1]	# on the top line: not a label drawn under it (London)
	line = [x for x in up if abs((x[1][1] + x[1][3]) / 2 - (top[1] + top[3]) / 2) <= (top[3] - top[1]) / 2]
	return max(line)[1]

def tfof(raw, boxes, h, tfs):
	"""the time frame of a capture h pixels high: the one its title line
	names (not a number under it, as the quantity to buy), as the OCR read
	it (raw, with boxes); None when not found"""
	tb = titleof(raw, boxes, h)
	if tb is None:
		return None
	online = [r for r, b in zip(raw, boxes) if tb[1] <= (b[1] + b[3]) / 2 <= tb[3] and b[0] >= tb[0]]
	return tfin(online, tfs)

def tfstrip(raw, boxes, h):
	"""the part of the title line of a capture h pixels high where the time
	frame is, from the end of the title through the exchange, (x0, y0, x1, y1), to be
	read again larger; None without a title"""
	tb = titleof(raw, boxes, h)
	if tb is None:
		return None
	th = tb[3] - tb[1]
	after = [b[2] for (t, _), b in zip(raw, boxes) if EXCHANGE.match(t.strip()) and b[0] > tb[2]
		and tb[1] <= (b[1] + b[3]) / 2 <= tb[3]]
	x1 = min(after) if after else tb[2] + 6 * th	# the exchange in it: the OCR reads a lone 1 better between words
	return max(0, tb[2] - 3 * th), max(0, tb[1] - th / 2), x1 + th / 2, tb[3] + th / 2

def pricein(text):
	"""the price written in text as TradingView does (27.560,00, 27,560.00), or None"""
	m = PRICETEXT.match(text.strip())
	if m is None:
		return None
	whole = float(m.group(1).replace(".", "").replace(",", ""))
	dec = m.group(2) or ""
	return whole + (float(dec) / 10 ** len(dec) if dec else 0)

def fitline(pts):
	"""(a, b, those kept) of the line v = a * u + b through points [(u, v,
	...)], those far off it (misread) left out one by one; None without
	two that agree"""
	pts = list(pts)
	while len({q[0] for q in pts}) >= 2:
		us, vs = np.array([q[0] for q in pts]), np.array([q[1] for q in pts])
		a, b = np.polyfit(us, vs, 1)
		res = np.abs(vs - (a * us + b))
		worst = int(res.argmax())
		span = vs.max() - vs.min()
		if res[worst] <= max(1e-9, 0.01 * span):
			return float(a), float(b), pts
		pts.pop(worst)
	return None

def axesof(raw, boxes, w, h, hidden=()):
	"""(hours of x, price of y, x where the price axis starts): functions
	mapping a point of a capture of a day (w by h pixels) to its time
	(hours from midnight, under 0 the day before; of a candle's middle)
	and price, fitted to the labels of its time and price axes the OCR
	read (raw, with their boxes); either is None when there aren't two
	that agree, and the axis at w without one. hidden, [(h0, h1)] in
	hours, are the times cut out of it (a chart with parts hidden, see
	hides.py): the times are fitted as drawn, with them out"""
	cuts = [(a, b, 0) for a, b in sorted(hidden) if b > a]
	times, prices = [], []
	for (t, _), (x0, y0, x1, y1) in zip(raw or [], boxes or []):
		x, y = (x0 + x1) / 2, (y0 + y1) / 2
		if x > PRICEAXIS * w:
			p = pricein(t)
			if p is not None:
				prices.append((y, p, x0))
		if y > TIMEAXIS * h:
			m = AXISTIME.match(t.strip())
			if m is not None and int(m.group(1)) < 24 and int(m.group(2)) < 60:
				hr = int(m.group(1)) + int(m.group(2)) / 60
				times.append((x, dataview.squeezed(hr - 24 if hr >= 18 else hr, cuts)))
	if prices:	# not the numbers of the labels drawn there (fib levels, sizes)
		mid = float(np.median([q[1] for q in prices]))
		prices = [q for q in prices if abs(q[1] - mid) < 0.5 * mid]
	tl = fitline(times) if len(times) >= 2 else None
	pl = fitline(prices) if len(prices) >= 2 else None
	hours = (lambda x, a=tl[0], b=tl[1]: dataview.unsqueezed(a * x + b, cuts)) if tl and tl[0] > 0 else None
	price = (lambda y, a=pl[0], b=pl[1]: a * y + b) if pl and pl[0] < 0 else None
	edge = float(np.median([q[2] for q in pl[2]])) if price is not None else w
	return hours, price, edge

def inkof(img):
	"""a mask of the pixels of img (h by w by 3, uint8) unlike the colour
	most seen around them in their row: candles, text, vertical lines; not
	the background, nor boxes or horizontal lines across it"""
	h, w = img.shape[:2]
	a = img.astype(np.int16)
	code = (a[:, :, 0] >> 3 << 10) | (a[:, :, 1] >> 3 << 5) | (a[:, :, 2] >> 3)
	bg = np.empty_like(a)
	for x in range(0, w, INKBLOCK):
		for y in range(h):
			vals, counts = np.unique(code[y, x:x + INKBLOCK], return_counts=True)
			m = vals[counts.argmax()]
			bg[y, x:x + INKBLOCK] = (m >> 10 << 3) + 4, (m >> 5 & 31) << 3 | 4, (m & 31) << 3 | 4
	return np.abs(a - bg).max(axis=2) > INK

def runof(col):
	"""(top, bottom) of the longest run of True in col (gaps of INKGAP
	bridged), or None"""
	ys = np.flatnonzero(col)
	if not len(ys):
		return None
	cuts = np.flatnonzero(np.diff(ys) > INKGAP + 1)
	starts, ends = np.r_[0, cuts + 1], np.r_[cuts, len(ys) - 1]
	k = int(np.argmax(ys[ends] - ys[starts]))
	return int(ys[starts[k]]), int(ys[ends[k]])

def candlefit(img, xs, hi, lo, top, bottom):
	"""price of y for a capture without a price axis: the scale that puts
	candles with highs hi and lows lo, centred at xs (pixels of img, h by
	w by 3), where their wicks are drawn between rows top and bottom.
	(price fn, share of candle ends that fit it), or (None, 0)"""
	ink = inkof(img[top:bottom])
	w = ink.shape[1]
	xs = np.asarray(xs, dtype=float)
	keep = (xs >= 1) & (xs < w - 1)
	xs, hi, lo = xs[keep], np.asarray(hi, dtype=float)[keep], np.asarray(lo, dtype=float)[keep]
	if len(xs) < 2:
		return None, 0
	# the centres the time axis gives may be a pixel or two off: the shift
	# that puts most ink under them (wicks, in the middle of their bodies)
	step = (xs[-1] - xs[0]) / max(1, len(xs) - 1)
	shifts = np.arange(-step / 2, step / 2 + 0.25, 0.5)
	inside = lambda d: np.clip(np.rint(xs + d).astype(int), 0, w - 1)
	dx = max(shifts, key=lambda d: ink[:, inside(d)].sum())
	pts = []
	for x, h, l in zip(inside(dx), hi, lo):
		r = runof(ink[:, x])
		if r is not None:
			pts += [(h, r[0] + top), (l, r[1] + top)]
	if len(pts) < 4:
		return None, 0
	p, y = np.array(pts).T
	ok = np.ones(len(p), dtype=bool)
	for _ in range(10):	# least squares, the ends far off it (text, lines) left out
		a, b = np.polyfit(p[ok], y[ok], 1)
		res = np.abs(y - (a * p + b))
		new = res <= max(MATCHPX, 3 * float(np.median(res[ok])))
		if (new == ok).all() or new.sum() < 4:
			break
		ok = new
	fit = float((res <= MATCHPX).mean())
	if a >= 0 or fit < MATCHED:
		return None, fit
	return (lambda y, a=float(a), b=float(b): (y - b) / a), fit

def bycandles(path, raw, boxes, hours, bars):
	"""price of y for the capture at path without a price axis, by
	matching its candles to bars (wall, o, h, l, c, zero: those of its day
	in its time frame, as m15.Data.bars), placed by hours (see axesof);
	the plot between the header and the labels of the time axis (raw,
	boxes, as the OCR read them). (price fn, share of candle ends that
	fit), or (None, 0)"""
	from PIL import Image
	with Image.open(path) as im:
		img = np.asarray(im.convert("RGB"))
	h = img.shape[0]
	axis = [b[1] for (t, _), b in zip(raw or [], boxes or []) if b[1] > TIMEAXIS * h and AXISTIME.match(t.strip())]
	top, bottom = int(HEADER * h), int(min(axis, default=h))
	wall, o, hi, lo, c, zero = bars
	a, b = hours(1) - hours(0), hours(0)
	xs = ((wall - zero) / 3600 - b) / a
	return candlefit(img, xs, hi, lo, top, bottom)

def ondata(drawing, hours, price, g):
	"""drawing (see viewer.drawingdata), made on a capture of a day whose
	times and prices are hours and price (see axesof), moved onto the
	data chart of that day of geometry g"""
	import dataview
	return dataview.movedrawing(drawing, lambda q: [round(g.X(hours(q[0]) + g.cw / 2), 1), round(g.Y(price(q[1])), 1)])

def weekname(d):
	"""the date in the name of the week profile for the week of d, or for the week
	starting the next Monday when d is a weekend day: the Sunday before that week"""
	if d.weekday() == 6:
		return d
	if d.weekday() == 5:
		return d + timedelta(days=1)
	return d - timedelta(days=d.weekday() + 1)

FACTSKEY = "DayJournal"	# the text of a PNG DayJournal saved with what its chart shows (see chartfacts)
FACTSVERSION = 1

def withfacts(img, facts):
	"""QImage img with facts (a dict: see DataModeMixin.chartfacts) kept in
	it, to be saved as PNG: RoadBook and DayJournal read them back
	(readfacts) instead of guessing from the pixels"""
	if facts:
		img.setText(FACTSKEY, json.dumps({**facts, "version": FACTSVERSION}, ensure_ascii=False))
	return img

def readfacts(path):
	"""the facts DayJournal kept in the PNG at path (see withfacts), or
	None: not one of its own, or not readable"""
	from PySide6.QtGui import QImageReader
	text = QImageReader(path).text(FACTSKEY)
	if not text:
		return None
	try:
		facts = json.loads(text)
	except ValueError:
		return None
	return facts if isinstance(facts, dict) else None

def savecapture(journal, src, name, replace=(), title="", facts=None):
	"""copy the image at src into the journal as name, as a PNG. replace
	are captures removed first, once the copy is made, with their drawings
	and tags; their notes are kept for the new one. title is the one
	shown for it in the list (HTF captures); facts, what its chart shows,
	kept in it (see withfacts). The path saved."""
	dst = journal.file(name)
	journal.makefolder(name)
	replaced = [e.name for e in replace]
	if os.path.exists(dst) and name not in replaced:
		raise OSError(f"{name} is already there")
	tmp = dst + ".tmp"
	try:
		if src.lower().endswith(".png") and not facts:
			shutil.copy2(src, tmp)
		else:
			img = withfacts(QImage(src), facts)
			if img.isNull() or not img.save(tmp, "PNG"):
				raise OSError(f"can't convert {os.path.basename(src)} to PNG")
	except OSError:
		if os.path.exists(tmp):
			os.remove(tmp)
		raise
	syncfile(tmp)
	notes = "\n\n".join(e.notes.strip() for e in replace if e.notes and e.notes.strip())
	for e in replace:
		journal.delete(e)
	os.replace(tmp, dst)
	syncfile(journal.dir)
	journal.load()
	if notes or title:
		e = journal.find(name)
		e.title = " ".join(title.split())
		journal.savenotes(e, notes + "\n" if notes else "")
	return dst

def syncfile(path):
	"""make sure what was written to file (or the names in folder) path is
	on the disk, not just in the system's buffers"""
	try:
		fd = os.open(path, os.O_RDONLY)
	except OSError:
		return
	try:
		os.fsync(fd)
	except OSError:
		pass	# folders can't be synced on some systems
	finally:
		os.close(fd)

def safecopy(src, dst):
	"""whether dst, the capture saved from image src, is on disk and
	reads as the same image"""
	if not os.path.isfile(dst) or os.path.getsize(dst) == 0:
		return False
	if src.lower().endswith(".png") and os.path.getsize(src) != os.path.getsize(dst):
		return False
	a, b = QImage(src), QImage(dst)
	return not b.isNull() and (a.isNull() or a.size() == b.size())

def totrash(path):
	"""move the file at path to the Trash (Recycle Bin); whether it went"""
	from PySide6.QtCore import QFile
	def move():
		ok = QFile.moveToTrash(path)
		return ok[0] if isinstance(ok, tuple) else bool(ok)
	if move():
		return True
	if sys.platform.startswith("linux"):	# Qt doesn't make the folder the trash goes in
		data = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
		try:
			os.makedirs(data, exist_ok=True)
		except OSError:
			return False
		return move()
	return False

def injournal(journal, src):
	"""whether src is already one of the images of the journal"""
	n = os.path.basename(src)
	return parsename(n) is not None and os.path.realpath(os.path.abspath(src)) == os.path.realpath(journal.file(n))

class CaptureDialog(QDialog):
	"""asks for the date of a capture being added; the OCR reads the dates
	written in it meanwhile. raw has what it read, if it finished.
	With entry, it changes the date of that capture of the journal instead,
	using the text read before."""
	def __init__(self, journal, src, parent=None, entry=None):
		super().__init__(parent)
		self.journal = journal
		self.src = src
		self.entry = entry
		self.raw = None
		self.touched = entry is not None	# the user changed the date or kind
		self.setting = False
		self.setWindowTitle("Add Capture" if entry is None else "Change Date")
		lay = QVBoxLayout(self)
		pv = QLabel()
		pm = QPixmap(src)
		if not pm.isNull():
			pv.setPixmap(pm.scaled(560, 340, Qt.AspectRatioMode.KeepAspectRatio,
				Qt.TransformationMode.SmoothTransformation))
		pv.setAlignment(Qt.AlignmentFlag.AlignCenter)
		lay.addWidget(pv)
		form = QFormLayout()
		srcl = QLabel(os.path.basename(src))
		srcl.setToolTip(showpath(src))
		form.addRow("Capture:", srcl)
		self.cands = QComboBox()
		self.cands.setToolTip("the dates found for this capture; pick one to use it")
		self.cands.activated.connect(self.candpicked)
		form.addRow("Dates found:", self.cands)
		self.dateedit = QDateEdit()
		self.dateedit.setCalendarPopup(True)
		self.dateedit.setDisplayFormat("ddd d MMM yyyy")
		self.dateedit.dateChanged.connect(self.datechanged)
		form.addRow("Date:", self.dateedit)
		self.weekbox = QCheckBox("Week profile")
		self.weekbox.setToolTip("a week profile is named on the Sunday before its week")
		self.weekbox.toggled.connect(self.weektoggled)
		form.addRow("", self.weekbox)
		self.htfbox = QCheckBox("High time frames (HTF)")
		self.htfbox.setToolTip("a chart of days, weeks or months, listed under HTF at the top of the list and "
			"named on the first day in it (htf220103.png); guessed from what is written in it")
		self.htfbox.toggled.connect(self.htftoggled)
		form.addRow("", self.htfbox)
		self.titleedit = QLineEdit()
		self.titleedit.setPlaceholderText("its date")
		self.titleedit.setToolTip("what the list shows for this HTF capture instead of its first date; "
			"it names the file too: 2022 rangos → htf2022-rangos.png, then htf2022-rangosb.png...")
		self.titleedit.textChanged.connect(lambda _: self.updatename())
		form.addRow("Title:", self.titleedit)
		self.titlelabel = form.labelForField(self.titleedit)
		self.namel = QLineEdit()
		self.namel.setToolTip("the file name; HTF ones can be changed, as long as they start with htf")
		self.namel.textEdited.connect(self.nameedited)
		self.namedit = False	# the user wrote the name
		form.addRow("Saved as:", self.namel)
		self.replacebox = QCheckBox("Replace the capture there")
		self.replacebox.setToolTip("remove the captures of that day (or week) and their drawings, "
			"and save this one instead; their notes are kept")
		self.replacebox.toggled.connect(lambda _: self.updatename())
		if entry is None:
			form.addRow("", self.replacebox)
		lay.addLayout(form)
		self.status = QLabel("Reading the dates in the image…")
		self.status.setStyleSheet("color: gray")
		lay.addWidget(self.status)
		self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
		self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Add" if entry is None else "Change")
		self.buttons.accepted.connect(self.accept)
		self.buttons.rejected.connect(self.reject)
		lay.addWidget(self.buttons)
		self.ocr = None
		if entry is not None:
			d = entry.day
			self.weekbox.setChecked(entry.week)
			self.htfbox.setChecked(entry.htf)
			self.titleedit.setText(entry.title)
			if entry.stem and not entry.title:	# named by hand: keep its name
				self.namedit = True
				self.namel.setText(entry.name)
			self.dateedit.setDate(QDate(d.year, d.month, d.day))
			c = journal.cache.get(entry.name)
			if c is not None:
				self.raw = c["raw"]
				n = len(datesin([t for t, _ in self.raw]))
				self.status.setText(f"{n} date{'s' if n != 1 else ''} found in the image." if n
					else "No dates found in the image.")
			else:
				self.status.setText("The image has not been read yet.")
			self.setguess()
			return
		self.setguess()
		self.ocr = OCRWorker("", [(src, src)], self)
		self.ocr.tagged.connect(self.tagged)
		self.ocr.failed.connect(self.ocrfailed)
		self.ocr.finished.connect(self.ocrdone)
		self.reading = Busy(self)
		self.ocr.start()

	def setguess(self):
		d, week, cands = guess(self.src, self.raw)
		htf, first = htfguess(self.src, self.raw)
		if htf:	# named on its first day
			d, week = first, False
		self.candlist = cands
		self.cands.clear()
		for c, where in cands:
			self.cands.addItem(f"{c:%a %d %b %Y} — {where}")
		if not self.touched:
			self.setting = True
			self.htfbox.setChecked(htf)
			self.weekbox.setChecked(week)
			self.dateedit.setDate(QDate(d.year, d.month, d.day))
			self.setting = False
		self.updatename()

	def tagged(self, _dir, _name, raw):
		self.raw = raw
		self.setguess()
		n = len(datesin([t for t, _ in raw]))
		self.status.setText(f"{n} date{'s' if n != 1 else ''} found in the image." if n else "No dates found in the image.")

	def ocrfailed(self, _name, err):
		self.status.setText(f"Can't read the image: {err}")

	def ocrdone(self):
		self.reading.done()
		if self.raw is None and self.status.text().startswith("Reading"):
			self.status.setText("The image could not be read.")

	def candpicked(self, i):
		"""use date i found: a weekend day is for a week profile (named on its
		Sunday), any other one for a day; the box can be changed afterwards"""
		if 0 <= i < len(self.candlist):
			d, week = kindof(self.candlist[i][0])
			if self.htf():
				d, week = self.candlist[i][0], False
			self.touched = True
			self.setting = True
			self.weekbox.setChecked(week)
			self.dateedit.setDate(QDate(d.year, d.month, d.day))
			self.setting = False
			self.updatename()

	def datechanged(self, _qd):
		if not self.setting:
			self.touched = True
		self.updatename()

	def htftoggled(self, on):
		if on and self.weekbox.isChecked():
			self.weekbox.setChecked(False)
		if not self.setting:
			self.touched = True
			if on:	# the first day in it
				_, first = htfguess(self.src, self.raw)
				self.setting = True
				self.dateedit.setDate(QDate(first.year, first.month, first.day))
				self.setting = False
		self.updatename()

	def htf(self):
		return self.htfbox.isChecked()

	def title(self):
		"""the title for an HTF capture, "" for others"""
		return " ".join(self.titleedit.text().split()) if self.htf() else ""

	def stem(self):
		"""what names the file instead of the date: from the title of HTF captures"""
		return htfstem(self.title())

	def nameedited(self, _text):
		self.namedit = True
		self.updatename()

	def typedname(self):
		"""the HTF name written, made a .png; None when it is not one or
		is taken"""
		n = self.namel.text().strip()
		if n and not n.lower().endswith(".png"):
			n += ".png"
		e = parsename(n)
		if e is None or not e.htf or e.week:
			return None
		if (self.entry is None or n != self.entry.name) and os.path.exists(self.journal.file(n)):
			return None
		return n

	def weektoggled(self, on):
		if on and self.htfbox.isChecked():
			self.htfbox.setChecked(False)
		if not self.setting:
			self.touched = True
			d = self.date()
			if on and d.weekday() != 6:
				self.setting = True
				d = weekname(d)
				self.dateedit.setDate(QDate(d.year, d.month, d.day))
				self.setting = False
		self.updatename()

	def date(self):
		return self.dateedit.date().toPython()

	def week(self):
		return self.weekbox.isChecked() and not self.htf()

	def there(self):
		"""the captures already there for the date and kind chosen"""
		if self.entry is not None:
			return []
		return self.journal.capturesof(self.date(), self.week(), self.htf(), self.stem())

	def replaced(self):
		"""the captures this one replaces"""
		return self.there() if self.replacebox.isChecked() else []

	def name(self):
		if self.htf() and self.namedit:
			return self.typedname()
		if self.replaced():
			return capturename(self.date(), self.week(), htf=self.htf(), stem=self.stem())
		return self.journal.newname(self.date(), self.week(), self.entry, self.htf(), self.stem())

	def updatename(self):
		there = self.there()
		self.replacebox.setEnabled(bool(there))
		if len(there) > 1:
			self.replacebox.setText(f"Replace the {len(there)} captures there")
		else:
			self.replacebox.setText(f"Replace {there[0].name}" if there else "Replace the capture there")
		self.titleedit.setVisible(self.htf())
		self.titlelabel.setVisible(self.htf())
		self.namel.setReadOnly(not self.htf())
		if not self.htf():
			self.namedit = False
		n = self.name()
		if not self.namedit:
			self.namel.setText(n or "no more letters left for that day")
		self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(n is not None)

	def done(self, r):
		if self.ocr is not None:
			self.ocr.stop()
			self.reading.done()
		super().done(r)
