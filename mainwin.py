#
# the main window: the images of a journal on the left, found by a search
# and a calendar, and the image with its tags and notes on the right; or
# the data view, its charts and the multi-TF panes. MainWindow is made of
# parts, each a class of its own module that it inherits from:
#
#	actions.py	the actions, toolbar and menus
#	datamode.py	the data view: data loaded, charts drawn, indicators, tools
#	datanav.py	moving about a data chart: view, axes, grips, panning
#	panes.py	the multi-TF view and its panes
#	trades.py	a trade shown on the data, its position
#	captures.py	the captures: drawings, adding, clipboard, export, delete
#	capturelist.py	the list, search, calendar, tags, week matching, notes, OCR
#
# This file has the window itself (its widgets, journals, windows kept in
# sync) and the helpers the parts share; they reach those as M.name
# (import mainwin as M), so a test that sets mainwin.name changes them all.
#
from types import SimpleNamespace
from typing import NamedTuple, Optional
from datetime import date, timedelta
import os

from PySide6.QtCore import QDate, QEvent, QObject, QFileSystemWatcher, QMimeData, QPoint, QPointF, QRect, QRectF, QSize, QStandardPaths, Qt, QTimer
from PySide6.QtGui import (
	QColor, QDrag, QImage, QImageReader, QPainter, QPalette, QPen, QPolygonF
)
from PySide6.QtWidgets import (
	QAbstractItemView, QApplication, QCalendarWidget, QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
	QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPlainTextEdit,
	QProgressBar, QSizePolicy, QSplitter, QStackedWidget, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QTableView, QToolTip, QToolButton, QTreeWidget, QVBoxLayout, QWidget
)

from journal import Journal, defaultjournals, setdrawing, tradedir
import journal
from search import Search
from util.busy import Busy, busy
from util.drawbar import STYLES, DrawBar, glyph
from util.viewer import ImageView
from weekprof import Profiles, similarity
from rail import withrail
from util import look, menufill, winlayout
from shiboken6 import isValid
from version import VERSION
import m15
import news
from util.upath import IGNOREDEFAULT, ignorepatterns, isignored, istemp, showpath, samepath, uniqpaths
import autofeed
import jconf
import libfiles
import indicators
import dataview	# (mainwin.dataview, for the tests)
from dataview import ChartItem, DataPanel, drawpts  # noqa: F401 (ChartItem: mainwin.ChartItem)
import tempfile
from actions import ActionsMixin
from datamode import INDMIME, DataModeMixin
from panes import PanesMixin
from datanav import DataNavMixin
from chartdraw import ChartDrawMixin
from labels import LabelsMixin
from hides import HidesMixin
from insets import InsetsMixin
from studies import StudiesMixin
from globalstudies import GlobalStudiesMixin
from studybrowse import StudyBrowseMixin
from bookmarkwin import BookmarksMixin
from captures import CapturesMixin
from trades import TradesMixin
from capturelist import CaptureListMixin
import winsets
from winsets import WinSetsMixin

