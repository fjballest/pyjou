#
# DayJournal ▸ Settings… (File ▸ Settings… out of macOS): the settings that
# apply to every window and journal, in one place: how the candles are
# drawn (colors, borders, wicks) and the frame around them, the toolbar,
# the captures, the journal names Open Recent hides, the roadbook of Import Operations and the indicators
# (their folders, text size and bars run on); and those of the journal of
# the window,
# kept in it (jconf.py): its name, symbols and whether its m1 candles are
# downloaded from TradingView by themselves, and whether DayJournal
# downloads them and the news dates itself, else TradeBar, the app in the
# menu bar, does (autofeed.here, tradebar.py). Each change applies at once.
# Advanced edits the text files of settings for every journal (libfiles.py):
# the thresholds of the conditions of queries and the aliases of searches.
#
import os

from PySide6.QtCore import QTime
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
	QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
	QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QSpinBox, QTimeEdit, QVBoxLayout, QWidget
)

import dataview
from util.upath import IGNOREDEFAULT
import m15

# the look of the candles of the data charts, and the frame around them:
# (setting, value of dataview, label, kind, tooltip); their defaults are
# dataview's values, as it starts
CANDLELOOK = (
	("upcolor", "UP", "Up candles:", "color", "the color of the bodies of the candles going up"),
	("downcolor", "DOWN", "Down candles:", "color", "the color of the bodies of the candles going down"),
	("edgecolor", "EDGECOLOR", "Borders:", "color", "the color of the borders of the candles' bodies"),
	("wickcolor", "WICKCOLOR", "Wicks:", "color", "the color of the candles' wicks"),
	("edgewidth", "EDGE", "Border width:", (0, 4), "the width of the borders of the bodies, 0 for none (1 by default)"),
	("wickwidth", "WICK", "Wick width:", (1, 8), "the width of the wicks of the candles (3 by default)"),
	("chartframe", "FRAME", "Frame around the chart", "check", "a thin black line around the area of the candles, "
		"to see where its edges are: a scroll near the left or right one scales the prices, near the top or bottom the times"),
)
LOOKDEFAULTS = {attr: getattr(dataview, attr) for _, attr, *_ in CANDLELOOK}
WICKKEY = "wickwidth"

def settings():
	from mainwin import settings
	return settings()

def lookvalue(key):
	"""the value of setting key of CANDLELOOK, as set or its default: a
	color name, a width in pixels or a bool"""
	_, attr, _, kind, _ = next(r for r in CANDLELOOK if r[0] == key)
	default = LOOKDEFAULTS[attr]
	v = settings().value(key, None)
	if kind == "color":
		return v if v is not None and QColor(v).isValid() else QColor(default).name()
	if kind == "check":
		return default if v is None else v not in (False, "false", "0", 0)
	try:
		return max(kind[0], min(kind[1], int(v if v is not None else default)))
	except (TypeError, ValueError):
		return int(default)

KEEPCANDLES = "keepcandles"

def keepcandles():
	"""whether a change of time frame keeps the candles as wide as they
	were (the times shown change), else the times shown (the candles get
	narrower or wider); on by default"""
	return settings().value(KEEPCANDLES, True) not in (False, "false", "0", 0)

CROSSCANDLE = "crosscandle"

def crosscandle():
	"""whether the crosshair's vertical goes to the middle of the candle
	under the mouse (else it is where the mouse is); off by default"""
	return settings().value(CROSSCANDLE, False) not in (False, "false", "0", 0)

# the data view: the time frame a day or a week is first shown in, and
# the hours of a day shown (from midnight; under 0, the day before)
TFKEYS = {"d": "daytf", "w": "weektf"}
TFDEFAULTS = {"d": 5, "w": 15}
DAYFROM, DAYTO = "dayfrom", "dayto"

def viewtfs():
	"""the time frames a day or week can be first shown in: under D"""
	return [t for t in m15.TFS if t < m15.DAILY]

def defaulttf(kind, s=None):
	"""the time frame a day ("d") or week ("w") is shown in when picked
	coming from the other: m5 for days and m15 for weeks by default; read
	from settings s when given (TradeBar's, which has no mainwin)"""
	try:
		tf = int((s or settings()).value(TFKEYS[kind], TFDEFAULTS[kind]))
	except (TypeError, ValueError):
		tf = TFDEFAULTS[kind]
	return tf if tf in viewtfs() else TFDEFAULTS[kind]

