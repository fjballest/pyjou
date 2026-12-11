#
# DayJournal ▸ Settings… (File ▸ Settings… out of macOS): the settings that
# apply to every window and journal, in one place: how the candles are
# drawn, the toolbar, the captures, the roadbook of Import Operations and
# the folders of the indicators; and those of the journal of the window,
# kept in it (jconf.py): its name, symbols and whether its m1 candles are
# downloaded from TradingView by themselves, and whether those downloads
# and the news dates' are made in the background, DayJournal staying with
# an icon in the menu bar when its windows are closed (bgfeed.py). Each change applies at once.
#
import os

from PySide6.QtWidgets import (
	QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
	QLineEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget
)

WICKKEY = "wickwidth"
WICKDEFAULT = 3

def settings():
	from mainwin import settings
	return settings()

def wickwidth():
	"""the width of the wicks of the candles set, 3 pixels by default"""
	try:
		return max(1, min(8, int(settings().value(WICKKEY, WICKDEFAULT))))
	except (TypeError, ValueError):
		return WICKDEFAULT

def apply():
	"""the settings that are module values, as they are set"""
	import dataview
	dataview.WICK = float(wickwidth())

class SettingsDialog(QDialog):
	def __init__(self, win):
		super().__init__(win)
		self.win = win
		self.setWindowTitle("DayJournal Settings")
		top = QVBoxLayout(self)

		charts = QGroupBox("Charts")
		f = QFormLayout(charts)
		self.wick = QSpinBox()
		self.wick.setRange(1, 8)
		self.wick.setSuffix(" px")
		self.wick.setValue(wickwidth())
		self.wick.setToolTip("the width of the wicks of the candles of the data charts (3 by default)")
		self.wick.valueChanged.connect(self.setwick)
		f.addRow("Candle wicks:", self.wick)
		top.addWidget(charts)

		look = QGroupBox("Toolbar")
		f = QFormLayout(look)
		self.style = QComboBox()
		for st, text in (("both", "Icons and Text"), ("icons", "Icons Only"), ("text", "Text Only")):
			self.style.addItem(text, st)
		self.style.setCurrentIndex(max(0, self.style.findData(win.buttonstyle())))
		self.style.currentIndexChanged.connect(lambda _: win.setbuttonstyle(self.style.currentData(), save=True))
		f.addRow("Buttons:", self.style)
		top.addWidget(look)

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
		top.addWidget(caps)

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
		top.addWidget(ops)

		ind = QGroupBox("Indicators")
		f = QHBoxLayout(ind)
		f.addWidget(QLabel("The folders the indicators are taken from"))
		folders = QPushButton("Indicator Folders…")
		folders.clicked.connect(self.indicatorfolders)
		f.addWidget(folders)
		top.addWidget(ind)

		dl = QGroupBox("Downloads")
		f = QVBoxLayout(dl)
		import autofeed
		self.bg = QCheckBox("Download m1 data and news dates in the background, from an icon in the menu bar")
		self.bg.setToolTip("DayJournal stays running when its windows are closed, with an icon in the menu bar, "
			"and downloads the m1 of the recent journals set to download by themselves every hour, and the news "
			"dates before those known run out; the icon's menu opens a window or RoadBook, downloads now and "
			"quits DayJournal (as File ▸ Quit, which then stops the downloads too)")
		self.bg.setChecked(autofeed.background())
		self.bg.toggled.connect(self.setbackground)
		f.addWidget(self.bg)
		top.addWidget(dl)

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
		top.addWidget(self.jgroup)
		self.showjournal()

		bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
		bb.rejected.connect(self.close)
		top.addWidget(bb)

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

	def setbackground(self, on):
		"""Download in the background: the menu bar's icon and its timer,
		or none and the open journals downloaded as they were"""
		import autofeed
		import bgfeed
		import mainwin
		from PySide6.QtWidgets import QApplication
		settings().setValue(autofeed.BGKEY, bool(on))
		settings().sync()
		if not autofeed.ENABLED:	# the tests
			return
		if on:
			bgfeed.start(QApplication.instance(), mainwin.bgrequest, mainwin.quitall)
			return
		bgfeed.stop(QApplication.instance())
		from mainwin import MainWindow
		for w in QApplication.topLevelWidgets():
			if isinstance(w, MainWindow) and w.host is None and w.journal is not None:
				autofeed.feed().watch(w.journal.dir, force=True)

	def setwick(self, v):
		settings().setValue(WICKKEY, int(v))
		apply()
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

	def indicatorfolders(self):
		import indicators
		if indicators.foldersdialog(self.win):
			self.win.indicatorschanged()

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
