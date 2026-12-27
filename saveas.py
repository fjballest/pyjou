#
# File ▸ Save As…: a copy of the journal to use somewhere else, on another
# machine too. A folder, or, compressed, zip files to send: as many as it
# takes for none to be over the size given, each holding whole files under
# the journal's folder name, so unzipping them all in one place gives the
# folder back. The journal open stays the one open.
#
# What the journal needs that is kept outside of it, for every journal,
# goes in its LIBCOPY folder (lib/): the conditions and aliases, the news
# dates and holidays fetched, the indicators (their scripts, from whatever folder, and
# their saved configurations) and the settings of the indicators (which
# are on, their inputs). Opening the copy takes them where there are none
# yet (libfiles.adopt). The indicator runs kept (indcache) are left out,
# as they are made again, and so are the backups of the studies and the
# files of the system (.DS_Store).
#
import os
import re
import shutil
import tempfile
import zipfile

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import (
	QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
	QMessageBox, QPushButton, QSpinBox, QVBoxLayout, QWidget
)

import indicators
import libfiles
import news
from indworker import CACHEDIR
from util import appconf
from util.busy import busy
from util.upath import showpath

MB = 1024 * 1024
ZIPMB = 1000	# the size of a zip by default, in MB
COPYSUFFIX = "-copy"	# of the folder of a copy by default: DayJournalNQ-copy
# names left out, at any level: dot files, unfinished writes, backups of
# the studies (m15draw.bak-261227092334), the indicator runs, an old copy
SKIPRE = re.compile(r"^\.|\.tmp$|\.bak-\d+$|^(" + re.escape(CACHEDIR) + "|" + re.escape(libfiles.LIBCOPY) + ")$")
STORED = (".gz", ".png", ".zip")	# compressed already: put in the zip as they are

def journalfiles(dir):
	"""[(path, path relative to dir)] of the files of journal dir that go
	in a copy"""
	out = []
	for root, dirs, names in os.walk(dir):
		dirs[:] = sorted(d for d in dirs if not SKIPRE.search(d))
		for n in sorted(names):
			if not SKIPRE.search(n):
				p = os.path.join(root, n)
				out.append((p, os.path.relpath(p, dir)))
	return out

def writelib(lib):
	"""write in folder lib what the journal needs from ~/lib/dayjournal"""
	os.makedirs(lib, exist_ok=True)
	files = [libfiles.path(n) for n in libfiles.FILES] + [news.FETCHED, news.holpath()]
	for p in files:
		if p and os.path.isfile(p):
			shutil.copy2(p, os.path.join(lib, os.path.basename(p)))
	ind = os.path.join(lib, libfiles.INDDIR)
	for name, p in indicators.scripts():	# those of other folders too, so they go with it
		os.makedirs(ind, exist_ok=True)
		shutil.copy2(p, os.path.join(ind, os.path.basename(p)))
	if indicators.DIR and os.path.isdir(os.path.join(indicators.DIR, "configs")):
		shutil.copytree(os.path.join(indicators.DIR, "configs"), os.path.join(ind, "configs"), dirs_exist_ok=True)
	src = appconf.djsettings()
	keys = [k for k in src.allKeys() if libfiles.isindkey(k)]
	if keys:
		dst = QSettings(os.path.join(lib, libfiles.SETTINGS), QSettings.Format.IniFormat)
		for k in keys:
			dst.setValue(k, src.value(k))
		dst.sync()

def parts(items, limit):
	"""items ([(path, rel)]) split in lists, in order, of at most limit
	bytes each; a file bigger than that goes alone; one list at least"""
	out, size = [], 0
	for it in items:
		n = os.path.getsize(it[0])
		if not out or (size + n > limit and size > 0):
			out.append([])
			size = 0
		out[-1].append(it)
		size += n
	return out or [[]]	# an empty journal: an empty zip

def zipnames(name, n):
	"""the names of the n zips of a copy named name"""
	if n == 1:
		return [name + ".zip"]
	return [f"{name}-{i}of{n}.zip" for i in range(1, n + 1)]

def checkdest(dir, dest):
	"""raise ValueError when dest can't take a copy of journal dir"""
	d, s = os.path.realpath(dest), os.path.realpath(dir)
	if d == s or d.startswith(s + os.sep):
		raise ValueError(f"{dest} is in the journal itself")

def copyfolder(items, dest):
	"""copy items into folder dest, which must be new or empty"""
	if os.path.exists(dest) and (not os.path.isdir(dest) or os.listdir(dest)):
		raise FileExistsError(f"{dest} is not an empty folder")
	for p, rel in items:
		os.makedirs(os.path.join(dest, os.path.dirname(rel)), exist_ok=True)
		shutil.copy2(p, os.path.join(dest, rel))
	return [dest]