def daywindow():
	"""the hours (from midnight, under 0 the day before) a day is shown
	from and to: within its trading day, 18:00 the day before to 17:00,
	all of it by default or when set wrong"""
	try:
		a = float(settings().value(DAYFROM, m15.DAYSTART))
		b = float(settings().value(DAYTO, m15.DAYEND))
	except (TypeError, ValueError):
		return m15.DAYSTART, m15.DAYEND
	a, b = max(a, m15.DAYSTART), min(b, m15.DAYEND)
	if a >= b:
		return m15.DAYSTART, m15.DAYEND
	return a, b

# the pixels of the text of size "normal" of the indicators (pine.draw.NORMAL)
TEXTKEY, TEXTRANGE, TEXTDEFAULT = "indtextsize", (8, 24), 12

def indtextsize(s=None):
	"""the pixels of the indicators' normal text, as set (12 by default);
	read from settings s when given (TradeBar's, which has no mainwin)"""
	try:
		n = int((s or settings()).value(TEXTKEY, TEXTDEFAULT))
	except (TypeError, ValueError):
		return TEXTDEFAULT
	return max(TEXTRANGE[0], min(TEXTRANGE[1], n))

def wickwidth():
	"""the width of the wicks of the candles set, 3 pixels by default"""
	return lookvalue(WICKKEY)

def apply():
	"""the settings that are module values, as they are set"""
	for key, attr, _, kind, _ in CANDLELOOK:
		v = lookvalue(key)
		if kind == "color":
			v = QColor(v)
		elif kind != "check":
			v = float(v)
		setattr(dataview, attr, v)
	from pine import draw
	draw.NORMAL = indtextsize()