RECENTMAX = 10
CLIPMIME = "application/x-pyjou-capture"	# {"dir", "name", "cut"} of a capture cut or copied
SEARCHTIP = ("<p>Show the images whose tags or notes have these words, ignoring case.</p>"
	"<p>Words one after another must all be there, <b>|</b> means or, <b>!</b> means not, "
	"and parentheses group: <code>(a b) | !(c d)</code>.</p>"
	"<p>Starting with <b>?</b> it is a query, run with Return in View ▸ Queries: "
	"<code>? share day takes asia.low</code>.</p>"
	"<p>A final lowercase s is optional (EQL finds EQLs) and <b>*</b> matches any letters "
	"within a word (EQ*). Esc empties the search.</p>"
	"<p>A word also finds its aliases, kept in aliases.txt for every journal (Edit ▸ Aliases…, or Settings ▸ Advanced): "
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

RECENTIGNORE = "recentignore"	# the setting with the names Open Recent leaves out

def recentignore():
	"""the patterns of the journal names Open Recent leaves out (Settings ▸ Open Recent)"""
	return ignorepatterns(str(settings().value(RECENTIGNORE, IGNOREDEFAULT)))


def journalconf(dir):
	"""the settings of journal dir (jconf.py): its name, data and TradingView
	symbols and auto-download; the TradingView symbol used before they were
	kept in the journal comes from the program's settings"""
	return jconf.load(dir, lambda sym: str(settings().value("tvsymbol/" + sym, "") or ""))

autofeed.CONF = journalconf
autofeed.SETTINGS = lambda: settings()

def quitall():
	"""File ▸ Quit: every window closed, and the program ends unless one
	stays (its question about saving was cancelled): whether it ends"""
	winsets.quitting()
	QApplication.closeAllWindows()
	if any(isinstance(w, MainWindow) and w.host is None and w.isVisible() for w in QApplication.topLevelWidgets()):
		winsets.unquit()
		return False
	QApplication.quit()
	return True

def bgrequest(verb, args):
	"""what TradeBar tells on the socket (tradebar.py, link.serve): show (a window to
	the front), data (the m1 of args' dir downloaded: its windows read it
	again) or news (the news dates read again)"""
	wins = [w for w in QApplication.topLevelWidgets() if isinstance(w, MainWindow) and w.host is None and isValid(w)]
	if verb == "show":
		w = QApplication.activeWindow()
		if w not in wins:
			w = next((w for w in wins if w.isVisible() and not w.isMinimized()), None)
		if w is None:
			w = next((w for w in wins if w.isVisible()), None)
		if w is None:
			w = MainWindow(None)
			w.show()
		if w.isMinimized():
			w.showNormal()
		w.raise_()
		w.activateWindow()
	elif verb == "data" and args.get("dir"):
		on = [w for w in wins if w.journal is not None and samepath(w.journal.dir, args["dir"])]
		done = [tuple(x) for x in args.get("done") or []]
		if on:
			on[0].dataarrived(done, args.get("tvsymbol") or "", on)
	elif verb == "news":
		for w in wins:
			w.newsread()

def reopened():
	"""the app made active, as by a click on its Dock icon: a window to the
	front when none is shown (all minimized or closed), as the menu bar's Open DayJournal"""
	wins = [w for w in QApplication.topLevelWidgets() if isinstance(w, MainWindow) and w.host is None and isValid(w)]
	if not any(w.isVisible() and not w.isMinimized() for w in wins):
		bgrequest("show", {})

def openedfiles(paths):
	"""images macOS asked to open (Open With, the Dock, the Share menu's
	shortcut, util/fileopen.py): captures of the journal in the window in
	front, asking their dates as Add Capture does"""
	from capture import isimage
	wins = [w for w in QApplication.topLevelWidgets() if isinstance(w, MainWindow) and w.host is None and isValid(w)]
	w = QApplication.activeWindow()
	if w not in wins:
		w = next((x for x in wins if x.isVisible() and x.journal is not None), None)
	if w is None:
		w = next((x for x in wins if x.isVisible()), None)
	if w is None:
		w = MainWindow(None)
		w.show()
	if w.isMinimized():
		w.showNormal()
	w.raise_()
	w.activateWindow()
	imgs = [p for p in paths if isimage(p)]
	if not imgs:
		return
	if w.journal is None:
		QMessageBox.warning(w, "Add Capture", "Open a journal first to add "
			+ ", ".join(os.path.basename(p) for p in imgs) + ".")
		return
	w.addcaptures(imgs)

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

def shiftheld():
	"""whether shift is held now (Import Data updates the data with it)"""
	return bool(QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier)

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
	menufill.changed()	# Open Recent, and the titles in the Window menus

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
	def empty(d):
		return not (d or {}).get("shapes") and not (d or {}).get("hides")
	if empty(a) and empty(b):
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

def samekept(a, b, g):
	"""whether drawings a and b of a data chart, as kept (see
	dataview.keptas), are the same on the whole chart of g, but for the
	rounding of their points (see samedrawing)"""
	gu = g.unzoomed()
	return samedrawing(dataview.onchart(a, gu), dataview.onchart(b, gu))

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
WINSIZE = QSize(1500, 950)	# a window as DayJournal opens
LASTDAY = "@last"	# saveday: the newest day was shown, show the newest one

class View(NamedTuple):
	"""what a window shows when it is made, set only by showview: the
	journal it is for, its view ("captures" or "data"), the capture shown
	(a name) and the data row (repr of its key), either LASTDAY for the
	newest, the time frame of its charts (None: its own), whether the data
	view is the multi-TF one, and the drawings and notes not saved yet.
	The first window gets the one saved at quit (savedview); New Window
	gets one from the window it is made from (childview), so nothing
	saved for another window leaks into it"""
	dir: str
	mode: str = "captures"
	capture: str = LASTDAY
	datakey: str = LASTDAY
	tf: Optional[int] = None
	multi: bool = False
	pending: Optional[dict] = None

def savedview():
	"""the View saved when DayJournal quit (saveday), for the first window"""
	parts = str(settings().value("lastday", "") or "").split("\n")
	multi = settings().value("datamultitf", False) in (True, "true", "1")
	if len(parts) != 3:
		return View("", multi=multi)
	d, mode, what = parts
	if mode == "data":
		return View(d, mode, capture="", datakey=what, multi=multi)
	return View(d, mode, capture=what, datakey="", multi=multi)
following = False	# synced windows are being moved: they don't move others

DRAGMIME = "application/x-pyjou-drag"	# a capture dragged from the list
NAMESROLE = Qt.ItemDataRole.UserRole + 3	# the captures of a day row, in order
MARKSROLE = Qt.ItemDataRole.UserRole + 12	# the EDITMARKS of a row of the lists
EDITMARKS = "✎¶"	# drawn on (or, a capture, with notes); with notes (a data row)

MATCHCOLOR = QColor("#e53935")
DATAPFX = "m15:"	# a week of the m15 data in Match Week: m15:2026-11-16
NOTESPFX = "notes:"	# notes not saved yet in pending: notes:day221010.png, notes:m15:w:2026-11-16 (a data row)
DRAWPFX = "m15draw:"	# the drawing of a data chart in pending: m15draw:w:2026-11-16:15 (its time frame)
UNSAVEDCOLOR = QColor(Qt.GlobalColor.darkBlue)	# the labels of the rows with changes not saved
UNSAVEDDOTCOLOR = QColor(30, 100, 230)	# and their dots (see unsaveddot)

UNSAVEDDOT = 4	# the radius of the dot right of the label of a row with changes not saved, or holding one

def holds(index, fn):
	"""whether fn(index) holds for the row of index or any row under it"""
	if fn(index):
		return True
	m = index.model()
	return any(holds(m.index(r, 0, index), fn) for r in range(m.rowCount(index)))

def heldmarks(index):
	"""the EDITMARKS of the rows under that of index, each once"""
	m = index.model()
	got = set()
	for r in range(m.rowCount(index)):
		i = m.index(r, 0, index)
		got.update(i.data(MARKSROLE) or "", heldmarks(i))
	return "".join(c for c in EDITMARKS if c in got)

def closedlabel(opt, index, tree):
	"""item view option opt, of a group of tree that is closed, with the
	marks of the rows hidden in it that it doesn't have itself"""
	if tree.isExpanded(index):
		return
	own = index.data(MARKSROLE) or ""
	opt.text += "".join(f"  {c}" for c in heldmarks(index) if c not in own)

def unsaveddot(painter, opt, x=None):
	"""the dot of a row with changes not saved, right of its label in
	item view option opt, or at x"""
	if x is None:
		st = opt.widget.style() if opt.widget else QApplication.style()
		r = st.subElementRect(QStyle.SubElement.SE_ItemViewItemText, opt, opt.widget)
		x = r.left() + min(opt.fontMetrics.horizontalAdvance(opt.text), r.width()) + 3
	painter.save()
	painter.setRenderHint(QPainter.RenderHint.Antialiasing)
	painter.setPen(QPen(QColor("white"), 1.2))	# seen on a row selected too
	painter.setBrush(UNSAVEDDOTCOLOR)
	painter.drawEllipse(QPointF(x + 2 + UNSAVEDDOT, opt.rect.center().y() + 0.5), UNSAVEDDOT, UNSAVEDDOT)
	painter.restore()

def unsavedlabel(opt, unsaved):
	"""item view option opt with its text in UNSAVEDCOLOR when unsaved,
	unless its row is selected"""
	if unsaved and not opt.state & QStyle.StateFlag.State_Selected:
		opt.palette.setColor(QPalette.ColorRole.Text, UNSAVEDCOLOR)
		opt.palette.setColor(QPalette.ColorRole.WindowText, UNSAVEDCOLOR)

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

	def initStyleOption(self, opt, index):
		super().initStyleOption(opt, index)
		names = index.data(NAMESROLE) or []
		if len(names) == 1 and index.data(Qt.ItemDataRole.ForegroundRole) is None:	# not the one cut
			unsavedlabel(opt, self.lst.win.isunsaved(names[0]))
		closedlabel(opt, index, self.lst)

	def unsaved(self, index):
		"""whether the row of index, or one under it, has changes not saved"""
		win = self.lst.win
		return holds(index, lambda i: any(win.isunsaved(n) for n in (i.data(NAMESROLE) or [])))

	def paint(self, painter, option, index):
		names = index.data(NAMESROLE) or []
		if len(names) < 2:
			super().paint(painter, option, index)
			self.paintprofile(painter, option, names)
			if self.unsaved(index):
				opt = QStyleOptionViewItem(option)
				self.initStyleOption(opt, index)
				unsaveddot(painter, opt)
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
		right = None
		for name, r in self.lst.chiprects(option.rect, opt.text, names, fm):
			right = r.right()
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
			elif win.isunsaved(name) and not cur:
				painter.setPen(UNSAVEDCOLOR)
			else:
				painter.setPen(pal.color(QPalette.ColorRole.HighlightedText if cur else QPalette.ColorRole.Text))
			painter.drawText(r, Qt.AlignmentFlag.AlignCenter, win.chiplabel(e) if e else "?")
		painter.restore()
		if right is not None and self.unsaved(index):
			unsaveddot(painter, opt, right + 2)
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
		if t is None or t.slot() != e.slot():
			return None
		r = rr
		after = pos.x() >= r.center().x()
		old = [x.name for x in self.win.journal.capturesof(e.day, e.week, e.htf, e.stem)]
		order = [n for n in old if n != e.name]
		if t.name != e.name:
			order.insert(order.index(t.name) + after, e.name)
		else:
			order = old
		if order == old:
			return None
		return order, (r.right() + 2 if after else r.left() - 2, r.top(), r.bottom())

	def dropday(self, md, pos):
		"""the day capture md (a day's or a week profile) goes to when
		dropped at pos: that of the row of another day there, or None"""
		e = self.win.owndrag(md)
		it = self.itemAt(pos)
		n = it.data(0, Qt.ItemDataRole.UserRole) if it is not None else None
		t = self.win.journal.find(n) if e is not None and n and self.win.journal else None
		if t is None or e.htf or t.htf or t.week or t.slot() == e.slot():
			return None
		return t.day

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
		pos = ev.position().toPoint()
		o = self.droporder(ev.mimeData(), pos)
		day = self.dropday(ev.mimeData(), pos) if o is None else None
		self.setdropline(o[1] if o else None)
		if o is None and day is None:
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
		pos = ev.position().toPoint()
		o = self.droporder(ev.mimeData(), pos)
		day = self.dropday(ev.mimeData(), pos) if o is None else None
		if o is None and day is None:
			ev.ignore()
			return
		ev.setDropAction(Qt.DropAction.MoveAction)
		ev.accept()
		e = self.win.owndrag(ev.mimeData())
		if o is not None:
			QTimer.singleShot(0, lambda: self.win.reorder(o[0], e.name))	# after the drop is over
		else:
			QTimer.singleShot(0, lambda: self.win.movetodate(e, day, False))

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
	"""the right button on the frame of a pane of the multi-TF view: the
	menu of the layout (a press on the pane itself selects it: see
	PanesMixin.panepress)"""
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

PANEMIME = "application/x-dj-pane"
PANEHANDLE = 14	# the side of the box that drags a pane, pixels

class PaneHandle(QWidget):
	"""the little box at the top left of a pane of the multi-TF view:
	dragging it moves the pane, where a rectangle shows it would go
	(DropOverlay, MainWindow.droptarget)"""
	def __init__(self, frame, host, slot):
		super().__init__(frame)
		self.host, self.slot = host, slot
		self.setFixedSize(PANEHANDLE, PANEHANDLE)
		self.setCursor(Qt.CursorShape.OpenHandCursor)
		self.setToolTip("Drag to move this chart: a rectangle shows where it goes (beside a chart, between charts or columns, or by the edges of the view)")
		self.press = None
		self.move(4, 4)

	def enterEvent(self, ev):
		self.update()

	def leaveEvent(self, ev):
		self.update()

	def paintEvent(self, ev):
		p = QPainter(self)
		look.paintdots(p, QRectF(self.rect()), self.underMouse())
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

class PaneFill(QWidget):
	"""the three little keys at the top right of a pane of the multi-TF
	view: the chart made to fill the whole view, its row or its column
	(multitf.FILLS, MainWindow.fillpane); the key of the fill shown is
	drawn on, and a click on it puts the others back"""
	KEYS = ("all", "row", "col")
	KEYW = 18	# the width of a key, pixels
	TIPS = {
		"all": "Make this chart fill the whole window (the others hidden)",
		"row": "Make this chart fill its row: across the window, or across the column the row is in",
		"col": "Make this chart fill its column: down the window, or down the row the column is in",
	}

	def __init__(self, frame, host, slot):
		super().__init__(frame)
		self.host, self.slot = host, slot
		n = len(self.KEYS)
		self.setFixedSize(n * self.KEYW, PANEHANDLE + 2)
		self.setMouseTracking(True)
		self.hot = None
		frame.installEventFilter(self)
		self.place()

	def place(self):
		f = self.parentWidget()
		self.move(f.width() - self.width() - 4, 4)
		self.raise_()

	def eventFilter(self, obj, ev):
		if ev.type() == QEvent.Type.Resize:
			self.place()
		return False

	def keyrect(self, i):
		return QRectF(i * self.KEYW, 0, self.KEYW, self.height())

	def keyat(self, pos):
		for i, k in enumerate(self.KEYS):
			if self.keyrect(i).contains(QPointF(pos)):
				return k
		return None

	def ison(self, k):
		return getattr(self.host, "panefill", None) == (self.slot, k)

	def paintEvent(self, ev):
		p = QPainter(self)
		hot = self.KEYS.index(self.hot) if self.hot else None
		on = next((i for i, k in enumerate(self.KEYS) if self.ison(k)), None)
		look.paintkeys(p, [self.keyrect(i) for i in range(len(self.KEYS))], hot, on)
		p.setRenderHint(QPainter.RenderHint.Antialiasing)
		for i, k in enumerate(self.KEYS):
			c = self.keyrect(i).center()
			p.setPen(QPen(look.keyink(i, hot, on), 1.2))
			p.setBrush(Qt.BrushStyle.NoBrush)
			d = 2.5 if self.ison(k) else 3.5	# in when it fills: the way back
			if k == "all":
				p.drawRect(QRectF(c.x() - d, c.y() - d, 2 * d, 2 * d))
			elif k == "row":
				p.drawLine(QPointF(c.x() - d - 1, c.y()), QPointF(c.x() + d + 1, c.y()))
				for s in (-1, 1):
					p.drawLine(QPointF(c.x() + s * (d + 1), c.y() - 2), QPointF(c.x() + s * (d + 1), c.y() + 2))
			else:
				p.drawLine(QPointF(c.x(), c.y() - d - 1), QPointF(c.x(), c.y() + d + 1))
				for s in (-1, 1):
					p.drawLine(QPointF(c.x() - 2, c.y() + s * (d + 1)), QPointF(c.x() + 2, c.y() + s * (d + 1)))
		p.end()

	def mouseMoveEvent(self, ev):
		k = self.keyat(ev.position().toPoint())
		if k != self.hot:
			self.hot = k
			tip = "Put the other charts back" if k and self.ison(k) else self.TIPS.get(k, "")
			self.setToolTip(tip)
			self.update()

	def leaveEvent(self, ev):
		self.hot = None
		self.update()

	def mousePressEvent(self, ev):
		k = self.keyat(ev.position().toPoint())
		if ev.button() == Qt.MouseButton.LeftButton and k is not None:
			self.host.fillpane(self.slot, k)
		ev.accept()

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

# the keys of the view of its own, sent as navigate (see datanav.navigate)
NAVKEYS = {Qt.Key.Key_Up: "prev", Qt.Key.Key_Down: "next", Qt.Key.Key_Left: "up", Qt.Key.Key_Right: "down",
	Qt.Key.Key_Home: "first", Qt.Key.Key_End: "last", Qt.Key.Key_I: "indicators"}

KEYHELP = (	# the keys of the view of its own (navkeys, enterkey, typedkey), for the ? popup (util/keyhelp.py)
	("↑  ↓", "the previous or the next day or capture"),
	("←", "up: from a day to its week, then to the HTF"),
	("→", "back down: to the week or day it came from"),
	("Home  End", "the first or the last"),
	("I", "hide or show the indicators"),
	("15 m ⏎", "the chart to a time frame typed: 15 m, 1 h, 4 h, 1 d, 1 w (also with the tools at the mouse)"),
	("Return", "multi-TF: the other panes to the crosshair"),
)

SHOWALL = "\0showall"	# the data of Show Indicators in IndMenu, not an indicator's name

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
		on = set(self.win.indfor())
		have = indicators.scripts()
		if have:
			a = self.addAction("Show Indicators")
			a.setCheckable(True)
			a.setChecked(self.win.isindshown())
			a.setData(SHOWALL)
			self.addSeparator()
		for name, _ in have:
			a = self.addAction(name)
			a.setCheckable(True)
			a.setChecked(name in on)
			a.setData(name)
		if have:
			self.addSeparator()
			self.win.addsetactions(self)
			self.win.addnamedsets(self)
			self.addSeparator()
			self.addAction("Reload Indicators", self.win.reloadindicators)
		else:
			a = self.addAction("No indicators: View ▸ Indicators ▸ Import Indicators…")
			a.setEnabled(False)

	def mouseReleaseEvent(self, ev):
		a = self.actionAt(ev.position().toPoint())
		if a is not None and a.isCheckable() and a.isEnabled() and a.data() is not None:	# an indicator, or Show Indicators
			if ev.button() == Qt.MouseButton.LeftButton:
				self.toggle(a)
			elif ev.button() == Qt.MouseButton.RightButton and a.data() != SHOWALL:
				self.settings(a.data())
			return	# open still
		super().mouseReleaseEvent(ev)

	def keyPressEvent(self, ev):
		a = self.activeAction()
		if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space) and a is not None and a.isCheckable() \
				and a.data() is not None:
			self.toggle(a)
			return
		super().keyPressEvent(ev)

	def toggle(self, a):
		"""a clicked: Show Indicators, or one indicator, which shows them
		again if they were hidden"""
		a.setChecked(not a.isChecked())
		if a.data() == SHOWALL:
			self.win.setindshown(a.isChecked())
			return
		self.win.setindicator(a.data(), a.isChecked())
		for b in self.actions():
			if b.data() == SHOWALL:
				b.setChecked(self.win.isindshown())

	def contextMenuEvent(self, ev):
		a = self.actionAt(ev.pos())
		if a is not None and a.isCheckable() and a.data() not in (SHOWALL, None):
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