def writezips(items, dest, name, limit, overwrite=False):
	"""items in zips in folder dest, none over limit bytes (but a file
	bigger than that), under folder name in them: the zips written"""
	groups = parts(items, limit)
	paths = [os.path.join(dest, z) for z in zipnames(name, len(groups))]
	if not overwrite:
		for p in paths:
			if os.path.exists(p):
				raise FileExistsError(f"{p} is there already")
	os.makedirs(dest, exist_ok=True)
	for p, group in zip(paths, groups):
		tmp = p + ".tmp"
		with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
			for src, rel in group:
				how = zipfile.ZIP_STORED if src.lower().endswith(STORED) else zipfile.ZIP_DEFLATED
				z.write(src, name + "/" + rel.replace(os.sep, "/"), compress_type=how)
		os.replace(tmp, p)
	return paths

def save(dir, dest, zipmb=0, overwrite=False):
	"""copy journal dir, with what it needs from ~/lib/dayjournal, into
	folder dest (zipmb 0), or as zips of at most zipmb MB in folder dest,
	named after the journal's folder. The paths written; raises OSError
	(FileExistsError when it would replace something) or ValueError"""
	checkdest(dir, dest)
	name = os.path.basename(os.path.normpath(dir))
	with tempfile.TemporaryDirectory() as t:
		lib = os.path.join(t, libfiles.LIBCOPY)
		writelib(lib)
		items = journalfiles(dir)
		items += [(p, os.path.join(libfiles.LIBCOPY, rel)) for p, rel in journalfiles(lib)]
		if zipmb > 0:
			return writezips(items, dest, name, zipmb * MB, overwrite)
		return copyfolder(items, dest)

class SaveAsDialog(QDialog):
	"""where the copy of journal dir goes, and whether compressed"""

	def __init__(self, dir, parent=None):
		super().__init__(parent)
		self.setWindowTitle("Save As")
		self.jdir = dir
		self.touched = False
		top = QVBoxLayout(self)
		f = QFormLayout()
		row = QHBoxLayout()
		row.setContentsMargins(0, 0, 0, 0)
		self.dest = QLineEdit()
		self.dest.textEdited.connect(lambda _: setattr(self, "touched", True))
		row.addWidget(self.dest, 1)
		browse = QPushButton("Choose…")
		browse.clicked.connect(self.choosedir)
		row.addWidget(browse)
		w = QWidget()
		w.setLayout(row)
		f.addRow("Folder:", w)
		top.addLayout(f)
		self.zip = QCheckBox("Compress: zip files to send to another machine")
		self.zip.setToolTip("zip files in the folder, named after the journal, instead of a copy of its folder")
		top.addWidget(self.zip)
		row = QHBoxLayout()
		row.addWidget(QLabel("At most"))
		self.mb = QSpinBox()
		self.mb.setRange(1, 100000)
		self.mb.setValue(ZIPMB)
		self.mb.setSuffix(" MB")
		self.mb.setToolTip("a bigger journal goes in more zips, each with files of its own: "
			"unzip them all in one folder to have it back")
		row.addWidget(self.mb)
		row.addWidget(QLabel("a zip"))
		row.addStretch(1)
		top.addLayout(row)
		note = QLabel("The copy takes with it the conditions, the aliases, the news dates, the indicators "
			"and their settings, which it gives to DayJournal on the machine it is opened on "
			"when that has none of its own. The indicator runs kept are left out: they are made again. "
			"This journal stays the one open.")
		note.setWordWrap(True)
		top.addWidget(note)
		bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
		bb.button(QDialogButtonBox.StandardButton.Ok).setText("Save")
		bb.accepted.connect(self.accept)
		bb.rejected.connect(self.reject)
		top.addWidget(bb)
		self.zip.toggled.connect(self.zipped)
		self.zipped(False)
		self.resize(620, self.sizeHint().height())

	def zipped(self, on):
		self.mb.setEnabled(on)
		if self.touched:
			return
		parent = os.path.dirname(os.path.normpath(self.jdir))
		if on:
			self.dest.setText(showpath(parent))
		else:
			self.dest.setText(showpath(os.path.normpath(self.jdir) + COPYSUFFIX))

	def choosedir(self):
		start = os.path.expanduser(self.dest.text().strip()) or self.jdir
		d = QFileDialog.getExistingDirectory(self, "Folder of the Copy", os.path.dirname(start))
		if d:
			self.dest.setText(showpath(d))
			self.touched = True

	def accept(self):
		dest = os.path.expanduser(self.dest.text().strip())
		mb = self.mb.value() if self.zip.isChecked() else 0
		if not dest:
			QMessageBox.warning(self, "Save As", "Say the folder the copy goes in.")
			return
		try:
			try:
				with busy():
					self.written = save(self.jdir, dest, mb)
			except FileExistsError as x:
				if not mb:
					raise
				if QMessageBox.question(self, "Save As", f"{showpath(str(x))}. Replace the zips?") != QMessageBox.StandardButton.Yes:
					return
				with busy():
					self.written = save(self.jdir, dest, mb, overwrite=True)
		except (OSError, ValueError) as x:
			QMessageBox.warning(self, "Save As", f"Can't save a copy of {showpath(self.jdir)}: {x}")
			return
		super().accept()

def ask(dir, parent=None):
	"""the paths written by a copy of journal dir, or None"""
	dlg = SaveAsDialog(dir, parent)
	return dlg.written if dlg.exec() == QDialog.DialogCode.Accepted else None