class SettingsDialog(QDialog):
	def __init__(self, win):
		super().__init__(win)
		self.win = win
		self.setWindowTitle("DayJournal Settings")
		top = QVBoxLayout(self)
		cols = QHBoxLayout()	# two columns: the charts' look, the rest; short enough for a laptop's screen
		left, right = QVBoxLayout(), QVBoxLayout()
		cols.addLayout(left)
		cols.addLayout(right)
		top.addLayout(cols)

		charts = QGroupBox("Charts")
		f = QFormLayout(charts)
		from util.viewer import ColorButton
		self.look = {}	# the widget of each setting of CANDLELOOK
		for key, _, label, kind, tip in CANDLELOOK:
			v = lookvalue(key)
			if kind == "color":
				w = ColorButton(v, label.rstrip(":"), self)
				w.setAutoDefault(False)
				w.picked.connect(lambda key=key, w=w: self.setlook(key, QColor(w.color).name()))
			elif kind == "check":
				w = QCheckBox(label)
				w.setChecked(v)
				w.toggled.connect(lambda on, key=key: self.setlook(key, bool(on)))
			else:
				w = QSpinBox()
				w.setRange(*kind)
				w.setSuffix(" px")
				w.setValue(v)
				w.valueChanged.connect(lambda n, key=key: self.setlook(key, int(n)))
			w.setToolTip(tip)
			if kind == "check":
				f.addRow(w)
			else:
				f.addRow(label, w)
			self.look[key] = w
		self.wick = self.look[WICKKEY]
		reset = QPushButton("Default Look")
		reset.setAutoDefault(False)
		reset.setToolTip("the candles and the frame as they come")
		reset.clicked.connect(self.resetlook)
		f.addRow(reset)
		self.keep = QCheckBox("Keep the candles' width when the time frame changes")
		self.keep.setToolTip("on a chart under D (and the panes of the multi-TF view), a change of time frame "
			"shows its candles as wide as they were, ending where the chart ended (m15 to m1 shows 15 times less "
			"time); off, it shows the same times, the candles narrower or wider")
		self.keep.setChecked(keepcandles())
		self.keep.toggled.connect(lambda on: settings().setValue(KEEPCANDLES, bool(on)))
		f.addRow(self.keep)
		self.crosscandle = QCheckBox("Crosshair on the middle of the candle")
		self.crosscandle.setToolTip("the vertical line of the crosshair goes to the middle of the candle under "
			"the mouse, on the chart the mouse is on; off, it is where the mouse is")
		self.crosscandle.setChecked(crosscandle())
		self.crosscandle.toggled.connect(lambda on: settings().setValue(CROSSCANDLE, bool(on)))
		f.addRow(self.crosscandle)
		left.addWidget(charts)

		look = QGroupBox("Toolbar")
		f = QFormLayout(look)
		self.style = QComboBox()
		for st, text in (("both", "Icons and Text"), ("icons", "Icons Only"), ("text", "Text Only")):
			self.style.addItem(text, st)
		self.style.setCurrentIndex(max(0, self.style.findData(win.buttonstyle())))
		self.style.currentIndexChanged.connect(lambda _: win.setbuttonstyle(self.style.currentData(), save=True))
		f.addRow("Buttons:", self.style)
		left.addWidget(look)

		caps = QGroupBox("Captures")
		f = QVBoxLayout(caps)
		self.trash = QCheckBox("Move dropped captures to the Trash once copied")
		from mainwin import trashdropped
		self.trash.setChecked(trashdropped())
		self.trash.toggled.connect(lambda on: settings().setValue("trashdropped", on))
		f.addWidget(self.trash)
		self.ask = QCheckBox("Ask before deleting a capture")
		self.ask.setChecked(settings().value("askdelete", True) not in (False, "false"))
		self.ask.toggled.connect(lambda on: settings().setValue("askdelete", on))
		f.addWidget(self.ask)
		left.addWidget(caps)

		rec = QGroupBox("Open Recent")
		f = QFormLayout(rec)
		from mainwin import RECENTIGNORE, recentignore
		self.ignore = QLineEdit(", ".join(recentignore()))
		self.ignore.setToolTip("journals whose folder name matches one of these patterns, separated by commas "
			"(* any text, ? one character, [0-9] a digit; case ignored), are left out of Open Recent; "
			"empty, none is")
		self.ignore.editingFinished.connect(lambda: settings().setValue(RECENTIGNORE, self.ignore.text().strip()))
		f.addRow("Hide names:", self.ignore)
		reset = QPushButton("Default Names")
		reset.setAutoDefault(False)
		reset.setToolTip("hide backups, temporary journals and copies saved before a change: " + IGNOREDEFAULT)
		reset.clicked.connect(self.resetignore)
		f.addRow(reset)
		left.addWidget(rec)

		dv = QGroupBox("Data View")
		f = QFormLayout(dv)
		self.tfs = {}	# the combo of the time frame of days and of weeks
		for kind, label, tip in (("d", "Days in:", "the time frame a day is shown in when picked from a week or a capture"),
				("w", "Weeks in:", "the time frame a week is shown in when picked from a day or a capture; "
					"in m15 or less, it is shown from its start")):
			c = QComboBox()
			for t in viewtfs():
				c.addItem(m15.tfname(t), t)
			c.setCurrentIndex(max(0, c.findData(defaulttf(kind))))
			c.setToolTip(tip)
			c.currentIndexChanged.connect(lambda _, kind=kind, c=c: settings().setValue(TFKEYS[kind], c.currentData()))
			f.addRow(label, c)
			self.tfs[kind] = c
		a, b = daywindow()
		self.dayfrom, self.dayto = QTimeEdit(), QTimeEdit()
		self.daybefore = QCheckBox("the day before")
		for w, h in ((self.dayfrom, a % 24), (self.dayto, b)):
			w.setDisplayFormat("HH:mm")
			w.setTime(QTime(int(h), round(h % 1 * 60)))
			w.timeChanged.connect(self.setdaywindow)
		self.daybefore.setChecked(a < 0)
		self.daybefore.toggled.connect(self.setdaywindow)
		tip = ("the hours a day is shown, New York time: from the day before (18:00 at the earliest, "
			"when its trading day starts) up to 17:00; scrolling shows the rest of it")
		row = QHBoxLayout()
		row.setContentsMargins(0, 0, 0, 0)
		for w in (self.dayfrom, self.daybefore, QLabel("to"), self.dayto):
			w.setToolTip(tip)
			row.addWidget(w)
		row.addStretch()
		w = QWidget()
		w.setLayout(row)
		f.addRow("Days from:", w)
		right.addWidget(dv)

		ops = QGroupBox("Import Operations")
		f = QFormLayout(ops)
		row = QHBoxLayout()
		self.rblabel = QLabel("")
		row.addWidget(self.rblabel, 1)
		change = QPushButton("Change…")
		change.clicked.connect(self.changeroadbook)
		row.addWidget(change)
		w = QWidget()
		w.setLayout(row)
		f.addRow("Roadbook:", w)
		self.showroadbook()
		right.addWidget(ops)

		ind = QGroupBox("Indicators")
		f = QFormLayout(ind)
		folders = QPushButton("Indicator Folders…")
		folders.setAutoDefault(False)
		folders.setToolTip("the folders the indicators are taken from")
		folders.clicked.connect(self.indicatorfolders)
		f.addRow(folders)
		import indicators
		self.textsize = QSpinBox()
		self.textsize.setRange(*TEXTRANGE)
		self.textsize.setSuffix(" px")
		self.textsize.setValue(indtextsize())
		self.textsize.setToolTip("the size of the indicators' text of size normal; "
			"the other sizes (tiny, small, large, huge) go with it")
		self.textsize.valueChanged.connect(self.settextsize)
		f.addRow("Normal text:", self.textsize)
		self.bars, self.longbars = QSpinBox(), QSpinBox()
		for w, n in ((self.bars, indicators.nbars()), (self.longbars, indicators.barsset(indicators.LONGBARSKEY, indicators.LONGBARS))):
			w.setRange(*indicators.BARSRANGE)
			w.setSingleStep(1000)
			w.setKeyboardTracking(False)	# typed: run once, when done
			w.setValue(n)
			w.valueChanged.connect(self.setbars)
		self.bars.setToolTip("how many candles of the chart the indicators run on, up to the last one shown, "
			"as TradingView loads by plan (Basic 5000, Premium 20000): fewer is faster, "
			"more finds older levels")
		f.addRow("Bars run on:", self.bars)
		self.longnames = QLineEdit(", ".join(indicators.longnames()))
		self.longnames.setToolTip("the indicators run on more bars than the others, by name, "
			"as those drawing the gaps of weeks ago (NDOGs, NWOGs)")
		self.longnames.editingFinished.connect(self.setbars)
		self.longbars.setToolTip("how many candles of the chart those indicators run on")
		row = QHBoxLayout()
		row.setContentsMargins(0, 0, 0, 0)
		row.addWidget(self.longnames, 1)
		row.addWidget(QLabel("on"))
		row.addWidget(self.longbars)
		w = QWidget()
		w.setLayout(row)
		f.addRow("More for:", w)
		self.usecache = QCheckBox("Use indicator cache")
		self.usecache.setChecked(indicators.usecache())
		self.usecache.setToolTip("keep the runs of the indicators in the journal (its indcache folder), "
			"so a chart seen before shows them at once; off, they are always run")
		self.usecache.toggled.connect(indicators.setusecache)
		f.addRow(self.usecache)
		right.addWidget(ind)

		dl = QGroupBox("Downloads")
		f = QVBoxLayout(dl)
		import autofeed
		self.here = QCheckBox("DayJournal downloads the m1 data and news dates itself")
		self.here.setToolTip("On, DayJournal downloads the m1 of the journals open and set to download by "
			"themselves, when opened and every hour, and the news dates before those known run out. "
			"Off (the default), TradeBar, the app in the menu bar, does it for the recent journals, also "
			"with DayJournal closed, and DayJournal starts it when it opens")
		self.here.setChecked(autofeed.here())
		self.here.toggled.connect(self.sethere)
		f.addWidget(self.here)
		right.addWidget(dl)

		self.jgroup = QGroupBox("Journal")
		f = QFormLayout(self.jgroup)
		self.jname, self.jsymbol, self.jtv = QLineEdit(), QLineEdit(), QLineEdit()
		self.jname.setToolTip("the name of the journal, as NQ for the Micro E-mini Nasdaq 100")
		self.jsymbol.setToolTip("the symbol its data files are named after (MNQ), when it has none yet")
		self.jtv.setToolTip("where its m1 candles come from on TradingView: EXCHANGE:SYMBOL, 1! for the continuous future")
		f.addRow("Name:", self.jname)
		f.addRow("Data symbol:", self.jsymbol)
		f.addRow("TradingView symbol:", self.jtv)
		self.jauto = QCheckBox("Download its m1 from TradingView by itself, at the start and every hour")
		f.addRow(self.jauto)
		for w, k in ((self.jname, "name"), (self.jsymbol, "symbol"), (self.jtv, "tvsymbol")):
			w.editingFinished.connect(lambda w=w, k=k: self.setjournal(k, w.text().strip() if k == "name" else w.text().strip().upper()))
		self.jauto.toggled.connect(lambda on: self.setjournal("auto", on))
		right.addWidget(self.jgroup)
		self.showjournal()

		adv = QGroupBox("Advanced")
		f = QHBoxLayout(adv)
		for text, tip, edit in (
			("Conditions…", "the thresholds of the conditions of queries: trend, consolidation, "
				"reversal, chopping, trending away, big trends", editconditions),
			("Aliases…", "the words a search word also finds, like news: NFP, PPI, CPI", editaliases)):
			b = QPushButton(text)
			b.setAutoDefault(False)
			b.setToolTip(tip + ", for every journal")
			b.clicked.connect(lambda _=False, edit=edit: edit(self.win))
			f.addWidget(b)
		f.addStretch()
		right.addWidget(adv)

		left.addStretch()
		right.addStretch()
		bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
		bb.rejected.connect(self.close)
		top.addWidget(bb)

	def resetignore(self):
		"""Default Names: Open Recent hides the names of IGNOREDEFAULT again"""
		from mainwin import RECENTIGNORE
		settings().remove(RECENTIGNORE)
		self.ignore.setText(IGNOREDEFAULT)

	def showjournal(self):
		"""the settings of the window's journal"""
		from mainwin import journalconf
		j = self.win.journal
		self.jgroup.setEnabled(j is not None)
		if j is None:
			self.jgroup.setTitle("Journal (none open)")
			return
		import os
		self.jgroup.setTitle(f"Journal {os.path.basename(j.dir)}")
		c = journalconf(j.dir)
		for w, v in ((self.jname, c["name"]), (self.jsymbol, c["symbol"]), (self.jtv, c["tvsymbol"])):
			w.setText(v or "")
		self.jsymbol.setReadOnly(self.win.data is not None and bool(self.win.data.symbol))	# named after its files
		self.jauto.blockSignals(True)
		self.jauto.setChecked(bool(c["auto"]))
		self.jauto.blockSignals(False)

	def setjournal(self, key, value):
		import autofeed
		import jconf
		from mainwin import journalconf
		j = self.win.journal
		if j is None or (key != "auto" and not value):
			return self.showjournal()
		c = journalconf(j.dir)
		if c.get(key) == value and jconf.read(j.dir):
			return
		c[key] = value
		try:
			jconf.save(j.dir, c)
		except OSError as x:
			self.win.statusBar().showMessage(f"Can't keep the settings of the journal: {x}", 5000)
			return
		if c["auto"] and key in ("auto", "tvsymbol"):
			autofeed.feed().watch(j.dir, force=True)

	def sethere(self, on):
		"""DayJournal downloads itself: the journals open now and every
		hour; off, TradeBar started to do it"""
		import autofeed
		import tradebar
		from PySide6.QtWidgets import QApplication
		settings().setValue(autofeed.HEREKEY, bool(on))
		settings().sync()
		if not autofeed.ENABLED:	# the tests
			return
		if not on:
			tradebar.ensure()
			return
		from mainwin import MainWindow
		for w in QApplication.topLevelWidgets():
			if isinstance(w, MainWindow) and w.host is None and w.journal is not None:
				autofeed.feed().watch(w.journal.dir, force=True)

	def setdaywindow(self):
		"""the hours a day is shown as set in the dialog, the charts drawn
		again with them; shown back as kept, within the trading day"""
		hours = lambda t: t.hour() + t.minute() / 60
		a = hours(self.dayfrom.time()) - (24 if self.daybefore.isChecked() else 0)
		settings().setValue(DAYFROM, a)
		settings().setValue(DAYTO, hours(self.dayto.time()))
		self.win.redrawall()

	def setlook(self, key, v):
		"""setting key of CANDLELOOK to v, the charts drawn again with it"""
		settings().setValue(key, v)
		apply()
		self.win.redrawall()

	def resetlook(self):
		"""the look of the candles back to its defaults"""
		for key, *_ in CANDLELOOK:
			settings().remove(key)
		apply()
		for key, _, _, kind, _ in CANDLELOOK:
			w, v = self.look[key], lookvalue(key)
			w.blockSignals(True)
			if kind == "color":
				w.setcolor(v)
			elif kind == "check":
				w.setChecked(v)
			else:
				w.setValue(v)
			w.blockSignals(False)
		self.win.redrawall()

	def showroadbook(self):
		import opswin
		rb = opswin.roadbook()
		from util.upath import showpath
		self.rblabel.setText(showpath(rb) if rb else "RoadBook's own")
		self.rblabel.setToolTip("where the trades sent from Import Operations go")

	def changeroadbook(self):
		import opswin
		d = QFileDialog.getExistingDirectory(self, "Roadbook to add the trades to", opswin.roadbook() or os.path.expanduser("~"))
		if d:
			settings().setValue(opswin.RBKEY, d)
			self.showroadbook()
			ow = getattr(self.win, "opswin", None)
			if ow is not None:
				try:
					ow.setroadbook(d)
				except RuntimeError:	# closed
					pass

	def settextsize(self, n):
		settings().setValue(TEXTKEY, int(n))
		apply()
		self.win.redrawall()

	def setbars(self):
		"""the bars the indicators run on as set in the dialog, the charts drawn again with them"""
		import indicators
		names = [n.strip() for n in self.longnames.text().split(",") if n.strip()]
		if (self.bars.value(), names, self.longbars.value()) == (indicators.nbars(), indicators.longnames(),
				indicators.barsset(indicators.LONGBARSKEY, indicators.LONGBARS)):
			return
		indicators.setnbars(self.bars.value(), names, self.longbars.value())
		self.win.indicatorschanged()

	def indicatorfolders(self):
		import indicators
		if indicators.foldersdialog(self.win):
			self.win.indicatorschanged()