PENDINGS = {}	# journal dir -> what its windows have not saved yet, one dict they all share (see journalpending)

def journalpending(dir):
	"""the drawings and notes not saved yet of the journal at dir, shared
	by every window on it: drawn in one, they show in the others"""
	key = os.path.realpath(dir)
	return PENDINGS.setdefault(key, {})

def mkchild(path, view, indon):
	"""a window made with New Window (or for a window set, see winsets.py)
	on journal path showing View view, with indicators indon on, not shown
	yet: its image almost all the window, kept in windows while open"""
	w = MainWindow(path, view=view)
	w.indon = list(indon)
	w.child = True
	w.syncact.setVisible(True)
	for panel, a in ((w.left, w.listact), (w.bottom, w.notespanelact)):	# the image almost all the window
		w.showpanel(panel, a, False, keep=False)
	w.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
	windows.append(w)
	w.destroyed.connect(lambda _=None, w=w: windows.remove(w) if w in windows else None)
	w.updatetitle()
	return w

def globalwords(data):
	"""the words of each shape of global drawings data that has some,
	with the day it is first drawn on: [(day, words)]"""
	got = []
	for sh in (data or {}).get("shapes", []):
		w = journal.shapestext([sh])
		t = dataview.firsttime(sh) if w else None
		if t is not None:
			got.append((m15.dayof(t), w))
	return got

