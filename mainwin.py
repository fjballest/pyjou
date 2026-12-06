#
# the main window: the images of a journal on the left, found by a search
# and a calendar, and the image with its tags and notes on the right
#
import copy
import html
from types import SimpleNamespace
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import json
import os
import sys
import time
import zipfile

from PySide6.QtCore import QDate, QEvent, QObject, QFileSystemWatcher, QMimeData, QPoint, QPointF, QRect, QRectF, QSize, QStandardPaths, Qt, QTimer, QUrl
from PySide6.QtGui import (
	QAction, QActionGroup, QBrush, QColor, QCursor, QDesktopServices, QDrag, QFont, QIcon, QKeySequence, QPainter, QPalette, QPen, QPixmap, QPolygonF, QTextCharFormat
)
from PySide6.QtWidgets import (
	QAbstractItemView, QApplication, QCalendarWidget, QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
	QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPlainTextEdit,
	QFrame, QInputDialog, QProgressBar, QSizePolicy, QSplitter, QStackedWidget, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QTableView, QToolTip, QToolBar, QToolButton, QTreeWidget, QTreeWidgetItem,
	QVBoxLayout, QWidget, QDialogButtonBox
)

from capture import IMAGEEXTS, CaptureDialog, injournal, isimage, safecopy, savecapture, totrash, weekname
from journal import Journal, defaultjournals, setdrawing, groupkeys, tradedir, weekno
from util.ocrworker import startocr
from search import Search
from util.drawbar import DrawBar, applystyle, glyph
from util.viewer import ImageView, renderfile
from weekprof import Profiles, dayprofile, matches, partial, similarity
from weekedit import ProfileEditor
from rail import withrail
from util import winlayout
from shiboken6 import isValid
from util.winlayout import windowmenu
from version import VERSION
from util.helpwin import addtopics, showguide
import m15
import news
from util.upath import showpath, samepath, uniqpaths
import autofeed
import jconf
import indicators
import dataview
from dataview import ChartItem, DataPanel, Geom, drawpts, mapdrawing, render, widened
import tempfile

RECENTMAX = 10
CLIPMIME = "application/x-pyjou-capture"	# {"dir", "name", "cut"} of a capture cut or copied
SEARCHTIP = ("<p>Show the images whose tags or notes have these words, ignoring case.</p>"
	"<p>Words one after another must all be there, <b>|</b> means or, <b>!</b> means not, "
	"and parentheses group: <code>(a b) | !(c d)</code>.</p>"
	"<p>Starting with <b>?</b> it is a query, run with Return in View ▸ Queries: "
	"<code>? share day takes asia.low</code>.</p>"
	"<p>A final lowercase s is optional (EQL finds EQLs) and <b>*</b> matches any letters "
	"within a word (EQ*). Esc empties the search.</p>"
	"<p>A word also finds its aliases, kept in the journal's aliases.txt (Edit ▸ Aliases…): "
	"with <code>news: NFP, PPI, CPI</code>, news also finds NFP, PPI and CPI.</p>")

ALIASHELP = ("One word per line, then : and the words it also finds, separated by commas. "
	"Case and a final s don't matter. # starts a comment.")

def settings():
	from util import appconf
	return appconf.djsettings()	# ~/lib/dayjournal/settings

def libdir():
	"""the folder with the program's own data, for every journal (the news
	dates fetched, the indicators imported): ~/lib/dayjournal, which takes
	what was kept before in the system's data folder"""
	from util import appconf
	old = os.path.join(QStandardPaths.writableLocation(
		QStandardPaths.StandardLocation.GenericDataLocation), "DayJournal")
	return appconf.datadir("dayjournal", old)

def trashdropped():
	"""whether captures dragged in go to the Trash once added (File ▸ Move Dropped Captures to Trash)"""
	return settings().value("trashdropped", True) not in (False, "false")

# where temporary directories are made: /tmp, and /var/folders on macOS
TEMPDIRS = ("/tmp", "/var/tmp", "/var/folders")

def journalconf(dir):
	"""the settings of journal dir (jconf.py): its name, data and TradingView
	symbols and auto-download; the TradingView symbol used before they were
	kept in the journal comes from the program's settings"""
	return jconf.load(dir, lambda sym: str(settings().value("tvsymbol/" + sym, "") or ""))

autofeed.CONF = journalconf

def tileorder(at, cells):
	"""cells put in the order of the points at (the centers of the windows
	to tile), so that each window goes to a cell near where it is: the
	order with the least sum of squared distances (tried them all for up
	to seven windows, else one by one, nearest first)"""
	import itertools
	def d2(p, c):
		q = c.center()
		return (p.x() - q.x()) ** 2 + (p.y() - q.y()) ** 2
	n = len(at)
	if n <= 7:
		best = min(itertools.permutations(range(n)), key=lambda o: sum(d2(at[i], cells[o[i]]) for i in range(n)))
		return [cells[k] for k in best]
	free, out = list(range(n)), []
	for p in at:
		k = min(free, key=lambda k: d2(p, cells[k]))
		free.remove(k)
		out.append(cells[k])
	return out

def istemp(path):
	"""whether path is in a temporary directory, as the tests make"""
	import tempfile
	p = os.path.realpath(path)
	for t in {os.path.realpath(t) for t in TEMPDIRS + (tempfile.gettempdir(),)}:
		if p == t or p.startswith(t.rstrip(os.sep) + os.sep):
			return True
	return False

def recentjournals():
	"""the journals used last, each once, leaving out those in temporary directories"""
	v = settings().value("recent", [])
	if isinstance(v, str):
		v = [v]
	return uniqpaths(p for p in (v or []) if p and not istemp(p))

def addrecent(path):
	if istemp(path):
		return
	l = uniqpaths([path] + recentjournals())
	settings().setValue("recent", l[:RECENTMAX])

class SearchEdit(QLineEdit):
	def keyPressEvent(self, ev):
		if ev.key() == Qt.Key.Key_Escape and self.text():
			self.clear()
			return
		super().keyPressEvent(ev)

windows = []	# the windows made with New Window, so they are kept

def samedrawing(a, b, tol=0.5):
	"""whether drawings a and b (see viewer.drawingdata) are the same, but for
	the rounding of their points after being mapped to a zoomed chart and
	back (a tenth of a pixel); nothing drawn is the same as no drawing"""
	if not (a or {}).get("shapes") and not (b or {}).get("shapes"):
		return True
	def same(x, y):
		if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool) and not isinstance(y, bool):
			return abs(float(x) - float(y)) <= tol
		if isinstance(x, dict) and isinstance(y, dict):
			return x.keys() == y.keys() and all(same(x[k], y[k]) for k in x)
		if isinstance(x, (list, tuple)) and isinstance(y, (list, tuple)):
			return len(x) == len(y) and all(same(p, q) for p, q in zip(x, y))
		return x == y
	return same(a or {}, b or {})

def gotorequest(r, first=None):
	"""a request of another program to show a time (link.py): in the window
	with the journal of its instrument, opening it in one if none has it"""
	import link
	from PySide6.QtWidgets import QApplication
	wins = [w for w in QApplication.topLevelWidgets() if isinstance(w, MainWindow) and w.isVisible() and w.host is None]
	first = first.host or first if first is not None else None	# a pane: the window it is in
	if first is not None and first not in wins:
		wins.insert(0, first)
	active = QApplication.activeWindow()
	wins.sort(key=lambda w: w is not active)
	if not r.get("names"):	# no instrument said: the journal open (the window in front), else the last one used
		for w in wins:
			if w.journal is not None:
				return w.gototrade(r)
		d = next((j for j in recentjournals() if os.path.isdir(j)), None)
	else:
		for w in wins:
			if w.journal is not None and link.matches(link.symbolof(w.journal.dir), r["names"]):
				return w.gototrade(r)
		d = link.journalfor(r["names"], recentjournals())
	w = wins[0] if wins else None
	if d is None:
		if w is None:	# said in a window that is seen, never waited on (the request is answered)
			w = MainWindow()
			windows.append(w)
		w.show()
		w.raise_()
		mb = QMessageBox(QMessageBox.Icon.Information, "DayJournal", f"No journal of the recent ones has data of "
			f"{r['names'][0] if r.get('names') else 'that instrument'}: open it once with File ▸ Open Journal.", parent=w)
		mb.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
		mb.open()
		return False
	if w is None or w.journal is not None:
		if w is None:
			w = MainWindow(d)
			windows.append(w)
		else:
			w = w.newwindow()
		if w.journal is None or os.path.realpath(w.journal.dir) != os.path.realpath(d):
			w.openjournal(d)
		w.show()
	else:
		w.openjournal(d)
	return w.gototrade(r)
following = False	# synced windows are being moved: they don't move others

DRAGMIME = "application/x-pyjou-drag"	# a capture dragged from the list
NAMESROLE = Qt.ItemDataRole.UserRole + 3	# the captures of a day row, in order

MATCHCOLOR = QColor("#e53935")
DATAPFX = "m15:"	# a week of the m15 data in Match Week: m15:2026-11-16
NOTESPFX = "notes:"	# notes not saved yet in pending: notes:day221010.png, notes:m15:w:2026-11-16 (a data row)
DRAWPFX = "m15draw:"	# the drawing of a data chart in pending: m15draw:w:2026-11-16:15 (its time frame)

def drawprofile(painter, box, pts, pal, selected=False, upto=None):
	"""draw week profile pts in box, with the midnights faint behind it; the
	part before day upto (a match) in red"""
	x = lambda t: box.left() + (t + 0.3) / 5.3 * box.width()
	y = lambda v: box.bottom() - v * box.height()
	painter.save()
	painter.setRenderHint(QPainter.RenderHint.Antialiasing)
	painter.setPen(QPen(pal.color(QPalette.ColorRole.Mid), 0.5, Qt.PenStyle.DotLine))
	for d in range(6):	# midnights, Monday to Saturday
		painter.drawLine(QPointF(x(d), box.top()), QPointF(x(d), box.bottom()))
	line = QPolygonF([QPointF(x(t), y(v)) for t, v in pts])
	painter.setPen(QPen(pal.color(QPalette.ColorRole.HighlightedText if selected else QPalette.ColorRole.Highlight), 1.5))
	if upto is None:
		painter.drawPolyline(line)
	else:	# the rest after the match, then the match over it
		painter.save()
		painter.setClipRect(QRectF(x(upto), box.top() - 2, box.right() - x(upto) + 4, box.height() + 4))
		painter.drawPolyline(line)
		painter.restore()
		painter.setClipRect(QRectF(box.left() - 4, box.top() - 2, x(upto) - box.left() + 4, box.height() + 4))
		painter.setPen(QPen(MATCHCOLOR, 2))
		painter.drawPolyline(line)
	painter.restore()

class MatchDialog(QDialog):
	"""the weeks like the one in progress, best first: click one to show it"""
	def __init__(self, win, src, found):
		super().__init__(win)
		self.win = win
		self.setWindowTitle("Match Week")
		self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
		lay = QVBoxLayout(self)
		lay.addWidget(QLabel(f"Weeks like the week of {win.matchmonday(src):%d %b %Y} so far, "
			f"to {daytime(win.matchend)} (in red):"))
		self.lst = QListWidget()
		self.lst.setItemDelegate(MatchDelegate(self.lst, win))
		for s, name in found:
			data = " (m15 data)" if name.startswith(DATAPFX) else ""
			it = QListWidgetItem(f"Week {win.matchmonday(name):%d %b %Y}{data}   {s:.0%}")
			it.setData(Qt.ItemDataRole.UserRole, name)
			self.lst.addItem(it)
		self.lst.setCurrentRow(-1)
		self.lst.currentItemChanged.connect(self.picked)
		self.lst.itemClicked.connect(lambda it: self.picked(it, None))	# the row current at first too
		lay.addWidget(self.lst)
		if not found:
			lay.addWidget(QLabel("No full week with a profile to compare it with."))
		self.resize(420, 360)
		self.finished.connect(lambda _: win.clearmatch())

	def picked(self, it, _prev):
		if it is not None:
			self.win.showmatch(it.data(Qt.ItemDataRole.UserRole))

class MatchDelegate(QStyledItemDelegate):
	"""a row of the match window: the week, how well it matches, and its profile"""
	def __init__(self, lst, win):
		super().__init__(lst)
		self.win = win

	def sizeHint(self, option, index):
		s = super().sizeHint(option, index)
		s.setHeight(max(s.height(), 2 * option.fontMetrics.height() + 8))
		return s

	def paint(self, painter, option, index):
		super().paint(painter, option, index)
		pts = self.win.profileof(index.data(Qt.ItemDataRole.UserRole))
		r = option.rect
		box = QRectF(r.right() - 150, r.top() + 4, 140, r.height() - 8)
		if pts:
			drawprofile(painter, box, pts, option.palette,
				bool(option.state & QStyle.StateFlag.State_Selected), self.win.matchend)

class MatchDayDialog(QDialog):
	"""the days of the data like day d up to a time, best first: click one to show it"""
	def __init__(self, win, d, cap=None):
		super().__init__(win)
		self.win, self.d, self.cap = win, d, cap
		self.setWindowTitle("Match Day")
		self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
		lay = QVBoxLayout(self)
		src = QHBoxLayout()
		src.addWidget(QLabel(f"Days like {d:%a %d %b %Y}, from"))
		self.source = QComboBox()
		data = win.data
		if cap:
			self.source.addItem("the capture, so far", "capture")
		if d in data.days():
			self.source.addItem("the m15 data", "data")
		self.source.currentIndexChanged.connect(self.refill)
		src.addWidget(self.source)
		src.addStretch()
		lay.addLayout(src)
		top = QHBoxLayout()
		top.addWidget(QLabel("up to"))
		self.until = QComboBox()
		end = data.end("d", d) or m15.DAYEND
		h = m15.DAYSTART + 1
		while h <= end + 1e-9:
			self.until.addItem(f"{int(h % 24):02d}:{int(round(h % 1 * 60)):02d}", h)
			h += 0.5
		if self.until.count() == 0 or self.until.itemData(self.until.count() - 1) < end - 1e-9:
			self.until.addItem(f"{int(end % 24):02d}:{int(round(end % 1 * 60)):02d}", end)
		self.until.setCurrentIndex(self.until.count() - 1)
		self.until.setToolTip("New York time; the part of the day compared (in red)")
		self.until.currentIndexChanged.connect(self.refill)
		top.addWidget(self.until)
		top.addWidget(QLabel("(New York)"))
		top.addStretch()
		lay.addLayout(top)
		self.lst = QListWidget()
		self.lst.setItemDelegate(MatchDayDelegate(self.lst, self))
		self.lst.currentItemChanged.connect(self.picked)
		self.lst.itemClicked.connect(lambda it: self.picked(it, None))	# the row current at first too
		lay.addWidget(self.lst)
		self.none = QLabel("No other day of the data to compare it with.")
		lay.addWidget(self.none)
		self.resize(440, 420)
		self.refill()

	def refill(self):
		data, d = self.win.data, self.d
		if self.source.currentData() == "capture":
			pts = self.cap
			self.upto = pts[-1][0]
			self.until.setEnabled(False)
		else:
			self.upto = self.until.currentData()
			self.until.setEnabled(True)
			pts = data.profile("d", d, until=self.upto)
		others = {x: data.profile("d", x) for x in data.days() if x != d}
		others = {x: p for x, p in others.items() if p and p[-1][0] >= m15.DAYEND - 0.5}	# whole days
		found = []
		for x, p in others.items():
			s = similarity(pts, p) if pts else None
			if s is not None:
				found.append((s, x))
		found.sort(reverse=True)
		self.lst.blockSignals(True)
		self.lst.clear()
		for s, x in found[:12]:
			it = QListWidgetItem(f"{x:%a %d %b %Y}   {s:.0%}")
			it.setData(Qt.ItemDataRole.UserRole, x)
			self.lst.addItem(it)
		self.lst.setCurrentRow(-1)	# none picked yet, so any click picks
		self.lst.blockSignals(False)
		self.none.setVisible(not found)

	def picked(self, it, _prev):
		if it is not None:
			self.win.showday(it.data(Qt.ItemDataRole.UserRole))

class MatchDayDelegate(QStyledItemDelegate):
	"""a row of Match Day: the day, how well it matches, and its profile, the part compared in red"""
	def __init__(self, lst, dlg):
		super().__init__(lst)
		self.dlg = dlg

	def sizeHint(self, option, index):
		s = super().sizeHint(option, index)
		s.setHeight(max(s.height(), 2 * option.fontMetrics.height() + 8))
		return s

	def paint(self, painter, option, index):
		super().paint(painter, option, index)
		pts = self.dlg.win.data.profile("d", index.data(Qt.ItemDataRole.UserRole))
		r = option.rect
		box = QRectF(r.right() - 170, r.top() + 4, 160, r.height() - 8)
		if pts:
			drawpts(painter, box, "d", pts, option.palette,
				bool(option.state & QStyle.StateFlag.State_Selected), upto=self.dlg.upto)

def daytime(t):
	"""day t of a week profile (days from Monday 00:00) as 'Tue 04:00'"""
	d = int(t // 1)
	h = round((t - d) * 24)
	if h == 24:
		d, h = d + 1, 0
	return f"{['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'][(d + 1) % 7]} {h:02d}:00"

class RowDelegate(QStyledItemDelegate):
	"""draws a day row with several captures as its day and a compact chip
	for each capture (a, b, c...), the one shown highlighted"""
	def __init__(self, lst):
		super().__init__(lst)
		self.lst = lst

	def paint(self, painter, option, index):
		names = index.data(NAMESROLE) or []
		if len(names) < 2:
			super().paint(painter, option, index)
			self.paintprofile(painter, option, names)
			return
		opt = QStyleOptionViewItem(option)
		self.initStyleOption(opt, index)
		fm = opt.fontMetrics
		opt.rect = QRect(option.rect.left(), option.rect.top(), self.lst.labelwidth(fm, opt.text), option.rect.height())
		st = opt.widget.style() if opt.widget else QApplication.style()
		st.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)
		win = self.lst.win
		pal = option.palette
		painter.save()
		painter.setRenderHint(QPainter.RenderHint.Antialiasing)
		for name, r in self.lst.chiprects(option.rect, opt.text, names, fm):
			e = win.journal.find(name) if win.journal else None
			cur = win.current is not None and win.current.name == name
			if cur:
				painter.setPen(Qt.PenStyle.NoPen)
				painter.setBrush(pal.color(QPalette.ColorRole.Highlight))
			else:
				painter.setPen(QPen(pal.color(QPalette.ColorRole.Mid), 1))
				painter.setBrush(Qt.BrushStyle.NoBrush)
			painter.drawRoundedRect(QRectF(r).adjusted(0.5, 0.5, -0.5, -0.5), 4, 4)
			if name == win.cutname:
				painter.setPen(QColor("gray"))
			else:
				painter.setPen(pal.color(QPalette.ColorRole.HighlightedText if cur else QPalette.ColorRole.Text))
			painter.drawText(r, Qt.AlignmentFlag.AlignCenter, win.chiplabel(e) if e else "?")
		painter.restore()
		self.paintprofile(painter, option, names)

	def sizeHint(self, option, index):
		"""a week profile's row is taller, for its profile"""
		s = super().sizeHint(option, index)
		names = index.data(NAMESROLE) or []
		win = self.lst.win
		e = win.journal.find(names[0]) if win.journal and names else None
		if e is not None and e.week:
			s.setHeight(max(s.height(), 2 * option.fontMetrics.height() + 6))
		return s

	def paintprofile(self, painter, option, names):
		"""the profile of the week at the right of a week profile's row"""
		win = self.lst.win
		e = win.journal.find(names[0]) if win.journal and names else None
		if e is None or not e.week or win.profiles is None:
			return
		pts = win.profiles.get(e.name)
		win.profsave.start()
		r = option.rect
		w = min(90, r.width() // 3)
		box = QRectF(r.right() - w - 4, r.top() + 3, w, r.height() - 6)
		if not pts or box.height() < 6:
			return
		sel = option.state & QStyle.StateFlag.State_Selected
		pal = option.palette
		upto = None
		if win.matchsrc is not None and (e.name == win.matchsrc or e.name in win.matching):
			upto = win.matchend
			if e.name in win.matching:	# how well it matches, left of the profile
				painter.save()
				painter.setPen(pal.color(QPalette.ColorRole.HighlightedText if sel else QPalette.ColorRole.Text))
				painter.drawText(QRectF(box.left() - 48, r.top(), 44, r.height()),
					Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{win.matching[e.name]:.0%}")
				painter.restore()
		drawprofile(painter, box, pts, pal, sel, upto)

class CaptureList(QTreeWidget):
	"""the list; its captures can be dragged, to a day of the calendar to
	move them there, before or after another capture of their day to
	reorder them, or to another program or window as image files"""
	def __init__(self, win):
		super().__init__()
		self.win = win
		self.dropline = None	# where a capture dropped goes: a y, or (x, top, bottom) in a row
		self.pick = None		# the capture of the row clicked
		self.pressed = None		# the capture the mouse went down on, to drag it
		self.setItemDelegate(RowDelegate(self))
		self.setDragEnabled(True)
		self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
		self.setAcceptDrops(True)
		self.viewport().setAcceptDrops(True)

	@staticmethod
	def labelwidth(fm, label):
		"""the width of a row's label, the same for all days so the chips line up"""
		return max(fm.horizontalAdvance(label), fm.horizontalAdvance("Wed 30")) + 14

	def chiprects(self, rect, label, names, fm):
		"""[(name, QRect)] of the chips of a day row at rect"""
		win = self.win
		x = rect.left() + self.labelwidth(fm, label) + 4
		out = []
		for n in names:
			e = win.journal.find(n) if win.journal else None
			w = fm.horizontalAdvance(win.chiplabel(e) if e else "?") + 14
			out.append((n, QRect(x, rect.top() + 2, w, rect.height() - 4)))
			x += w + 4
		return out

	def chips(self, it):
		"""[(name, QRect)] of the chips of row it, in viewport coordinates;
		empty for a row with one capture, or a group"""
		names = it.data(0, NAMESROLE) if it is not None else None
		if not names or len(names) < 2:
			return []
		return self.chiprects(self.visualItemRect(it), it.text(0), names, self.fontMetrics())

	def chiprect(self, name):
		"""where the chip of capture name is, or the rect of its row"""
		it = self.win.items.get(name)
		for n, r in self.chips(it):
			if n == name:
				return r
		return self.visualItemRect(it) if it is not None else QRect()

	def captureat(self, pos):
		"""the name of the capture at pos: its chip, or the only one of its row"""
		it = self.itemAt(pos)
		names = it.data(0, NAMESROLE) if it is not None else None
		if not names:
			return None
		if len(names) == 1:
			return names[0]
		for n, r in self.chips(it):
			if r.contains(pos):
				return n
		return None

	def mousePressEvent(self, ev):
		pos = ev.position().toPoint()
		n = self.captureat(pos)
		self.pick = self.pressed = n
		super().mousePressEvent(ev)
		self.pick = None
		w = self.win
		if n and ev.button() == Qt.MouseButton.LeftButton and (w.current is None or w.current.name != n):
			e = w.journal.find(n) if w.journal else None
			if e is not None:
				w.show_(e)

	def keyPressEvent(self, ev):
		"""left and right go along the captures of a day row"""
		it = self.currentItem()
		names = it.data(0, NAMESROLE) if it is not None else None
		w = self.win
		if names and len(names) > 1 and ev.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right) \
				and w.current is not None and w.current.name in names:
			i = names.index(w.current.name) + (1 if ev.key() == Qt.Key.Key_Right else -1)
			if 0 <= i < len(names):
				w.show_(w.journal.find(names[i]))
				return
		super().keyPressEvent(ev)

	def viewportEvent(self, ev):
		if ev.type() == QEvent.Type.ToolTip:
			pos = ev.pos()
			it = self.itemAt(pos)
			if self.chips(it):
				n = self.captureat(pos)
				e = self.win.journal.find(n) if n and self.win.journal else None
				if e is not None:
					QToolTip.showText(ev.globalPos(), e.name + ("\n" + self.win.itemtip(e) if self.win.itemtip(e) else ""), self)
				else:
					QToolTip.hideText()
				return True
		return super().viewportEvent(ev)

	def startDrag(self, actions):
		md = self.win.dragdata(self.pressed or self.currentItem())
		if md is None:
			return
		drag = QDrag(self)
		drag.setMimeData(md)
		drag.exec(Qt.DropAction.CopyAction | Qt.DropAction.MoveAction, Qt.DropAction.CopyAction)

	def droporder(self, md, pos):
		"""the names of the captures of its day in the order they get when
		capture md is dropped at pos, and the y where it goes; None when it
		goes nowhere, or stays where it is"""
		e = self.win.owndrag(md)
		it = self.itemAt(pos)
		chips = self.chips(it)
		name, rr = None, None
		for n, r in chips:	# the chip under pos, or the nearest one
			if name is None or abs(r.center().x() - pos.x()) < abs(rr.center().x() - pos.x()):
				name, rr = n, r
		t = self.win.journal.find(name) if e is not None and name else None
		if t is None or t.day != e.day or t.week != e.week:
			return None
		r = rr
		after = pos.x() >= r.center().x()
		old = [x.name for x in self.win.journal.capturesof(e.day, e.week)]
		order = [n for n in old if n != e.name]
		if t.name != e.name:
			order.insert(order.index(t.name) + after, e.name)
		else:
			order = old
		if order == old:
			return None
		return order, (r.right() + 2 if after else r.left() - 2, r.top(), r.bottom())

	def dragEnterEvent(self, ev):
		if self.win.owndrag(ev.mimeData()) is None:
			self.win.dragEnterEvent(ev)	# images from elsewhere are added
			return
		ev.setDropAction(Qt.DropAction.MoveAction)
		ev.accept()	# it may come to a capture of its day

	def dragMoveEvent(self, ev):
		if self.win.owndrag(ev.mimeData()) is None:
			self.win.dragMoveEvent(ev)
			return
		o = self.droporder(ev.mimeData(), ev.position().toPoint())
		self.setdropline(o[1] if o else None)
		if o is None:
			ev.ignore()
			return
		ev.setDropAction(Qt.DropAction.MoveAction)
		ev.accept()

	def dragLeaveEvent(self, ev):
		self.setdropline(None)

	def dropEvent(self, ev):
		self.setdropline(None)
		if self.win.owndrag(ev.mimeData()) is None:
			self.win.dropEvent(ev)
			return
		o = self.droporder(ev.mimeData(), ev.position().toPoint())
		if o is None:
			ev.ignore()
			return
		ev.setDropAction(Qt.DropAction.MoveAction)
		ev.accept()
		e = self.win.owndrag(ev.mimeData())
		QTimer.singleShot(0, lambda: self.win.reorder(o[0], e.name))	# after the drop is over

	def setdropline(self, y):
		if y != self.dropline:
			self.dropline = y
			self.viewport().update()

	def paintEvent(self, ev):
		super().paintEvent(ev)
		if self.dropline is not None:
			p = QPainter(self.viewport())
			p.setPen(QPen(self.palette().color(QPalette.ColorRole.Highlight), 2))
			if isinstance(self.dropline, tuple):
				x, y0, y1 = self.dropline
				p.drawLine(x, y0, x, y1)
			else:
				p.drawLine(0, self.dropline, self.viewport().width(), self.dropline)
			p.end()

def calendardate(cal, pos):
	"""the date of the calendar cell at pos of its view's viewport, or None"""
	v = cal.findChild(QTableView, "qt_calendar_calendarview")
	if v is None:
		return None
	i = v.indexAt(pos)
	m = v.model()
	if not i.isValid():
		return None
	first = None	# where the 1st of the month shown is
	for r in range(min(4, m.rowCount())):
		for c in range(m.columnCount()):
			if m.data(m.index(r, c)) == 1:
				first = (r, c)
				break
		if first:
			break
	if first is None or not isinstance(m.data(i), int):
		return None
	off = 7 * (i.row() - first[0]) + i.column() - first[1]
	return date(cal.yearShown(), cal.monthShown(), 1) + timedelta(days=off)

class PaneFocus(QObject):
	"""a press on a pane of the multi-TF view selects it"""
	def __init__(self, host):
		super().__init__(host)
		self.host = host

	def eventFilter(self, obj, ev):
		if ev.type() == QEvent.Type.ContextMenu and isValid(self.host):
			for w, f in getattr(self.host, "frames", {}).items():
				if obj is f and isValid(w):
					self.host.panemenu(w, ev.globalPos())
					return True
			return False
		t = ev.type()
		if t == QEvent.Type.MouseButtonPress and isValid(self.host):
			for _, w in self.host.multiwins():
				if isValid(w) and isValid(w.view) and obj is w.view.viewport():
					sel = getattr(self.host, "joinsel", [])
					if ev.modifiers() & Qt.KeyboardModifier.ShiftModifier:
						# shift-click: add to (or take out of) the charts to join
						if not sel and getattr(self.host, "selected", None) is not None:
							sel = [self.host.selected]
						sel = [x for x in sel if x is not w] if w in sel and len(sel) > 1 else sel + ([w] if w not in sel else [])
						self.host.joinsel = sel
						self.host.selectpane(w)
						return True
					self.host.joinsel = [w]
					if w is not getattr(self.host, "selected", None):
						self.host.selectpane(w)
					else:
						self.host.selectpane(w)	# the join marks gone
					break
		return False

PANEMIME = "application/x-dj-pane"

class PaneHandle(QWidget):
	"""the little box at the top left of a pane of the multi-TF view:
	dragging it moves the pane, where a rectangle shows it would go
	(DropOverlay, MainWindow.droptarget)"""
	def __init__(self, frame, host, slot):
		super().__init__(frame)
		self.host, self.slot = host, slot
		self.setFixedSize(12, 12)
		self.setCursor(Qt.CursorShape.OpenHandCursor)
		self.setToolTip("Drag to move this chart: a rectangle shows where it goes (beside a chart, between charts or columns, or by the edges of the view)")
		self.press = None
		self.move(4, 4)

	def paintEvent(self, ev):
		p = QPainter(self)
		p.setPen(QPen(QColor(120, 120, 120), 1))
		p.setBrush(QColor(200, 200, 200, 200))
		p.drawRect(0, 0, self.width() - 1, self.height() - 1)
		p.end()

	def mousePressEvent(self, ev):
		if ev.button() == Qt.MouseButton.LeftButton:
			self.press = ev.position().toPoint()
		ev.accept()

	def mouseMoveEvent(self, ev):
		if self.press is None or (ev.position().toPoint() - self.press).manhattanLength() < QApplication.startDragDistance():
			return
		self.press = None
		md = QMimeData()
		md.setData(PANEMIME, str(self.slot).encode())
		d = QDrag(self)
		d.setMimeData(md)
		pm = self.parentWidget().grab().scaledToWidth(160, Qt.TransformationMode.SmoothTransformation)
		d.setPixmap(pm)
		ov = DropOverlay(self.host, self.slot)
		try:
			d.exec(Qt.DropAction.MoveAction)
		finally:
			target = ov.target if ov.dropped else None
			ov.hide()
			ov.deleteLater()
		if target is not None:
			QTimer.singleShot(0, lambda: self.host.panedrop(self.slot, target))

	def mouseReleaseEvent(self, ev):
		self.press = None

class DropOverlay(QWidget):
	"""over the multi-TF view while a pane is dragged by its handle: the
	rectangle where it would go (MainWindow.droptarget) drawn as it moves"""
	def __init__(self, host, slot):
		super().__init__(host)
		self.host, self.slot = host, slot
		self.target, self.rect_, self.dropped = None, None, False
		self.setAcceptDrops(True)
		g = host.grid
		self.setGeometry(QRect(host.mapFromGlobal(g.mapToGlobal(QPoint(0, 0))), g.size()))
		self.raise_()
		self.show()

	def at(self, ev):
		ok = ev.mimeData().hasFormat(PANEMIME)
		got = self.host.droptarget(self.slot, self.mapToGlobal(ev.position().toPoint())) if ok else None
		self.target, self.rect_ = got if got else (None, None)
		self.update()
		if ok:
			ev.acceptProposedAction()
		else:
			ev.ignore()

	def dragEnterEvent(self, ev):
		self.at(ev)

	def dragMoveEvent(self, ev):
		self.at(ev)

	def dragLeaveEvent(self, ev):
		self.target, self.rect_ = None, None
		self.update()

	def dropEvent(self, ev):
		self.at(ev)
		self.dropped = self.target is not None
		ev.acceptProposedAction()

	def paintEvent(self, ev):
		if self.rect_ is None:
			return
		r = QRect(self.mapFromGlobal(self.rect_.topLeft()), self.rect_.size())
		p = QPainter(self)
		p.setPen(QPen(QColor(41, 98, 255), 2))
		p.setBrush(QColor(41, 98, 255, 60))
		p.drawRect(r.adjusted(1, 1, -2, -2))
		p.end()

class IndMenu(QMenu):
	"""the Ind menu of the drawing bar: the indicators, checked when shown in
	the window; clicking one shows or hides it there and the menu stays
	open (a click outside closes it), and a right click opens its settings"""
	def __init__(self, win, parent=None):
		super().__init__(parent)
		self.win = win
		self.aboutToShow.connect(self.fill)

	def fill(self):
		self.clear()
		on = set(self.win.windowind())
		have = indicators.scripts()
		for name, _ in have:
			a = self.addAction(name)
			a.setCheckable(True)
			a.setChecked(name in on)
			a.setData(name)
		if not have:
			a = self.addAction("No indicators: View ▸ Indicators ▸ Import Indicators…")
			a.setEnabled(False)

	def mouseReleaseEvent(self, ev):
		a = self.actionAt(ev.position().toPoint())
		if a is not None and a.isCheckable() and a.isEnabled():
			if ev.button() == Qt.MouseButton.LeftButton:
				a.setChecked(not a.isChecked())
				self.win.setindicator(a.data(), a.isChecked())
			elif ev.button() == Qt.MouseButton.RightButton:
				self.settings(a.data())
			return	# open still
		super().mouseReleaseEvent(ev)

	def keyPressEvent(self, ev):
		a = self.activeAction()
		if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space) and a is not None and a.isCheckable():
			a.setChecked(not a.isChecked())
			self.win.setindicator(a.data(), a.isChecked())
			return
		super().keyPressEvent(ev)

	def contextMenuEvent(self, ev):
		a = self.actionAt(ev.pos())
		if a is not None and a.isCheckable():
			self.settings(a.data())
			return
		super().contextMenuEvent(ev)

	def settings(self, name):
		"""close the menu and open the settings of indicator name (once, for
		the press or release that asked)"""
		if getattr(self, "opening", False):
			return
		self.opening = True
		self.close()
		def go():
			self.opening = False
			self.win.indicatorinputs(name)
		QTimer.singleShot(0, go)

	def mousePressEvent(self, ev):
		if ev.button() == Qt.MouseButton.RightButton and self.actionAt(ev.position().toPoint()) is not None:
			return	# its settings, on the release (contextMenuEvent)
		super().mousePressEvent(ev)