def edittext(parent, title, help, text, placeholder, save):
	"""a dialog editing text, help above it; Save calls save(text), which
	keeps it and returns the numbers of the lines it ignored. Whether it
	was saved. The dialog is parent.textdlg while it is open (the tests)"""
	dlg = QDialog(parent)
	dlg.setWindowTitle(title)
	l = QVBoxLayout(dlg)
	h = QLabel(help)
	h.setWordWrap(True)
	l.addWidget(h)
	ed = QPlainTextEdit(text)
	ed.setPlaceholderText(placeholder)
	ed.setMinimumSize(520, 320)
	l.addWidget(ed)
	bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
	bb.accepted.connect(dlg.accept)
	bb.rejected.connect(dlg.reject)
	l.addWidget(bb)
	parent.textdlg = dlg
	if dlg.exec() != QDialog.DialogCode.Accepted:
		return False
	try:
		bad = save(ed.toPlainText())
	except OSError as x:
		QMessageBox.warning(parent, title, f"DayJournal: can't save {title.lower()}: {x}")
		return False
	if bad:
		lines = ", ".join(str(n) for n in bad)
		what = f"Lines {lines} were" if len(bad) > 1 else f"Line {lines} was"
		QMessageBox.information(parent, title, f"{what} ignored: {placeholder} is how they go.")
	return True