class MainWindow(ActionsMixin, DataModeMixin, ChartDrawMixin, LabelsMixin, StudiesMixin, GlobalStudiesMixin, StudyBrowseMixin, BookmarksMixin, HidesMixin, InsetsMixin, PanesMixin, DataNavMixin, CapturesMixin, TradesMixin,
		CaptureListMixin, WinSetsMixin, QMainWindow):
	def __init__(self, path=None, host=None, view=None):
		"""a window on journal path (the last one used without it),
		showing view (a View; without it the one saved at quit); with
		host, a pane of host's multi-TF view (see mkpane) instead"""
		super().__init__()
		if host is not None:
			# never a window, not even for a moment: made native then, macOS
			# keeps it native in its host, and the small repaints of its
			# chart (a line being drawn) don't reach the screen; nor a native
			# menu bar, which would be the host's macOS one, gone with it
			self.setWindowFlags(Qt.WindowType.Widget)
			self.menuBar().setNativeMenuBar(False)
		if news.FETCHED is None:	# the news dates fetched, for every journal
			news.FETCHED = os.path.join(libdir(), news.NEWSFILE)
		if indicators.DIR is None:	# the Pine indicators imported, for every journal
			indicators.setup(os.path.join(libdir(), libfiles.INDDIR), settings)
		self.dataoverlay = None	# what the indicators draw on the data chart
		self.indon = list(indicators.enabled())	# the indicators on in this window (a new one starts with the last chosen)
		self.indhidden = False	# all hidden (Show Indicators off), those on kept (see shownind)
		self.cameup = {}	# a row or capture climbed to (left) and the one it came from, to go back down (see climb)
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
		self.hiding = None		# while the end of a part to hide is picked (see hidestart)
		self.insets = []		# the charts inset on the data chart (see insets.py)
		self.insetpick = None	# the rubber band while the rectangle of one is dragged (see insetstart)
		if view is None and host is None:
			view = savedview()
		self.multitf = view.multi if view else False	# the data view is the multi time frame one (multitf.py)
		self.multiend = None	# the UTC time the panes of the multi-TF view end at
		self.panes = {}			# the multi-TF view: time frame -> the MainWindow of its pane (this one is the m15 one)
		self.host = host		# for a pane, the window it is in
		self.contn = None		# for a pane: the days its continuous chart has each way (see Geom)
		self.alignedkey = None	# the data row the panes were last put at
		self.panning = None		# dragging a zoomed data chart: see pangesture
		self.holding = None		# the mouse held on a candle: see pangesture
		self.redrawn = None		# the chart drawn again once the gesture on it ends (see showdata)

		self.pending = {}		# image name -> its drawing not saved yet (None: no drawings); NOTESPFX+name -> its notes
		self.mkactions()
		self.mkwidgets()
		self.mktoolbar()
		self.mkmenus()
		self.resize(WINSIZE)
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
		feed.newsdone.connect(self.newsread)
		if path is None:
			path = self.startjournal()
		if path:
			self.openjournal(path)
			self.showview(view)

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
		self.datapanel.picked.connect(lambda kind, d, study: self.pickstudy((kind, d), study))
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
		self.view.inputframe = True	# the chart getting the input shows it (Francisco, Jan 1 2027)
		self.view.delkey = lambda: self.delpressed(True)
		self.view.enterkey = lambda: self.syncpanes(self.view.cross)
		self.view.keyhelp = KEYHELP
		self.view.navkeys = NAVKEYS
		self.view.typedkey = self.typedtf
		self.view.dclickzoom = False	# a double tap zooms; double clicks are for the drawings
		self.view.navigate.connect(self.navigate)
		self.view.hint.connect(lambda t: (self.host or self).statusBar().showMessage(t) if t
			else (self.host or self).statusBar().clearMessage())	# a pane's in its window's
		self.view.drawchanged.connect(self.drawchanged)
		self.view.hiddenchanged.connect(self.datahidden)
		self.view.canon = (self.tocanon, self.fromcanon)	# a data chart's undo goes on when it is zoomed
		self.resizetimer = QTimer(self)
		self.resizetimer.setSingleShot(True)
		self.resizetimer.setInterval(250)
		self.resizetimer.timeout.connect(self.viewresized)
		self.view.resizehook = self.viewresizing	# the data chart fills the window once it's done resizing
		self.view.zoomhook = self.datazoom	# zooming a data chart scales its axes, which stay in the window
		self.view.viewport().installEventFilter(self)	# scrolling on the axes of the data charts
		# the gestures of the mouse on a data chart (see util/gesture.py): the
		# parts hidden, its grips, keys and buttons first; then, after the
		# drawings', joining panes and dragging or holding on the plot
		self.view.prestarters = [self.hidehandle, self.gripgesture]
		self.view.poststarters = [self.joingesture, self.pangesture]
		self.view.pressfn = self.panepress
		self.view.hoverfn = self.charthover
		self.view.focusfn = self.panefocus
		self.view.gestureend = self.redrawlater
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
		tb.frontfn = self.tfaction	# the time frame, first in the tools at the mouse
		tb.viewsfn = lambda: [w.view for _, w in self.multiwins()] if self.multion() else [self.view]	# Edit All: every pane
		tb.relookfn = self.relookall	# and every file of the journal
		self.view.infofn = self.drawinginfo	# its study and time frame in its context menu
		self.view.menufn = self.notemenu	# Note for… on a text box
		self.view.formfn = self.drawingform	# Show up to and Drawn at in a drawing's form
		self.toolacts = tb.toolacts
		self.undoact, self.redoact, self.delact = tb.undoact, tb.redoact, tb.delact
		self.copyimgact = tb.copyimgact
		self.looksact = tb.looksact
		self.copyimgact.setText("Copy Image")
		self.copyimgact.setIconText("Copy")
		self.setcolor = tb.setcolor
		tb.backfn = lambda parent: self.indbutton(parent) if self.datamode else None	# last in the tools at the mouse
		tb.addSeparator()
		b = self.indbtn = self.indbutton(tb)
		self.indbtnact = tb.addWidget(b)
		self.indbtnact.setVisible(False)	# in the data view
		return tb

	def indbutton(self, parent):
		"""a button with the Ind menu of this window, for the drawing bar
		and the tools at the mouse"""
		b = QToolButton(parent)
		b.setText("Ind")
		b.setIcon(glyph("ind", self.palette().color(QPalette.ColorRole.ButtonText)))
		b.setToolTip("the indicators shown in this window: click to show or hide them (the menu stays open), "
			"right click one for its settings")
		b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
		b.setMenu(IndMenu(self, b))
		b.setToolButtonStyle(STYLES.get(self.buttonstyle(), STYLES["both"]))
		return b

	def eventFilter(self, obj, ev):
		if hasattr(self, "view") and isValid(self.view) and obj is self.view.viewport():
			t = ev.type()
			if t in (QEvent.Type.MouseMove, QEvent.Type.Leave, QEvent.Type.HoverMove) and self.datamode:
				if not getattr(self, "crosssoon", False):	# once the view has moved its own, once for a burst of moves
					self.crosssoon = True
					QTimer.singleShot(0, self.sendcross)
			if t == QEvent.Type.Leave and self.datamode:
				self.showhot(None)
			if t == QEvent.Type.Resize and self.insets:
				QTimer.singleShot(0, self.placeinsets)	# once the viewport has its size
			# what no gesture took (see util/gesture.py): the menu of the chart,
			# double clicks and the wheel
			if t == QEvent.Type.ContextMenu and self.datamode:
				return self.hidemenu(ev)
			if t == QEvent.Type.MouseButtonDblClick:
				return (self.datamode and self.gripdouble(ev)) or self.dataaxis(ev) or self.syncdouble(ev)
			if t == QEvent.Type.Wheel:
				return self.dataaxis(ev)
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

	def dragEnterEvent(self, ev):
		if self.takesindicators(ev.mimeData()):
			ev.acceptProposedAction()
		elif self.owndrag(ev.mimeData()) is not None:
			ev.ignore()	# from the list, to the calendar only
		elif self.journal is not None and (self.droppedimages(ev) or self.droppeddata(ev)):
			ev.acceptProposedAction()
		else:
			ev.ignore()

	def dragMoveEvent(self, ev):
		self.dragEnterEvent(ev)

	def dropEvent(self, ev):
		if self.takesindicators(ev.mimeData()):
			ev.acceptProposedAction()
			raw = bytes(ev.mimeData().data(INDMIME))
			QTimer.singleShot(0, lambda: self.takeindicators(raw))	# after the drop is over
			return
		data = self.droppeddata(ev) if self.owndrag(ev.mimeData()) is None else []
		if data:
			ev.acceptProposedAction()
			replace = shiftheld()
			QTimer.singleShot(0, lambda: self.importdata(data, replace))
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

	# ---- journals ----
	def saveday(self):
		"""remember the journal, view and day (or week) shown by the main
		window, for savedview"""
		if self.host is not None or self.child or self.journal is None:
			return
		capture, datakey = self.shownkeys(True)
		mode = "data" if self.datamode else "captures"
		what = datakey if self.datamode else capture
		settings().setValue("lastday", "\n".join((self.journal.dir, mode, what)))

	def shownkeys(self, newest):
		"""the capture shown (its name) and the data row (repr of its key,
		"" out of the data view), as a View has them; with newest, LASTDAY
		for the newest one, to show the newest one again"""
		capture = self.current.name if self.current else ""
		if newest and self.shown and self.current is self.shown[-1]:
			capture = LASTDAY
		datakey = ""
		if self.datamode and self.datakey is not None:
			keys = self.datapanel.keys()
			datakey = repr(self.datakey)
			if newest and keys and self.datakey == keys[-1]:
				datakey = LASTDAY
		return capture, datakey

	def showview(self, v):
		"""show View v, if it is for this journal (else the newest day
		stays): the one place a window's view is set when it is made"""
		if self.journal is None or not v.dir or not samepath(v.dir, self.journal.dir):
			return
		if v.pending is not None:	# its maker's, with what it changed for it
			self.pending.clear()
			self.pending.update(v.pending)
		if v.tf is not None:
			self.datatf = v.tf
			self.settfs(None, v.tf)
		self.keeptf = v.tf is not None	# not the time frame of Settings ▸ Data View (see pickdata)
		try:
			self.showviewkey(v)
		finally:
			self.keeptf = False

	def showviewkey(self, v):
		"""the capture or the data row of View v shown (see showview)"""
		if v.capture == LASTDAY:
			self.jump(True)
		elif v.capture:
			self.reveal(self.journal.find(v.capture), force=True)
		if v.mode != "data":
			return
		self.setdatamode(True)
		if v.datakey == LASTDAY:
			self.jump(True)
			return
		for k in self.datapanel.keys():
			if repr(k) == v.datakey:
				self.pickdata(k, force=True)
				return
		self.jump(True)	# a row the data no longer has: its newest

	def childview(self, tf=None):
		"""the View of a New Window made from this one: its journal, view
		and day, in time frame tf (or this one's), never the multi-TF view
		again (one chart), with the drawings not saved yet"""
		multi = self.multion()
		if multi and tf is None:	# the time frame of the pane last used there
			sel = getattr(self, "selected", self)
			tf = (sel if isValid(sel) else self).datatf
		datakey = repr(self.datakey) if self.datamode and self.datakey is not None else ""
		return View(self.journal.dir, "data" if self.datamode else "captures",
			self.current.name if self.current else "", datakey,
			(tf or self.datatf) if self.datamode else None,
			self.multitf and not multi, dict(self.pending))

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

	def saveas(self):
		"""File ▸ Save As…: a copy of the journal, its drawings and notes
		saved first, to use elsewhere; this one stays open"""
		import saveas
		if self.journal is None:
			return
		if not self.savedrawings():
			QMessageBox.warning(self, "Save As", "Some drawings or notes could not be saved: "
				"the copy would not have them.")
			return
		written = saveas.ask(self.journal.dir, self)
		if written:
			self.statusBar().showMessage("Saved " + ", ".join(showpath(p) for p in written), 10000)

	def choosejournal(self):
		start = self.journal.dir if self.journal else (defaultjournals() or [None])[0]
		d = QFileDialog.getExistingDirectory(self, "Open Journal", os.path.dirname(start) if start else tradedir())
		if d:
			self.openjournal(d)

	def fillrecent(self):
		m = self.recentmenu
		m.clear()
		ignore = recentignore()
		paths = [p for p in uniqpaths(recentjournals() + defaultjournals()) if not isignored(p, ignore)]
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
			with busy():
				j = Journal(showpath(path))
		except OSError as e:
			QMessageBox.warning(self, "Open Journal", f"Can't open {showpath(path)}: {e}")
			return
		ondata = self.datamode	# it opens in the view this window was in
		if ondata:	# its captures first, the old journal's view left as it should
			self.setdatamode(False)
		with busy():	# its data and captures read
			if self.watcher.directories():
				self.watcher.removePaths(self.watcher.directories())
			self.journal = j
			self.pending = journalpending(j.dir)
			self.profiles = Profiles(j.dir)
			self.watcher.addPath(j.dir)
			addrecent(j.dir)
			self.current = None
			self.initialgroups()
			self.datapanel.expanded = None	# the last month open
			self.droppanes()
			self.loaddata()
			self.applysearch(keep=False)
			if (ondata or not self.journal.entries) and self.data is not None and len(self.data):
				self.setdatamode(True)	# from the data view, or a journal of data only
			else:
				self.jump(True)
			self.updatetitle()
			self.startocr()
		if self.host is None:
			autofeed.feed().watch(j.dir)
			self.view.setFocus()	# the keys go to the chart (space its tools), not to the list's search box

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
				(e.name not in self.pending and self.journal.readdrawing(e) != self.capturedrawing(e))):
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
			on = self.current is not None and not self.current.htf and self.datafor(self.current) is not None
			for text, drawings, tip in (("Data for Capture", False, ""),
					("Data for Capture with Drawings", True, ", with what is drawn on it")):
				a = m.addAction(text)
				a.setToolTip("a new window with the data of this capture's day or week, "
					"in the time frame and hours it shows" + tip)
				a.setEnabled(on)
				a.triggered.connect(lambda _=False, drawings=drawings: self.capturedata(drawings))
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

	def capturedata(self, drawings=False, here=False):
		"""Data for Capture (the New Window menu, on a capture): a new window
		(or this one, here) with the data view of the capture's day or week
		in the time frame and hours it shows, with drawings what is drawn on
		the capture of a day on its chart, not saved yet; all placed by the
		capture's header and axes, read now by the OCR (what isn't read is
		as in this window). The window is made when they are read
		(capturewindow); the cursor says it is busy until then. The study
		the drawings go to is asked first (see studies.py)"""
		e = self.current
		key = self.datafor(e) if e is not None and not self.datamode else None
		if key is None:
			return
		self.savenotes()
		self.view.commitedit()
		drawn = self.capturedrawing(e) if drawings else None
		study = None
		if key[0] == "d" and drawn and drawn.get("shapes"):
			study = self.askcapturestudy(e, key)
			if study is None:
				return
		path = self.journal.file(e.name)
		self.statusBar().showMessage("Reading the time frame, times and prices of the capture…")
		wait = Busy(self)
		def read(raw, boxes):
			try:
				self.captureheader(e, raw, boxes, wait,
					lambda tf: self.capturewindow(e, key, drawn, raw, boxes, tf, here, study))
			except Exception:	# no window coming: not busy any more
				wait.done()
				raise
		self.ocrread(path, read)

	def todata(self):
		"""Drawings to Data (the button in place of Capture, on a capture):
		the data of its day in this window, in the time frame and hours it
		shows, with what is drawn on it (see capturedata)"""
		self.capturedata(True, here=True)

	def ocrread(self, path, fn):
		"""read the image at path with the OCR, in the background, then call
		fn(raw, boxes) with what was read ([], [] when it couldn't)"""
		from util.ocrworker import OCRWorker
		ocr = OCRWorker("", [(path, path)], self)
		got = []
		def done(raw, boxes):
			if not got:
				got.append(True)
				fn(raw, boxes)
		ocr.read.connect(lambda _, raw, boxes: done(raw, boxes))
		ocr.finished.connect(lambda: done([], []))
		ocr.start()

	def askcapturestudy(self, e, key):
		"""the study the drawings of capture e go to on data row key, asked:
		"" for none, None if cancelled. First offered, a tag of e that is
		the label of a study, else the one used last"""
		import studies
		labels = self.studylabels(key)
		tags = {t.lower() for t in e.tags}
		first = next((x for x in labels if x.lower() in tags), labels[0] if labels else "")
		label = self.asklabel("Drawings to Data", "Study the drawings go to (empty: none):",
			self.studylabels(key, first) + [""], first)
		if label:
			studies.usedstudy(label)
		return label

	def captureheader(self, e, raw, boxes, wait, then):
		"""capturedata, once capture e is read (raw, boxes): its time frame,
		from its title line read again larger when it wasn't there (a lone
		1 often isn't), then then(tf) (None if not read) inside wait (a
		Busy, that ends with it, or another context)"""
		import capture
		import settingswin
		path = self.journal.file(e.name)
		h = QImageReader(path).size().height()
		facts = capture.readfacts(path) or {}
		tf = facts.get("tf") or capture.tfof(raw, boxes, h, settingswin.viewtfs())	# its own, said in it
		strip = capture.tfstrip(raw, boxes, h) if tf is None else None
		if strip is None:
			self.statusBar().clearMessage()
			with wait:
				then(tf)
			return
		x0, y0, x1, y1 = (round(v) for v in strip)
		img = QImage(path).copy(x0, y0, x1 - x0, y1 - y0)
		img = img.scaled(img.width() * capture.STRIPZOOM, img.height() * capture.STRIPZOOM,
			Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
		fd, tmp = tempfile.mkstemp(".png")
		os.close(fd)
		img.save(tmp)
		def read(sraw, _):
			with wait:
				os.remove(tmp)
				self.statusBar().clearMessage()
				then(capture.tfin(sraw, settingswin.viewtfs()))
		self.ocrread(tmp, read)

	def capturewindow(self, e, key, drawn, raw, boxes, tf, here=False, study=""):
		"""the window of capturedata (this one, here) for capture e and data
		row key, in time frame tf (this window's when None), with drawn, the
		drawing of e, by the axes the OCR read in it (raw, with boxes), in
		study (showing it; "": none)"""
		pending = dict(self.pending)
		tf, hours, msg, _ = self.capturemoves(e, key, drawn, raw, boxes, tf, study, pending)
		if here:
			if self.datamode or self.current is not e:	# moved on meanwhile
				return None
			win = self
			self.pending.clear()
			self.pending.update(pending)
			self.datatf = tf
			self.settfs(None, tf)
			keep, self.keeptf = getattr(self, "keeptf", False), True	# not the time frame of Settings ▸ Data View
			self.setdatamode(True)
			self.keeptf = keep
			if self.datakey != key:
				self.pickdata(key, force=True)
		else:
			win = mkchild(self.journal.dir, View(self.journal.dir, "data", e.name, repr(key), tf, False, pending), self.indon)
			win.resize(self.size())
			win.move(self.pos() + QPoint(40, 40))
		if study and win.datakey == key:
			win.pickstudy(key, study)
		if hours is not None and key[0] == "d" and win.datakey == key:
			win.showhours(key, tf, *hours)
		win.show()
		if msg:
			win.statusBar().showMessage(msg, 10000)
		return win

	def capturemoves(self, e, key, drawn, raw, boxes, tf, study, pending):
		"""drawn, the drawing of capture e, put on the chart of data row key
		(a day's) in pending, in study ("": none), by the axes the OCR read
		in it (raw, with boxes), in time frame tf (this window's when None):
		(tf, the hours e shows or None, what was done, the drawings put)"""
		import capture
		import hides
		if tf is None or not self.hasdatatf(tf):
			tf = self.datatf
		low = self.getlow() if m15.needslow(tf) else None
		g = dataview.Geom(self.data, *key, tf, low)
		cut = hides.hidesof(drawn) if key[0] == "d" and g.ok else []	# the parts it has hidden (see addchart)
		size = QImageReader(self.journal.file(e.name)).size()
		xhours, yprice, edge = capture.axesof(raw, boxes, size.width(), size.height(),
			[(g.tx(h["from"]), g.tx(h["to"])) for h in cut if h["hidden"]])
		hours = (xhours(0), xhours(edge)) if xhours is not None else None	# from the left edge to the price axis
		if key[0] != "d" or not drawn or not drawn.get("shapes"):
			return tf, hours, "", 0
		how = ""
		if yprice is not None:
			# TradingView shows the prices as they were then; the data was
			# moved at the changes of contract after the day (see rollover.py)
			shift = self.data.backadjustment(int(m15.daystart([self.data.dayn(key[1])])[0]))
			price = lambda y: yprice(y) + shift
		elif xhours is not None and g.ok:	# no price axis: its candles matched to the data's
			price, _ = capture.bycandles(self.journal.file(e.name), raw, boxes, xhours, g.bars)
			how = ", placed by its candles"
		else:
			price = None
		if xhours is None or price is None or not g.ok:
			return tf, hours, "Couldn't read the times and prices of the capture: its drawings are not on the chart.", 0
		moved = capture.ondata(drawn, xhours, price, g)["shapes"]
		if study:
			moved = [{**sh, "study": study} for sh in moved]
		name = self.drawkey(key, tf)
		own = pending[name] if name in pending else self.data.readdrawing(*key, tf)
		own = dataview.fitted(own, g, tf) or {"version": drawn.get("version", 1), "shapes": [], "space": dataview.TIMEPRICE}
		moved = dataview.keptas({"shapes": moved}, g)["shapes"]	# from the pixels of g to times and prices, as own
		had = hides.hidesof(own)
		more = [{**h, "study": study} if study else h for h in cut]	# hidden on the chart too, in the study
		more = [h for h in more if h not in had]
		pending[name] = dataview.keptas(hides.withhides({**own, "shapes": own["shapes"] + moved}, had + more), g)
		msg = (f"{len(moved)} drawing{'s' if len(moved) != 1 else ''} of the capture put on the chart{how}"
			+ (f", study {study}" if study else "") + ", not saved yet.")
		return tf, hours, msg, len(moved)

	def newwindow(self, tf=None):
		"""another window, on the same journal and image, a bit lower and to
		the right; it can browse it or open another journal. In the data
		view, on the same chart, in time frame tf (or this one's); from the
		multi-TF view, a chart of its own, in the time frame of the pane
		last used there (the one selected). What it shows is childview's"""
		self.savenotes()
		self.view.commitedit()
		w = mkchild(self.journal.dir if self.journal else None, self.childview(tf) if self.journal else View(""),
			self.indon)
		w.resize(self.size())
		w.move(self.pos() + QPoint(40, 40))
		w.syncact.setChecked(w.datamode)	# on the data, synced; on a capture, not
		w.show()
		return w

	def updatenews(self):
		"""fetch the news dates again, and show them in every window"""
		self.statusBar().showMessage("Reading the news calendars…")
		QApplication.processEvents()
		try:
			with busy(), autofeed.locked(False):	# not while another download writes it (tradebar.py, autofeed.py)
				res = news.fetch()
		except BlockingIOError as x:
			self.statusBar().clearMessage()
			QMessageBox.warning(self, "Update News Dates", f"Can't read them now: {x}. Try again in a while.")
			return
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
		tags = (n.names(d) if kind == "d" else list(dict.fromkeys(x for _, _, x in n.inweek(d)))) if n and kind != "h" else []
		if kind == "h":
			tags = ["htf"]
		mv = (self.host or self).__dict__.get("moves", {}).get(d, ()) if kind == "d" else ()
		if mv:	# its conditions, as queries find them (findmoves), with their groups
			import query
			tags = tags + list(mv) + [g for g, ws in query.GROUPS.items() if set(mv) & set(ws)]
		notes = self.data.readnotes(kind, d) if self.data is not None else ""
		words = self.datawords(kind, d) if self.data is not None and kind in ("d", "w") else ""
		return SimpleNamespace(tags=tags, notes=notes, drawtext=words)

	def datawords(self, kind, d):
		"""the words drawn on the charts of day or week d, as the search
		sees them: the text boxes and labels of its drawings in every time
		frame, and of the global ones first drawn on its days, saved or not"""
		words = self.digests((kind, d), journal.drawtext)
		days = {d} if kind == "d" else set(self.data.daysof(d))
		for k in {dataview.weekkey(d), self.globalmonth(d)}:
			for byday in self.digests(k, globalwords):
				words += [w for x, w in byday if x in days]
		return " ".join(w for w in words if w)

	def digests(self, k, fn):
		"""fn of each drawing of the charts of key k (kind, date), one a
		time frame, as kept now: pending or saved (see Data.digest)"""
		pfx = f"{DRAWPFX}{k[0]}:{k[1].isoformat()}:"
		got = [fn(v) for n, v in self.pending.items() if n.startswith(pfx)]
		return got + [self.data.digest(*k, t, fn) for t in self.data.drawntfs(*k) if pfx + str(t) not in self.pending]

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
		"""the other windows shown that move with this one, on the same journal"""
		if not self.insync() or self.journal is None:
			return []
		return [w for w in QApplication.topLevelWidgets() if isinstance(w, MainWindow) and w is not self
			and isValid(w) and w.isVisible()	# not one closed, to be deleted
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
		if e is None or e.htf:
			return None
		return ("w", e.weekmonday()) if e.week else ("d", e.day)

	def moved(self):
		"""this window went to another day or week: the synced ones too, and
		the panes of the multi-TF view"""
		global following
		if self.host is not None:
			return
		again, self.dayagain = getattr(self, "dayagain", False), False
		if self.datamode and self.datakey is not None and self.datakey[0] == "h":	# all the data: one chart, not synced
			if self.multion():
				self.offforhtf = True	# the panes back when a day or week is picked
				self.showgrid(False)
			return
		if getattr(self, "offforhtf", False):
			self.offforhtf = False
			if self.datamode and self.multitf and not self.multion():
				self.showgrid(True)	# back from all the data
				return
		if self.multion() and self.datakey is not None and (self.datakey != self.alignedkey or again):
			key = self.datakey if self.datakey[0] == "d" else self.dayrow()
			self.multiweek = self.datakey[1] if self.datakey[0] == "w" else None	# the whole week in m15 and h4
			if key is not None:
				self.alignpanes(key, self.multiendof(key), True)
		if following or not self.isVisible():	# a window being made doesn't move the others
			return
		k = self.shownkey()
		if self.datamode and k == getattr(self, "followedkey", None):
			return	# moved on the same day or week: they follow its time (see followtime)
		self.followedkey = k
		group = self.syncgroup()
		if k is None or not group:
			return
		following = True
		try:
			for w in group:
				w.follow(*k, self.viewhours())
		finally:
			following = False

	def follow(self, kind, d, at=None):
		"""go to day or week d as another window did, staying on days or
		weeks as this one shows them; at, the time (see Geom.when) in the
		middle of that one: a continuous chart keeps its place and scales,
		moved only to show at when it doesn't (see carryview)"""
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
			if to is None or to not in keys:
				return
			if at is not None and self.carryview(to, at):
				return
			if to != self.datakey:
				self.pickdata(to)
			return
		if self.journal is None:
			return
		week = mine is not None and mine[0] == "w" or kind == "w"
		if mine == (("w", monday) if week else ("d", d)):
			return
		if week:
			e = next((x for x in self.journal.entries if x.week and x.weekmonday() == monday), None)
		else:
			e = next((x for x in self.journal.entries if not x.week and not x.htf and x.day == d), None)
		if e is not None:
			self.reveal(e)

	def sendcross(self):
		"""the crosshair of this data chart on those of the synced windows
		(and of the panes of their multi-TF views), at the same time and price"""
		self.crosssoon = False
		g = self.datageom
		p = self.view.cross if self.datamode and g is not None else None
		at = g.when(p.x(), p.y()) if p is not None else None
		host = self.host or self
		if host.multion():	# its time in the title
			host.crossat = at[0] if at is not None else None
			host.multititles()
		synced = self.syncgroup()
		wins = synced + [p for w in synced for p in w.peers()] + self.peers()	# with the panes of their multi-TF views
		group = [w for w in dict.fromkeys(wins) if w is not self and w.datamode and w.datageom is not None and w.view.hasimage()]
		if not group:
			return
		for w in group:
			q = w.datageom.where(*at) if at is not None else None
			w.view.setcross(QPointF(*q) if q is not None else None)

	def about(self):
		QMessageBox.about(self, "About DayJournal",
			"<b>DayJournal</b><p>Browse the day and week chart snapshots of a journal, "
			"search them by the words read from each image, and keep notes for each one.</p>"
			f"<p>Version {VERSION}</p>")

	def showEvent(self, ev):
		super().showEvent(ev)
		self.startdata()	# the data chart, at the window's size at last

	def closeEvent(self, ev):
		self.savenotes()
		if not self.keepdrawings("quitting"):
			ev.ignore()
			return
		self.saveday()
		if self.host is None and not self.child:
			self.savelastwinset()
		self.stopocr()
		self.savecache()
		super().closeEvent(ev)
