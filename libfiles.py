#
# The text files of DayJournal's settings that apply to every journal,
# kept in ~/lib/dayjournal next to its settings, where Settings ▸
# Advanced edits them: the thresholds of the conditions of the queries
# (conditions.txt, see query.py) and the aliases of the words searched
# (aliases.txt, see search.py). Before 4.8 each journal had its own; the
# first time a journal is opened they are moved here (adopt). A copy
# made by File ▸ Save As… (saveas.py) carries in its LIBCOPY folder these
# and the rest it needs from here: the news dates, the indicators and
# their settings; opening it takes what is not here yet.
#
import os
import shutil

from util import appconf

CONDFILE = "conditions.txt"
ALIASFILE = "aliases.txt"
FILES = (CONDFILE, ALIASFILE)
LIBCOPY = "lib"		# in a copy of a journal: what it needs from here
INDDIR = "indicators"	# the indicators imported, here and in LIBCOPY
SETTINGS = "settings"	# in LIBCOPY: the settings of the indicators
INDKEY = "indicators/"	# the settings of the indicators start so
NOTKEYS = ("indicators/folders",)	# but these, the folders of this machine

def isindkey(k):
	"""whether setting k is one of the indicators that a copy carries"""
	return k.startswith(INDKEY) and k not in NOTKEYS

def path(name):
	"""the path of file name in ~/lib/dayjournal"""
	return os.path.join(appconf.datadir("dayjournal"), name)

def read(name):
	"""the text of file name, "" when there is none"""
	try:
		with open(path(name), encoding="utf-8") as f:
			return f.read()
	except FileNotFoundError:
		return ""

def write(name, text):
	"""write file name; empty text removes it"""
	p = path(name)
	if text.strip() == "":
		if os.path.exists(p):
			os.remove(p)
		return
	tmp = p + ".tmp"
	with open(tmp, "w", encoding="utf-8") as f:
		f.write(text if text.endswith("\n") else text + "\n")
	os.replace(tmp, p)

def adopt(dir):
	"""move the files journal dir kept of its own here, when there are
	none here yet, and those of its LIBCOPY folder; those of a journal
	opened later are left in it, unused. The names moved"""
	moved = [n for n in FILES if take(os.path.join(dir, n), n)]
	lib = os.path.join(dir, LIBCOPY)
	for root, _, names in os.walk(lib):
		for n in sorted(names):
			p = os.path.join(root, n)
			rel = os.path.relpath(p, lib)
			if rel == SETTINGS:
				ok = takesettings(p)
			else:
				ok = take(p, rel)
			if ok:
				moved.append(rel)
	return moved

def take(old, name):
	"""move file old here as name, when there is none: whether it was"""
	if not os.path.isfile(old) or os.path.exists(path(name)):
		return False
	try:
		os.makedirs(os.path.dirname(path(name)), exist_ok=True)
		shutil.move(old, path(name))
	except OSError:
		return False	# left in the journal: tried again when it is opened
	return True

def takesettings(file):
	"""take the settings of the indicators in file, removed then, when
	there are none here: whether they were"""
	from PySide6.QtCore import QSettings
	s = appconf.djsettings()
	if any(isindkey(k) for k in s.allKeys()):
		return False
	src = QSettings(file, QSettings.Format.IniFormat)
	for k in src.allKeys():
		if isindkey(k):
			s.setValue(k, src.value(k))
	s.sync()
	try:
		os.remove(file)
	except OSError:
		pass	# taken: left there, it is not taken again
	return True
