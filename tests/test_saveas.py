#
# headless tests of File ▸ Save As… (saveas.py): QT_QPA_PLATFORM=offscreen python3 tests/test_saveas.py
# A copy of a journal as a folder and as zips, what it leaves out, what it
# takes from ~/lib/dayjournal and gives to the machine it is opened on.
#
import os
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import sandbox
import indicators
import journal
import libfiles
import news
import saveas
from util import appconf

def write(path, data):
	os.makedirs(os.path.dirname(path), exist_ok=True)
	with open(path, "wb") as f:
		f.write(data)

def tree(dir):
	"""{relative path: bytes} of the files under dir"""
	out = {}
	for root, _, names in os.walk(dir):
		for n in names:
			p = os.path.join(root, n)
			with open(p, "rb") as f:
				out[os.path.relpath(p, dir)] = f.read()
	return out

def setlib():
	"""a ~/lib/dayjournal of its own, as a machine has"""
	appconf.LIBDIR = tempfile.mkdtemp()
	lib = appconf.datadir("dayjournal")
	news.FETCHED = os.path.join(lib, news.NEWSFILE)
	indicators.setup(os.path.join(lib, libfiles.INDDIR), appconf.djsettings)
	return lib

# this machine: a journal, and what it needs in ~/lib/dayjournal
setlib()
libfiles.write(libfiles.CONDFILE, "against = 0.4\n")
libfiles.write(libfiles.ALIASFILE, "news: NFP, CPI\n")
write(news.FETCHED, b"2026-12-05 NFP\n")
mine = tempfile.mkdtemp()	# a folder of scripts of one's own
write(os.path.join(mine, "fvgs.txt"), b"//@version=5\nindicator('fvgs')\n")
indicators.setfolders([mine])
src = tempfile.mkdtemp()
write(os.path.join(src, "levels.txt"), b"//@version=5\nindicator('levels')\n")
indicators.importfiles([os.path.join(src, "levels.txt")])
write(os.path.join(indicators.confdir("levels"), "conf.txt"), b"# conf\nlen = 5\n")
check(sorted(indicators.enabled()) == ["levels"], "an indicator on")

base = tempfile.mkdtemp()
jd = os.path.join(base, "DayJournalNQ")
big = os.urandom(300 * 1024)
kept = {
	"journal.txt": b"name = NQ\n",
	"tags.txt": b"# tags\n",
	"MNQ-261118.m1.csv.gz": big,
	"MNQ-251203.m15.csv.gz": os.urandom(200 * 1024),
	os.path.join("2612", "day261201.png"): os.urandom(100 * 1024),
	os.path.join("2612", "day261201.txt"): b"a note\n",
	os.path.join("m15draw", "d261201.drw"): b"{}\n",
}
left = [".DS_Store", os.path.join("indcache", "ab.pickle"), os.path.join("m15draw.bak-261227092334", "d.drw"),
	"day261202.png.tmp", os.path.join("lib", "old.txt")]
for n, data in kept.items():
	write(os.path.join(jd, n), data)
for n in left:
	write(os.path.join(jd, n), b"x")

# as a folder
dest = os.path.join(base, "copy")
check(saveas.save(jd, dest) == [dest], "the folder written")
got = tree(dest)
check({n: got[n] for n in kept} == kept, "every file of the journal copied as it is")
check(not any(n in got for n in left), "no dot files, indicator runs, backups, unfinished writes or old lib")
lib = {n[len("lib/"):]: d for n, d in got.items() if n.startswith("lib" + os.sep)}
check(lib[libfiles.CONDFILE] == b"against = 0.4\n" and lib[libfiles.ALIASFILE] == b"news: NFP, CPI\n",
	"the conditions and aliases go with it")
check(lib[news.NEWSFILE] == b"2026-12-05 NFP\n", "and the news dates fetched")
check(os.path.join("indicators", "levels.txt") in lib and os.path.join("indicators", "fvgs.txt") in lib,
	"the indicators imported and those of other folders")
check(os.path.join("indicators", "configs", "levels", "conf.txt") in lib, "their configurations")
check(set(got) == set(kept) | {os.path.join("lib", n) for n in lib}, "nothing else")
try:
	saveas.save(jd, dest)
	check(False, "a folder not empty refused")
except FileExistsError:
	check(True, "a folder not empty refused")
try:
	saveas.save(jd, os.path.join(jd, "2612", "x"))
	check(False, "a copy in the journal refused")
except ValueError:
	check(True, "a copy in the journal refused")

# as zips of at most 0.5 MB: each has whole files; all unzipped give the folder back
zd = os.path.join(base, "zips")
zips = saveas.save(jd, zd, zipmb=0.5)
check(len(zips) >= 2 and all(os.path.basename(z).startswith("DayJournalNQ-") for z in zips), "a big journal in several zips")
check(all(os.path.getsize(z) <= saveas.MB for z in zips), "none much over the size")
out = tempfile.mkdtemp()
for z in zips:
	with zipfile.ZipFile(z) as f:
		f.extractall(out)
check(tree(os.path.join(out, "DayJournalNQ")) == got, "unzipped together: the same as the folder")
try:
	saveas.save(jd, zd, zipmb=0.5)
	check(False, "zips there already not replaced")
except FileExistsError:
	check(True, "zips there already not replaced")
check(saveas.save(jd, zd, zipmb=0.5, overwrite=True) == zips, "unless asked")
check(saveas.save(jd, zd, zipmb=1000, overwrite=True) == [os.path.join(zd, "DayJournalNQ.zip")], "a small one in one zip")
check(len(saveas.parts([], 10)) == 1, "an empty journal: one zip still")

# the other machine: nothing in its ~/lib/dayjournal; opening the copy gives it all
there = os.path.join(out, "DayJournalNQ")
setlib()
journal.Journal(there)
check(libfiles.read(libfiles.CONDFILE) == "against = 0.4\n" and libfiles.read(libfiles.ALIASFILE) == "news: NFP, CPI\n",
	"its conditions and aliases taken")
check(open(news.FETCHED, "rb").read() == b"2026-12-05 NFP\n", "its news dates")
check(sorted(n for n, _ in indicators.scripts()) == ["fvgs", "levels"], "its indicators")
check(indicators.loadconfig("levels", "conf") == {"len": 5}, "their configurations")
check(indicators.enabled() == ["levels"], "and their settings")
check(not os.path.exists(os.path.join(there, "lib", libfiles.SETTINGS)), "the settings taken are removed from it")
check(indicators.folders() == [], "but not the folders of the first machine")

# a machine with its own: they stay, the copy's are left in it
setlib()
libfiles.write(libfiles.CONDFILE, "against = 0.2\n")
indicators.setenabled([])
there = os.path.join(base, "copy")
journal.Journal(there)
check(libfiles.read(libfiles.CONDFILE) == "against = 0.2\n", "its own conditions kept")
check(os.path.exists(os.path.join(there, "lib", libfiles.CONDFILE)), "the copy's left in it")
check(os.path.exists(os.path.join(there, "lib", libfiles.SETTINGS)) and indicators.enabled() == [],
	"its own settings of the indicators kept")

# the dialog: a folder next to the journal, the zips beside it
dlg = saveas.SaveAsDialog(jd)
check(dlg.dest.text().endswith("DayJournalNQ-copy") and not dlg.mb.isEnabled(), "a copy next to it by default")
dlg.zip.setChecked(True)
check(os.path.expanduser(dlg.dest.text()) == base and dlg.mb.isEnabled(), "zips in the journal's folder")
print("all ok")
