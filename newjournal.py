#
# File ▸ New Journal…: a journal made in a folder, with its settings
# (jconf.py): an instrument of the list (jconf.PRESETS) or one's own, its
# name (NQ), the symbol of its data files (MNQ), the TradingView symbol
# its m1 candles come from (CME_MINI:MNQ1!) and whether they are
# downloaded by themselves. The folder is DayJournal<name> where the
# journals are, unless another one is picked.
#
import os
from upath import showpath

from PySide6.QtWidgets import (
	QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
	QMessageBox, QPushButton, QVBoxLayout, QWidget
)

import jconf
from journal import tradedir

CUSTOM = "Other…"

class NewJournalDialog(QDialog):
	def __init__(self, parent=None, base=None):
		super().__init__(parent)
		self.setWindowTitle("New Journal")
		self.base = showpath(base or tradedir())
		self.dirtouched = False
		top = QVBoxLayout(self)
		f = QFormLayout()
		self.preset = QComboBox()
		for name, sym, tv, what in jconf.PRESETS:
			self.preset.addItem(f"{name} — {what} ({tv})", name)
		self.preset.addItem(CUSTOM, "")
		self.preset.setToolTip("the instrument of the journal: the micro futures of the US indices and commodities "
			"and CFDs of the European indices, or Other… to say its symbols")
		f.addRow("Instrument:", self.preset)
		self.name = QLineEdit()
		self.name.setToolTip("the name of the journal, as NQ for the Micro E-mini Nasdaq 100 (MNQ)")
		f.addRow("Name:", self.name)
		self.symbol = QLineEdit()
		self.symbol.setToolTip("the symbol its data files are named after: MNQ for MNQ-260102.m1.csv.gz")
		f.addRow("Data symbol:", self.symbol)
		self.tv = QLineEdit()
		self.tv.setToolTip("where its m1 candles come from on TradingView: EXCHANGE:SYMBOL, 1! for the continuous future")
		f.addRow("TradingView symbol:", self.tv)
		row = QHBoxLayout()
		row.setContentsMargins(0, 0, 0, 0)
		self.dir = QLineEdit()
		self.dir.textEdited.connect(lambda _: setattr(self, "dirtouched", True))
		row.addWidget(self.dir, 1)
		browse = QPushButton("Choose…")
		browse.clicked.connect(self.choosedir)
		row.addWidget(browse)
		w = QWidget()
		w.setLayout(row)
		f.addRow("Folder:", w)
		top.addLayout(f)
		self.auto = QCheckBox("Download the m1 candles from TradingView by themselves (at the start and every hour)")
		self.auto.setChecked(True)
		top.addWidget(self.auto)
		note = QLabel("TradingView sends the last three or four trading days of m1; older data can be added "
			"with File ▸ Import Data… from CSVs exported from TradingView.")
		note.setWordWrap(True)
		top.addWidget(note)
		bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
		bb.button(QDialogButtonBox.StandardButton.Ok).setText("Create")
		bb.accepted.connect(self.accept)
		bb.rejected.connect(self.reject)
		top.addWidget(bb)
		self.preset.currentIndexChanged.connect(self.picked)
		self.name.textChanged.connect(self.namechanged)
		self.picked()
		self.resize(620, self.sizeHint().height())

	def picked(self, _=None):
		p = jconf.preset(self.preset.currentData())
		if p is None:
			for w in (self.name, self.symbol, self.tv):
				w.clear()
			self.name.setFocus()
			return
		self.name.setText(p[0])
		self.symbol.setText(p[1])
		self.tv.setText(p[2])

	def namechanged(self, text):
		if not self.dirtouched:
			self.dir.setText(os.path.join(self.base, "DayJournal" + text.strip()) if text.strip() else "")

	def choosedir(self):
		d = QFileDialog.getExistingDirectory(self, "Folder of the New Journal", os.path.dirname(self.dir.text()) or self.base)
		if d:
			self.dir.setText(showpath(d))
			self.dirtouched = True

	def conf(self):
		name = self.name.text().strip()
		sym = self.symbol.text().strip().upper() or name.upper()
		return {"name": name, "symbol": sym, "tvsymbol": self.tv.text().strip().upper(), "auto": self.auto.isChecked()}

	def accept(self):
		c, d = self.conf(), os.path.expanduser(self.dir.text().strip())
		if not c["name"] or not d:
			QMessageBox.warning(self, "New Journal", "The journal needs a name and a folder.")
			return
		if c["auto"] and not c["tvsymbol"]:
			QMessageBox.warning(self, "New Journal", "Say the TradingView symbol to download its candles from, "
				"or don't download them.")
			return
		if os.path.isdir(d) and os.listdir(d):
			if os.path.exists(os.path.join(d, jconf.FILE)) or any(n.endswith((".png", ".csv.gz")) for n in os.listdir(d)):
				QMessageBox.warning(self, "New Journal", f"{d} is a journal already: open it with File ▸ Open Journal….")
				return
			if QMessageBox.question(self, "New Journal", f"{d} is not empty. Make the journal in it?") != QMessageBox.StandardButton.Yes:
				return
		try:
			os.makedirs(d, exist_ok=True)
			jconf.save(d, c)
		except OSError as x:
			QMessageBox.warning(self, "New Journal", f"Can't make the journal in {d}: {x}")
			return
		self.made = d
		super().accept()

def ask(parent=None):
	"""the folder of the journal made, or None"""
	dlg = NewJournalDialog(parent)
	return dlg.made if dlg.exec() == QDialog.DialogCode.Accepted else None
