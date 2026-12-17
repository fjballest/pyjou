#
# The text files of DayJournal's settings that apply to every journal,
# kept in ~/lib/dayjournal next to its settings, where Settings ▸
# Advanced edits them: the thresholds of the conditions of the queries
# (conditions.txt, see query.py) and the aliases of the words searched
# (aliases.txt, see search.py). Before 4.8 each journal had its own; the
# first time a journal is opened they are moved here (adopt).
#
import os
import shutil

from util import appconf

CONDFILE = "conditions.txt"
ALIASFILE = "aliases.txt"
FILES = (CONDFILE, ALIASFILE)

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
	none here yet; those of a journal opened later are left in it, unused.
	The names moved"""
	moved = []
	for n in FILES:
		old = os.path.join(dir, n)
		if os.path.isfile(old) and not os.path.exists(path(n)):
			try:
				shutil.move(old, path(n))
			except OSError:
				continue	# left in the journal: tried again when it is opened
			moved.append(n)
	return moved
