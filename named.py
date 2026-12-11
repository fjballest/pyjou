#
# Things saved under a name: one plain text file each, name.txt, in a
# folder of ~/lib/dayjournal (the configurations of an indicator's inputs,
# the layouts of the multi-TF view), and the menu that lists them, to pick
# one or delete it, with a Save as field to save the one in use under a
# name (replacing one of the same name).
#
import os

EXT = ".txt"

def safename(n):
	"""name n as a file name: no folders, not hidden"""
	n = n.strip().replace("/", "_").replace(os.sep, "_")
	return "_" + n[1:] if n.startswith(".") else n

def names(d):
	"""the names saved in folder d, sorted"""
	try:
		files = os.listdir(d)
	except (OSError, TypeError):
		return []
	return sorted((f[:-len(EXT)] for f in files if f.endswith(EXT) and not f.startswith(".")), key=str.lower)

def read(d, name):
	"""the text saved as name in folder d, None if there is none"""
	try:
		with open(os.path.join(d, safename(name) + EXT), encoding="utf-8") as f:
			return f.read()
	except OSError:
		return None

def write(d, name, text):
	"""save text as name in folder d, replacing one of that name: the name
	it was saved as; OSError or ValueError (no name) when it can't be"""
	name = safename(name)
	if not name:
		raise ValueError("no name given")
	os.makedirs(d, exist_ok=True)
	path = os.path.join(d, name + EXT)
	with open(path + ".new", "w", encoding="utf-8") as f:
		f.write(text)
	os.replace(path + ".new", path)
	return name

def remove(d, name):
	"""remove the one saved as name in folder d; OSError if it can't be"""
	path = os.path.join(d, safename(name) + EXT)
	if os.path.exists(path):
		os.remove(path)

def fillmenu(menu, have, use, delete, save, current="", fixed=(), checked=None):
	"""fill menu with the names in have (and first, those in fixed, that
	can't be deleted): picking one calls use(name); a Delete submenu calls
	delete(name); a Save as field calls save(name) with the name typed.
	current is the name the field starts with, checked the one in use.
	The field (a QLineEdit), for the tests"""
	from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QWidget, QWidgetAction
	menu.clear()
	for n in list(fixed) + [n for n in have if n not in fixed]:
		a = menu.addAction(n, lambda n=n: use(n))
		a.setCheckable(checked is not None)
		a.setChecked(n == checked)
	gone = [n for n in have if n not in fixed]
	if gone:
		dm = menu.addMenu("Delete")
		for n in gone:
			dm.addAction(n, lambda n=n: delete(n))
	elif not fixed:
		menu.addAction("None saved").setEnabled(False)
	menu.addSeparator()
	box = QWidget()
	row = QHBoxLayout(box)
	row.setContentsMargins(8, 4, 8, 4)
	row.addWidget(QLabel("Save as"))
	edit = QLineEdit(current)
	edit.setPlaceholderText("Name")
	edit.setMinimumWidth(180)
	def saveit():
		n = edit.text().strip()
		if n:
			menu.close()
			save(n)
	edit.returnPressed.connect(saveit)
	row.addWidget(edit, 1)
	b = QPushButton("Save")
	b.clicked.connect(saveit)
	row.addWidget(b)
	wa = QWidgetAction(menu)
	wa.setDefaultWidget(box)
	menu.addAction(wa)
	edit.setFocus()
	edit.selectAll()
	return edit