def asksave(parent, title, text, verb):
	"""ask whether to save before verb (Quit, Open, ...): Save (save, then
	verb), Discard (verb without saving) or Cancel, as QMessageBox buttons"""
	qm = QMessageBox
	box = qm(qm.Icon.Question, title, text, qm.StandardButton.Save | qm.StandardButton.Discard | qm.StandardButton.Cancel, parent)
	box.setDefaultButton(qm.StandardButton.Save)
	box.button(qm.StandardButton.Save).setText(f"Save && {verb}")
	box.button(qm.StandardButton.Discard).setText(f"{verb} Without Saving")
	box.exec()
	r = box.standardButton(box.clickedButton()) if box.clickedButton() is not None else qm.StandardButton.Cancel
	return r if r in (qm.StandardButton.Save, qm.StandardButton.Discard) else qm.StandardButton.Cancel

def verbof(why):
	"""the button word for asking before why: Quit for "quitting"..."""
	w = why.split()[0] if why else ""
	return {"quitting": "Quit", "opening": "Open", "closing": "Close", "copying": "Copy", "creating": "Create",
		"backing": "Back Up"}.get(w, "Continue")

class MainWindow(QMainWindow):
	def __init__(self, path=None, host=None):
		"""a window on journal path (the last one used without it); with
		host, a pane of host's multi-TF view (see mkpane) instead"""
		super().__init__()
		if news.FETCHED is None:	# the news dates fetched, for every journal
			news.FETCHED = os.path.join(libdir(), "news.txt")
		if indicators.DIR is None:	# the Pine indicators imported, for every journal
			indicators.setup(os.path.join(libdir(), "indicators"), settings)
		self.dataoverlay = None	# what the indicators draw on the data chart
		self.indon = list(indicators.enabled())	# the indicators on in this window (a new one starts with the last chosen)
		self.indknown = {n for n, _ in indicators.scripts()}	# the indicators there were when it was last looked
		self.datapending = False	# and whether runs for it are still to come
		indicators.runner().done.connect(self.indicatorsdone)
		self.journal = None
		self.child = False		# made by New Window: it can be synced
		self.current = None		# the Entry shown
		self.shown = []			# entries that pass the search, in order
		self.search = Search("")
		self.ocrworker = None
		self.ocrpending = []

		self.searchtimer = QTimer(self, singleShot=True, interval=250)
		self.searchtimer.timeout.connect(self.applysearch)
		self.reloadtimer = QTimer(self, singleShot=True, interval=1000)
		self.reloadtimer.timeout.connect(self.reload)
		self.watcher = QFileSystemWatcher(self)
		self.watcher.directoryChanged.connect(lambda _: self.reloadtimer.start())
		self.profiles = None	# the profiles of the weeks, found in their captures
		self.profsave = QTimer(self)	# saved a while after finding new ones
		self.profsave.setSingleShot(True)
		self.profsave.setInterval(3000)
		self.profsave.timeout.connect(lambda: self.profiles and self.profiles.save())
		self.matchsrc = None	# the week profile matched, its time up to which, and the others' scores
		self.matchend = None
		self.matching = {}
		self.adjuster = None	# the ProfileEditor while adjusting a week profile
		self.data = None		# the m15 data of the journal (m15.Data)
		self.datamode = False	# the data view is shown instead of the captures
		self.datakey = None		# ("w" or "d", date) shown in the data view
		self.indcuts = {}		# ("w" or "d", date) -> the UTC time its indicators run up to, set with the grip at the top
		self.candleends = {}	# in the multi-TF view, the same -> the UTC time a pane's candles end (its now); the grip moves it only to the right
		self.datatf = 15		# the time frame of its charts, minutes
		self.lowdata = None		# the data of a time frame under m15, read when first needed
		self.datapath = None	# the chart shown, and its time frame
		self.datashowntf = 15
		self.datadir = tempfile.mkdtemp(prefix="dj-data-")	# where its charts are drawn
		self.datageom = None	# the Geom of the chart shown
		self.datazooms = {}		# (kind, date, tf) -> the part of the chart shown (see Geom.zoomed)
		self.multitf = settings().value("datamultitf", False) in (True, "true", "1")	# the multi time frame view (multitf.py)
		self.multiend = None	# the UTC time the panes of the multi-TF view end at
		self.panes = {}			# the multi-TF view: time frame -> the MainWindow of its pane (this one is the m15 one)
		self.host = host		# for a pane, the window it is in
		self.contn = None		# for a pane: the days its continuous chart has each way (see Geom)
		self.alignedkey = None	# the data row the panes were last put at
		self.panning = None		# dragging a zoomed data chart: see datapan

		self.pending = {}		# image name -> its drawing not saved yet (None: no drawings); NOTESPFX+name -> its notes
		self.mkactions()
		self.mkwidgets()
		self.mktoolbar()
		self.mkmenus()
		self.resize(1500, 950)
		self.updatetitle()
		for w, a, key in ((self.left, self.listact, "showlist"), (self.bottom, self.notespanelact, "shownotes")):
			if settings().value(key, True) in (False, "false"):
				self.showpanel(w, a, False)
		# captures dropped anywhere on the window are added
		self.setAcceptDrops(True)
		for w in (self.view, self.view.viewport(), self.notes):
			w.setAcceptDrops(False)

		if host is not None:
			return
		feed = autofeed.feed()
		feed.started.connect(self.feedstarted)
		feed.done.connect(self.feeddone)
		if path is None:
			path = self.startjournal()
		if path:
			self.openjournal(path)

	# ---- building ----
	def mkaction(self, text, fn, icon=None, shortcut=None, tip=None):
		a = QAction(text, self)
		if icon is not None:
			a.setIcon(self.style().standardIcon(icon))
		if shortcut:
			a.setShortcut(QKeySequence(shortcut))
		if tip:
			a.setToolTip(tip)
			a.setStatusTip(tip)
		a.triggered.connect(lambda _=False: fn())
		return a

	def dupicon(self):
		"""two windows, one over the other, for New Window"""
		pm = QPixmap(36, 36)
		pm.fill(Qt.GlobalColor.transparent)
		p = QPainter(pm)
		p.setRenderHint(QPainter.RenderHint.Antialiasing)
		fg = self.palette().color(QPalette.ColorRole.WindowText)
		pen = QPen(fg, 2.5)
		p.setPen(pen)
		p.drawRoundedRect(QRectF(3, 3, 21, 17), 2, 2)
		p.fillRect(QRectF(3, 3, 21, 4), fg)
		p.setBrush(self.palette().color(QPalette.ColorRole.Window))
		p.drawRoundedRect(QRectF(12, 15, 21, 17), 2, 2)
		p.fillRect(QRectF(12, 15, 21, 4), fg)
		p.end()
		return QIcon(pm)

	def mkactions(self):
		S = QStyle.StandardPixmap
		self.newjournalact = self.mkaction("New &Journal…", self.newjournal, None, None,
			"make a journal in a folder, for an instrument of the list or another, with the TradingView symbol "
			"its m1 candles are downloaded from")
		self.openact = self.mkaction("&Open Journal…", self.choosejournal, S.SP_DirOpenIcon,
			QKeySequence.StandardKey.Open, "open a journal directory")
		self.saveact = self.mkaction("&Save", self.savedrawings, S.SP_DialogSaveButton,
			QKeySequence.StandardKey.Save, "save the drawings and notes written")
		self.saveact.setIconText("Save")
		self.aliasact = self.mkaction("&Aliases…", self.editaliases, None, None,
			"words a search word also finds, like news: NFP, PPI, CPI")
		self.saveact.setEnabled(False)
		self.addact = self.mkaction("&Add Capture…", self.choosecaptures, None, "Ctrl+I",
			"add a capture to the journal; you can also drop it on the window")
		self.reloadact = self.mkaction("&Reload", self.reload, S.SP_BrowserReload,
			QKeySequence.StandardKey.Refresh, "look for new images and notes")
		self.prevact = self.mkaction("Previous", lambda: self.step(-1), S.SP_ArrowBack,
			"PgUp", "the previous image (PgUp)")
		self.nextact = self.mkaction("Next", lambda: self.step(1), S.SP_ArrowForward,
			"PgDown", "the next image (PgDown)")
		self.weekact = self.mkaction("Week", self.toggleweek, S.SP_FileDialogDetailedView,
			"Ctrl+W", "switch between a day and the profile of its week")
		self.todayact = self.mkaction("Last", lambda: self.jump(True), S.SP_MediaSkipForward,
			"Ctrl+End", "the last image")
		self.firstact = self.mkaction("First", lambda: self.jump(False), S.SP_MediaSkipBackward,
			"Ctrl+Home", "the first image")
		self.fitact = self.mkaction("Fit", lambda: self.datazoom(None) or self.view.fit(), None, "Ctrl+0", "fit the image in the window")
		self.realact = self.mkaction("Real Size", lambda: self.view.realsize(), None, "Ctrl+1", "show the image at its size")
		self.zoominact = self.mkaction("Zoom +", lambda: self.view.zoom(1.25), None,
			QKeySequence.StandardKey.ZoomIn, "zoom in")
		self.zoomoutact = self.mkaction("Zoom −", lambda: self.view.zoom(0.8), None,
			QKeySequence.StandardKey.ZoomOut, "zoom out")
		fg = self.palette().color(QPalette.ColorRole.ButtonText)
		for a, kind in ((self.fitact, "fit"), (self.realact, "realsize"), (self.zoominact, "zoomin"), (self.zoomoutact, "zoomout")):
			a.setIcon(glyph(kind, fg))
		self.osviewact = self.mkaction("Open in Preview", self.osview, None, "Ctrl+Shift+O",
			"open the image with the system viewer")
		self.retagact = self.mkaction("Read Tags Again", self.retag, None, "Ctrl+T",
			"read the text of this image again to make its tags")
		self.retagallact = self.mkaction("Read All Tags Again", self.retagall, None, None,
			"read the text of every image again")
		self.findact = self.mkaction("&Search", self.find,
			None, QKeySequence.StandardKey.Find, "search the tags and notes")
		self.notesact = self.mkaction("Edit &Notes", self.editnotes, None, "Ctrl+N",
			"write notes for this image")
		self.listact = self.mkaction("Show &List", lambda: self.showpanel(self.left, self.listact), None,
			"Ctrl+Shift+L", "show or hide the list of images, the search and the calendar")
		self.notespanelact = self.mkaction("Show N&otes", lambda: self.showpanel(self.bottom, self.notespanelact),
			None, "Ctrl+Shift+N", "show or hide the tags and notes under the image")
		for a, text in ((self.listact, "List"), (self.notespanelact, "Notes")):
			a.setCheckable(True)
			a.setChecked(True)
			a.setIconText(text)
		self.newwinact = self.mkaction("&New Window", self.newwindow, None, "Ctrl+Alt+N",
			"open another window on this journal and image, to browse it or open another journal")
		self.newwinact.setIcon(self.dupicon())
		self.newwinact.setIconText("Window")
		self.syncact = self.mkaction("S&ync with Other Windows", self.syncchanged, None, None,
			"move with the main window (and the other synced ones) to the day or week shown, "
			"and show their crosshair here")
		self.syncact.setCheckable(True)
		self.syncact.setIconText("Sync")
		self.syncact.setVisible(False)	# only in the windows made with New Window
		self.contact = self.mkaction("&Continuous Data", self.togglecont, None, None,
			"page: scrolling past the start or end of a day or week goes to the one before or after; "
			"continuous: the chart moves on over the candles before and after, as a window on all the data")
		self.contact.setCheckable(True)
		self.contact.setChecked(self.continuous())
		self.setconticon()
		self.multitfact = self.mkaction("&Multi-TF View", lambda: self.setmultitf(self.multitfact.isChecked()), None, "Ctrl+Shift+T",
			"show h4, h1, m15, m1, m5 and m3 at once, all up to the same time: the exit of a trade from RoadBook, "
			"the cut set with the grip at the top of a chart, or the end of the day")
		self.multitfact.setCheckable(True)
		self.multitfact.setChecked(self.multitf)
		self.multitfact.setIconText("Multi-TF")
		self.multitfact.setVisible(False)	# in the data view
		self.earlieract = self.mkaction("Multi-TF &Earlier", lambda: self.multistep(-1), None, "Ctrl+Alt+Left",
			"move the end of the multi-TF view five minutes back")
		self.lateract = self.mkaction("Multi-TF &Later", lambda: self.multistep(1), None, "Ctrl+Alt+Right",
			"move the end of the multi-TF view five minutes on")
		self.exportselact = self.mkaction("&Export Selected…", lambda: self.export(False), None, "Ctrl+E",
			"save the capture selected, or those of the week, month or year selected, as PNGs with their drawings in a zip file")
		self.exportallact = self.mkaction("Export &All…", lambda: self.export(True), None, "Ctrl+Shift+E",
			"save the captures shown, as the search and the Days and Weeks boxes leave them, as PNGs with their drawings in a zip file")
		self.scaleact = self.mkaction("Scale &Panel…", self.scalepanel, None, "Ctrl+Shift+S",
			"scale one of two charts of a capture vertically, so its price levels match the other one")
		self.matchact = self.mkaction("&Match Week…", self.matchweek, None, "Ctrl+Shift+M",
			"compare the week profile shown, a week in progress, with the same days of the other weeks, and list the closest")
		self.resetprofact = self.mkaction("Find the Data Profile Again", self.resetprofile, None, None,
			"forget the profile adjusted by hand for the day or week of the data shown")
		self.matchdayact = self.mkaction("Match &Day…", self.matchday, None, "Ctrl+Shift+Y",
			"compare the day shown (a capture's day or a day of the data), up to a time, with the other days of the m15 data, and list the closest")
		self.adjustact = self.mkaction("Adjust P&rofile…", self.adjustprofile, None, "Ctrl+Shift+R",
			"draw the profile of the week shown on its capture, or of the day or week of the data on its chart, "
			"to move its points, add or remove some")
		import settingswin
		settingswin.apply()	# the candles' wicks as set
		self.settingsact = self.mkaction("Se&ttings…", lambda: settingswin.show(self), None, QKeySequence.StandardKey.Preferences,
			"the settings of DayJournal for every window: candle wicks, toolbar, captures, roadbook, indicator folders")
		self.settingsact.setMenuRole(QAction.MenuRole.PreferencesRole)
		self.quitact = self.mkaction("&Quit", QApplication.closeAllWindows, None, QKeySequence.StandardKey.Quit)
		self.quitact.setMenuRole(QAction.MenuRole.QuitRole)
		# cut, copy and paste captures in the list, between journals too
		self.cutact = self.mkaction("Cu&t", lambda: self.clipcapture(True), None,
			QKeySequence.StandardKey.Cut, "cut this capture, to paste it in another journal")
		self.copyact = self.mkaction("&Copy", lambda: self.clipcapture(False), None,
			QKeySequence.StandardKey.Copy, "copy this capture, to paste it in this or another journal")
		self.pasteact = self.mkaction("&Paste", self.pastecapture, None,
			QKeySequence.StandardKey.Paste, "paste the capture cut or copied here, keeping its date")
		self.delcapact = self.mkaction("&Delete Capture…", self.deletecapture, None, None,
			"delete this capture, with its notes and drawings (Del in the list)")
		# Del in the list, or with the mouse on it: the menu entry has no
		# shortcut, so Del on the image deletes the drawings selected there
		self.dellistact = QAction("Delete Capture", self)
		self.dellistact.setShortcuts([QKeySequence(Qt.Key.Key_Delete), QKeySequence(Qt.Key.Key_Backspace)])
		self.dellistact.triggered.connect(lambda: self.delpressed(False))
		self.trashact = self.mkaction("&Move Dropped Captures to Trash", lambda: settings().setValue("trashdropped",
			self.trashact.isChecked()), None, None,
			"move the image files dragged into the journal to the Trash once their copy is safe on disk")
		self.trashact.setCheckable(True)
		self.trashact.setChecked(trashdropped())
		self.askdelact = self.mkaction("As&k Before Deleting", lambda: settings().setValue("askdelete",
			self.askdelact.isChecked()), None, None, "ask before deleting a capture")
		self.askdelact.setCheckable(True)
		self.sessionsact = self.mkaction("&Session Rectangles", lambda: self.setsessions(self.sessionsact.isChecked()), None, None,
			"Draw the Asia, London, NY AM and NY PM sessions of the days of the data as rectangles")
		self.sessionsact.setCheckable(True)
		dataview.SHOWSESSIONS = settings().value("datasessions", True) not in (False, "false")
		self.sessionsact.setChecked(dataview.SHOWSESSIONS)
		self.profileact = self.mkaction("&Profile Lines", lambda: self.setprofilelines(self.profileact.isChecked()), None, None,
			"Draw the profile lines (the ones adjusted) on the data charts; the drawings are shown or hidden on their own")
		self.profileact.setCheckable(True)
		dataview.SHOWPROFILE = settings().value("dataprofile", True) not in (False, "false")
		self.profileact.setChecked(dataview.SHOWPROFILE)
		self.swingact = self.mkaction("S&wing Times…", self.swingtimes, None, None,
			"the times of the day, the hours of the week and the days of the month when swings and retracements "
			"started, from the data")
		self.testeract = self.mkaction("Strategy &Tester…", self.strategytester, None, None,
			"run a Pine strategy on the data and see its trades, as TradingView's Strategy Tester")
		self.queryact = self.mkaction("&Queries…", self.queries, None, None,
			"ask the data in a few words: the conditions of days, weeks and sessions, their highs and lows, "
			"what was taken after, as a table and a chart")
		self.newsact = self.mkaction("Update &News Dates", self.updatenews, None, None,
			"read the FOMC, CPI, PPI and NFP dates scheduled from the Federal Reserve's and the BLS's calendars")
		self.importdataact = self.mkaction("Import &Data…", self.choosedata, None, None,
			"add the candles of a CSV exported from TradingView (or a zip with it), in m15 or a lower time frame "
			"(m1 also makes m15), to the journal's data; only those after the last one kept or before the first are added")
		self.tvdataact = self.mkaction("Download m&1 from TradingView…", self.downloaddata, None, None,
			"get the last m1 candles of the journal's market from TradingView (about three or four trading days) "
			"and add those missing to the data, as Import Data does: run it every day or two to keep the data complete")
		self.opsact = self.mkaction("Import &Operations…", self.importoperations, None, None,
			"step through the trades of a list of trades or a history of orders exported from TradingView, in the "
			"multi-TF view, and send those you pick to RoadBook, each with a capture of that view")
		self.addchartact = self.mkaction("Add Chart as &Capture", self.addchart, None, "Ctrl+Shift+K",
			"add the chart of the data view, in its time frame and with its drawings, to the captures of its day or week")
		self.captureact = self.mkaction("Take Ca&pture", self.takecapture, None, "Ctrl+Alt+K",
			"add what the data view shows to the captures of its day: the six panes of the multi-TF view as they are, "
			"or the chart, as Add Chart as Capture")
		self.captureact.setIcon(glyph("camera", self.palette().color(QPalette.ColorRole.ButtonText)))
		self.captureact.setIconText("Capture")
		self.captureact.setVisible(False)	# in the data view
		self.dataact = self.mkaction("&Data View", lambda: self.setdatamode(not self.datamode), None,
			"Ctrl+Shift+D", "switch between the captures and the weeks and days of the m15 data, "
			"drawn from the candles with their profiles")
		self.dataact.setIconText("Data")
		self.recentmenu = QMenu("Open &Recent", self)
		self.recentmenu.aboutToShow.connect(self.fillrecent)

	def mktoolbar(self):
		tb = QToolBar("Journal", self)
		tb.setObjectName("journaltoolbar")
		tb.setMovable(False)
		tb.setIconSize(QSize(18, 18))
		tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
		# first, so they don't end up hidden under » when the window is narrow
		tb.addAction(self.listact)
		tb.addAction(self.notespanelact)
		tb.addSeparator()
		ob = QToolButton(tb)
		ob.setDefaultAction(self.openact)
		self.openact.setIconText("Open")
		ob.setMenu(self.recentmenu)
		ob.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
		ob.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
		tb.addWidget(ob)
		tb.addAction(self.saveact)
		tb.addAction(self.reloadact)
		nb = QToolButton(tb)	# with a menu of time frames, in the data view
		nb.setDefaultAction(self.newwinact)
		self.newwinmenu = QMenu(nb)
		self.newwinmenu.aboutToShow.connect(self.filltfwindows)
		nb.setMenu(self.newwinmenu)
		nb.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
		nb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
		tb.addWidget(nb)
		tb.addAction(self.syncact)
		tb.addSeparator()
		for a in (self.firstact, self.prevact, self.nextact, self.todayact, self.weekact, self.dataact):
			tb.addAction(a)
		self.tfcombo = QComboBox(tb)
		self.tfcombo.setToolTip("the time frame of the data charts; a lower one than m15 takes data of it "
			"(File ▸ Import Data… with an m1 CSV)")
		self.tfcombo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
		self.tfcombo.activated.connect(lambda i: self.setdatatf(self.tfcombo.itemData(i)))
		self.tfcomboact = tb.addWidget(self.tfcombo)
		self.tfcomboact.setVisible(False)	# in the data view
		tb.addAction(self.contact)
		self.contact.setVisible(False)	# in the data view
		tb.addAction(self.multitfact)
		tb.addAction(self.captureact)
		tb.addSeparator()
		for a in (self.fitact, self.realact, self.zoominact, self.zoomoutact):
			tb.addAction(a)
		tb.addSeparator()
		self.toolsmenu = QMenu("Tools", self)	# the gear: the tools on the data and the profiles
		for a in (self.swingact, self.testeract, self.queryact, self.matchdayact, self.matchact):
			self.toolsmenu.addAction(a)
		self.toolsmenu.addSeparator()
		self.toolsmenu.addAction(self.tvdataact)
		self.toolsact = QAction(glyph("gear", self.palette().color(QPalette.ColorRole.ButtonText)), "Tools", self)
		self.toolsact.setToolTip("Swing Times, Strategy Tester, Queries, Match Day, Match Week and Download m1 from TradingView")
		self.toolsact.setMenu(self.toolsmenu)
		tb.addAction(self.toolsact)
		w = tb.widgetForAction(self.toolsact)
		if w is not None:
			w.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
		self.journaltb = tb
		self.addToolBar(tb)
		self.setbuttonstyle(self.buttonstyle())

	@staticmethod
	def buttonstyle():
		"""how the toolbars show their buttons: "both" (icons and text), "icons" or "text" """
		st = settings().value("buttonstyle", "both")
		return st if st in ("both", "icons", "text") else "both"

	def setbuttonstyle(self, style, save=False):
		"""show the buttons of the toolbars with icons and text, icons only or text only"""
		if save:	# every window
			settings().setValue("buttonstyle", style)
			for w in QApplication.topLevelWidgets():
				if isinstance(w, MainWindow) and w is not self:
					w.setbuttonstyle(style)
		applystyle(self.journaltb, style, (self.toolsact,))
		self.drawbar.setbuttonstyle(style)
		for a in getattr(self, "styleacts", {}).values():
			a.setChecked(a.data() == style)

	def mkmenus(self):
		mb = self.menuBar()
		f = mb.addMenu("&File")
		f.aboutToShow.connect(lambda: self.trashact.setChecked(trashdropped()))
		f.addAction(self.newwinact)
		f.addAction(self.syncact)
		f.addAction(self.newjournalact)
		f.addAction(self.openact)
		f.addMenu(self.recentmenu)
		f.addAction(self.saveact)
		f.addAction(self.addact)
		f.addAction(self.trashact)
		f.addAction(self.importdataact)
		f.addAction(self.tvdataact)
		f.addAction(self.opsact)
		f.addAction(self.newsact)
		f.addAction(self.addchartact)
		f.addAction(self.captureact)
		f.addAction(self.reloadact)
		f.addSeparator()
		f.addAction(self.exportselact)
		f.addAction(self.exportallact)
		f.addSeparator()
		f.addAction(self.settingsact)
		f.addAction(self.quitact)
		e = mb.addMenu("&Edit")
		e.addAction(self.undoact)
		e.addAction(self.redoact)
		e.addAction(self.delact)
		e.addSeparator()
		e.addAction(self.delcapact)
		e.addAction(self.askdelact)
		e.addAction(self.copyimgact)
		e.addAction(self.scaleact)
		e.addAction(self.matchact)
		e.addAction(self.matchdayact)
		e.addAction(self.adjustact)
		e.addAction(self.resetprofact)
		e.aboutToShow.connect(lambda: (self.updateclipacts(),
			self.askdelact.setChecked(settings().value("askdelete", True) not in (False, "false"))))
		e.addSeparator()
		e.addAction(self.findact)
		e.addAction(self.aliasact)
		e.addAction(self.notesact)
		e.addSeparator()
		e.addAction(self.retagact)
		e.addAction(self.retagallact)
		g = mb.addMenu("&Go")
		for a in (self.firstact, self.prevact, self.nextact, self.todayact, self.weekact):
			g.addAction(a)
		v = mb.addMenu("&View")
		v.addAction(self.listact)
		v.addAction(self.notespanelact)
		v.addAction(self.dataact)
		self.tfmenu = v.addMenu("&Time Frame")
		self.tfmenu.setEnabled(False)	# in the data view
		v.addAction(self.multitfact)
		self.layoutmenu_ = v.addMenu("Multi-TF &Layout")
		self.layoutmenu_.setToolTip("the charts of the multi-TF view: add, remove and move them, and their columns or rows")
		self.layoutmenu_.aboutToShow.connect(lambda: self.layoutmenu(self.layoutmenu_))
		v.addAction(self.earlieract)
		v.addAction(self.lateract)
		self.indmenu = v.addMenu("&Indicators")
		self.indmenu.aboutToShow.connect(self.fillindicators)
		v.addAction(self.sessionsact)
		v.addAction(self.profileact)
		v.addAction(self.swingact)
		v.addAction(self.testeract)
		v.addAction(self.queryact)
		v.addSeparator()
		bm = v.addMenu("Tool&bar")
		grp = QActionGroup(self)
		self.styleacts = {}
		for st, text in (("both", "Icons and Text"), ("icons", "Icons Only"), ("text", "Text Only")):
			a = bm.addAction(text)
			a.setCheckable(True)
			a.setData(st)
			a.setChecked(st == self.buttonstyle())
			grp.addAction(a)
			a.triggered.connect(lambda _=False, st=st: self.setbuttonstyle(st, save=True))
			self.styleacts[st] = a
		v.addSeparator()
		for a in (self.fitact, self.realact, self.zoominact, self.zoomoutact):
			v.addAction(a)
		v.addSeparator()
		tools = v.addMenu("&Draw")
		for a in self.toolacts.values():
			tools.addAction(a)
		v.addSeparator()
		v.addAction(self.osviewact)
		mb.addMenu(windowmenu(self, self.mainwindow))
		h = mb.addMenu("&Help")
		guide = h.addAction("DayJournal &User Guide")
		guide.setShortcut(QKeySequence.StandardKey.HelpContents)
		guide.triggered.connect(lambda: showguide("DayJournal", self))
		addtopics(h, "DayJournal")
		about = h.addAction("&About DayJournal")
		about.setMenuRole(QAction.MenuRole.AboutRole)
		about.triggered.connect(self.about)

	def mkwidgets(self):
		# left: search, list, calendar
		self.searchbox = SearchEdit()
		self.searchbox.setPlaceholderText("Search tags and notes: a b | !c")
		self.searchbox.setClearButtonEnabled(True)
		self.searchbox.setToolTip(SEARCHTIP)
		self.searchbox.textChanged.connect(self.searchchanged)
		self.searchbox.returnPressed.connect(self.searchenter)
		self.daysbox = QCheckBox("Days")
		self.weeksbox = QCheckBox("Weeks")
		for b in (self.daysbox, self.weeksbox):
			b.setChecked(True)
			b.toggled.connect(self.applysearch)
		self.countlabel = QLabel()
		self.allbtn = QToolButton()
		self.allbtn.setAutoRaise(True)
		self.allbtn.clicked.connect(self.toggleall)
		self.monthsbtn = QToolButton()
		self.monthsbtn.setText("m")
		self.monthsbtn.setToolTip("collapse to months, showing the weeks of the last month and the days of its last week")
		self.monthsbtn.clicked.connect(lambda: self.collapseto("m"))
		self.weeksbtn = QToolButton()
		self.weeksbtn.setText("w")
		self.weeksbtn.setToolTip("collapse to weeks, showing the days of the last week")
		self.weeksbtn.clicked.connect(lambda: self.collapseto("w"))
		kinds = QHBoxLayout()
		kinds.addWidget(self.allbtn)
		for b in (self.monthsbtn, self.weeksbtn):
			b.setAutoRaise(True)
			kinds.addWidget(b)
		kinds.addWidget(self.daysbox)
		kinds.addWidget(self.weeksbox)
		kinds.addStretch()
		kinds.addWidget(self.countlabel)
		self.list = CaptureList(self)
		self.list.setHeaderHidden(True)
		self.list.setIndentation(14)
		self.list.setUniformRowHeights(False)	# week profile rows are taller, for their profiles
		self.list.currentItemChanged.connect(self.listchanged)
		self.list.itemClicked.connect(self.groupclicked)
		self.list.itemDoubleClicked.connect(self.itemdoubleclicked)
		self.list.itemExpanded.connect(lambda it: self.groupexpanded(it, True))
		self.list.itemCollapsed.connect(lambda it: self.groupexpanded(it, False))
		self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
		self.list.customContextMenuRequested.connect(self.listmenu)
		for a in (self.cutact, self.copyact, self.pasteact, self.dellistact):
			a.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)	# not in the notes
			self.list.addAction(a)
		self.items = {}			# entry name -> its row in the list
		self.cutname = None		# the capture cut, gray in the list
		self.groups = {}		# group key -> its tree item
		self.expanded = set()	# keys of the groups open
		self.calendar = QCalendarWidget()
		self.calendar.setGridVisible(False)
		self.calendar.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
		self.calendar.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
		self.calendar.clicked.connect(self.calendarclicked)
		self.calview = self.calendar.findChild(QTableView, "qt_calendar_calendarview")
		self.calview.viewport().setAcceptDrops(True)
		self.calview.viewport().installEventFilter(self)
		left = self.left = QWidget()
		ll = QVBoxLayout(left)
		ll.setContentsMargins(4, 4, 4, 4)
		caps = QWidget()	# the captures, or the data view
		cl = QVBoxLayout(caps)
		cl.setContentsMargins(0, 0, 0, 0)
		cl.addLayout(kinds)
		cl.addWidget(withrail(self.list), 1)
		self.datapanel = DataPanel(self)
		self.datapanel.picked.connect(lambda kind, d: self.showdata((kind, d)))
		self.datapanel.importbtn.clicked.connect(self.choosedata)
		self.datapanel.backbtn.clicked.connect(lambda: self.setdatamode(False))
		self.datapanel.tfbox.setVisible(False)	# it is on the toolbar, and in View ▸ Time Frame
		self.datapanel.capbtn.clicked.connect(self.addchart)
		self.leftstack = QStackedWidget()
		self.leftstack.addWidget(caps)
		self.leftstack.addWidget(self.datapanel)
		ll.addWidget(self.searchbox)	# searching the captures, or the days and weeks of the data
		ll.addWidget(self.leftstack, 1)
		ll.addWidget(self.calendar)

		# right: title, image, tags, notes
		self.titlelabel = QLabel()
		f = self.titlelabel.font()
		f.setBold(True)
		f.setPointSizeF(f.pointSizeF() * 1.2)
		self.titlelabel.setFont(f)
		self.view = ImageView()
		self.view.delkey = lambda: self.delpressed(True)
		self.view.enterkey = lambda: self.syncpanes(self.view.cross)
		self.view.dclickzoom = False	# a double tap zooms; double clicks are for the drawings
		self.view.navigate.connect(self.navigate)
		self.view.hint.connect(lambda t: self.statusBar().showMessage(t) if t else self.statusBar().clearMessage())
		self.view.drawchanged.connect(self.drawchanged)
		self.view.hiddenchanged.connect(self.datahidden)
		self.resizetimer = QTimer(self)
		self.resizetimer.setSingleShot(True)
		self.resizetimer.setInterval(250)
		self.resizetimer.timeout.connect(self.viewresized)
		self.view.resizehook = self.resizetimer.start	# the data chart fills the window once it's done resizing
		self.view.zoomhook = self.datazoom	# zooming a data chart scales its axes, which stay in the window
		self.view.viewport().installEventFilter(self)	# scrolling on the axes of the data charts
		drawbar = self.mkdrawbar()
		self.tagslabel = QLabel()
		self.tagslabel.setWordWrap(True)
		self.tagslabel.setTextFormat(Qt.TextFormat.RichText)
		self.tagslabel.setToolTip("tags read from the image; click one to search it")
		self.tagslabel.linkActivated.connect(self.tagclicked)
		self.notes = QPlainTextEdit()
		self.notes.setPlaceholderText("Notes for this image. File ▸ Save keeps them, "
			"in a .txt file next to it.")
		self.notes.textChanged.connect(self.noteschanged)
		bottom = self.bottom = QWidget()
		bl = QVBoxLayout(bottom)
		bl.setContentsMargins(0, 0, 0, 0)
		bl.addWidget(self.tagslabel)
		bl.addWidget(self.notes, 1)
		vsplit = QSplitter(Qt.Orientation.Vertical)
		vsplit.addWidget(self.view)
		vsplit.addWidget(bottom)
		vsplit.setStretchFactor(0, 4)
		vsplit.setStretchFactor(1, 1)
		vsplit.setSizes([700, 200])
		right = QWidget()
		rl = QVBoxLayout(right)
		rl.setContentsMargins(4, 4, 4, 4)
		top = self.toprow = QHBoxLayout()
		self.drawstack = QStackedWidget()	# the draw bar of the pane selected, in the multi-TF view
		self.drawstack.addWidget(drawbar)
		self.drawstack.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
		top.addWidget(self.drawstack)
		top.addSpacing(12)
		top.addWidget(self.titlelabel, 1)
		rl.addLayout(top)
		rl.addWidget(vsplit, 1)
		self.vsplit = vsplit

		split = QSplitter(Qt.Orientation.Horizontal)
		split.addWidget(left)
		split.addWidget(right)
		split.setStretchFactor(1, 1)
		split.setSizes([330, 1170])
		self.setCentralWidget(split)

		self.ocrlabel = QLabel()
		self.ocrbar = QProgressBar()
		self.ocrbar.setMaximumWidth(200)
		self.ocrbar.hide()
		self.statusBar().addPermanentWidget(self.ocrlabel)
		self.statusBar().addPermanentWidget(self.ocrbar)

	def mkdrawbar(self):
		"""the tools for drawing on the image"""
		tb = DrawBar(self.view, self)
		self.drawbar = tb
		self.toolacts = tb.toolacts
		self.undoact, self.redoact, self.delact = tb.undoact, tb.redoact, tb.delact
		self.copyimgact = tb.copyimgact
		self.copyimgact.setText("Copy Image")
		self.copyimgact.setIconText("Copy")
		self.setcolor = tb.setcolor
		tb.addSeparator()
		b = QToolButton(tb)
		b.setText("Ind")
		b.setToolTip("the indicators shown in this window: click to show or hide them (the menu stays open), "
			"right click one for its settings")
		b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
		self.indpopup = IndMenu(self, b)
		b.setMenu(self.indpopup)
		self.indbtn = b
		self.indbtnact = tb.addWidget(b)
		self.indbtnact.setVisible(False)	# in the data view
		return tb

	# ---- the data view ----
	def loaddata(self):
		"""read the m15 data of the journal, if it has any"""
		grid = self.multion()
		self.droppanes()	# made again on the new data
		try:
			self.data = m15.Data(self.journal.dir) if self.journal else None
		except (OSError, ValueError) as x:
			self.data = None
			self.statusBar().showMessage(f"Can't read the m15 data: {x}", 5000)
		self.lowdata = None
		self.findmoves()
		low = m15.lowtfs(self.journal.dir) if self.journal else []
		tfs = [t for t in m15.TFS if t >= 15 or (low and t >= low[0] and t % low[0] == 0)]
		if self.datatf not in tfs and not self.hasdatatf(self.datatf):
			self.datatf = 15
		self.settfs(tfs, self.datatf)
		self.datapanel.fill(self.data)
		self.dataact.setEnabled(self.journal is not None)
		if self.datamode:
			keys = self.datapanel.keys()
			self.showdata(self.datakey if self.datakey in keys else (keys[-1] if keys else None), force=True)
			if grid:
				self.showgrid(True)

	def findmoves(self):
		"""the condition of each day of the data (query.daymoves: trend,
		consolidation, chopping…), kept in the journal's moves.txt; days
		added are found once, and tag their day"""
		self.moves = {}
		if self.host is not None or self.data is None or not len(self.data) or self.journal is None:
			return
		import query
		try:
			self.moves = query.daymoves(self.journal.dir, self.data.rows())
		except (OSError, ValueError, query.QueryError) as x:
			self.statusBar().showMessage(f"Can't find the conditions of the days: {x}", 5000)

	def getlow(self):
		"""the data of the lowest time frame under m15, read now if not yet"""
		if self.host is not None and self.lowdata is None:	# a pane: its window's
			self.lowdata = self.host.getlow()
		if self.lowdata is None and self.journal is not None:
			low = m15.lowtfs(self.journal.dir)
			if low:
				QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
				try:
					self.lowdata = m15.Data(self.journal.dir, low[0])
				except (OSError, ValueError) as x:
					self.statusBar().showMessage(f"Can't read the {m15.tfname(low[0])} data: {x}", 5000)
				finally:
					QApplication.restoreOverrideCursor()
		return self.lowdata

	def settfs(self, tfs, tf):
		"""the time frames to pick (None keeps them), and tf picked, on the
		toolbar and in View ▸ Time Frame"""
		if tfs is not None:
			self.tftfs = list(tfs)
		tfs = list(getattr(self, "tftfs", None) or [])
		if tf and tf not in tfs:	# one typed (Other…), shown in its place
			tfs = sorted(tfs + [tf])
		self.datapanel.settfs(tfs, tf)
		self.tfcombo.blockSignals(True)
		self.tfcombo.clear()
		self.tfmenu.clear()
		for t in tfs:
			self.tfcombo.addItem(m15.tfname(t), t)
			a = self.tfmenu.addAction(m15.tfname(t))
			a.setCheckable(True)
			a.setData(t)
			a.triggered.connect(lambda _=False, t=t: self.setdatatf(t))
		self.tfcombo.addItem("Other…", 0)
		self.tfmenu.addSeparator()
		self.tfmenu.addAction("Other…").triggered.connect(lambda: self.setdatatf(0))
		i = self.tfcombo.findData(tf)
		if i >= 0:
			self.tfcombo.setCurrentIndex(i)
		self.tfcombo.blockSignals(False)
		for a in self.tfmenu.actions():
			a.setChecked(a.data() == tf)

	def setdatatf(self, tf):
		"""draw the charts of the data view in time frame tf; in the
		multi-TF view, the chart of the pane selected"""
		if not tf:	# Other…: typed as TradingView writes them
			tf = self.asktf()
			if tf is None:
				self.settfs(None, (getattr(self, "selected", self) if self.multion() else self).datatf)
				return
		if self.multion():
			return self.setpanetf(getattr(self, "selected", self), tf)
		if tf == self.datatf:
			return
		if self.adjuster is not None:
			self.adjuster.finish(False)
		self.datatf = tf
		self.settfs(None, tf)
		if self.datamode:
			self.showdata(self.datakey, force=True)

	def asktf(self, title="Time Frame"):
		"""a time frame typed as TradingView writes them (5, 45, 2H, D), with
		data to draw it: minutes, or None"""
		while True:
			text, ok = QInputDialog.getText(self, title,
				"Time frame, as in TradingView (minutes: 2, 45, 90; hours: 2H; D, W, M):")
			if not ok:
				return None
			tf = m15.parsetf(text)
			if tf is not None and self.hasdatatf(tf):
				return tf
			QMessageBox.information(self, title, f"“{text}” is not a time frame there is data for: "
				"a number of minutes, of hours (2H), or D, W, M. Under m15, or not a multiple of m15, "
				"it takes the m1 (or lower time frame) data.")

	def drawkey(self, k, tf=None):
		"""the name of the drawing of data chart k in pending"""
		return DRAWPFX + f"{k[0]}:{k[1].isoformat()}:{tf or self.datatf}"

	def addchart(self):
		"""add the chart of the data view, as drawn in its time frame, to the
		captures, with its drawing (which can still be edited there)"""
		k = self.datakey if self.datamode else None
		if k is None or self.journal is None or not self.datapath or not self.view.hasimage():
			QMessageBox.information(self, "Add Chart as Capture", "Show a day or week of the data first.")
			return
		self.view.commitedit()
		if self.datapending:	# the indicators as they are for this chart
			QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
			try:
				self.redrawdata(wait=True)
			finally:
				QApplication.restoreOverrideCursor()
		kind, d = k
		week = kind == "w"
		day = weekname(d) if week else d
		self.journal.load()
		name = self.journal.newname(day, week)
		if name is None:
			QMessageBox.warning(self, "Add Chart as Capture", f"No names left for {day:%d %b %Y}")
			return
		try:
			savecapture(self.journal, self.datapath, name)
			drawing = self.view.drawingdata()
			if drawing and drawing.get("shapes"):
				self.journal.savedrawing(self.journal.find(name), drawing)
		except OSError as x:
			QMessageBox.warning(self, "Add Chart as Capture", f"Can't add it: {x}")
			return
		self.applysearch()
		self.startocr()
		self.statusBar().showMessage(f"Added {name} to the captures", 5000)

	def drawntexts(self):
		"""the texts of the drawings of the multi-TF view (or of the chart):
		text boxes, labels, and the names of fib sets (OTE), one per line,
		for RoadBook's AutoFeatures"""
		from util.drawing import FIBSETS
		from util import drawbar
		host = self.host or self
		sets = {tuple(round(x, 4) for x in v): n for n, v in FIBSETS.items()}
		try:
			for n, v in drawbar.savedfibs().items():
				sets.setdefault(tuple(round(x, 4) for x in v.get("levels", ())), n)
		except Exception as e:
			print("dj: the fib levels saved:", e, file=sys.stderr)
		texts = []
		wins = [w for _, w in host.multiwins()] if host.multion() else [self]
		for w in wins:
			for it in w.view.shapes():
				d = it.todict() if hasattr(it, "todict") else {}
				if d.get("kind") == "trade":
					continue
				for k in ("text", "label"):
					t = str(d.get(k) or "").strip()
					if t:
						texts.append(t)
				if d.get("kind") == "fib":
					n = sets.get(tuple(round(x, 4) for x in d.get("levels", ())))
					if n:
						texts.append(n)
		return "\n".join(dict.fromkeys(texts))

	def takecapture(self):
		"""the camera: the multi-TF view as it is (its six panes, with what is
		drawn on them and the indicators run) added to the captures of its
		day, or, with one chart, that chart (addchart); the name, or None"""
		host = self.host or self
		if not host.multion():
			return host.addchart()
		k = host.datakey
		if k is None or host.journal is None:
			QMessageBox.information(host, "Take Capture", "Show a day of the data first.")
			return None
		path = os.path.join(tempfile.mkdtemp(prefix="dj-capture-"), "multitf.png")
		QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
		try:
			ok = host.savemulti(path)
		finally:
			QApplication.restoreOverrideCursor()
		kind, d = k
		day = m15.dayof(host.multiend - 1) if host.multiend else d
		host.journal.load()
		name = host.journal.newname(day, False) if ok else None
		if name is None:
			QMessageBox.warning(host, "Take Capture", "Can't take it" if not ok else f"No names left for {day:%d %b %Y}")
			return None
		try:
			savecapture(host.journal, path, name)
		except OSError as x:
			QMessageBox.warning(host, "Take Capture", f"Can't add it: {x}")
			return None
		host.applysearch()
		host.startocr()
		host.statusBar().showMessage(f"Added {name} to the captures", 5000)
		return name

	def choosedata(self):
		if self.journal is None:
			return
		path, _ = QFileDialog.getOpenFileName(self, "Import Data", os.path.expanduser("~"),
			"CSV or zip (*.csv *.zip);;All files (*)")
		if path:
			self.importdata([path])

	def downloaddata(self):
		"""File ▸ Download m1 from TradingView…: the last m1 candles of the
		journal's market added to its data where missing; the symbol asked
		for is kept in the journal (jconf.py) for the next time and for the
		downloads made by themselves (autofeed.py)"""
		if self.journal is None:
			return
		from PySide6.QtWidgets import QInputDialog
		conf = journalconf(self.journal.dir)
		sym, ok = QInputDialog.getText(self, "Download m1 from TradingView",
			"TradingView symbol (EXCHANGE:SYMBOL, 1! the continuous future):", QLineEdit.EchoMode.Normal,
			conf["tvsymbol"])
		sym = sym.strip().upper()
		if not ok or not sym:
			return
		self.statusBar().showMessage(f"Downloading m1 of {sym} from TradingView…")
		QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
		QApplication.processEvents()
		try:
			done = autofeed.fetch(self.journal.dir, sym, conf["symbol"], wait=False)
		except (OSError, ValueError) as x:
			QApplication.restoreOverrideCursor()
			self.statusBar().clearMessage()
			QMessageBox.warning(self, "Download m1 from TradingView", f"Can't download {sym}: {x}")
			return
		QApplication.restoreOverrideCursor()
		if sym != conf["tvsymbol"] or not jconf.exists(self.journal.dir):
			try:
				jconf.update(self.journal.dir, tvsymbol=sym)
			except OSError:
				pass
		self.dataarrived(done, sym, [w for w in QApplication.topLevelWidgets() if isinstance(w, MainWindow)
			and w.host is None and w.journal is not None and samepath(w.journal.dir, self.journal.dir)])
		if self.data is not None and len(self.data) and not self.datamode:
			self.setdatamode(True)

	def feedstarted(self, dir, sym):
		if self.journal is not None and samepath(self.journal.dir, dir):
			self.statusBar().showMessage(f"Downloading m1 of {sym} from TradingView…", 5000)

	def feeddone(self, dir, done, err):
		"""the m1 of journal dir downloaded by itself (autofeed.py)"""
		if self.journal is None or self.journal.dir != dir or not isValid(self):
			return
		if err:
			self.statusBar().showMessage(f"Can't download m1 from TradingView: {err}", 8000)
			return
		self.dataarrived(done, journalconf(dir)["tvsymbol"], [self])

	def dataarrived(self, done, sym, wins):
		"""candles of TradingView's sym added to the data ([(tf, added,
		skipped)]): read again in windows wins, on its journal"""
		added = sum(a for _, a, _ in done)
		msg = f"m1 of {sym} from TradingView: " + (", ".join(f"{a} {m15.tfname(tf)} candles added" for tf, a, _ in done)
			if added else "the data is up to date")
		for w in wins:
			if added:
				w.view.commitedit()
				w.loaddata()
			w.statusBar().showMessage(msg, 8000)

	def importoperations(self, path=None):
		"""File ▸ Import Operations… (path, a CSV dropped): the window to pick its trades for RoadBook"""
		import opswin
		if self.host is not None:	# dropped on a pane of the multi-TF view: the window it is in shows them
			return self.host.importoperations(path)
		if self.journal is None:
			return None
		return opswin.importoperations(self, path)

	def importdata(self, paths):
		"""add the candles of the files at paths to the journal's data"""
		if self.journal is None:
			return
		from util import tvops
		trades = [p for p in paths if tvops.ispositions(p)]	# lists of trades or orders: Import Operations
		for p in trades:
			self.importoperations(p)
		paths = [p for p in paths if p not in trades]
		if not paths:
			return
		if self.data is None:
			self.data = m15.Data(self.journal.dir)
		msgs = []
		for p in paths:
			self.statusBar().showMessage(f"Importing {os.path.basename(p)}…")
			QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
			QApplication.processEvents()
			try:
				offs = []
				done = m15.importfile(self.journal.dir, p, self.data, offs)
			except (OSError, ValueError) as x:
				QApplication.restoreOverrideCursor()
				QMessageBox.warning(self, "Import Data", f"Can't import {os.path.basename(p)}: {x}")
				continue
			QApplication.restoreOverrideCursor()
			msgs.append(f"{os.path.basename(p)}: " + ", ".join(f"{added} {m15.tfname(tf)} candles added"
				+ (f" ({skipped} already there)" if skipped else "") for tf, added, skipped in done)
				+ ("; prices moved " + ", ".join(f"{o:+g} from {d:%-d %b %Y}" for d, o in offs) + " to match the data there" if offs else ""))
		self.loaddata()
		if msgs:
			self.statusBar().showMessage("; ".join(msgs), 8000)
			if self.data is not None and len(self.data):
				self.setdatamode(True)
				keys = self.datapanel.keys()
				self.showdata(keys[-1] if keys else None, force=True)

	def datafor(self, e):
		"""the data row for capture e: its day, or its week"""
		keys = self.datapanel.keys()
		if not keys:
			return None
		if e is None:
			return keys[-1]
		if e.week:
			k = ("w", e.weekmonday())
			if k in keys:
				return k
		elif ("d", e.day) in keys:
			return ("d", e.day)
		d = e.weekmonday() if e.week else e.day
		days = [k for k in keys if k[0] == ("w" if e.week else "d")] or keys
		return min(days, key=lambda k: abs((k[1] - d).days))

	def capturefor(self, key):
		"""the capture for data row key: the week profile of its week, or the
		capture of its day, or the nearest one"""
		if self.journal is None or not self.shown or key is None:
			return None
		kind, d = key
		if kind == "w":
			l = [e for e in self.shown if e.week and e.weekmonday() == d]
		else:
			l = [e for e in self.shown if not e.week and e.day == d]
		return l[0] if l else self.journal.nearest(d, self.shown)

	def setdatamode(self, on):
		"""show the data view, at the day or week of the capture shown, or
		go back to the captures at the day or week shown"""
		on = bool(on) and self.journal is not None
		self.dataact.setText("&Capture View" if on else "&Data View")
		self.tfcomboact.setVisible(on)
		self.contact.setVisible(on)
		self.multitfact.setVisible(on)
		self.captureact.setVisible(on)
		self.earlieract.setEnabled(on)
		self.lateract.setEnabled(on)
		if hasattr(self, "indbtnact"):
			self.indbtnact.setVisible(on)
		self.tfmenu.setEnabled(on)
		self.dataact.setIconText("Captures" if on else "Data")
		self.dataact.setToolTip("back to the captures, on this day or week" if on
			else "the weeks and days of the m15 data, drawn from the candles with their profiles")
		if on == self.datamode:
			return
		if on:
			if self.adjuster is not None:
				self.adjuster.finish(False)
			self.savenotes()
			self.view.commitedit()
			back = self.current
			self.datamode = True
			self.view.datalike = False	# the chart's own scrolls (see dataaxis)
			self.current = None	# no notes or drawings are saved for the data
			self.capturekey = back.name if back else None
			self.leftstack.setCurrentIndex(1)
			self.markcalendar()
			self.showdata(self.datafor(back), force=True)
			if self.multitf:
				self.showgrid(True)
		else:
			if self.adjuster is not None:
				self.adjuster.finish(False)
			self.savenotes()
			self.showgrid(False)
			self.datanoteskey = None	# the notes shown now are a capture's
			self.datamode = False
			self.view.datalike = True
			self.view.pricefn = None
			self.leftstack.setCurrentIndex(0)
			self.markcalendar()
			e = self.capturefor(self.datakey)
			if e is None and getattr(self, "capturekey", None) and self.journal:
				e = self.journal.find(self.capturekey)
			self.show_(e, force=True)

	def showdata(self, key, force=False):
		"""show the chart of data row key, drawn from its candles"""
		if not self.datamode:
			return
		if self.adjuster is not None and key != self.datakey:
			self.adjuster.finish(False)	# leaving the chart drops the adjusting
		self.dayagain = (not force and key == self.datakey and self.multion() and key is not None and key[0] == "d"
			and getattr(self, "multiweek", None) is not None)	# the day shown, picked when its week is: the day, now
		if key == self.datakey and not force and self.view.hasimage() and not self.dayagain:
			self.datapanel.select(key)
			return
		if key != self.datakey:
			self.savenotes()
		self.datakey = key
		self.datanoteskey = None
		self.notes.blockSignals(True)
		self.notes.setPlainText("")
		self.notes.blockSignals(False)
		self.tagslabel.setText("<b>Data:</b> drawn from the candles, in New York time; the profile, sessions and summary from m15")
		if key is None or self.data is None:
			self.view.setimage(None)
			self.titlelabel.setText("No data: File ▸ Import Data…")
			self.updateactions()
			return
		kind, d = key
		tf = self.datatf
		low = self.getlow() if m15.needslow(tf) else None
		path = os.path.join(self.datadir, f"{kind}{d:%Y%m%d}-{m15.tfname(tf)}.png")
		if self.renderdata(kind, d, path, tf, low) is None and m15.needslow(tf):
			self.statusBar().showMessage(f"No {m15.tfname(tf)} data for this {'day' if kind == 'd' else 'week'}: "
				"drawn in m15", 5000)
			tf = 15
			path = os.path.join(self.datadir, f"{kind}{d:%Y%m%d}-m15.png")
			self.renderdata(kind, d, path, tf, None)
		self.datapath = path
		self.datashowntf = tf
		name = self.drawkey(key, tf)
		drawing = self.pending[name] if name in self.pending else self.data.readdrawing(kind, d, tf)
		g = self.datageom
		if g is not None:
			drawing = widened(drawing, g.unzoomed(), tf)
		self.view.setimage(path, mapdrawing(drawing, g.unzoomed(), g) if g is not None and g.mapped() else drawing)
		self.sharpchart()
		self.titlelabel.setText((f"Data {m15.tfname(tf)}: Week " + f"{d:%d %b} – {d + timedelta(days=4):%d %b %Y}") if kind == "w"
			else f"Data {m15.tfname(tf)}: {d:%a %d %b %Y}")
		self.titlelabel.setToolTip("drawn from the m15 candles, in New York time; its drawings are kept in the "
			f"journal's {m15.DRAWDIR} folder")
		news = self.journal.news if self.journal else None
		lines = [f"{day:%a %d} {int(h):02d}:{int(h % 1 * 60):02d} {n}" for day, h, n in
			([(d, h, n) for h, n in news.of(d)] if kind == "d" else news.inweek(d))] if news else []
		tags = self.dataentry(kind, d).tags
		links = " ".join(f'<a href="{html.escape(t)}" style="text-decoration:none">{html.escape(t)}</a>' for t in tags)
		self.tagslabel.setText((f"<b>Tags:</b> {links}<br>" if tags else "") + (f"<b>News:</b> {html.escape(', '.join(lines))}<br>" if lines else "")
			+ html.escape(self.data.summary(kind, d)))
		self.notes.blockSignals(True)
		self.datanoteskey = key
		self.notes.setPlainText(self.pending.get(self.noteskey(), self.data.readnotes(kind, d)))
		self.notes.blockSignals(False)
		self.notes.setEnabled(True)
		self.datapanel.select(key)
		self.calendar.blockSignals(True)
		self.calendar.setSelectedDate(QDate(d.year, d.month, d.day))
		self.calendar.blockSignals(False)
		self.updateactions()
		self.moved()
		self.multititles()

	def datawidth(self, kind, tf):
		"""the width of the data charts so they fill the view, as tall as
		their own height: None while the view has no size yet"""
		vp = self.view.maximumViewportSize()
		if vp.width() < 200 or vp.height() < 150:
			return None
		H = 1000 if tf in m15.PERIODS or kind == "d" else 1100
		return round(H * vp.width() / vp.height())

	PANESCALE = 1.3	# the pixels of a chart in the multi-TF view, per pixel of its pane

	def dataheight(self):
		"""the height of the data charts: their own (None), or in the panes of
		the multi-TF view, as tall as the pane, so their text can be read"""
		if self.host is None and not self.multion():
			return None
		vp = self.view.maximumViewportSize()
		if vp.width() < 120 or vp.height() < 100:
			return None
		return round(vp.height() * self.PANESCALE)

	def datasize(self, kind, tf):
		"""(width, height) of the data charts (see datawidth, dataheight)"""
		h = self.dataheight()
		if h is None:
			return self.datawidth(kind, tf), None
		vp = self.view.maximumViewportSize()
		return round(vp.width() * self.PANESCALE), h

	def viewresized(self):
		"""the view changed size: the data chart is drawn again to fill it"""
		if not self.datamode or self.datakey is None or not self.view.hasimage():
			return
		g = self.datageom
		kind, tf = self.datakey[0], getattr(self, "datashowntf", self.datatf)
		w, h = self.datasize(kind, tf)
		if g is None or w is None or (abs(min(max(w, dataview.MINW if h is None else 300), dataview.MAXW) - g.W) < 8
				and (h is None or abs(min(max(h, 300), 2000) - g.H) < 8)):
			return
		self.showdata(self.datakey, force=True)

	def renderdata(self, kind, d, path, tf, low, wait=False):
		"""draw the chart of day or week d in tf at path, as zoomed, with or
		without its profile as the drawings are shown or not; its Geom
		goes in datageom. The indicators are drawn as their last runs of the
		chart while the runs for it are made in the background (and it is
		drawn again when they are done, see indicatorsdone), or as they are
		run now with wait"""
		view = self.datazooms.get((kind, d, tf))
		width, height = self.datasize(kind, tf)
		cont = self.continuous()
		g = Geom(self.data, kind, d, tf, low, view, 0, width, cont, self.contn, height)
		cut = self.indcuts.get((kind, d)) if hasattr(self, "indcuts") else None
		g.cut = cut
		self.dataoverlay = None
		self.datapending = False
		if g.ok and self.windowind():
			moving = getattr(self, "datamoving", False) and not wait
			self.dataoverlay, self.datapending, bad = indicators.overlay(self.data, self.getlow, g, tf, wait=wait, run=not moving,
				names=self.windowind())
			if bad and not self.datapending:
				self.statusBar().showMessage("; ".join(bad), 10000)
		tr = getattr(self, "tradeshown", None)
		if getattr(self.host or self, "tradeedit", None):	# its position and lines are drawings (marktrade)
			tr = None
		if tr is not None and tr["tf"] in (tf, None) and g.ok:	# a trade of the Strategy Tester, drawn as a position
			import backtest
			import link
			ov, paint = self.dataoverlay, (link.markpainter(tr) if tr.get("mark") else backtest.tradepainter(tr))
			def both(p, geom, ov=ov, paint=paint):
				if ov is not None:
					ov(p, geom)
				paint(p, geom)
			both.reach = getattr(ov, "reach", None)
			both.last = getattr(ov, "last", None)
			self.dataoverlay = both
		margin = 0
		far = getattr(self.dataoverlay, "reach", None)
		last = getattr(self.dataoverlay, "last", None)
		if far is not None and cut is not None and last is not None and g.ok and g.lastend() is not None:
			far += max(0, (g.lastend() - tf * 60) * 1000 - last)	# drawn past the last candle shown (see pine.draw.Mapper)
		share = self.marginshare()
		if (self.host or self).multion() and g.ok:	# a pane: the same share of room in all of them, right of the now
			import multitf
			reach = max(0.0, g.tx(far / 1000) + 3 * g.cw - g.vt1) if far is not None else 0.0
			margin = multitf.margin(share, g.t0, g.vt1, reach)
		elif share is not None and g.ok:	# the room right of the last candle set by hand
			margin = dataview.marginof(share, g.t0, g.vt1)
		elif far is not None and g.ok:	# room right of the last candle for what they draw there
			margin = min(max(0.0, g.tx(far / 1000) + 3 * g.cw - g.vt1), dataview.MAXMARGIN * (g.vt1 - g.t0))
		if margin:
			g = Geom(self.data, kind, d, tf, low, view, margin, width, cont, self.contn, height)
			g.cut = cut
		img = render(self.data, kind, d, path, tf, low, view, self.profileshown(),
			self.journal.news if self.journal else None, self.dataoverlay, margin, width, cut, cont, self.contn, height,
			sessions=not (self.host is not None and tf >= 60),	# too small to tell in the h1 and h4 panes
			upto=self.multinow())
		if self.host is not None and tf >= 60:
			g.sessions = False
		g.upto = self.multinow()
		self.datageom = g if img is not None else None
		self.view.pricefn = (lambda y: self.datageom.price(y) if self.datageom is not None else None)
		self.view.axesfn = self.chartaxes
		return img

	def chartaxes(self):
		"""the price and time axes of the data chart shown, for the tags of
		its positions on them: (x where the price axis starts, y where the
		time axis starts, fn(x) the time there, as HH:MM), or None"""
		g = self.datageom
		if g is None or not self.datamode or not g.ok:
			return None
		def timeat(x):
			if not g.L <= x <= g.L + g.pw:
				return ""
			m = int(round(g.when(x, g.T)[0] * 60)) % 1440
			return f"{m // 60:02d}:{m % 60:02d}"
		return g.L + g.pw, g.T + g.ph, timeat

	def fillindicators(self):
		"""the Indicators menu: the scripts imported, on or off, and how to import more"""
		m = self.indmenu
		m.clear()
		on = set(self.windowind())
		have = indicators.scripts()
		for name, _ in have:
			a = m.addAction(name)
			a.setCheckable(True)
			a.setChecked(name in on)
			a.toggled.connect(lambda checked, n=name: self.setindicator(n, checked))
		if not have:
			a = m.addAction("No indicators yet")
			a.setEnabled(False)
		m.addSeparator()
		if have:
			st = m.addMenu("&Settings")
			for name, _ in have:
				st.addAction(name + "…", lambda n=name: self.indicatorinputs(n))
		m.addAction("&Import Indicators…", self.importindicators)
		own = [name for name, _ in have if indicators.imported(name)]
		if own:
			rm = m.addMenu("&Remove")
			for name in own:
				rm.addAction(name, lambda n=name: self.removeindicator(n))
		m.addAction("Indicator Fol&ders…", lambda: indicators.foldersdialog(self) and self.indicatorschanged())
		m.addAction("Show Indicators &Folder", lambda: (os.makedirs(indicators.DIR, exist_ok=True),
			QDesktopServices.openUrl(QUrl.fromLocalFile(indicators.DIR))))

	def indicatorinputs(self, name, accept=None):
		"""edit the inputs of indicator name, as TradingView does"""
		g = self.datageom if self.datamode else None
		QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
		try:
			specs, title = indicators.inputsof(name, self.data, self.getlow, g, self.datashowntf if g else 15)
		finally:
			QApplication.restoreOverrideCursor()
		if not specs and g is None:
			QMessageBox.information(self, "Indicator Settings", "Show a day or week of the data first.")
			return
		# the chart follows the inputs while they are edited
		if indicators.inputsdialog(self, name, specs, title, accept, preview=self.indicatorschanged):
			self.indicatorschanged()

	def setsessions(self, on):
		"""draw the session rectangles on the data charts or not, in every window"""
		settings().setValue("datasessions", bool(on))
		dataview.SHOWSESSIONS = bool(on)
		for w in QApplication.topLevelWidgets():
			if isinstance(w, MainWindow):
				w.sessionsact.setChecked(bool(on))
				if w.datamode and w.datakey is not None:
					w.showdata(w.datakey, force=True)

	def filtered(self):
		"""the data the search leaves in the list: (day numbers of its days,
		day numbers of the Mondays of its weeks), or None without a search"""
		m = self.datapanel.match if self.data is not None else None
		if m is None:
			return None
		days = {self.data.dayn(d) for d in self.data.days() if m("d", d)}
		weeks = {self.data.dayn(w) for w in self.data.weeks() if m("w", w)}
		return days, weeks

	def strategytester(self):
		"""the window to run Pine strategies on the data"""
		if self.data is None or not len(self.data):
			QMessageBox.information(self, "Strategy Tester", "There is no data: File ▸ Import Data…")
			return
		import backtest
		w = getattr(self, "testerwin", None)
		if w is not None and isValid(w) and w.data is self.data:
			w.fill()
			w.show()
			w.raise_()
			return
		self.testerwin = backtest.TesterWindow(self)
		self.testerwin.show()

	def queries(self):
		"""the window to ask the data with queries"""
		if self.data is None or not len(self.data):
			QMessageBox.information(self, "Queries", "There is no data: File ▸ Import Data…")
			return
		import querywin
		w = getattr(self, "querywin", None)
		if w is None or not isValid(w) or w.dir != self.journal.dir:
			w = self.querywin = querywin.QueryWindow(self)
		w.show()
		w.raise_()

	def swingtimes(self):
		"""the window of the times swings and retracements started"""
		if self.data is None or not len(self.data):
			QMessageBox.information(self, "Swing Times", "There is no data: File ▸ Import Data…")
			return
		import patterns
		w = getattr(self, "swingwin", None)
		if w is not None and isValid(w) and w.data is self.data:
			w.compute()
			w.show()
			w.raise_()
			return
		QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
		try:
			self.swingwin = patterns.PatternsWindow(self.data, self)
		finally:
			QApplication.restoreOverrideCursor()
		self.swingwin.show()

	def setprofilelines(self, on):
		"""draw the profile lines on the data charts or not, in every window"""
		settings().setValue("dataprofile", bool(on))
		dataview.SHOWPROFILE = bool(on)
		for w in QApplication.topLevelWidgets():
			if isinstance(w, MainWindow):
				w.profileact.setChecked(bool(on))
				if w.datamode and w.datakey is not None:
					w.showdata(w.datakey, force=True)

	def profileshown(self):
		"""whether the data chart draws its profile: with the drawings, when Profile Lines is on"""
		return dataview.SHOWPROFILE and not self.view.hidden

	def windowind(self):
		"""the indicators on in this window, of those there are; those that
		appear (imported, or in a folder added) are on as they are by default"""
		have = {n for n, _ in indicators.scripts()}
		known = getattr(self, "indknown", None)
		if known is not None:
			new = [n for n in indicators.enabled() if n in have and n not in known and n not in self.indon]
			self.indon += new
		self.indknown = have
		return [n for n in self.indon if n in have]

	def setindicator(self, name, on):
		"""turn indicator name on or off in this window (and so for the
		windows opened next)"""
		self.indon = [n for n in self.indon if n != name] + ([name] if on else [])
		indicators.setenabled(self.indon)
		if self.datamode and self.datakey is not None:
			self.showdata(self.datakey, force=True)

	def indicatorschanged(self):
		"""draw the data chart again with the indicators on now, in every window"""
		for w in QApplication.topLevelWidgets():
			if isinstance(w, MainWindow) and w.datamode and w.datakey is not None:
				w.showdata(w.datakey, force=True)

	def importindicators(self):
		paths, _ = QFileDialog.getOpenFileNames(self, "Import Indicators", os.path.expanduser("~"),
			"Pine scripts (*.txt *.pine);;All files (*)")
		if not paths:
			return
		try:
			names = indicators.importfiles(paths)
		except OSError as x:
			QMessageBox.warning(self, "Import Indicators", f"Can't import them: {x}")
			return
		self.statusBar().showMessage(f"Imported {', '.join(names)}", 5000)
		self.indon = list(dict.fromkeys(self.indon + names))	# on here
		self.indicatorschanged()

	def removeindicator(self, name):
		if QMessageBox.question(self, "Remove Indicator", f"Remove {name} from the indicators?") != QMessageBox.StandardButton.Yes:
			return
		try:
			indicators.remove(name)
		except OSError as x:
			QMessageBox.warning(self, "Remove Indicator", f"Can't remove it: {x}")
			return
		self.indicatorschanged()

	def datahidden(self, hidden):
		"""the drawings were hidden or shown: the profile of the chart too"""
		if not self.datamode or self.datakey is None or self.datageom is None or self.datapath is None:
			return
		self.redrawdata()

	def redrawdata(self, wait=False):
		"""draw the data chart shown again, where it is (the drawings stay)"""
		if not self.datamode or self.datakey is None or self.datageom is None or self.datapath is None:
			return
		kind, d = self.datakey
		tf = self.datashowntf
		was = self.datageom.margin
		if self.renderdata(kind, d, self.datapath, tf, self.getlow() if m15.needslow(tf) else None, wait) is not None and self.view.pixitem is not None:
			if self.datageom.margin != was:	# the drawings are put where they go now
				self.showdata(self.datakey, force=True)
				return
			self.view.pixitem.setPixmap(QPixmap(self.datapath))
			self.sharpchart()

	def indicatorsdone(self):
		"""runs of the indicators were made: the chart drawn again if it waited for them"""
		if getattr(self, "datapending", False) and isValid(self):
			self.redrawdata()

	def sharpchart(self):
		"""the image of the data chart shown as a ChartItem, that draws the
		candles again, sharp, when zoomed in on"""
		old, g = self.view.pixitem, self.datageom
		if old is None or g is None or self.datakey is None:
			return
		args = (g, self.data, *self.datakey, self.datashowntf,
			self.profileshown(), self.journal.news if self.journal else None)
		if isinstance(old, ChartItem):
			old.args = args
			old.overlay = self.dataoverlay
			old.update()
			return
		it = ChartItem(old.pixmap(), args)
		it.overlay = self.dataoverlay
		it.setZValue(old.zValue())
		sc = self.view.scene()
		sc.removeItem(old)
		sc.addItem(it)
		self.view.pixitem = it

	BORDER = 70	# pixels of the window by the edges of a data chart where a scroll scales its axes

	def wheelzone(self, g, q):
		"""what a scroll at scene point q of the chart of g does: "p" scale
		the prices (on the price axis, or by the left or right edge), "t"
		the times (on the time axis, or by the top or bottom edge), "z"
		zoom (around the center), "s" scroll, None off the chart"""
		where = g.inplot(q.x(), q.y())
		if where != "c":
			return where
		s = self.view.transform().m11() or 1
		bx, by = min(self.BORDER / s, g.pw / 5), min(self.BORDER / s, g.ph / 5)
		dl, dr = q.x() - g.L, g.L + g.pw - q.x()
		dt, db = q.y() - g.T, g.T + g.ph - q.y()
		side, edge = min(dl, dr) / bx, min(dt, db) / by
		if min(side, edge) < 1:
			return "p" if side <= edge else "t"
		cx, cy = (q.x() - g.L) / g.pw - 0.5, (q.y() - g.T) / g.ph - 0.5
		return "z" if abs(cx) < 0.25 and abs(cy) < 0.25 else "s"

	def datazoom(self, factor, at=None):
		"""zoom the data chart by factor on both axes around viewport point
		at (the center without it), keeping its axes in the window; factor
		None shows all of it again. True when taken"""
		g = self.datageom
		if not self.datamode or g is None or self.datakey is None or self.adjuster is not None or not self.view.hasimage():
			return False
		if self.view.mode != "fit":
			self.view.fit()
		if at is None:
			q = QPointF(g.L + g.pw / 2, g.T + g.ph / 2)
		else:
			q = self.view.mapToScene(at)
			q = QPointF(min(max(q.x(), g.L), g.L + g.pw), min(max(q.y(), g.T), g.T + g.ph))
		v = None if factor is None else self.pendinggeom(g).zoomedat(g.t(q.x()), g.price(q.y()), 1 / factor)
		self.setdataview(v)
		return True

	def continuous(self):
		"""whether the data charts are continuous (see contact) instead of pages"""
		if self.contn or self.multion():
			return True
		return settings().value("datacontinuous", False) in (True, "true", "1")

	def setconticon(self):
		on = self.contact.isChecked()
		self.contact.setIcon(glyph("strip" if on else "page", self.palette().color(QPalette.ColorRole.ButtonText)))
		self.contact.setIconText("Continuous" if on else "Page")

	def togglecont(self):
		"""switch the data charts between pages and continuous, in every window"""
		on = self.contact.isChecked()
		settings().setValue("datacontinuous", on)
		for w in QApplication.topLevelWidgets():
			if isinstance(w, MainWindow):
				w.contact.setChecked(on)
				w.setconticon()
		self.redrawall()

	# ---- the multi time frame view (multitf.py): six panes, each a data window ----
	def multion(self):
		"""whether the multi-TF view is shown in this window"""
		return self.host is None and getattr(self, "gridon", False)

	def multiwins(self):
		"""[(tf, window)] of the multi-TF view: this one (m15) and the panes"""
		return [(15, self)] + list(self.panes.items())

	def peers(self):
		"""the other windows of the multi-TF view this one is in"""
		if self.host is not None:
			return [self.host] + [p for p in self.host.panes.values() if p is not self]
		return list(self.panes.values()) if self.multion() else []

	def setmultitf(self, on):
		"""show the data view as one chart (off) or as the panes of the multi-TF layout (on)"""
		on = bool(on)
		self.multitfact.setChecked(on)
		self.multitf = on
		settings().setValue("datamultitf", on)
		if on and self.datamode:
			self.showgrid(True)
		elif not on:
			self.showgrid(False)

	def mkpane(self, slot):
		"""a pane of the multi-TF view: a window of its own, on this one's journal,
		data and drawings not saved, for slot of the layout (multitf.Layout),
		showing the time frame it has there; its draw bar goes in this one's"""
		import multitf
		p = MainWindow(host=self)
		p.setWindowFlags(Qt.WindowType.Widget)
		p.menuBar().hide()
		p.statusBar().hide()
		for tb in p.findChildren(QToolBar):
			if not isinstance(tb, DrawBar):
				tb.hide()
		for a in p.findChildren(QAction):	# this window's are the ones; the selected pane gets undo, redo and copy
			a.setShortcuts([])
		p.showpanel(p.left, p.listact, False, keep=False)
		p.showpanel(p.bottom, p.notespanelact, False, keep=False)
		self.drawstack.addWidget(p.drawbar)
		p.drawstack.hide()
		p.titlelabel.hide()	# its chart has its title
		p.slot = slot
		p.datatf = self.slottf(slot)
		p.contn = multitf.spec(p.datatf)[1]
		p.indon = list(self.indon)
		p.journal, p.data, p.lowdata = self.journal, self.data, self.getlow()
		p.pending = self.pending	# saved with this one's
		p.datapanel.fill(p.data)
		p.setdatamode(True)
		return p

	def mkpanes(self, keep=None):
		"""the panes of the multi-TF view, in its layout (multilayout), in
		self.grid; the panes of keep ({slot: pane}) are used again where
		their slots still are, and those left are given back"""
		import multitf
		keep = dict(keep or {})
		lay = self.multilayout()
		self.frames = {}
		self.panes = {}
		self.splitws = {}	# path of each split of the layout -> its QSplitter
		if getattr(self, "focusfilter", None) is None:
			self.focusfilter = PaneFocus(self)
		self.handles = {}
		def build(n, path):
			if multitf.isleaf(n):
				slot, tf = n
				f = QFrame()
				f.setObjectName("pane")
				fl = QVBoxLayout(f)
				fl.setContentsMargins(2, 2, 2, 2)
				fl.setSpacing(0)
				if slot == multitf.HOST:
					self.m15cell = fl
					w = self
				else:
					w = keep.pop(slot, None) or self.mkpane(slot)
					self.panes[slot] = w
					fl.addWidget(w)
				w.view.viewport().installEventFilter(self.focusfilter)
				f.installEventFilter(self.focusfilter)	# the menu of the layout, on the right button
				self.frames[w] = f
				self.handles[w] = PaneHandle(f, self, slot)
				return f
			sp = QSplitter(Qt.Orientation.Horizontal if n["dir"] == "h" else Qt.Orientation.Vertical)
			sp.setChildrenCollapsible(False)
			self.splitws[path] = sp
			for k, kid in enumerate(n["kids"]):
				sp.addWidget(build(kid, path + (k,)))
			for k, c in enumerate(n["sizes"]):
				sp.setStretchFactor(k, max(1, int(round(c))))
			W = max(self.width() if n["dir"] == "h" else self.height(), 1000)
			tot = sum(n["sizes"]) or 1
			sp.setSizes([max(1, int(W * c / tot)) for c in n["sizes"]])
			sp.splitterMoved.connect(lambda *_: self.keepsizes())
			return sp
		self.grid = build(lay["tree"], ())
		self.raisehandles()
		return keep

	def raisehandles(self):
		"""the panes' handles over their charts"""
		for h in getattr(self, "handles", {}).values():
			if isValid(h):
				h.move(4, 4)
				h.raise_()
				h.show()

	def droptarget(self, slot, gpos):
		"""where the pane of slot dragged to gpos (global) would go:
		(target for multitf.moveto, the rectangle it would take, in global
		coordinates), or None. By the edges of the whole view, a column or
		row of its own there; on the line between two charts or columns, in
		between; on a chart, at its side by the quarter of it (left, right)
		or the half (top, bottom) it is on"""
		import multitf
		lay = self.multilayout()
		g = getattr(self, "grid", None)
		if g is None or multitf.where(lay, slot) is None:
			return None
		def grect(wd):
			return QRect(wd.mapToGlobal(QPoint(0, 0)), wd.size())
		G = grect(g)
		if not G.contains(gpos):
			return None
		E = 16
		x, y = gpos.x(), gpos.y()
		for side, near, r in (("left", x - G.left() < E, QRect(G.left(), G.top(), G.width() // 4, G.height())),
				("right", G.right() - x < E, QRect(G.right() - G.width() // 4, G.top(), G.width() // 4, G.height())),
				("above", y - G.top() < E, QRect(G.left(), G.top(), G.width(), G.height() // 4)),
				("below", G.bottom() - y < E, QRect(G.left(), G.bottom() - G.height() // 4, G.width(), G.height() // 4))):
			if near:
				return ("edge", side), r
		B = 10	# the lines between the kids of a split
		for path, sp in sorted(self.splitws.items(), key=lambda kv: -len(kv[0])):
			if not isValid(sp) or sp.count() < 2:
				continue
			S = grect(sp)
			h = sp.orientation() == Qt.Orientation.Horizontal
			if not S.contains(gpos):
				continue
			for k in range(1, sp.count()):
				a, b = grect(sp.widget(k - 1)), grect(sp.widget(k))
				at = (a.right() + b.left()) // 2 if h else (a.bottom() + b.top()) // 2
				if abs((x if h else y) - at) <= B:
					wd = (S.width() if h else S.height()) // (sp.count() + 1)
					r = QRect(at - wd // 2, S.top(), wd, S.height()) if h else QRect(S.left(), at - wd // 2, S.width(), wd)
					return ("gap", path, k), r
		for w, f in self.frames.items():
			if not isValid(f):
				continue
			F = grect(f)
			if not F.contains(gpos):
				continue
			target = getattr(w, "slot", multitf.HOST) if w is not self else multitf.HOST
			if target == slot:
				return None
			fx, fy = (x - F.left()) / max(1, F.width()), (y - F.top()) / max(1, F.height())
			if fx > 0.75:
				return ("chart", target, "right"), QRect(F.left() + F.width() // 2, F.top(), F.width() - F.width() // 2, F.height())
			if fx < 0.25:
				return ("chart", target, "left"), QRect(F.left(), F.top(), F.width() // 2, F.height())
			if fy < 0.5:
				return ("chart", target, "above"), QRect(F.left(), F.top(), F.width(), F.height() // 2)
			return ("chart", target, "below"), QRect(F.left(), F.top() + F.height() // 2, F.width(), F.height() - F.height() // 2)
		return None

	def panedrop(self, slot, target):
		"""the pane of slot dropped at target (droptarget)"""
		import multitf
		self.relayout(multitf.moveto(self.multilayout(), slot, target))

	def joinpanes(self):
		"""the charts selected (click one, shift-click others) joined into the first one"""
		import multitf
		sel = [w for w in getattr(self, "joinsel", []) if w in dict((x, 1) for _, x in self.multiwins())]
		slots = [getattr(w, "slot", multitf.HOST) if w is not self else multitf.HOST for w in sel]
		why = multitf.canjoin(self.multilayout(), slots)
		if why:
			QMessageBox.information(self, "Join Charts", why)
			return
		self.relayout(multitf.join(self.multilayout(), slots))

	def multilayout(self):
		"""the layout of the multi-TF view (multitf.py), as kept"""
		import multitf
		lay = getattr(self, "layout_", None)
		if lay is None:
			got = str(settings().value("multitfs", "") or "")	# the time frames of the panes before 3.39
			try:
				picked = [int(x) for x in got.split(",")] if got else None
			except ValueError:
				picked = None
			lay = self.layout_ = multitf.loads(str(settings().value("multilayout", "") or ""), picked)
		return lay

	def keepsizes(self):
		"""the sizes of the columns, rows and charts, as dragged, kept"""
		import multitf
		lay = self.multilayout()
		for path, sp in getattr(self, "splitws", {}).items():
			try:
				n = multitf.node(lay, path)
			except (IndexError, KeyError, TypeError):
				return
			if not isValid(sp) or multitf.isleaf(n) or sp.count() != len(n["kids"]):
				return
			sz = sp.sizes()
			if sum(sz) > 0:
				n["sizes"] = [max(1.0, round(100.0 * v / sum(sz), 1)) for v in sz]
		self.savelayout(lay)

	def savelayout(self, lay):
		import multitf
		self.layout_ = lay
		settings().setValue("multilayout", multitf.dumps(lay))

	def relayout(self, lay):
		"""the multi-TF view in layout lay, kept: the panes that stay are
		kept as they are, those gone go, the new ones are made"""
		import multitf
		self.savelayout(lay)
		if not self.multion() or getattr(self, "grid", None) is None:
			return
		for _, w in self.multiwins():
			w.view.commitedit()
		sel = getattr(self, "selected", self)
		old = self.grid
		left = self.mkpanes(self.panes)
		for p in left.values():	# removed
			self.drawstack.removeWidget(p.drawbar)
			p.drawbar.setParent(p)
			p.setParent(None)
			p.deleteLater()
		self.vsplit.replaceWidget(0, self.grid)
		self.m15cell.addWidget(self.view, 1)
		self.grid.show()
		old.hide()
		old.setParent(None)
		old.deleteLater()
		for slot, w in self.panes.items():	# a time frame changed
			tf = multitf.tfof(lay, slot)
			if tf and w.datatf != tf:
				w.datatf = self.slottf(slot)
				w.contn = multitf.spec(w.datatf)[1]
		self.selectpane(sel if sel in [x for _, x in self.multiwins()] else self)
		self.raisehandles()
		key = self.datakey if self.datakey is not None and self.datakey[0] == "d" else self.dayrow()
		if key is not None:
			self.alignpanes(key, self.multiend or self.multiendof(key))

	def layoutmenu(self, m, w=None):
		"""fill menu m with the changes of the layout of the multi-TF view
		around pane w (the one selected by default)"""
		import multitf
		m.clear()
		if not self.multion():
			a = m.addAction("The layout is the multi-TF view's (View ▸ Multi-TF View)")
			a.setEnabled(False)
			return m
		w = w if w is not None else getattr(self, "selected", self)
		lay = self.multilayout()
		slot = getattr(w, "slot", multitf.HOST) if w is not self else multitf.HOST
		cols = lay["tree"]["dir"] == "h"	# the view in columns (else rows)
		group, other = ("Column", "Row") if cols else ("Row", "Column")
		gbefore, gafter = ("Left", "Right") if cols else ("Above", "Below")
		tfs = [t for t in m15.TFS if t < m15.DAILY and self.hasdatatf(t)]
		def othertf(fn):
			t = self.asktf()
			if t is not None:
				fn(t)
		def tfsub(text, fn):
			sub = m.addMenu(text)
			for t in tfs:
				sub.addAction(m15.tfname(t)).triggered.connect(lambda _=False, t=t: fn(t))
			sub.addSeparator()
			sub.addAction("Other…").triggered.connect(lambda _=False: othertf(fn))
			return sub
		cur = m.addMenu(f"Time Frame of This Chart ({m15.tfname(w.datatf)})")
		for t in sorted(set(tfs) | {w.datatf}):
			a = cur.addAction(m15.tfname(t))
			a.setCheckable(True)
			a.setChecked(t == w.datatf)
			a.triggered.connect(lambda _=False, t=t: self.setpanetf(w, t))
		cur.addSeparator()
		cur.addAction("Other…").triggered.connect(lambda _=False: othertf(lambda t: self.setpanetf(w, t)))
		m.addSeparator()
		for side in ("above", "below", "left", "right"):
			tfsub(f"Add Chart {side.title()}", lambda t, side=side: self.relayout(multitf.add(self.multilayout(), slot, t, side)[0]))
		a = m.addAction("Remove This Chart")
		a.setEnabled(slot != multitf.HOST)
		if slot == multitf.HOST:
			a.setToolTip("the chart of the window itself can be moved, not removed")
		a.triggered.connect(lambda: self.relayout(multitf.remove(self.multilayout(), slot)))
		m.addSeparator()
		for text, side in ((gbefore, gbefore.lower()), (gafter, gafter.lower())):
			tfsub(f"Add {group} {text}", lambda t, side=side: self.relayout(multitf.addgroup(self.multilayout(), slot, t, side)[0]))
		a = m.addAction(f"Remove This {group}")
		a.setEnabled(multitf.canremovegroup(lay, slot))
		a.triggered.connect(lambda: self.relayout(multitf.removegroup(self.multilayout(), slot)))
		m.addSeparator()
		fl = multitf.flipped(lay, slot)	# its charts side by side
		a = m.addAction("Arrange These Charts in a Column" if fl else "Arrange These Charts in a Row")
		a.setToolTip("the charts with this one, one over the other" if fl else "the charts with this one, side by side")
		a.triggered.connect(lambda: self.relayout(multitf.setflip(self.multilayout(), slot, not fl)))
		sel = [x for x in getattr(self, "joinsel", []) if x in dict((y, 1) for _, y in self.multiwins())]
		a = m.addAction(f"Join Selected Charts ({len(sel)})" if len(sel) > 1 else "Join Selected Charts")
		a.setToolTip("keeps the first chart selected, in the room of all of them (shift-click charts to select them)")
		a.setEnabled(len(sel) > 1)
		a.triggered.connect(self.joinpanes)
		a = m.addAction("Reset Layout")
		a.triggered.connect(lambda: self.relayout(multitf.default()))
		return m

	def panemenu(self, w, pos):
		"""the right button on pane w of the multi-TF view, off its drawings"""
		self.selectpane(w)
		m = self.layoutmenu(QMenu(self), w)
		self.panectx = m	# for the tests
		m.exec(pos)
		self.panectx = None
		m.deleteLater()

	def hasdatatf(self, tf):
		"""whether there is data to draw charts of tf"""
		return (tf > 0 and not m15.needslow(tf)) or (self.journal is not None and any(tf >= t and tf % t == 0 for t in m15.lowtfs(self.journal.dir)))

	def showgrid(self, on):
		"""put the panes of the multi-TF view in place of the chart (on), or
		the chart back"""
		import multitf
		if on == getattr(self, "gridon", False) or self.host is not None:
			return
		if on:
			if self.journal is None or self.data is None:
				return
			self.view.commitedit()
			self.singletf = self.datatf
			tf = self.slottf(15)
			self.contn = multitf.spec(tf)[1]
			if self.datatf != tf:
				self.datatf = tf
				self.settfs(None, tf)
			if getattr(self, "grid", None) is None:
				self.mkpanes()
			self.vsplit.replaceWidget(0, self.grid)
			self.m15cell.addWidget(self.view, 1)
			self.grid.show()
			self.gridon = True
			self.raisehandles()	# the window's own over its chart, put in after it
			self.selectpane(self)
			self.alignedkey = None
			key = self.datakey if self.datakey is not None and self.datakey[0] == "d" else self.dayrow()
			self.multiweek = self.datakey[1] if self.datakey is not None and self.datakey[0] == "w" else None
			if key is not None:
				self.alignpanes(key, self.multiendof(key), True)
		else:
			for _, w in self.multiwins():
				w.view.commitedit()
			self.gridon = False
			self.contn = None
			self.selectpane(self)
			self.vsplit.replaceWidget(0, self.view)
			self.grid.hide()
			self.grid.setParent(self)
			self.tfcomboact.setVisible(self.datamode)
			tf = getattr(self, "singletf", self.datatf)
			if tf != self.datatf:
				self.datatf = tf
				self.settfs(None, tf)
			if self.datamode and self.datakey is not None:
				self.showdata(self.datakey, force=True)

	def droppanes(self):
		"""the multi-TF view gone, its panes too (another journal, new data)"""
		if getattr(self, "grid", None) is None:
			return
		self.showgrid(False)
		for p in self.panes.values():
			self.drawstack.removeWidget(p.drawbar)
			p.drawbar.setParent(p)
			p.deleteLater()
		self.grid.deleteLater()
		self.grid = None
		self.panes, self.frames = {}, {}

	def dayrow(self):
		"""the data row of the last day, for the multi-TF view on a week"""
		keys = self.datapanel.keys()
		if self.datakey is not None and self.datakey[0] == "w":
			days = [k for k in keys if k[0] == "d" and self.datakey[1] <= k[1] < self.datakey[1] + timedelta(days=7)]
			if days:
				return max(days)
		days = [k for k in keys if k[0] == "d"]
		return max(days) if days else None

	def selectpane(self, w):
		"""pane w (or this window) is the one the draw bar, Undo, Redo and
		Copy Image act on, and the title and tags tell of"""
		if w not in dict((x, 1) for _, x in self.multiwins()):
			w = self
		self.selected = w
		self.drawstack.setCurrentWidget(w.drawbar)
		join = [x for x in getattr(self, "joinsel", []) if x is not w] if len(getattr(self, "joinsel", [])) > 1 else []
		for x, f in getattr(self, "frames", {}).items():
			f.setStyleSheet("QFrame#pane { border: 2px solid #2962ff; }" if x is w and self.multion()
				else "QFrame#pane { border: 2px dashed #ff9800; }" if x in join and self.multion()
				else "QFrame#pane { border: 2px solid transparent; }")
		for _, x in self.multiwins():
			on = x is w
			x.undoact.setShortcut(QKeySequence.StandardKey.Undo if on else QKeySequence())
			x.redoact.setShortcut(QKeySequence.StandardKey.Redo if on else QKeySequence())
			x.copyimgact.setShortcut(QKeySequence("Ctrl+Shift+C") if on else QKeySequence())
		if self.multion():	# the time frame menu and box are the selected pane's
			self.settfs(None, w.datatf)
		self.multititles()

	def multititles(self):
		"""the title of the multi-TF view: its time, and the pane selected"""
		if not self.multion():
			return
		w = getattr(self, "selected", self)
		now = w.multinow() if isValid(w) else self.multiend	# the selected pane's, each has its own
		at = (datetime.fromtimestamp(now, ZoneInfo("America/New_York")).strftime(" up to %a %d %b %H:%M New York")
			if now else "")
		h = getattr(self, "crossat", None)
		cur = ""
		if h is not None:
			d = date.fromordinal(int(h // 24))
			m = int(round((h - d.toordinal() * 24) * 60))
			cur = f" · cursor at {d:%a %d %b} {m // 60:02d}:{m % 60:02d}"
		self.titlelabel.setText(f"Multi-TF{at}{cur} · {m15.tfname(w.datashowntf)} selected")
		if w is not self:
			self.tagslabel.setText(w.tagslabel.text())

	def multinow(self):
		"""the UTC time (s) of the now of this pane of the multi-TF view,
		after which no candles are drawn: the one alignpanes set for it,
		or later when its grip was dragged past it (to the left the grip
		only stops the indicators, candleends); None out of it"""
		host = self.host or self
		if not (host.multion() and host.multiend):
			return None
		own = self.candleends.get(self.datakey) if self.datakey is not None else None
		return int(own) if own is not None else host.multiend

	def multiendof(self, key):
		"""the UTC time (s) the multi-TF view of data row key ends at: the cut
		set for it (with the grip at the top of a chart, or Earlier and
		Later), else a while after the exit of the trade shown, if it is on
		that day (see multitf.after), else the end of the day's (or week's)
		last candle; None without data"""
		import multitf
		kind, d = key
		cut = self.indcuts.get(key)
		if cut is not None:
			return int(cut)
		end = self.tradeend(key, min(multitf.tfs()))
		if end is not None:
			return end
		for k in (range(4, -1, -1) if kind == "w" else (0,)):
			end = multitf.dayend(self.data, d + timedelta(days=k))
			if end is not None:
				return end
		return None

	def tradeend(self, key, tf):
		"""the UTC time (s) the pane of tf ends at for the trade shown, when
		it is on the day of data row key: a while after its exit, as the
		candles there are (see multitf.after); else None"""
		import multitf
		kind, d = key
		tr = getattr(self, "tradeshown", None)
		if tr is None or kind != "d" or m15.dayof(tr["at"] / 1000) != d:
			return None
		at, ex = tr["at"] / 1000, (tr.get("exitat") or tr["at"]) / 1000
		end = int(ex) + 60	# its minute included
		last = multitf.dayend(self.data, d)
		if last is not None and last > end:	# and the candles after it, as many as there are
			end = min(last, end + multitf.after(at, ex, tf))
		return end

	def alignpanes(self, key, end, follow=False):
		"""every pane of the multi-TF view to the chart of its time frame up
		to UTC time end, the day of key; its indicators run up to it. With
		follow, and a trade shown that day with no cut set, each pane
		goes on after its exit as long as fits its time frame (tradeend)"""
		follow = follow and self.indcuts.get(key) is None
		import multitf
		if end is None or not self.multion():
			return
		self.multiend = end
		self.alignedkey = key
		tr = getattr(self, "tradeshown", None)
		low = self.getlow()
		week = getattr(self, "multiweek", None)
		for _, w in self.multiwins():
			tf = w.datatf
			e = (self.tradeend(key, tf) if follow else None) or end
			whole = week is not None and (tf in multitf.WEEKTFS or tf >= 240)
			hours = None
			g = w.datageom
			if week is not None and not whole and g is not None and g.ok and g.kind == "d" and w.datashowntf == tf:
				hours = g.vt1 - g.t0	# at the scale it was
			w.contn = multitf.contn(tf, e, week if whole else None)
			v = multitf.view(self.data, low, tf, e, tr, hours, week if whole else None)
			if w is not self:
				w.tradeshown = tr
			if v is None:
				if w is not self:
					w.view.setimage(None)
					w.titlelabel.setText(f"{m15.tfname(tf)}: no data" + ("" if tf >= 15 else " (File ▸ Import Data… with m1 candles)"))
				continue
			k, zoom = v
			w.datazooms[(*k, tf)] = zoom
			w.indcuts[k] = e
			w.candleends[k] = e
			if w is self:
				self.alignedkey = k
			w.showdata(k, force=True)
		self.multititles()

	def syncdouble(self, ev):
		"""a double click on a chart of the multi-TF view, with nothing
		there (no drawing, no tool at work), syncs the others to it"""
		if (ev.button() != Qt.MouseButton.LeftButton or self.view.tool != "select" or self.view.drawing is not None
				or self.view.scaler is not None or self.adjuster is not None):
			return False
		at = ev.position().toPoint()
		if self.view.itemAt(at) not in (None, self.view.pixitem):
			return False
		return self.syncpanes(self.view.mapToScene(at))

	def syncpanes(self, q):
		"""the other panes of the multi-TF view moved to show the time and
		price at scene point q of this one, where it is in this one (as far
		across and down), keeping their scales; True when done"""
		host = self.host or self
		g = self.datageom
		if q is None or not host.multion() or not self.datamode or g is None or not g.ok or g.inplot(q.x(), q.y()) != "c":
			return False
		hours, price = g.when(q.x(), q.y())
		fx, fy = (q.x() - g.L) / g.pw, (q.y() - g.T) / g.ph
		for _, w in host.multiwins():
			if w is self or not w.datamode or w.datageom is None or not w.datageom.ok or w.datakey is None:
				continue
			cur = w.pendinggeom(w.datageom)
			t = cur.tat(hours)
			if t is None:
				continue
			span, pspan = cur.vt1 - cur.t0, cur.top - cur.bot
			full = span + w.datageom.margin	# the times across the pane, its margin's too
			w0, w1 = cur.lim
			t0 = min(max(t - fx * full, w0), max(w0, w1 - span))
			top = price + fy * pspan
			w.setdataview((top, top - pspan, t0, t0 + span))
			if w.datageom is not None:
				p = w.datageom.where(hours, price)
				w.view.setcross(QPointF(*p) if p is not None else None)
		return True

	def multistep(self, n):
		"""move the end of the multi-TF view n steps of five minutes"""
		if not self.multion() or self.multiend is None or self.datakey is None:
			return
		self.alignpanes(self.datakey, self.multiend + n * 300)

	def slottf(self, slot):
		"""the time frame of the pane of slot in the layout (View ▸ Time
		Frame with the pane selected), if there is data of it"""
		import multitf
		tf = multitf.tfof(self.multilayout(), slot) or slot
		if not self.hasdatatf(tf):
			return slot if slot < multitf.NEW and self.hasdatatf(slot) else 15
		return tf if 0 < tf < m15.DAILY else 15

	def setpanetf(self, w, tf):
		"""show pane w (or this window, the middle one) of the multi-TF view
		in time frame tf, kept for its place in the layout"""
		import multitf
		if tf >= m15.DAILY:
			self.statusBar().showMessage("The multi-TF view shows time frames under a day", 5000)
			self.settfs(None, w.datatf)
			return
		if tf == w.datatf:
			return
		slot = getattr(w, "slot", multitf.HOST) if w is not self else multitf.HOST
		self.savelayout(multitf.settf(self.multilayout(), slot, tf))
		if w.adjuster is not None:
			w.adjuster.finish(False)
		w.view.commitedit()
		w.datatf = tf
		w.contn = multitf.spec(tf)[1]
		self.settfs(None, tf)
		key = self.datakey if self.datakey is not None and self.datakey[0] == "d" else self.dayrow()
		if key is not None:
			self.alignpanes(key, self.multiend or self.multiendof(key))

	def savemulti(self, path):
		"""save the multi-TF view as it is, the indicators run for it, at
		path (a PNG): whether it did"""
		if not self.multion():
			return False
		for _, w in self.multiwins():
			w.view.commitedit()
		QApplication.processEvents()
		wins = [w for _, w in self.multiwins() if w.datakey is not None and w.view.hasimage()]
		for w in wins:	# at the size of its pane now (drawn again only if it isn't)
			w.viewresized()
		clock = time.time()	# the runs of the indicators still to come, made (each pane drawn again when they are)
		while any(getattr(w, "datapending", False) for w in wins) and time.time() - clock < 60:
			QApplication.processEvents()
			time.sleep(0.01)
		for w in wins:	# those missing, made now; the others stay as shown, zoom, drawings and all
			if getattr(w, "datapending", False):
				w.redrawdata(wait=True)
		QApplication.processEvents()
		try:
			os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
		except OSError:
			return False
		return self.grid.grab().save(path, "PNG")

	def reanchor(self, v):
		"""in the continuous view, view v of the chart shown with its middle
		on a day or week around it: show that one instead, at the same
		place; True when it did"""
		g = self.datageom
		if self.host is not None or self.multion():	# the panes stay at the time they were put at
			return False
		if v is None or g is None or not g.segs or self.datakey is None:
			return False
		r0, r1 = dataview.trange(g.kind)
		per = g.per()
		mid = (v[2] + v[3]) / 2
		k = round((mid - (r0 + r1) / 2) / per)
		if k == 0:
			return False
		seg = next((sg for sg in g.segs if sg[0] == k), None)
		if seg is None:
			return False
		to = (g.kind, seg[1])
		tf = self.datashowntf
		self.datazooms[(*to, tf)] = (v[0], v[1], v[2] - k * per, v[3] - k * per)
		self.datazooms.pop((*self.datakey, tf), None)
		self.showdata(to)
		return True

	EDGEPUSH = 150	# pixels of scrolling past the start or end of a chart that go to the one before or after

	def edgepush(self, dx, cur):
		"""a scroll of dx pixels (to the right: earlier times) that the chart
		cur can't follow: once EDGEPUSH of them add up, the day or week
		before or after, in the same time frame, with as much of its times
		and prices shown; True when it went"""
		now = time.monotonic()
		a = getattr(self, "edgeacc", None)
		if a is None or (a[0] > 0) != (dx > 0) or now - a[1] > 0.6:
			a = [0, now]
		a[0] += dx
		a[1] = now
		self.edgeacc = a
		if abs(a[0]) < self.EDGEPUSH:
			return False
		self.edgeacc = None
		if not self.toneighbour(-1 if dx > 0 else 1, cur):
			return False
		self.edgequiet = now + 0.5
		return True

	def toneighbour(self, step, cur):
		"""show the day or week step (-1, 1) from the one of geometry cur,
		as much of it shown as of cur, from where cur was left; True when
		there is one"""
		if cur.periods or self.datakey is None:
			return False
		kind = self.datakey[0]
		keys = [k for k in self.datapanel.keys() if k[0] == kind]
		if self.datakey not in keys:
			return False
		i = keys.index(self.datakey) + step
		if not 0 <= i < len(keys):
			return False
		to, tf = keys[i], self.datashowntf
		low = self.getlow() if m15.needslow(tf) else None
		v = dataview.edgeview(self.data, to[0], to[1], tf, low, cur.vt1 - cur.t0, cur.top - cur.bot, step < 0)
		key = (*to, tf)
		if v is None:
			self.datazooms.pop(key, None)
		else:
			self.datazooms[key] = v
		self.showdata(to)
		return True

	def pendinggeom(self, g):
		"""g with the view the chart is to show (scrolls not drawn yet included)"""
		cur = copy.copy(g)
		v = self.datazooms.get((*self.datakey, self.datashowntf))
		cur.top, cur.bot, cur.t0, cur.vt1 = v or g.whole
		cur.t1 = cur.vt1
		return cur

	QUIET = 1000	# ms without scrolls or drags before the indicators are run on where the chart went

	def datamoved(self):
		"""the chart is being scrolled, scaled or dragged: its indicators are
		drawn as they were, runs going on are stopped, and they are run
		again once it is quiet for QUIET ms"""
		self.datamoving = True
		indicators.cancel()
		t = getattr(self, "quiettimer", None)
		if t is None:
			t = self.quiettimer = QTimer(self)
			t.setSingleShot(True)
			t.timeout.connect(self.dataquiet)
		t.start(self.QUIET)

	def dataquiet(self):
		self.datamoving = False
		if self.datamode and self.datakey is not None and self.windowind():
			self.redrawdata()

	def setdataview(self, v):
		"""show view v (see Geom) of the data chart, soon: a burst of
		scrolls or pinches is drawn once"""
		key = (*self.datakey, self.datashowntf)
		if v == (self.datazooms.get(key)):
			return
		self.datamoved()
		if v is None:
			self.datazooms.pop(key, None)
		else:
			self.datazooms[key] = v
		if self.reanchor(v):
			return
		if getattr(self, "dataviewsoon", False):	# drawn when the last one is a moment old
			self.dataviewdirty = True
			return
		self.dataviewsoon, self.dataviewdirty = True, False
		self.showdata(self.datakey, force=True)
		QTimer.singleShot(15, self.dataviewnow)

	def dataviewnow(self):
		if not isValid(self):
			return
		self.dataviewsoon = False
		if self.dataviewdirty and self.datamode and self.datakey is not None:
			self.dataviewdirty = False
			self.showdata(self.datakey, force=True)

	def dataaxis(self, ev):
		"""a scroll on the price or time axis of a data chart, or by its
		edges, scales it there; around its center it zooms, and elsewhere
		it scrolls the chart; a double click on an axis shows all of it
		again; True when taken"""
		g = self.datageom
		if not self.datamode or g is None or self.datakey is None or self.adjuster is not None or not self.view.hasimage():
			return False
		q = self.view.mapToScene(ev.position().toPoint())
		if ev.type() == QEvent.Type.Wheel:
			if self.view.scaler is not None:
				return False
			axis = self.wheelzone(g, q)
			if axis is None:
				return False
			if self.view.mode != "fit":	# the axes stay in the window
				self.view.fit()
				q = self.view.mapToScene(ev.position().toPoint())
			ad, pd = ev.angleDelta(), ev.pixelDelta()
			if ev.modifiers() & Qt.KeyboardModifier.ShiftModifier:	# zoom on both, around the mouse, anywhere
				axis = "z"
			if axis == "s":
				s = self.view.transform().m11() or 1
				dx, dy = (pd.x(), pd.y()) if not pd.isNull() else (ad.x() / 3, ad.y() / 3)
				if not dx and not dy:
					return True
				cur = self.pendinggeom(g)
				dt = -dx / s / g.pw * (cur.vt1 - cur.t0)
				dp = dy / s / g.ph * (cur.top - cur.bot)
				if dx and time.monotonic() < getattr(self, "edgequiet", 0):
					return True	# the rest of the scroll that went to another chart
				if dx and not cur.segs and cur.atedge(dt) and abs(dx) >= abs(dy) and self.edgepush(dx, cur):
					return True
				self.setdataview(cur.panned(dt, dp))
				return True
			dy = ad.y() or ad.x()
			if not dy:
				return True
			f = 0.85 ** (dy / 120)
			at, price = g.t(min(q.x(), g.X(g.vt1))), g.price(q.y())	# where the mouse is, as drawn
			cur = self.pendinggeom(g)
			if axis == "z":
				self.setdataview(cur.zoomedat(at, price, f))
			else:
				self.setdataview(cur.zoomed(axis, price if axis == "p" else at, f))
			return True
		else:	# the whole of that axis again
			axis = g.inplot(q.x(), q.y())
			if axis not in ("p", "t"):
				return False
			v = g.view()
			if v is None:
				return True
			w = g.whole
			v = (w[0], w[1], v[2], v[3]) if axis == "p" else (v[0], v[1], w[2], w[3])
			if v == w:
				v = None
		if v == g.view():
			return True
		key = (*self.datakey, self.datashowntf)
		if v is None:
			self.datazooms.pop(key, None)
		else:
			self.datazooms[key] = v
		self.showdata(self.datakey, force=True)
		return True

	def marginshare(self):
		"""the share of a data chart's width kept right of the last candle,
		as set by dragging its grip, or None to keep what indicators need"""
		v = settings().value("datamargin", None)
		try:
			return None if v in (None, "", "auto") else float(v)
		except (TypeError, ValueError):
			return None

	def setmarginshare(self, share):
		"""set it (None: as the indicators need) and draw the data charts again"""
		if share is None:
			settings().remove("datamargin")
		else:
			settings().setValue("datamargin", round(min(max(float(share), 0.0), dataview.MAXSHARE), 4))

	def ongrip(self, ev):
		"""whether the mouse of ev is on the margin's grip of the data chart"""
		g = self.datageom
		if not self.datamode or g is None or not self.view.hasimage():
			return False
		q = self.view.mapToScene(ev.position().toPoint())
		y0 = g.T + g.ph
		return abs(q.x() - dataview.gripx(g)) <= dataview.GRIP + 3 and y0 - 2 <= q.y() <= y0 + dataview.GRIP * 1.4 + 6

	def oncut(self, ev):
		"""whether the mouse of ev is on the grip at the top of the data
		chart that sets the indicators' last candle"""
		g = self.datageom
		if not self.datamode or g is None or not self.view.hasimage():
			return False
		q = self.view.mapToScene(ev.position().toPoint())
		return abs(q.x() - g.cutx()) <= dataview.GRIP + 3 and g.T - dataview.GRIP * 1.4 - 6 <= q.y() <= g.T + 2

	def cutdrag(self, ev):
		"""dragging the grip at the top of the chart sets the last candle the
		indicators run on (they draw as they were then); a double click puts
		it back at the last candle. True when taken"""
		t = ev.type()
		c = getattr(self, "cutting", None)
		if t == QEvent.Type.MouseButtonDblClick and self.oncut(ev):
			self.cutting = None
			host = self.host or self
			if host.multion():	# the indicators back at this pane's last candle
				self.indcuts[self.datakey] = self.multinow()
				self.showdata(self.datakey, force=True)
				host.multititles()
				return True
			self.indcuts.pop(self.datakey, None)
			self.showdata(self.datakey, force=True)
			return True
		if t == QEvent.Type.MouseButtonPress:
			if ev.button() == Qt.MouseButton.LeftButton and self.view.tool == "select" and self.oncut(ev):
				self.cutting = {"g": self.datageom, "key": self.datakey, "timer": False}
				return True
			return False
		if c is None:
			return False
		if t == QEvent.Type.MouseMove:
			g = c["g"]
			x = self.view.mapToScene(ev.position().toPoint()).x()
			if (self.host or self).multion() and x > g.X(g.vt1) and self.pullcandles(c, g, x):
				return True
			cut = g.cutat(x)
			if cut is None and (self.host or self).multion() and g.lastend():	# a pane's now: up to its last candle
				cut = int(g.lastend())
			if cut is None:
				self.indcuts.pop(c["key"], None)
			else:
				self.indcuts[c["key"]] = cut
				if (self.host or self).multion() and cut > (self.candleends.get(c["key"]) or 0):	# past the now: more candles
					self.candleends[c["key"]] = cut
			if not c["timer"]:
				c["timer"] = True
				QTimer.singleShot(30, self.cutapply)
			return True
		if t == QEvent.Type.MouseButtonRelease:
			self.cutting = None
			host = self.host or self
			if host.multion():	# this pane's indicators (and its now, if dragged past it): the others stay where they are
				if self.indcuts.get(c["key"]) is None:
					self.indcuts[c["key"]] = int(c["g"].lastend() or host.multiend)
				if self.datakey == c["key"]:
					self.showdata(self.datakey, force=True)
				host.multititles()
				return True
			if self.datakey == c["key"]:
				self.showdata(self.datakey, force=True)
			return True
		return False

	def pullcandles(self, c, g, x):
		"""the cut grip of a pane of the multi-TF view dragged into its
		margin, to x of geometry g (the pane's when the drag started): the
		candles up to there are drawn, the view stretched to end at them
		(its now at the grip again); True when there were more"""
		import numpy as np
		if g.utcs is None or not len(g.utcs):
			return False
		tt = (g.bars[0] - g.bars[5]) / g.unit
		k = int(np.searchsorted(tt, g.t(x), "right")) - 1
		if k < 0:
			return False
		end = int(g.utcs[k]) + g.tf * 60
		was = self.multinow() or 0
		if end <= was and self.candleends.get(c["key"]) == end:
			return True
		end = max(end, int(g.lastend() or end))
		self.candleends[c["key"]] = end
		self.indcuts[c["key"]] = end
		key = (*c["key"], self.datashowntf)
		self.datazooms[key] = (g.top, g.bot, g.t0, max(g.vt1, g.tx(end)))
		if not c["timer"]:
			c["timer"] = True
			QTimer.singleShot(30, self.cutapply)
		return True

	def cutapply(self):
		c = getattr(self, "cutting", None)
		if c is None:
			return
		c["timer"] = False
		if self.datakey == c["key"]:
			self.datamoved()	# the indicators run again once it stops
			self.showdata(self.datakey, force=True)

	def margindrag(self, ev):
		"""dragging the grip on the time axis sets the room right of the last
		candle, as a share of the chart's width; a double click on it gives
		it back to the indicators. True when taken"""
		if self.cutdrag(ev):
			return True
		t = ev.type()
		m = getattr(self, "gripping", None)
		if t == QEvent.Type.MouseButtonDblClick and self.ongrip(ev):
			self.gripping = None
			self.setmarginshare(None)
			self.redrawall()
			return True
		if t == QEvent.Type.MouseButtonPress:
			if ev.button() == Qt.MouseButton.LeftButton and self.view.tool == "select" and self.ongrip(ev):
				self.gripping = {"g": self.datageom, "share": None, "timer": False}
				return True
			return False
		if t == QEvent.Type.MouseMove:
			if m is None:
				over = not ev.buttons() and (self.ongrip(ev) or self.oncut(ev))
				if over != getattr(self, "gripcursor", False):
					self.gripcursor = over
					if over:
						self.view.viewport().setCursor(Qt.CursorShape.SizeHorCursor)
					else:
						self.view.viewport().unsetCursor()
				return False
			g = m["g"]
			x = self.view.mapToScene(ev.position().toPoint()).x()
			m["share"] = min(max((g.L + g.pw - x) / g.pw, 0.0), dataview.MAXSHARE)
			if not m["timer"]:
				m["timer"] = True
				QTimer.singleShot(30, self.gripapply)
			return True
		if t == QEvent.Type.MouseButtonRelease and m is not None:
			self.gripping = None
			if m["share"] is not None:
				self.setmarginshare(m["share"])
				self.redrawall()
			return True
		return False

	def gripapply(self):
		m = getattr(self, "gripping", None)
		if m is None:
			return
		m["timer"] = False
		if m["share"] is not None:
			self.setmarginshare(m["share"])
			self.datamoved()
			self.showdata(self.datakey, force=True)

	def redrawall(self):
		"""draw the data charts of every window again, and of their panes"""
		for w in QApplication.topLevelWidgets():
			if isinstance(w, MainWindow) and w.datamode and w.datakey is not None:
				w.showdata(w.datakey, force=True)
				for p in (w.panes.values() if w.multion() else ()):
					if p.datakey is not None:
						p.showdata(p.datakey, force=True)

	HOLD = 450	# ms the mouse is held down still on a candle for its popup

	def candlehold(self, ev):
		"""holding the mouse down still on a candle of a data chart shows a
		popup with its prices and its ranges (see dataview.candletext),
		until it is let go"""
		t = ev.type()
		h = getattr(self, "holding", None)
		if t == QEvent.Type.MouseButtonPress:
			self.holding = None
			g = self.datageom
			if (not self.datamode or g is None or not g.ok or ev.button() != Qt.MouseButton.LeftButton
					or self.view.tool != "select" or self.adjuster is not None or not self.view.hasimage()):
				return
			at = ev.position().toPoint()
			q = self.view.mapToScene(at)
			if g.inplot(q.x(), q.y()) != "c" or self.view.itemAt(at) not in (None, self.view.pixitem):
				return
			h = self.holding = {"at": QPointF(ev.position()), "g": g, "x": q.x(), "shown": False}
			timer = QTimer(self)
			timer.setSingleShot(True)
			timer.timeout.connect(lambda h=h: self.candlepopup(h))
			timer.start(self.HOLD)
			h["timer"] = timer
			return
		if h is None:
			return
		if t == QEvent.Type.MouseMove and (ev.position() - h["at"]).manhattanLength() <= 4:
			return
		h["timer"].stop()
		h["timer"].deleteLater()
		self.holding = None
		if h["shown"]:
			QToolTip.hideText()
			self.candletip = None

	def candlepopup(self, h):
		"""the popup of the candle held down on (see candlehold)"""
		if getattr(self, "holding", None) is not h or not isValid(self):
			return
		g = h["g"]
		k = g.barat(h["x"])
		if k is None or g is not self.datageom:
			return
		import dataview
		h["shown"] = True
		self.candletip = dataview.candletext(g, k)	# for the tests
		vp = self.view.viewport()
		QToolTip.showText(vp.mapToGlobal(h["at"].toPoint()) + QPoint(14, -10), self.candletip, vp)

	SCROLLSLACK = 8	# pixels the image may scroll and still be taken as fitting the view

	def datapan(self, ev):
		"""dragging a data chart scaled on its axes moves it over its data,
		in the directions the image itself can't be scrolled; True when taken"""
		t = ev.type()
		if self.datamode and self.margindrag(ev):
			return True
		if t == QEvent.Type.MouseButtonPress:
			self.panning = None
			g = self.datageom
			if (not self.datamode or g is None or (g.view() is None and not g.segs) or ev.button() != Qt.MouseButton.LeftButton
					or self.view.tool != "select" or self.adjuster is not None):
				return False
			at = ev.position().toPoint()
			q = self.view.mapToScene(at)
			if g.inplot(q.x(), q.y()) != "c" or self.view.itemAt(at) not in (None, self.view.pixitem):
				return False
			self.panning = {"at": QPointF(at), "g": g, "key": (*self.datakey, self.datashowntf), "on": False, "view": None}
			return False	# the view sees the press, and the release
		p = self.panning
		if p is None:
			return False
		if t == QEvent.Type.MouseButtonRelease:
			self.panning = None
			return False
		if not ev.buttons() & Qt.MouseButton.LeftButton:
			self.panning = None
			return False
		p["last"] = QPointF(ev.position())
		d = ev.position() - p["at"]
		if not p["on"]:
			if abs(d.x()) + abs(d.y()) < 4:
				return False
			p["on"] = True
		inc = ev.position() - p.get("prev", p["at"])
		p["prev"] = QPointF(ev.position())
		g, s = p["g"], self.view.transform().m11() or 1
		h, v = self.view.horizontalScrollBar(), self.view.verticalScrollBar()
		def stuck(bar, step):
			"""the image can't scroll that way (or only by a few pixels): the data moves"""
			return (bar.maximum() - bar.minimum() <= self.SCROLLSLACK or (step > 0 and bar.value() <= bar.minimum())
				or (step < 0 and bar.value() >= bar.maximum()))
		acc = p.get("acc", QPointF(0, 0)) + QPointF(inc.x() if stuck(h, inc.x()) else 0, inc.y() if stuck(v, inc.y()) else 0)
		p["acc"] = acc
		dx, dy = acc.x() / s, acc.y() / s
		if not dx and not dy:
			return False
		if (inc.x() and not stuck(h, inc.x())) or (inc.y() and not stuck(v, inc.y())):
			return False	# the image scrolls first, as far as it goes
		dt = -dx / g.pw * (g.t1 - g.t0)
		dp = dy / g.ph * (g.top - g.bot)
		w0, w1 = g.whole[2], g.whole[3]
		past = max(w0 - (g.t0 + dt), (g.vt1 + dt) - w1, 0) / (g.t1 - g.t0) * g.pw * s	# pixels dragged past its start or end
		if not g.segs and past >= self.EDGEPUSH and abs(d.x()) >= abs(d.y()) and self.toneighbour(-1 if dt < 0 else 1, self.pendinggeom(g)):
			self.panning = None
			return True
		p["view"] = g.panned(dt, dp)
		if not p.get("timer"):
			p["timer"] = True
			QTimer.singleShot(30, self.panapply)
		return True

	def panapply(self):
		"""show the chart where the drag took it"""
		p = self.panning
		if p is None:
			return
		p["timer"] = False
		v, key = p["view"], p["key"]
		if key != (*self.datakey, self.datashowntf) if self.datakey else True:
			return
		self.datamoved()
		if v is None:
			self.datazooms.pop(key, None)
		else:
			self.datazooms[key] = v
		if self.reanchor(v):	# on into the day or week around: the drag goes on from there
			p.update(g=self.datageom, key=(*self.datakey, self.datashowntf), at=p.get("last", p["at"]), view=None,
				prev=p.get("last", p["at"]), acc=QPointF(0, 0))
			return
		self.showdata(self.datakey, force=True)

	def datastep(self, delta=None, last=None, week=False):
		"""move in the data view: delta rows, to the first or last, or
		between a day and its week"""
		keys = self.datapanel.keys()
		if not keys:
			return
		k = self.datakey
		if last is not None:
			to = keys[-1] if last else keys[0]
		elif week:
			if k is None:
				return
			if k[0] == "d":
				to = ("w", k[1] - timedelta(days=k[1].weekday()))
			else:
				days = [x for x in keys if x[0] == "d" and k[1] <= x[1] < k[1] + timedelta(days=7)]
				to = days[0] if days else None
		else:
			i = keys.index(k) + delta if k in keys else 0
			to = keys[i] if 0 <= i < len(keys) else None
		if to in keys:
			self.showdata(to)

	def navigate(self, what):
		{"prev": lambda: self.step(-1), "next": lambda: self.step(1),
			"first": lambda: self.jump(False), "last": lambda: self.jump(True),
			"week": self.toggleweek}[what]()

	def drawchanged(self):
		"""the drawing of the image shown changed: it is pending until saved"""
		if self.datamode:
			k = self.datakey
			if self.view.loading or k is None or self.data is None or not self.view.hasimage():
				return
			tf = getattr(self, "datashowntf", self.datatf)
			name = self.drawkey(k, tf)
			data = self.view.drawingdata()
			g = self.datageom
			if g is not None and g.mapped():	# kept as on the whole chart
				data = mapdrawing(data, g, g.unzoomed())
			saved = self.data.readdrawing(*k, tf)
			if data and g is not None and (tf < 15 or self.host is not None or self.multion()):	# so it isn't taken for one of the wider charts of before (a pane is never one)
				data = {**data, "width": g.W0}
				if saved and "width" not in saved:
					saved = {**widened(saved, g.unzoomed(), tf), "width": g.W0}
			if samedrawing(data, saved):
				self.pending.pop(name, None)
			else:
				self.pending[name] = data
			self.updatetitle()
			if getattr(self.host or self, "tradeedit", None):
				self.positionmoved(self)
			return
		e = self.current
		if self.view.loading or e is None or self.journal is None or not self.view.hasimage():
			return
		data = self.view.drawingdata()
		if data == self.journal.readdrawing(e):
			self.pending.pop(e.name, None)	# back as saved
		else:
			self.pending[e.name] = data
		setdrawing(e, data)
		self.refreshitem(e)
		self.updatetitle()

	def drawingof(self, e):
		"""the drawing of e: the one not saved yet, or the one in its file"""
		if e.name in self.pending:
			return self.pending[e.name]
		return self.journal.readdrawing(e)

	def savedrawings(self):
		"""write the drawings not saved yet; False if one could not be"""
		self.view.commitedit()
		ok = True
		self.savenotes()
		for name, data in list(self.pending.items()):
			if name.startswith(NOTESPFX):
				if not self.writenotes(name, data):
					ok = False
				continue
			if name.startswith(DRAWPFX):	# a chart of the data view
				kind, d, tf = (name[len(DRAWPFX):].split(":") + ["15"])[:3]
				try:
					if self.data is not None:
						self.data.savedrawing(kind, date.fromisoformat(d), data, int(tf))
					self.pending.pop(name)
				except OSError as x:
					ok = False
					self.statusBar().showMessage(f"Can't save the drawing of {d}: {x}", 5000)
				continue
			e = self.journal.find(name) if self.journal else None
			if e is None:
				self.pending.pop(name)
				continue
			try:
				self.journal.savedrawing(e, data)
				self.pending.pop(name)
			except OSError as x:
				ok = False
				self.statusBar().showMessage(f"Can't save the drawing of {name}: {x}", 5000)
		if self.data is not None:
			self.datapanel.mark()
		if ok:
			self.statusBar().showMessage("Saved", 1500)
		self.updatetitle()
		return ok

	def keepdrawings(self, why):
		"""ask what to do with the drawings not saved, before why.
		False if the user cancels"""
		self.view.commitedit()
		self.savenotes()
		if not self.pending:
			return True
		n = len({k[len(NOTESPFX):] if k.startswith(NOTESPFX) else k.replace(DRAWPFX, "m15:", 1).rsplit(":", 1)[0] if k.startswith(DRAWPFX) else k
			for k in self.pending})
		what = "drawings and notes" if any(k.startswith(NOTESPFX) for k in self.pending) else "drawings"
		if all(k.startswith(NOTESPFX) for k in self.pending):
			what = "notes"
		qm = QMessageBox
		r = asksave(self, f"Unsaved {what}",
			f"The {what} of {n} image{'s' if n > 1 else ''} are not saved. Save them before {why}?", verbof(why))
		if r == qm.StandardButton.Cancel:
			return False
		if r == qm.StandardButton.Save:
			return self.savedrawings()
		self.pending = {}
		self.updatetitle()
		return True

	# ---- adding captures ----
	def droppedimages(self, ev):
		md = ev.mimeData()
		if not md.hasUrls():
			return []
		return [u.toLocalFile() for u in md.urls() if u.isLocalFile() and isimage(u.toLocalFile())]

	def owndrag(self, md):
		"""the capture of this journal dragged from a list, or None"""
		if self.journal is None or not md.hasFormat(DRAGMIME):
			return None
		try:
			c = json.loads(bytes(md.data(DRAGMIME)).decode())
		except ValueError:
			return None
		if os.path.realpath(c.get("dir", "")) != os.path.realpath(self.journal.dir):
			return None
		return self.journal.find(c.get("name", ""))

	def dragdata(self, what):
		"""what dragging a capture from the list carries: what is its name,
		or a row of the list, for the capture of it shown"""
		name = what if isinstance(what, str) or what is None else self.rowentry(what)
		e = self.journal.find(name) if name and self.journal else None
		if e is None:
			return None
		self.savenotes()
		md = QMimeData()
		md.setData(DRAGMIME, json.dumps({"dir": self.journal.dir, "name": e.name}).encode())
		md.setUrls([QUrl.fromLocalFile(self.journal.path(e))])	# to other programs and journals
		return md

	def eventFilter(self, obj, ev):
		if hasattr(self, "view") and isValid(self.view) and obj is self.view.viewport():
			t = ev.type()
			if t in (QEvent.Type.MouseMove, QEvent.Type.Leave, QEvent.Type.HoverMove) and self.datamode:
				QTimer.singleShot(0, self.sendcross)	# once the view has moved its own
			if t == QEvent.Type.MouseButtonDblClick and self.datamode and self.margindrag(ev):
				return True
			if t == QEvent.Type.MouseButtonDblClick:
				return self.dataaxis(ev) or self.syncdouble(ev)
			if t == QEvent.Type.Wheel:
				return self.dataaxis(ev)
			if t in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove, QEvent.Type.MouseButtonRelease):
				self.candlehold(ev)
				return self.datapan(ev)
			return False
		if hasattr(self, "calview") and obj is self.calview.viewport():
			t = ev.type()
			if t in (QEvent.Type.DragEnter, QEvent.Type.DragMove):
				e = self.owndrag(ev.mimeData())
				d = calendardate(self.calendar, ev.position().toPoint()) if e is not None else None
				if d is None:
					ev.ignore()
					return True
				self.calendar.blockSignals(True)
				self.calendar.setSelectedDate(QDate(d.year, d.month, d.day))	# where it goes
				self.calendar.blockSignals(False)
				ev.acceptProposedAction()
				return True
			if t == QEvent.Type.DragLeave:
				self.showcalendarday()
				return False
			if t == QEvent.Type.Drop:
				e = self.owndrag(ev.mimeData())
				d = calendardate(self.calendar, ev.position().toPoint()) if e is not None else None
				if d is None:
					ev.ignore()
					return True
				ev.acceptProposedAction()
				QTimer.singleShot(0, lambda: self.movetodate(e, d))	# after the drop is over
				return True
		return super().eventFilter(obj, ev)

	def showcalendarday(self):
		e = self.current
		if e is not None:
			self.calendar.blockSignals(True)
			self.calendar.setSelectedDate(QDate(e.day.year, e.day.month, e.day.day))
			self.calendar.blockSignals(False)

	def movetodate(self, e, d):
		"""move capture e to day d: a day goes to that day, a week profile to
		the week of d (named on the Sunday before it)"""
		self.savenotes()
		self.journal.load()
		e = self.journal.find(e.name)
		if e is None:
			return
		if e.week:
			d = weekname(d)
		if d == e.day:
			self.showcalendarday()
			return
		name = self.journal.newname(d, e.week, e)
		if name is None:
			QMessageBox.warning(self, "Move", f"No names left for {d:%d %b %Y}")
			self.showcalendarday()
			return
		self.renamecapture(e, name, "Move")

	def reorder(self, names, moved=None):
		"""rename the captures of a day so they go in the order of names,
		showing the one moved"""
		self.savenotes()
		self.view.commitedit()
		self.journal.load()
		try:
			new = self.journal.reorder(names)
		except OSError as x:
			QMessageBox.warning(self, "Reorder", f"Can't reorder: {x}")
			self.reload()
			return
		for pfx in ("", NOTESPFX):
			pend = {a: self.pending.pop(pfx + a) for a in new if pfx + a in self.pending}
			for a, v in pend.items():
				self.pending[pfx + new[a]] = v
		c = self.clipped()
		if c and c["name"] in new and new[c["name"]] != c["name"] \
				and os.path.realpath(c["dir"]) == os.path.realpath(self.journal.dir):
			QApplication.clipboard().clear()	# it names one that has another name now
		self.statusBar().showMessage("Reordered " + ", ".join(f"{a} → {b}" for a, b in new.items() if a != b), 4000)
		show = new.get(moved or names[0])
		self.current = None	# its notes were saved; don't save the ones shown into it
		self.applysearch()
		self.reveal(self.journal.find(show), force=True)

	def droppeddata(self, ev):
		"""the m15 CSV files (or zips) dropped"""
		md = ev.mimeData()
		if not md.hasUrls():
			return []
		return [u.toLocalFile() for u in md.urls() if u.isLocalFile()
			and u.toLocalFile().lower().endswith((".csv", ".zip"))]

	def dragEnterEvent(self, ev):
		if self.owndrag(ev.mimeData()) is not None:
			ev.ignore()	# from the list, to the calendar only
		elif self.journal is not None and (self.droppedimages(ev) or self.droppeddata(ev)):
			ev.acceptProposedAction()
		else:
			ev.ignore()

	def dragMoveEvent(self, ev):
		self.dragEnterEvent(ev)

	def dropEvent(self, ev):
		data = self.droppeddata(ev) if self.owndrag(ev.mimeData()) is None else []
		if data:
			ev.acceptProposedAction()
			QTimer.singleShot(0, lambda: self.importdata(data))
			return
		paths = self.droppedimages(ev) if self.owndrag(ev.mimeData()) is None else []
		if not paths:
			ev.ignore()
			return
		ev.acceptProposedAction()
		# after the drop is over, so the dialog doesn't hold the program it came from
		# a capture of another journal's window is copied, never trashed
		trash = not ev.mimeData().hasFormat(DRAGMIME) and trashdropped()
		QTimer.singleShot(0, lambda: self.addcaptures(paths, trash))

	def choosecaptures(self):
		if self.journal is None:
			return
		exts = " ".join("*" + x for x in IMAGEEXTS)
		paths, _ = QFileDialog.getOpenFileNames(self, "Add Capture", os.path.expanduser("~/Desktop"),
			f"Images ({exts})")
		self.addcaptures(paths)

	def addcaptures(self, paths, trash=False):
		"""add the images at paths to the journal, asking the date of each;
		with trash (dragged in, and Move Dropped Captures to Trash on), each
		one added is moved to the Trash once its copy is safe on disk"""
		if self.journal is None:
			return
		added = None
		trashed, kept = 0, []
		for p in paths:
			if injournal(self.journal, p):
				QMessageBox.information(self, "Add Capture", f"{os.path.basename(p)} is already in the journal.")
				continue
			self.journal.load()	# the names in use now
			dlg = CaptureDialog(self.journal, p, self)
			if dlg.exec() != QDialog.DialogCode.Accepted:
				continue
			name = dlg.name()
			gone = dlg.replaced()
			try:
				savecapture(self.journal, p, name, gone)
				for x in gone:
					self.forget(x.name)
					if self.current is not None and self.current.name == x.name:
						self.current = None
			except OSError as x:
				QMessageBox.warning(self, "Add Capture", f"Can't add {os.path.basename(p)}: {x}")
				continue
			self.journal.load()
			e = self.journal.find(name)
			if e is not None and dlg.raw is not None:
				self.journal.settext(e, dlg.raw)	# no need to read it again
				self.savecache()
			added = name
			self.statusBar().showMessage(f"Added {name}", 3000)
			if trash:
				if safecopy(p, os.path.join(self.journal.dir, name)) and totrash(p):
					trashed += 1
				else:
					kept.append(os.path.basename(p))
		if trashed:
			self.statusBar().showMessage(f"Added {added}; {trashed} dropped file{'s' if trashed > 1 else ''} "
				"moved to the Trash", 5000)
		if kept:
			QMessageBox.warning(self, "Add Capture", "Added, but not moved to the Trash (the copy couldn't be "
				"checked, or the file couldn't be moved): " + ", ".join(kept))
		if added is not None:
			self.reload()
			self.reveal(self.journal.find(added))

	def reveal(self, e, force=False):
		"""show entry e, making sure the list shows it"""
		if e is None:
			return
		if e not in self.shown:
			(self.daysbox if not e.week else self.weeksbox).setChecked(True)
			if e not in self.shown:
				self.searchbox.clear()
				self.applysearch()
		self.show_(e, force=force)

	# ---- cut, copy and paste ----
	def listmenu(self, pos):
		n = self.list.captureat(pos)
		if n is not None:	# the capture the menu is for
			self.show_(self.journal.find(n))
		self.updateclipacts()
		m = QMenu(self)
		for a in (self.cutact, self.copyact, self.pasteact):
			m.addAction(a)
		m.addAction(self.copyimgact)
		m.addSeparator()
		m.addAction(self.delcapact)
		m.exec(self.list.viewport().mapToGlobal(pos))

	def listentry(self):
		"""the capture selected in the list, or None"""
		name = self.rowentry(self.list.currentItem())
		return self.journal.find(name) if name and self.journal else None

	def rowentry(self, it):
		"""the name of the capture of row it: the one shown when it is
		there, else its first; None for a group"""
		names = it.data(0, NAMESROLE) if it is not None else None
		if not names:
			return None
		if self.list.pick in names:
			return self.list.pick
		if self.current is not None and self.current.name in names:
			return self.current.name
		return names[0]

	def clipped(self):
		"""the capture cut or copied, as {"dir", "name", "cut"}, or None"""
		md = QApplication.clipboard().mimeData()
		if md is None or not md.hasFormat(CLIPMIME):
			return None
		try:
			c = json.loads(bytes(md.data(CLIPMIME)).decode())
			return c if isinstance(c, dict) and c.get("dir") and c.get("name") else None
		except ValueError:
			return None

	def clippedfiles(self):
		"""image files copied elsewhere (in the Finder), to add as captures"""
		md = QApplication.clipboard().mimeData()
		if md is None or not md.hasUrls() or md.hasFormat(CLIPMIME):
			return []
		return [u.toLocalFile() for u in md.urls() if u.isLocalFile() and isimage(u.toLocalFile())]

	def updateclipacts(self):
		on = self.listentry() is not None
		self.cutact.setEnabled(on)
		self.copyact.setEnabled(on)
		self.delcapact.setEnabled(on)
		self.pasteact.setEnabled(self.journal is not None and (self.clipped() is not None or bool(self.clippedfiles())))

	def clipcapture(self, cut):
		"""put the capture selected on the clipboard; a cut one is moved
		from its journal when pasted"""
		e = self.listentry()
		if e is None:
			return
		self.savenotes()
		if (e.name in self.pending or NOTESPFX + e.name in self.pending) and not self.keepdrawings("copying it"):
			return
		md = QMimeData()
		md.setData(CLIPMIME, json.dumps({"dir": self.journal.dir, "name": e.name, "cut": cut}).encode())
		md.setUrls([QUrl.fromLocalFile(self.journal.path(e))])
		md.setText(self.journal.path(e))
		QApplication.clipboard().setMimeData(md)
		self.markcut()
		self.statusBar().showMessage(f"{'Cut' if cut else 'Copied'} {e.name}: paste it in "
			f"{'another' if cut else 'this or another'} journal", 4000)

	def markcut(self):
		"""show the capture cut in gray until it is pasted"""
		c = self.clipped()
		cut = c["name"] if c and c.get("cut") and self.journal and samepath(c["dir"], self.journal.dir) else None
		self.cutname = cut
		for name, it in self.items.items():
			if len(it.data(0, NAMESROLE) or []) < 2:
				it.setData(0, Qt.ItemDataRole.ForegroundRole, QBrush(QColor("gray")) if name == cut else None)
		self.list.viewport().update()

	def pastecapture(self):
		"""paste the capture cut or copied in this journal, keeping its date,
		with the next name free for it; image files copied elsewhere are added"""
		if self.journal is None:
			return
		c = self.clipped()
		if c is None:
			files = self.clippedfiles()
			if files:
				self.addcaptures(files)
			return
		same = os.path.realpath(c["dir"]) == os.path.realpath(self.journal.dir)
		if same and c.get("cut"):
			self.statusBar().showMessage(f"{c['name']} is already in this journal", 4000)
			return
		self.savenotes()
		try:
			src = self.journal if same else Journal(c["dir"])
			self.journal.load()	# the names in use now
			e = src.find(c["name"])
			if e is None:
				raise OSError(f"{c['name']} is not in {os.path.basename(c['dir'])} any more")
			name = self.journal.paste(src, e, move=bool(c.get("cut")))
		except OSError as x:
			QMessageBox.warning(self, "Paste", f"Can't paste {c['name']}: {x}")
			return
		if c.get("cut"):
			QApplication.clipboard().clear()	# it was moved; it can't be pasted again
		self.statusBar().showMessage(f"Pasted {c['name']} as {name}", 4000)
		self.reload()
		self.reveal(self.journal.find(name))

	def selectedentries(self):
		"""the capture selected in the list, or the ones shown in the
		group (year, month or week) selected"""
		it = self.list.currentItem()
		if it is None or self.journal is None:
			return []
		if it.data(0, NAMESROLE):	# a row: the capture shown of it
			e = self.listentry()
			return [e] if e is not None else []
		out, todo = [], [it]
		while todo:
			x = todo.pop(0)
			for name in x.data(0, NAMESROLE) or []:
				e = self.journal.find(name)
				if e is not None:
					out.append(e)
			todo[0:0] = [x.child(i) for i in range(x.childCount())]
		return out

	def export(self, every):
		"""save the captures shown (every) or selected as PNGs, with their
		drawings, in a zip file the user picks"""
		if self.journal is None:
			return
		self.view.commitedit()
		entries = list(self.shown) if every else self.selectedentries()
		if not entries:
			self.statusBar().showMessage("No captures to export", 3000)
			return
		name = os.path.basename(os.path.normpath(self.journal.dir)) or "journal"
		if not every and len(entries) == 1:
			name = entries[0].base()
		start = os.path.join(settings().value("exportdir", os.path.expanduser("~")), name + ".zip")
		path, _ = QFileDialog.getSaveFileName(self, "Export Captures", start, "Zip files (*.zip)")
		if not path:
			return
		if not path.lower().endswith(".zip"):
			path += ".zip"
		settings().setValue("exportdir", os.path.dirname(path))
		n, bad = self.exportto(path, entries)
		msg = f"{n} capture{'s' if n != 1 else ''} exported to {os.path.basename(path)}"
		if bad:
			msg += f"; can't read {', '.join(bad)}"
		self.statusBar().showMessage(msg, 5000)

	def exportto(self, path, entries):
		"""write entries as PNGs, drawings included, to the zip file path;
		(how many were written, names that could not be read)"""
		from PySide6.QtCore import QBuffer, QByteArray, QIODevice
		n, bad, used = 0, [], set()
		QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
		try:
			with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
				for i, e in enumerate(entries):
					if i % 5 == 0:
						self.statusBar().showMessage(f"Exporting {i + 1} of {len(entries)}…")
						QApplication.processEvents()
					src = self.journal.path(e)
					drawing = self.drawingof(e)
					if not (drawing or {}).get("shapes") and src.lower().endswith(".png") and os.path.isfile(src):
						with open(src, "rb") as f:
							data = f.read()
					else:
						img = renderfile(src, drawing)
						if img is None:
							bad.append(e.name)
							continue
						ba = QByteArray()
						buf = QBuffer(ba)
						buf.open(QIODevice.OpenModeFlag.WriteOnly)
						img.save(buf, "PNG")
						buf.close()
						data = bytes(ba.data())
					arc = e.base() + ".png"
					k = 2
					while arc in used:
						arc = f"{e.base()}-{k}.png"
						k += 1
					used.add(arc)
					z.writestr(arc, data)
					n += 1
		finally:
			QApplication.restoreOverrideCursor()
		return n, bad

	def deletecapture(self, e=None):
		"""delete capture e (the one selected in the list), with its notes
		and drawings, asking first unless told not to ask again"""
		e = e or self.listentry()
		if e is None:
			return
		self.savenotes()
		if settings().value("askdelete", True) not in (False, "false"):
			qm = QMessageBox(QMessageBox.Icon.Question, "Delete Capture",
				f"Delete {e.name}, {e.label()}, with its notes and drawings?",
				QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, self)
			qm.setDefaultButton(QMessageBox.StandardButton.Cancel)
			qm.button(QMessageBox.StandardButton.Yes).setText("Delete")
			dontask = QCheckBox("Don't ask again")
			qm.setCheckBox(dontask)
			self.deldlg = qm	# for the tests
			if qm.exec() != QMessageBox.StandardButton.Yes:
				return
			if dontask.isChecked():
				settings().setValue("askdelete", False)
		# where to go next: the one after it in the list, or the one before
		shown = [x.name for x in self.shown]
		i = shown.index(e.name) if e.name in shown else -1
		near = [n for n in shown[i + 1:] + shown[:i][::-1] if n != e.name] if i >= 0 else []
		try:
			self.journal.delete(e)
		except OSError as x:
			QMessageBox.warning(self, "Delete Capture", f"Can't delete {e.name}: {x}")
			return
		self.forget(e.name)
		self.statusBar().showMessage(f"Deleted {e.name}", 4000)
		gone = self.current is not None and self.current.name == e.name
		if gone:
			self.current = None
		self.reload()
		if gone:
			nxt = next((self.journal.find(n) for n in near if self.journal.find(n)), None)
			self.show_(nxt, force=True)

	def mouseon(self, w):
		"""whether the mouse is on widget w"""
		return w.isVisible() and w.rect().contains(w.mapFromGlobal(QCursor.pos()))

	def delpressed(self, onimage):
		"""Del with the focus on the image (onimage) or in the list: with the
		mouse on the list it deletes the capture; else the drawings selected,
		when the focus or the mouse is on the image. Whether it took it."""
		if self.mouseon(self.list):
			self.deletecapture()
			return True
		if onimage:
			return False	# the image deletes its drawings selected
		if self.view.scene().selectedItems() and self.mouseon(self.view):
			self.view.deleteselected()
		else:
			self.deletecapture()
		return True

	def forget(self, name):
		"""drop what is kept of a capture removed: its drawing not saved, and
		the clipboard if it has it"""
		if self.pending.pop(name, None) is not None or self.pending.pop(NOTESPFX + name, None) is not None:
			self.updatetitle()
		c = self.clipped()
		if c and c["name"] == name and os.path.realpath(c["dir"]) == os.path.realpath(self.journal.dir):
			QApplication.clipboard().clear()

	def showpanel(self, w, a, on=None, keep=True):
		"""show or hide panel w (the list or the notes), as action a says;
		keep makes it the default for the next windows"""
		on = a.isChecked() if on is None else on
		a.setChecked(on)
		w.setVisible(on)
		if keep and not self.child:
			settings().setValue("showlist" if w is self.left else "shownotes", on)
		f = QApplication.focusWidget()
		if not on and f is not None and w.isAncestorOf(f):
			self.view.setFocus()

	def find(self):
		if not self.left.isVisible():
			self.showpanel(self.left, self.listact, True)
		self.searchbox.setFocus()
		self.searchbox.selectAll()

	def editnotes(self):
		if not self.bottom.isVisible():
			self.showpanel(self.bottom, self.notespanelact, True)
		self.notes.setFocus()

	def itemdoubleclicked(self, item, _col):
		name = self.rowentry(item)
		e = self.journal.find(name) if name and self.journal else None
		if e is not None:
			QTimer.singleShot(0, lambda: self.changedate(e))	# after the click is over

	def changedate(self, e):
		"""ask for another date or kind for capture e, and rename it"""
		self.savenotes()
		self.journal.load()
		e = self.journal.find(e.name)
		if e is None:
			return
		dlg = CaptureDialog(self.journal, self.journal.path(e), self, entry=e)
		if dlg.exec() != QDialog.DialogCode.Accepted:
			return
		name = dlg.name()
		if name is None or name == e.name:
			return
		self.renamecapture(e, name, "Change Date")

	def renamecapture(self, e, name, what):
		"""rename capture e to name, with its notes, drawing and tags, and show it"""
		self.view.commitedit()
		try:
			self.journal.rename(e, name)
		except OSError as x:
			QMessageBox.warning(self, what, f"Can't rename {e.name}: {x}")
			self.showcalendarday()
			return
		for a, b in ((e.name, name), (NOTESPFX + e.name, NOTESPFX + name)):
			if a in self.pending:
				self.pending[b] = self.pending.pop(a)
		self.statusBar().showMessage(f"{e.name} is now {name}", 3000)
		n = self.journal.find(name)
		self.current = None	# its notes were saved; don't save the ones shown into it
		self.applysearch()
		self.reveal(n, force=True)

	# ---- journals ----
	def startjournal(self):
		"""the last journal used, or the first one found"""
		for p in recentjournals() + defaultjournals():
			if os.path.isdir(p):
				return p
		return None

	def newjournal(self):
		"""File ▸ New Journal…: make one, and open it in this window"""
		import newjournal
		d = newjournal.ask(self)
		if d:
			self.openjournal(d)

	def choosejournal(self):
		start = self.journal.dir if self.journal else (defaultjournals() or [None])[0]
		d = QFileDialog.getExistingDirectory(self, "Open Journal", os.path.dirname(start) if start else tradedir())
		if d:
			self.openjournal(d)

	def fillrecent(self):
		m = self.recentmenu
		m.clear()
		paths = uniqpaths(recentjournals() + defaultjournals())
		for p in paths:
			a = m.addAction(f"{os.path.basename(p)}    {os.path.dirname(p)}")
			a.setEnabled(os.path.isdir(p))
			a.setCheckable(True)
			a.setChecked(self.journal is not None and samepath(self.journal.dir, p))
			a.triggered.connect(lambda _=False, p=p: self.openjournal(p))
		if not paths:
			m.addAction("No journals found").setEnabled(False)

	def openjournal(self, path):
		self.savenotes()
		if not self.keepdrawings("opening another journal"):
			return
		self.stopocr()
		try:
			j = Journal(showpath(path))
		except OSError as e:
			QMessageBox.warning(self, "Open Journal", f"Can't open {showpath(path)}: {e}")
			return
		if self.watcher.directories():
			self.watcher.removePaths(self.watcher.directories())
		self.journal = j
		self.profiles = Profiles(j.dir)
		self.watcher.addPath(j.dir)
		addrecent(j.dir)
		self.current = None
		self.initialgroups()
		self.datamode = False
		self.view.datalike = True
		self.datapanel.expanded = None	# the last month open
		self.droppanes()
		self.loaddata()
		self.applysearch(keep=False)
		self.jump(True)
		self.updatetitle()
		self.startocr()
		if self.host is None:
			autofeed.feed().watch(j.dir)

	def reload(self):
		if self.journal is None:
			return
		self.savenotes()
		cur = self.current.name if self.current else None
		before = self.journal.mtime(self.current) if self.current else None
		self.journal.load()
		for name, data in self.pending.items():
			e = self.journal.find(name)
			if e is not None:
				setdrawing(e, data)
		self.current = self.journal.find(cur) if cur else None
		self.applysearch()
		e = self.current
		if e is not None and (self.journal.mtime(e) != before or
				(e.name not in self.pending and self.journal.readdrawing(e) != self.view.drawingdata())):
			# the image or its drawing changed on disk (in another window);
			# otherwise keep its drawing and undo
			self.show_(e, force=True)
		elif e is not None and NOTESPFX + e.name not in self.pending and e.notes != self.notes.toPlainText():
			self.notes.blockSignals(True)	# written in another window
			self.notes.setPlainText(e.notes)
			self.notes.blockSignals(False)
		self.startocr()

	def filltfwindows(self):
		"""the New Window menu: a window in each time frame, in the data view"""
		m = self.newwinmenu
		m.clear()
		if not self.datamode:
			a = m.addAction("New windows in other time frames are for the data view")
			a.setEnabled(False)
			return
		for i in range(self.tfcombo.count()):
			t = self.tfcombo.itemData(i)
			a = m.addAction(f"New Window in {m15.tfname(t)}")
			a.triggered.connect(lambda _=False, t=t: self.tfwindow(t))

	def tfwindow(self, tf):
		"""a new window on this chart in time frame tf, and the windows of
		the data of this journal tiled, each in the cell nearest to where
		it was (the new one last), when the screen has room"""
		w = self.newwindow(tf)
		self.tfkids = [k for k in getattr(self, "tfkids", []) if isValid(k) and k.isVisible()] + [w]
		scr = winlayout.screenof(self)
		if scr.width() < 1200 or scr.height() < 700:
			return w	# no room: they stay one over the other
		group = [self] + [x for x in QApplication.topLevelWidgets() if isinstance(x, MainWindow) and x not in (self, w)
			and x.host is None and x.isVisible() and not x.isMinimized() and x.datamode
			and x.journal is not None and self.journal is not None and samepath(x.journal.dir, self.journal.dir)] + [w]
		at = [x.frameGeometry().center() for x in group[:-1]] + [scr.bottomRight() + QPoint(1, 1)]
		cells = winlayout.grid(scr, len(group))
		for x, r in zip(group, tileorder(at, cells)):
			winlayout.place(x, r, scr)
		w.raise_()
		return w

	def gototrade(self, r):
		"""show the day of request r (link.parse) zoomed on its time, in the
		data view: with its prices, a trade position added to the chart's
		drawings (not saved until Save, deleted or hidden as any other);
		else lines at its entry and exit"""
		if self.data is None or not len(self.data):
			return False
		if r.get("multitf") and not self.multitf:
			self.setmultitf(True)
		if not self.datamode:
			self.setdatamode(True)
		if not self.datamode:
			return False
		at = int(r["at"])
		ex = r.get("exitat")
		info = {"tf": None, "mark": True, "at": at * 1000, "exitat": int(ex) * 1000 if ex else None,
			"price": None, "exitprice": None, "sl": None, "tp": None,
			"label": f"{'Long' if r.get('dir', 1) > 0 else 'Short'}" + (f" #{r['trade']}" if r.get("trade") else "")}
		import link
		given = link.given(r)	# the prices RoadBook has for it, if any
		for src in (() if given else (self.getlow(), self.data)):	# or from the lowest time frame there is
			pr = link.infer(src, r)
			if pr is not None:
				if pr["exitprice"] is not None or pr["sl"] is not None or pr["tp"] is not None:
					info.update(pr, mark=False, dir=1 if r.get("dir", 1) > 0 else -1, points=r.get("out"), profit=None)
				break
		if given:
			info.update(given, mark=False, dir=1 if r.get("dir", 1) > 0 else -1, points=r.get("out"), profit=None)
		if r.get("position") and self.multitf and not info["mark"] and (info["sl"] is None or info["tp"] is None):
			sl, tp = link.defaultstops(self.getlow() or self.data, at, int(ex) if ex else None,
				info["dir"], info["price"], info["exitprice"])	# a small one, to be moved on the position
			info["sl"] = info["sl"] if info["sl"] is not None else sl
			info["tp"] = info["tp"] if info["tp"] is not None else tp
		d = m15.dayof(at)
		shown = getattr(self, "tradeshown", None)
		minute = lambda t: int(t) // 60 if t else None	# RoadBook sends its times to the minute
		this = (("d", d), minute(r["at"]), minute(r.get("exitat")))
		same = r.get("capture") and self.multion() and getattr(self, "shownfor", None) == this	# the trade shown, as left
		if not (same and shown is not None):
			self.tradeshown = info	# else the one shown, as moved on its position, stays
		tf = getattr(self, "datashowntf", self.datatf)
		if tf > 60:
			self.setdatatf(15)
			tf = 15
		from dataview import Geom
		import backtest
		g = Geom(self.data, "d", d, tf, self.getlow() if m15.needslow(tf) else None)
		if g.ok:
			if info["exitat"] is None:
				info2 = dict(info, exitat=info["at"] + 3600 * 1000)	# an hour after it, to zoom
			else:
				info2 = info
			if not self.multion():	# the multi-TF view zooms its panes itself (alignpanes); a capture keeps them as left
				self.datazooms[("d", d, tf)] = backtest.tradeview(g, info2)
			if not info["mark"] and not self.multitf:	# a position drawn on the chart
				self.addtradeshape(("d", d), tf, g, info)
				self.tradeshown = None
		key = ("d", d)
		if self.multion():
			if not same:	# else shown already, as it was left
				lowest = min(self.multiwins(), key=lambda x: x[1].datatf)[1]	# the trade is followed in the lowest time frame
				self.dropposition()	# the one of the trade shown before goes
				edit = r.get("position") and not info["mark"]
				if edit:	# its position goes there: the others mark it with lines
					self.tradeedit = (lowest, info.get("label") or "")
				self.indcuts.pop(key, None)
				self.multiweek = None
				self.alignpanes(key, self.multiendof(key), True)
				self.selectpane(lowest)
				if edit:
					self.editposition(lowest, info)
					self.marktrade(info)
			self.shownfor = this
		else:
			self.showdata(key, force=True)
		self.showNormal() if self.isMinimized() else None
		self.raise_()
		self.activateWindow()
		if r.get("capture"):
			return self.savemulti(r["capture"])
		return True

	def editposition(self, w, info):
		"""draw trade info in pane w of the multi-TF view as a position of
		its drawing, whose stop and target can be moved there (the
		others draw it as it is); see positionmoved"""
		g = w.datageom
		if g is None or w.datakey is None or not g.ok:
			return
		w.tradeshown = None
		w.addtradeshape(w.datakey, w.datashowntf, g.unzoomed(), info)
		self.tradeedit = (w, info.get("label") or "")
		w.showdata(w.datakey, force=True)
		ow = getattr(self, "opswin", None)
		if ow is not None and info["sl"] is not None and info["tp"] is not None:
			ow.adjusted(info["sl"], info["tp"])

	TRADELINES = ("IN", "OUT", "in", "out")	# the labels of the lines marktrade draws

	def marktrade(self, info):
		"""lines of the drawings of the panes of the multi-TF view at trade
		info: across at its entry and exit prices, labelled IN and OUT on the
		right, and, in the panes without its position, up and down at its
		entry and exit times; drawings as any other (Clear takes them away,
		as dropposition does)"""
		from util.drawing import LineShape
		ed = getattr(self, "tradeedit", None)
		for _, w in self.multiwins():
			g = w.datageom
			if g is None or not g.ok or w.datakey is None or not w.view.hasimage():
				continue
			for at, price, label, col in ((info["at"], info["price"], "IN", "#2962ff"),
					(info.get("exitat"), info.get("exitprice"), "OUT", "#ff6d00")):
				if at is None:
					continue
				x = g.X(g.candlet(at / 1000))	# on its candle
				if price is not None:
					y = g.Y(price)
					w.view.additem(LineShape(QPointF(x, y), QPointF(x + 40, y), col, 1.5, False, "dash", label, None,
						"above", "right", 12, True))
				if ed is None or ed[0] is not w:
					w.view.additem(LineShape(QPointF(x, g.T + 10), QPointF(x, g.T + 60), col, 1.5, False, "dash",
						label, None, "center", "left" if label == "IN" else "right", 12, True))	# IN at the top, OUT at the bottom
			w.drawchanged()

	def dropposition(self):
		"""take the position of the trade shown (editposition) out of the
		drawing it is in; its stop and target were kept by then"""
		ed = getattr(self, "tradeedit", None)
		self.tradeedit = None
		if not ed:
			return
		w, label = ed
		for name in [n for n in self.pending if n.startswith(DRAWPFX) and isinstance(self.pending[n], dict)]:
			dr = self.pending[name]
			shapes = [x for x in dr.get("shapes", []) if not (x.get("kind") == "trade" and (x.get("label") or "") == label)
				and not (x.get("kind") == "line" and x.get("label") in self.TRADELINES)]
			if len(shapes) != len(dr.get("shapes", [])):
				kind, d, tf = (name[len(DRAWPFX):].split(":") + ["15"])[:3]
				saved = self.data.readdrawing(kind, date.fromisoformat(d), int(tf)) if self.data is not None else None
				dr = dict(dr, shapes=shapes)
				if not shapes and not saved:
					self.pending.pop(name)
				else:
					self.pending[name] = dr
		self.updatetitle()

	def positionmoved(self, w):
		"""the drawing of pane w changed: when it has the position of the
		trade shown, its stop and target are the trade's (its entry and exit
		stay where they are), drawn so in the other panes and told to the
		window of Import Operations"""
		host = w.host or w
		ed = getattr(host, "tradeedit", None)
		tr = getattr(host, "tradeshown", None)
		if not ed or ed[0] is not w or tr is None or w.datageom is None:
			return
		data = w.view.drawingdata() or {}
		sh = next((x for x in data.get("shapes", []) if x.get("kind") == "trade" and (x.get("label") or "") == ed[1]), None)
		if sh is None:	# cleared: nothing else drawn for it (no marks of tradeshown), till another trade
			return
		g = w.datageom
		pts = sh["points"]
		px = 1.5 * (g.top - g.bot) / max(g.ph, 1)	# the prices of a pixel and a half: not moved
		def at(y, was):
			p = g.price(y)
			return was if was is not None and abs(p - was) < px else round(p, 2)
		sl, tp = at(pts[1][1], tr["sl"]), at(pts[2][1], tr["tp"])
		moved = abs(g.price(pts[0][1]) - tr["price"]) >= px
		if (sl, tp) != (tr["sl"], tr["tp"]):
			tr["sl"], tr["tp"] = sl, tp
			for _, x in host.multiwins():
				if x is not w and x.datakey is not None:
					x.showdata(x.datakey, force=True)
		if moved:	# its entry is the trade's: back where it was, with the stop and target as set
			w.addtradeshape(w.datakey, w.datashowntf, g.unzoomed(), tr)
			w.showdata(w.datakey, force=True)
		ow = getattr(host, "opswin", None)
		if ow is not None:
			ow.adjusted(sl, tp)

	def addtradeshape(self, key, tf, g, info):
		"""add trade info (see gototrade) to the drawing of chart key in tf,
		of geometry g (the whole chart), as a position, replacing one of
		the same trade there; pending until saved"""
		from util.drawing import TradeShape
		def at(ms, price):
			return [round(g.X(g.tx(ms / 1000)), 1), round(g.Y(price), 1)]
		xe = info["exitat"] or info["at"] + 3600 * 1000
		e = at(info["at"], info["price"])
		pts = [e, at(xe, info["sl"] if info["sl"] is not None else info["price"]),
			at(xe, info["tp"] if info["tp"] is not None else info["price"])]
		if info["exitprice"] is not None:
			pts.append(at(xe, info["exitprice"]))
		label = info.get("label") or ""
		name = self.drawkey(key, tf)
		drawing = self.pending[name] if name in self.pending else self.data.readdrawing(*key, tf)
		drawing = dict(drawing or {"version": 1, "shapes": []})
		shapes = [sh for sh in drawing.get("shapes", []) if not (sh.get("kind") == "trade" and sh.get("label") == label)]
		shapes.append(TradeShape([QPointF(*q) for q in pts], label).todict())
		drawing["shapes"] = shapes
		if tf < 15 or self.host is not None or self.multion():
			drawing["width"] = g.W0
		self.pending[name] = drawing
		self.updatetitle()

	def newwindow(self, tf=None):
		"""another window, on the same journal and image, a bit lower and to
		the right; it can browse it or open another journal. In the data
		view, on the same chart, in time frame tf (or this one's); from the
		multi-TF view, a chart of its own, in the time frame of the pane
		last used there (the one selected)"""
		self.savenotes()
		self.view.commitedit()
		multi = self.multion()
		if multi and tf is None:
			sel = getattr(self, "selected", self)
			tf = (sel if isValid(sel) else self).datatf
		w = MainWindow(self.journal.dir if self.journal else None)
		if multi:	# not the multi-TF view again: one chart (the setting stays for this window)
			w.multitf = False
			w.multitfact.setChecked(False)
		w.indon = list(self.indon)	# the indicators of this window
		w.child = True
		w.syncact.setVisible(True)
		for panel, a in ((w.left, w.listact), (w.bottom, w.notespanelact)):	# the image almost all the window
			w.showpanel(panel, a, False, keep=False)
		w.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
		windows.append(w)
		w.destroyed.connect(lambda _=None, w=w: windows.remove(w) if w in windows else None)
		w.resize(self.size())
		w.move(self.pos() + QPoint(40, 40))
		if self.journal is not None and w.journal is not None:
			w.pending = dict(self.pending)	# the drawings as they are now
			w.updatetitle()
			if self.current is not None:
				w.reveal(w.journal.find(self.current.name), force=True)
			if self.datamode:	# on the same chart, to look at it in another time frame
				w.datatf = tf or self.datatf
				w.settfs(None, w.datatf)
				w.setdatamode(True)
				w.showdata(self.datakey, force=True)
				w.syncact.setChecked(True)	# on the data, synced; on a capture, not
		w.show()
		return w

	def updatenews(self):
		"""fetch the news dates again, and show them in every window"""
		self.statusBar().showMessage("Reading the news calendars…")
		QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
		QApplication.processEvents()
		try:
			res = news.fetch()
		finally:
			QApplication.restoreOverrideCursor()
		self.statusBar().clearMessage()
		for w in QApplication.topLevelWidgets():
			if isinstance(w, MainWindow):
				w.newsread()
		ok = [f"{n}: {r} dates" for n, r in res.items() if isinstance(r, int)]
		bad = [f"{n}: {r}" for n, r in res.items() if not isinstance(r, int)]
		text = ("Read " + ", ".join(ok) + "." if ok else "Nothing read.") + (
			"\n\nCouldn't read " + "; ".join(bad) + ". The dates built in are still used." if bad else "")
		(QMessageBox.information if not bad else QMessageBox.warning)(self, "Update News Dates", text)

	def newsread(self):
		"""the news dates changed: their tags, list and charts again"""
		if self.journal is None:
			return
		self.journal.news = news.News(self.journal.dir)
		for e in self.journal.entries:
			e.tags = self.journal.tagsof(e)
		self.applysearch()
		if self.current is not None and not self.datamode:
			self.showtags(self.current)
		self.datapanel.mark()
		self.markcalendar()
		if self.datamode and self.datakey is not None:
			self.showdata(self.datakey, force=True)

	def dataentry(self, kind, d):
		"""the day or week d of the data as the search sees it: its news as
		tags, and its notes"""
		n = self.journal.news if self.journal else None
		tags = (n.names(d) if kind == "d" else list(dict.fromkeys(x for _, _, x in n.inweek(d)))) if n else []
		mv = (self.host or self).__dict__.get("moves", {}).get(d) if kind == "d" else None
		if mv:	# its condition, as queries find it (findmoves)
			tags = tags + [mv] + (["consolidation"] if mv == "chopping" else [])
		notes = self.data.readnotes(kind, d) if self.data is not None else ""
		return SimpleNamespace(tags=tags, notes=notes, drawtext="")

	def mainwindow(self):
		"""the main window, for the Window menu's layouts: one with its list
		and calendar shown, this one if it has them, else the first made"""
		ws = [w for w in QApplication.topLevelWidgets() if isinstance(w, MainWindow) and w.isVisible()]
		withlist = [w for w in ws if w.left.isVisible()]
		if self in withlist:
			return self
		withlist.sort(key=lambda w: w.child)
		return withlist[0] if withlist else self

	# ---- synced windows ----
	def insync(self):
		"""whether this window moves with the others: the main one, and
		those made with New Window that are synced"""
		return not self.child or self.syncact.isChecked()

	def syncgroup(self):
		"""the other windows that move with this one, on the same journal"""
		if not self.insync() or self.journal is None:
			return []
		return [w for w in QApplication.topLevelWidgets() if isinstance(w, MainWindow) and w is not self
			and w.insync() and w.journal is not None and samepath(w.journal.dir, self.journal.dir)]

	def syncchanged(self):
		"""synced again: to the day or week of the main window"""
		if not self.syncact.isChecked():
			return
		main = next((w for w in self.syncgroup() if not w.child), None)
		if main is not None and main.shownkey() is not None:
			self.follow(*main.shownkey())

	def shownkey(self):
		"""("d" or "w", date) shown: the day or week of the chart or capture"""
		if self.datamode:
			return self.datakey
		e = self.current
		if e is None:
			return None
		return ("w", e.weekmonday()) if e.week else ("d", e.day)

	def moved(self):
		"""this window went to another day or week: the synced ones too, and
		the panes of the multi-TF view"""
		global following
		if self.host is not None:
			return
		again, self.dayagain = getattr(self, "dayagain", False), False
		if self.multion() and self.datakey is not None and (self.datakey != self.alignedkey or again):
			key = self.datakey if self.datakey[0] == "d" else self.dayrow()
			self.multiweek = self.datakey[1] if self.datakey[0] == "w" else None	# the whole week in m15 and h4
			if key is not None:
				self.alignpanes(key, self.multiendof(key), True)
		if following or not self.isVisible():	# a window being made doesn't move the others
			return
		k = self.shownkey()
		group = self.syncgroup()
		if k is None or not group:
			return
		following = True
		try:
			for w in group:
				w.follow(*k)
		finally:
			following = False

	def follow(self, kind, d):
		"""go to day or week d as another window did, staying on days or
		weeks as this one shows them"""
		monday = d - timedelta(days=d.weekday())
		mine = self.shownkey()
		if self.datamode:
			keys = set(self.datapanel.keys())
			if mine is not None and mine[0] == "w" or kind == "w" and (mine is None or mine[0] == "w"):
				to = ("w", monday)
			elif kind == "d":
				to = ("d", d)
			else:	# a week, and this one is on a day: stay if it is in that week
				if mine is not None and mine[1] - timedelta(days=mine[1].weekday()) == monday:
					return
				to = next((k for k in sorted(keys) if k[0] == "d" and monday <= k[1] < monday + timedelta(days=5)), None)
			if to is not None and to in keys and to != self.datakey:
				self.showdata(to)
			return
		if self.journal is None:
			return
		week = mine is not None and mine[0] == "w" or kind == "w"
		if mine == (("w", monday) if week else ("d", d)):
			return
		if week:
			e = next((x for x in self.journal.entries if x.week and x.weekmonday() == monday), None)
		else:
			e = next((x for x in self.journal.entries if not x.week and x.day == d), None)
		if e is not None:
			self.reveal(e)

	def sendcross(self):
		"""the crosshair of this data chart on those of the synced windows,
		at the same time and price"""
		g = self.datageom
		p = self.view.cross if self.datamode and g is not None else None
		at = g.when(p.x(), p.y()) if p is not None else None
		host = self.host or self
		if host.multion():	# its time in the title
			host.crossat = at[0] if at is not None else None
			host.multititles()
		group = [w for w in self.syncgroup() + self.peers() if w.datamode and w.datageom is not None and w.view.hasimage()]
		if not group:
			return
		for w in group:
			q = w.datageom.where(*at) if at is not None else None
			w.view.setcross(QPointF(*q) if q is not None else None)

	def updatetitle(self):
		if self.host is not None:
			return self.host.updatetitle()
		if self.journal is None:
			self.setWindowTitle("DayJournal")
			return
		n = len(self.journal.entries)
		unsaved = " (unsaved)" if self.pending else ""
		self.setWindowTitle(f"DayJournal — {os.path.basename(self.journal.dir)} ({n} images){unsaved}")
		self.saveact.setEnabled(bool(self.pending))

	# ---- search and list ----
	def searchchanged(self, text):
		if text.lstrip().startswith("?"):	# a query, run with Return
			self.searchtimer.stop()
			self.searchbox.setStyleSheet("")
			self.searchbox.setToolTip("<p>Return runs the query after the <b>?</b> in View ▸ Queries.</p>")
			return
		err = Search.error(text, self.aliases())
		self.searchbox.setStyleSheet("QLineEdit { color: #c62828; }" if err else "")
		self.searchbox.setToolTip(f"<p><b>{html.escape(err)}</b></p>{SEARCHTIP}" if err else SEARCHTIP)
		if err is None:
			self.searchtimer.start()
		else:
			self.searchtimer.stop()

	def aliases(self):
		return self.journal.aliases if self.journal is not None else {}

	def editaliases(self):
		"""edit the journal's aliases.txt"""
		if self.journal is None:
			return
		self.journal.load()	# edited in another window or by hand
		dlg = QDialog(self)
		dlg.setWindowTitle(f"Aliases — {os.path.basename(self.journal.dir)}")
		l = QVBoxLayout(dlg)
		help = QLabel(ALIASHELP)
		help.setWordWrap(True)
		l.addWidget(help)
		ed = QPlainTextEdit(self.journal.readaliases())
		ed.setPlaceholderText("news: NFP, PPI, CPI")
		ed.setMinimumSize(420, 260)
		l.addWidget(ed)
		bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
		bb.accepted.connect(dlg.accept)
		bb.rejected.connect(dlg.reject)
		l.addWidget(bb)
		self.aliasdlg = dlg	# for the tests
		if dlg.exec() != QDialog.DialogCode.Accepted:
			return
		try:
			self.journal.savealiases(ed.toPlainText())
		except OSError as x:
			QMessageBox.warning(self, "Aliases", f"Can't save the aliases: {x}")
			return
		if self.journal.badaliases:
			lines = ", ".join(str(n) for n in self.journal.badaliases)
			QMessageBox.information(self, "Aliases", f"Lines {lines} were ignored: they need a word, : and its aliases.")
		self.searchchanged(self.searchbox.text())
		self.applysearch()

	def searchenter(self):
		text = self.searchbox.text().strip()
		if text.startswith("?"):
			self.askquery(text[1:].strip())
		else:
			self.applysearch()

	def askquery(self, text):
		"""run query text in View ▸ Queries, with the search shown before"""
		if not text:
			return
		self.queries()
		w = getattr(self, "querywin", None)
		if w is None or not isValid(w) or not w.isVisible():
			return
		w.edit.setEditText(text)
		w.run()

	def applysearch(self, keep=True):
		if self.journal is None:
			return
		text = self.searchbox.text().strip()
		if text.startswith("?"):
			return	# a query, not a search: the last search stays
		try:
			self.search = Search(text, self.aliases())
		except ValueError:
			return	# keep the last good search
		days, weeks = self.daysbox.isChecked(), self.weeksbox.isChecked()
		self.shown = [e for e in self.journal.entries
			if (weeks if e.week else days) and self.search.match(e)]
		if self.search.expr is not None:
			# show what was found
			for e in self.shown:
				self.expanded.update(k for k, _ in self.groupkeys(e))
		self.fillist()
		search = self.search
		self.datapanel.match = (lambda kind, d: search.match(self.dataentry(kind, d))) if search.expr is not None else None
		if self.data is not None:
			self.datapanel.refill()
			sw = getattr(self, "swingwin", None)
			if sw is not None and isValid(sw) and sw.isVisible():
				sw.compute()	# for the days the search leaves
		if keep and self.current is not None and self.current in self.shown:
			self.selectitem(self.current)
		elif keep and self.shown and self.current is not None:
			# the one shown went away: go to the nearest date
			self.show_(self.journal.nearest(self.current.day, self.shown))
		elif not self.shown:
			self.show_(None)
		self.markcalendar()

	def groupkeys(self, e):
		"""the year, month and week groups of entry e in the list"""
		return groupkeys(e, getattr(self.journal, "weekmonths", None))

	def fillist(self):
		"""the entries shown, in year, month and week groups"""
		self.list.blockSignals(True)
		self.list.clear()
		self.items = {}
		self.groups = {}
		bold = QFont(self.list.font())
		bold.setBold(True)
		weeks = self.journal.weeks() if self.journal else []
		rows = {}
		for e in self.shown:
			parent = None
			for key, label in self.groupkeys(e):
				g = self.groups.get(key)
				if g is None:
					if key[0] == "w":	# numbered: 5. Week 26 Oct
						label = f"{weekno(key[3], weeks[0])}. {label}"
					g = QTreeWidgetItem([label])
					g.setData(0, Qt.ItemDataRole.UserRole, None)
					g.setFont(0, bold)
					g.setData(0, Qt.ItemDataRole.UserRole + 1, label)
					g.setData(0, Qt.ItemDataRole.UserRole + 2, 0)
					if parent is None:
						self.list.addTopLevelItem(g)
					else:
						parent.addChild(g)
					self.groups[key] = g
				g.setData(0, Qt.ItemDataRole.UserRole + 2, g.data(0, Qt.ItemDataRole.UserRole + 2) + 1)
				parent = g
			rk = (id(parent), e.day, e.week)
			it = rows.get(rk)
			if it is None:	# a row for the captures of the day (or the week profiles)
				it = QTreeWidgetItem([self.itemtext(e)])
				it.setData(0, Qt.ItemDataRole.UserRole, e.name)
				it.setData(0, NAMESROLE, [e.name])
				if e.week:
					it.setFont(0, bold)
				it.setToolTip(0, self.itemtip(e))
				parent.addChild(it)
				rows[rk] = it
			else:
				it.setData(0, NAMESROLE, it.data(0, NAMESROLE) + [e.name])
				it.setText(0, self.rowlabel(e))
				it.setToolTip(0, "")
			self.items[e.name] = it
		for key, g in self.groups.items():
			n = g.data(0, Qt.ItemDataRole.UserRole + 2)
			g.setText(0, f"{g.data(0, Qt.ItemDataRole.UserRole + 1)}   ({n})")
			g.setExpanded(key in self.expanded)
		self.list.blockSignals(False)
		self.markcut()
		self.updateallbtn()
		total = len(self.journal.entries) if self.journal else 0
		self.countlabel.setText(f"{len(self.shown)} of {total}, {len(weeks)} week{'s' if len(weeks) != 1 else ''}")
		self.countlabel.setToolTip("images shown of all the images, and the weeks with images")

	def rowlabel(self, e):
		"""the label of a row with several captures"""
		return ("Week profile" if e.week else e.day.strftime("%a %d")) + self.marksof(e)

	def marksof(self, e):
		"""the news and holidays of the day (or week) of capture e, as the lists show them"""
		n = getattr(self.journal, "news", None) if self.journal else None
		if n is None:
			return ""
		m = n.marks(e.weekmonday(), True) if e.week else n.marks(e.day)
		return f"  · {m}" if m else ""

	@staticmethod
	def chiplabel(e):
		"""the compact name of a capture in its row: its letter (a for the
		first), marked when it has notes or drawings"""
		return (e.extra or "a") + ("✎" if e.notes.strip() or e.drawn else "")

	def itemtext(self, e):
		if e.week:
			s = "Week profile"
		else:
			s = e.day.strftime("%a %d") + e.extra	# Tue 26, Tue 26b
		return s + self.marksof(e) + ("  ✎" if e.notes.strip() or e.drawn else "")	# news, holidays, notes or drawings

	@staticmethod
	def itemtip(e):
		tip = " ".join(e.tags[:30])
		if e.notes.strip():
			tip = e.notes.strip()[:300] + ("\n\n" + tip if tip else "")
		return tip

	def groupkey(self, g):
		for k, x in self.groups.items():
			if x is g:
				return k
		return None

	def groupexpanded(self, g, open):
		k = self.groupkey(g)
		if k is None:
			return
		if open:
			self.expanded.add(k)
		else:
			self.expanded.discard(k)
		self.updateallbtn()

	def groupclicked(self, item, _col):
		"""a click on a group: an open one closes; a closed one opens, and
		its first capture is shown, as if it had been open"""
		if item.data(0, Qt.ItemDataRole.UserRole) is not None:
			return
		if item.isExpanded():
			item.setExpanded(False)
			return
		item.setExpanded(True)
		first = item
		while first is not None and first.data(0, Qt.ItemDataRole.UserRole) is None:
			first = first.child(0) if first.childCount() else None
			if first is not None and first.data(0, Qt.ItemDataRole.UserRole) is None:
				first.setExpanded(True)
		if first is not None:
			self.list.setCurrentItem(first)	# shown by listchanged
			self.list.scrollToItem(first)

	def initialgroups(self):
		"""open only the last year, month and week, and the week before
		when the last one has less than two days"""
		self.expanded = set()
		days = [e for e in self.journal.entries if not e.week] if self.journal else []
		if not days:
			days = list(self.journal.entries) if self.journal else []
		if not days:
			return
		weeks = []
		for e in reversed(days):
			k = self.groupkeys(e)[-1][0]
			if k not in weeks:
				weeks.append(k)
		last = [e for e in days if self.groupkeys(e)[-1][0] == weeks[0]]
		open = [last[-1]]
		if len(last) < 2 and len(weeks) > 1:
			open.append([e for e in days if self.groupkeys(e)[-1][0] == weeks[1]][-1])
		for e in open:
			for k, _ in self.groupkeys(e):
				self.expanded.add(k)
			if self.journal:
				w = self.journal.weekof(e)
				if w is not None:
					self.expanded.update(k for k, _ in self.groupkeys(w))

	def allcollapsed(self):
		return not any(g.isExpanded() for g in self.groups.values())

	def updateallbtn(self):
		c = self.allcollapsed()
		self.allbtn.setText("▸" if c else "▾")
		self.allbtn.setToolTip("expand all" if c else "collapse all")

	def toggleall(self):
		expand = self.allcollapsed()
		self.list.blockSignals(True)
		for k, g in self.groups.items():
			g.setExpanded(expand)
		self.list.blockSignals(False)
		self.expanded = set(self.groups) if expand else set()
		self.updateallbtn()
		if expand and self.current is not None:
			self.selectitem(self.current)

	def collapseto(self, level):
		"""collapse the list to months ("m") or weeks ("w"); the last month
		stays open with its last week, or the last week stays open"""
		keep = {k for k in self.groups if k[0] == "y" or (level == "w" and k[0] == "m")}
		if self.shown:
			keep.update(k for k, _ in self.groupkeys(self.shown[-1]))
		self.list.blockSignals(True)
		for k, g in self.groups.items():
			g.setExpanded(k in keep)
		self.list.blockSignals(False)
		self.expanded = keep
		self.updateallbtn()
		if self.current is not None and self.current.name in self.items:
			it = self.items[self.current.name]
			if it.parent() is not None and it.parent().isExpanded():
				self.list.scrollToItem(it)

	def selectitem(self, e):
		it = self.items.get(e.name) if e is not None else None
		self.list.blockSignals(True)
		if it is None:
			self.list.setCurrentItem(None)
			self.list.viewport().update()
		else:
			p = it.parent()
			while p is not None:	# open its groups
				p.setExpanded(True)
				k = self.groupkey(p)
				if k is not None:
					self.expanded.add(k)
				p = p.parent()
			self.list.setCurrentItem(it)
			self.list.scrollToItem(it)
			self.list.viewport().update()	# the chip of the one shown
		self.list.blockSignals(False)
		self.updateallbtn()

	def listchanged(self, item, _prev):
		if item is None or self.journal is None:
			return
		name = self.rowentry(item)
		if name is None:
			return	# a group
		e = self.journal.find(name)
		if e is not None:
			self.show_(e)

	HOLIDAYBG = QColor(255, 205, 205)	# the calendar's holidays
	NEWSBG = QColor(200, 240, 210)	# and news days

	def markcalendar(self):
		"""the days with captures (or data) in bold, and the holidays in red
		and the news days in green behind them"""
		self.calendar.setDateTextFormat(QDate(), QTextCharFormat())	# clear
		if self.journal is None:
			return
		fmts = {}
		if self.datamode:
			has = QTextCharFormat()
			has.setFontWeight(QFont.Weight.Bold)
			has.setForeground(QColor("#089981"))
			for d in (self.data.days() if self.data is not None else []):
				fmts[d] = has
		else:
			shown = {e.day for e in self.shown if not e.week}
			other = QTextCharFormat()
			other.setForeground(Qt.GlobalColor.gray)
			has = QTextCharFormat()
			has.setFontWeight(QFont.Weight.Bold)
			has.setForeground(Qt.GlobalColor.darkBlue)
			for d in self.journal.days():
				fmts[d] = has if d in shown else other
		n = getattr(self.journal, "news", None)
		if n is not None:
			for days, bg in ((n.days, self.NEWSBG), (n.hol, self.HOLIDAYBG)):	# a holiday's red over the green
				for d in days:
					f = QTextCharFormat(fmts.get(d, QTextCharFormat()))
					f.setBackground(bg)
					fmts[d] = f
		for d, f in fmts.items():
			self.calendar.setDateTextFormat(QDate(d.year, d.month, d.day), f)

	def calendarclicked(self, qd):
		if self.datamode:
			d = qd.toPython()
			keys = [k for k in self.datapanel.keys() if k[0] == "d"]
			if keys:
				self.showdata(min(keys, key=lambda k: abs((k[1] - d).days)))
			return
		if self.journal is None or not self.shown:
			return
		d = qd.toPython()
		day = [e for e in self.shown if e.day == d and not e.week]
		self.show_(day[0] if day else self.journal.nearest(d, self.shown))

	def tagclicked(self, tag):
		t = self.searchbox.text().strip()
		self.searchbox.setText(f"{t} {tag}".strip() if t else tag)
		self.applysearch()

	# ---- showing ----
	def show_(self, e, force=False):
		if self.datamode:	# the captures come back where the data view leaves them
			self.capturekey = e.name if e is not None else None
			return
		if self.adjuster is not None and e is not self.current:
			self.adjuster.finish(False)	# leaving the capture drops the adjusting
		if e is self.current and not force:
			self.selectitem(e)
			return
		self.savenotes()
		self.view.commitedit()	# a text being written goes into the drawing
		self.current = e
		self.notes.blockSignals(True)
		if e is None:
			self.view.setimage(None)
			self.titlelabel.setText("No images" if self.journal else "No journal open")
			self.tagslabel.clear()
			self.notes.setPlainText("")
			self.notes.setEnabled(False)
		else:
			self.view.setimage(self.journal.path(e), self.drawingof(e))
			self.titlelabel.setText(e.label())
			self.titlelabel.setToolTip(showpath(self.journal.path(e)))
			self.showtags(e)
			self.notes.setPlainText(self.pending.get(NOTESPFX + e.name, e.notes))
			self.notes.setEnabled(True)
			self.selectitem(e)
			self.calendar.blockSignals(True)
			self.calendar.setSelectedDate(QDate(e.day.year, e.day.month, e.day.day))
			self.calendar.blockSignals(False)
		self.notes.blockSignals(False)
		self.updateactions()
		self.moved()

	def showtags(self, e):
		if e.tags:
			links = " ".join(f'<a href="{html.escape(t)}" style="text-decoration:none">{html.escape(t)}</a>'
				for t in e.tags)
			self.tagslabel.setText(f"<b>Tags:</b> {links}")
		elif self.journal.needsocr(e):
			self.tagslabel.setText("<i>Reading the tags…</i>")
		else:
			self.tagslabel.setText("<i>No tags found in the image</i>")

	def updateactions(self):
		if self.datamode:
			keys = self.datapanel.keys()
			i = keys.index(self.datakey) if self.datakey in keys else -1
			self.prevact.setEnabled(i > 0)
			self.nextact.setEnabled(0 <= i < len(keys) - 1)
			self.weekact.setEnabled(i >= 0)
			self.weekact.setText("Day" if i >= 0 and self.datakey[0] == "w" else "Week")
			for a in (self.retagact, self.osviewact):
				a.setEnabled(a is self.osviewact and i >= 0)
			return
		e = self.current
		i = self.shown.index(e) if e in self.shown else -1
		self.prevact.setEnabled(i > 0)
		self.nextact.setEnabled(0 <= i < len(self.shown) - 1)
		self.weekact.setEnabled(self.weektarget(e) is not None)
		self.weekact.setText("Day" if e is not None and e.week else "Week")
		for a in (self.retagact, self.osviewact):
			a.setEnabled(e is not None)

	def step(self, delta):
		if self.datamode:
			self.datastep(delta)
			return
		if not self.shown:
			return
		if self.current not in self.shown:
			self.show_(self.shown[0])
			return
		i = self.shown.index(self.current) + delta
		if 0 <= i < len(self.shown):
			self.show_(self.shown[i])

	def jump(self, last):
		if self.datamode:
			self.datastep(last=last)
			return
		if self.shown:
			self.show_(self.shown[-1] if last else self.shown[0])
		else:
			self.show_(None)

	def weektarget(self, e):
		"""the week profile of day e, or the first day of week profile e"""
		if e is None or self.journal is None:
			return None
		if e.week:
			days = self.journal.daysof(e)
			return days[0] if days else None
		return self.journal.weekof(e)

	def toggleweek(self):
		if self.datamode:
			self.datastep(week=True)
			return
		e = self.current
		if e is None:
			return
		to = self.weektarget(e)
		if to is None:
			self.statusBar().showMessage("No week profile for this day" if not e.week
				else "No days for this week", 3000)
			return
		if to not in self.shown:
			# make sure the list shows it
			(self.daysbox if not to.week else self.weeksbox).setChecked(True)
			if to not in self.shown:
				self.searchbox.clear()
				self.applysearch()
		self.show_(to)

	def matchweek(self):
		"""list the weeks whose profiles look like the one shown so far: the
		week profiles of the captures and the weeks of the m15 data without
		one; in the data view, the weeks of the data, to the end of the day
		shown"""
		e = self.current
		k = self.datakey if self.datamode else (("d", e.day) if e is not None and not e.week else None)
		if self.journal is None:
			return
		if k is not None:	# a day: its week up to the end of it, from the data
			monday = k[1] - timedelta(days=k[1].weekday())
			pts = self.data.profile("w", monday, upto=k[1] if k[0] == "d" else None) if self.data else None
			src = DATAPFX + monday.isoformat()
		elif e is not None and e.week:
			pts = self.profiles.get(e.name)
			monday, src = e.weekmonday(), e.name
		else:
			QMessageBox.information(self, "Match Week", "Show a week profile, a day, or a week or day of the data first.")
			return
		if not pts:
			QMessageBox.information(self, "Match Week", "No week profile found for this week"
				+ ("" if self.data else ": import m15 data to match a day") + ".")
			return
		# the week profiles of the captures and the weeks of the data, but this one
		others = {x.name: self.profiles.get(x.name) for x in self.journal.entries
			if x.week and x.weekmonday() != monday}
		if self.data is not None:
			for w in self.data.weeks():
				if w != monday:
					others[DATAPFX + w.isoformat()] = self.data.profile("w", w)
		others = {n: p for n, p in others.items() if p and not partial(p)}
		self.profsave.start()
		if getattr(self, "matchdlg", None) is not None:
			self.matchdlg.close()	# clears the last match
		found = matches(pts, others)
		self.matchsrc, self.matchend = src, pts[-1][0]
		self.matchpts = pts
		self.matching = dict((n, s) for s, n in found)
		self.list.viewport().update()
		self.datapanel.tree.viewport().update()
		self.matchdlg = MatchDialog(self, src, found[:8])
		self.matchdlg.show()

	def matchday(self):
		"""list the days of the data like the one shown, up to a time"""
		cap = None	# the profile of the day so far in the capture shown
		if self.datamode and self.datakey is not None and self.datakey[0] == "d":
			d = self.datakey[1]
		elif not self.datamode and self.current is not None and not self.current.week:
			d = self.current.day
			try:
				cap = dayprofile(self.journal.path(self.current))
			except Exception:
				cap = None
		else:
			QMessageBox.information(self, "Match Day", "Show a day, a capture or a day of the data, first.")
			return
		if self.data is None or not len(self.data):
			QMessageBox.information(self, "Match Day", "Match Day compares a day with the days of the m15 data: "
				"File ▸ Import Data… adds it.")
			return
		if cap is None and d not in self.data.days():
			QMessageBox.information(self, "Match Day", f"No m15 data for {d:%a %d %b %Y}, and the day can't be "
				"read from this capture: it takes an m15 chart in New York time with the dotted lines at midnight "
				"(and the one before, or the dashed one of the week).")
			return
		if getattr(self, "matchdaydlg", None) is not None:
			self.matchdaydlg.close()
		self.matchdaydlg = MatchDayDialog(self, d, cap)
		self.matchdaydlg.show()

	def showday(self, d):
		"""show day d from Match Day: its capture in the captures, or its chart"""
		if not self.datamode:
			e = [x for x in self.shown if not x.week and x.day == d]
			if e:
				self.show_(e[0])
				return
			self.setdatamode(True)
		self.showdata(("d", d))

	def matchmonday(self, name):
		"""the Monday of the week of a capture or a data week (DATAPFX)"""
		if name.startswith(DATAPFX):
			return date.fromisoformat(name[len(DATAPFX):])
		e = self.journal.find(name) if self.journal else None
		return e.weekmonday() if e else None

	def profileof(self, name):
		"""the week profile of a capture or a data week"""
		if name == self.matchsrc and getattr(self, "matchpts", None):
			return self.matchpts	# so far
		if name.startswith(DATAPFX):
			return self.data.profile("w", self.matchmonday(name)) if self.data else None
		return self.profiles.get(name) if self.profiles else None

	def showmatch(self, name):
		"""show a week of Match Week: its capture, or its chart from the data"""
		if name.startswith(DATAPFX):
			self.setdatamode(True)
			self.showdata(("w", self.matchmonday(name)))
			return
		e = self.journal.find(name) if self.journal else None
		if e is not None:
			self.setdatamode(False)
			self.show_(e)
			self.selectitem(e)

	def resetprofile(self):
		k = self.datakey if self.datamode else None
		if k is None or self.data is None:
			QMessageBox.information(self, "Find the Data Profile Again", "Show a day or week of the data first.")
			return
		if self.adjuster is not None:
			self.adjuster.finish(False)
		self.data.adjust(*k, None)
		self.datapanel.tree.viewport().update()
		self.showdata(k, force=True)

	def adjustprofile(self):
		"""adjust the profile of the week shown on its capture, or of the
		day or week of the data shown on its chart"""
		if self.datamode:
			k = self.datakey
			if k is None or self.data is None or self.view.pixitem is None or self.adjuster is not None:
				return
			if self.datageom is None or self.datageom.periods:
				self.statusBar().showMessage("Profiles are adjusted on the charts of m15 and lower", 5000)
				return
			pts = self.data.profile(*k, prices=True)
			g = self.datageom
			px = g.topx(pts) if pts else [[g.X(g.t0 + 0.05), g.Y((g.top + g.bot) / 2)], [g.X(g.t1 - 0.05), g.Y((g.top + g.bot) / 2)]]
			self.statusBar().showMessage("Drag the profile's points, click a segment to add one, right click one to remove it; "
				"double click or Return when done, Esc to cancel")
			def done(px, k=k, g=g):
				self.adjuster = None
				self.statusBar().clearMessage()
				if px and self.data is not None:
					try:
						self.data.adjust(*k, g.frompx(px))
					except OSError as x:
						self.statusBar().showMessage(f"Can't keep the profile: {x}", 5000)
					self.datapanel.tree.viewport().update()
					if self.datamode and self.datakey == k:
						self.showdata(k, force=True)
			self.adjuster = ProfileEditor(self.view, px, done)
			self.view.setFocus()
			return
		e = self.current
		if e is None or not e.week or self.journal is None or self.view.pixitem is None:
			QMessageBox.information(self, "Adjust Week Profile", "Show a week profile first.")
			return
		if self.adjuster is not None:
			return
		g = self.profiles.geom(e.name)
		if g and g.get("px"):
			px = g["px"]
		else:	# none found: a flat line across the image, to shape
			r = self.view.sceneRect()
			px = [[r.left() + r.width() * .05, r.center().y()], [r.right() - r.width() * .05, r.center().y()]]
		self.statusBar().showMessage("Drag the profile's points, click a segment to add one, right click one to remove it; "
			"double click or Return when done, Esc to cancel")
		self.adjuster = ProfileEditor(self.view, px, lambda px, name=e.name: self.adjusted(name, px))
		self.view.setFocus()

	def adjusted(self, name, px):
		"""the adjusting ended, with the new points or None"""
		self.adjuster = None
		self.statusBar().clearMessage()
		if px:
			self.profiles.adjust(name, px)
		self.list.viewport().update()

	def clearmatch(self):
		"""the match window closed: no more red profiles"""
		self.matchsrc, self.matchend, self.matching = None, None, {}
		self.matchdlg = None
		self.list.viewport().update()

	def scalepanel(self):
		"""scale a chart of the capture shown (see ImageView.startscale)"""
		if self.current is not None:
			self.view.startscale(self.panelscaled)

	def panelscaled(self, img, f, side):
		"""the panel was scaled: replace the capture with img if the user says so"""
		e = self.current
		if e is None or self.journal is None:
			self.view.endscale(False)
			return
		what = {"left": "the left chart", "right": "the right chart"}.get(side, "the image")
		ok = QMessageBox.question(self, "Scale Panel",
			f"Scale {what} ×{f:.3f} and replace {e.name} with the result?",
			QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
			QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes
		drawing = self.view.scaledrawing() if ok else None	# its drawings follow the chart
		if ok and not img.save(self.journal.path(e), "PNG"):
			QMessageBox.warning(self, "Scale Panel", f"Can't write {e.name}")
			ok = False
		self.view.endscale(ok)
		if ok:
			if drawing:
				try:
					self.journal.savedrawing(e, drawing)
					self.pending.pop(e.name, None)
				except OSError as x:
					self.pending[e.name] = drawing
					self.statusBar().showMessage(f"Can't save the drawing of {e.name}: {x}", 5000)
				setdrawing(e, drawing)
				self.view.setimage(self.journal.path(e), drawing)
				self.refreshitem(e)
				self.updatetitle()
			self.statusBar().showMessage(f"{e.name} scaled", 3000)

	def osview(self):
		if self.current is not None or (self.datamode and self.view.hasimage()):
			self.view.osview()	# with its drawings

	# ---- notes ----
	def noteschanged(self):
		self.savenotes()

	def noteskey(self):
		"""the name in pending of the notes shown, or None"""
		if self.datamode:
			k = getattr(self, "datanoteskey", None)
			return None if k is None or self.data is None else f"{NOTESPFX}m15:{k[0]}:{k[1].isoformat()}"
		e = self.current
		return None if e is None or self.journal is None else NOTESPFX + e.name

	def savednotes(self, name):
		"""the notes of pending name as saved, or None if gone"""
		name = name[len(NOTESPFX):]
		if name.startswith("m15:"):
			if self.data is None:
				return None
			_, kind, d = name.split(":")
			return self.data.readnotes(kind, date.fromisoformat(d))
		e = self.journal.find(name) if self.journal else None
		return None if e is None else e.notes

	def savenotes(self):
		"""the notes shown, as typed, are pending until saved (File ▸ Save)"""
		name = self.noteskey()
		if name is None:
			return
		text = self.notes.toPlainText()
		was = name in self.pending
		if text == self.savednotes(name):
			self.pending.pop(name, None)
		else:
			self.pending[name] = text
		if was != (name in self.pending):
			self.updatetitle()

	def writenotes(self, name, text):
		"""write the notes pending as name; False if they could not be"""
		key = name[len(NOTESPFX):]
		try:
			if key.startswith("m15:"):
				_, kind, d = key.split(":")
				if self.data is not None:
					self.data.savenotes(kind, date.fromisoformat(d), text)
			else:
				e = self.journal.find(key) if self.journal else None
				if e is not None:
					self.journal.savenotes(e, text)
					self.refreshitem(e)
		except OSError as x:
			self.statusBar().showMessage(f"Can't save the notes of {key}: {x}", 5000)
			return False
		self.pending.pop(name, None)
		return True

	def refreshitem(self, e):
		"""show e's mark in the list as it is now"""
		it = self.items.get(e.name)
		if it is not None:
			if len(it.data(0, NAMESROLE) or []) < 2:
				it.setText(0, self.itemtext(e))
				it.setToolTip(0, self.itemtip(e))
			self.list.viewport().update()

	# ---- tags ----
	def startocr(self, entries=None):
		if self.journal is None:
			return
		if entries is None:
			entries = [e for e in self.journal.entries if self.journal.needsocr(e)]
			entries.reverse()	# the newest first
		todo = [(e.name, self.journal.path(e)) for e in entries]
		if not todo:
			return
		if self.ocrworker is not None:
			self.ocrpending += [t for t in todo if t not in self.ocrpending]
			return
		self.ocrbar.setRange(0, len(todo))
		self.ocrbar.setValue(0)
		self.ocrbar.show()
		self.ocrlabel.setText("Starting the OCR…")
		self.ocrcount = 0
		self.ocrworker = startocr(self, self.journal.dir, todo,
			self.tagged, self.ocrprogress, self.ocrdone)

	def ocrprogress(self, done, total):
		self.ocrbar.setRange(0, total)
		self.ocrbar.setValue(done)
		self.ocrlabel.setText(f"Reading tags: {done} of {total} done…" if done < total else "")

	def tagged(self, dir, name, raw):
		j = self.journal
		if j is None or dir != j.dir:
			return	# another journal was opened meanwhile
		e = j.find(name)
		if e is None:
			return
		j.settext(e, raw)
		self.ocrcount += 1
		if self.ocrcount % 5 == 0:
			self.savecache()
		if e is self.current:
			self.showtags(e)
		if self.search.expr is not None:
			self.applysearch()
		else:
			it = self.items.get(e.name)
			if it is not None and len(it.data(0, NAMESROLE) or []) < 2:
				it.setToolTip(0, self.itemtip(e))

	def ocrdone(self):
		if self.ocrworker is not None:
			self.ocrworker.deleteLater()
		self.ocrworker = None
		self.ocrbar.hide()
		self.ocrlabel.setText("")
		self.savecache()
		if self.current is not None:
			self.showtags(self.current)
		if self.ocrpending:
			names = [n for n, _ in self.ocrpending]
			self.ocrpending = []
			if self.journal:
				self.startocr([e for e in self.journal.entries if e.name in names])

	def stopocr(self):
		self.ocrpending = []
		if self.ocrworker is not None:
			self.ocrworker.stop()
			self.ocrworker.deleteLater()
			self.savecache()
		self.ocrworker = None
		self.ocrbar.hide()
		self.ocrlabel.setText("")

	def savecache(self):
		if self.journal is None:
			return
		try:
			self.journal.savecache()
		except OSError as e:
			self.statusBar().showMessage(f"Can't save the tags: {e}", 5000)

	def retag(self):
		if self.current is None:
			return
		self.journal.forget(self.current)
		self.showtags(self.current)
		self.startocr([self.current])

	def retagall(self):
		if self.journal is None:
			return
		if QMessageBox.question(self, "Read All Tags Again",
				f"Read the text of all {len(self.journal.entries)} images again? It takes a while.") \
				!= QMessageBox.StandardButton.Yes:
			return
		for e in self.journal.entries:
			self.journal.forget(e)
		self.startocr()

	def about(self):
		QMessageBox.about(self, "About DayJournal",
			"<b>DayJournal</b><p>Browse the day and week chart snapshots of a journal, "
			"search them by the words read from each image, and keep notes for each one.</p>"
			f"<p>Version {VERSION}</p>")

	def closeEvent(self, ev):
		self.savenotes()
		if not self.keepdrawings("quitting"):
			ev.ignore()
			return
		self.stopocr()
		self.savecache()
		super().closeEvent(ev)
