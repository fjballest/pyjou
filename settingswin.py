#
# DayJournal ▸ Settings… (File ▸ Settings… out of macOS): the settings that
# apply to every window and journal, in one place: how the candles are
# drawn, the toolbar, the captures, the roadbook of Import Operations and
# the folders of the indicators. Each change applies at once.
#
import os

from PySide6.QtWidgets import (
	QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
	QPushButton, QSpinBox, QVBoxLayout, QWidget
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

		bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
		bb.rejected.connect(self.close)
		top.addWidget(bb)

	def setwick(self, v):
		settings().setValue(WICKKEY, int(v))
		apply()
		self.win.redrawall()

	def showroadbook(self):
		import opswin
		rb = opswin.roadbook()
		self.rblabel.setText(rb or "RoadBook's own")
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
	dlg.show()
	dlg.raise_()
	dlg.activateWindow()
	return dlg