def editaliases(win):
	"""edit the aliases of the words searched, the same for every journal;
	the windows search with them at once"""
	import libfiles
	from mainwin import ALIASHELP, MainWindow
	from search import parsealiases
	from PySide6.QtWidgets import QApplication

	def save(text):
		libfiles.write(libfiles.ALIASFILE, text)
		return parsealiases(text)[1]
	if not edittext(win, "Aliases", ALIASHELP, libfiles.read(libfiles.ALIASFILE), "news: NFP, PPI, CPI", save):
		return
	for w in QApplication.topLevelWidgets():
		if isinstance(w, MainWindow):
			w.aliaseschanged()

def editconditions(win):
	"""edit the thresholds of the conditions of queries, the same for
	every journal; the next query (and the days' conditions) use them"""
	import libfiles
	import query

	def save(text):
		libfiles.write(libfiles.CONDFILE, text)
		return query.parseconditions(text)[1]
	help = ("The thresholds of the conditions queries find in periods (View ▸ Queries), "
		"explained in the # lines. Removing a line uses its default; removing them all, every default.")
	edittext(win, "Conditions", help, query.conditionstext(), "awaypull = 0.3", save)

def show(win):
	"""the settings window of win, made once"""
	dlg = getattr(win, "settingsdlg", None)
	if dlg is None:
		dlg = win.settingsdlg = SettingsDialog(win)
	else:
		dlg.showjournal()	# another may be open now
	dlg.show()
	dlg.raise_()
	dlg.activateWindow()
	return dlg
