#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_appconf.py
# Settings and journal files as plain text, and the old ones (native
# QSettings, journal.json, .pyjou-tags.json, .pyjou-weekprof.json) moved
# into them.
#
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings

from util import appconf
import jconf
import journal
import weekprof

ok = True
def check(c, what):
	global ok
	print(("ok " if c else "FAIL ") + what)
	ok = ok and c

D = tempfile.mkdtemp()
appconf.LIBDIR = os.path.join(D, "lib")

# native settings taken the first time
org, app = "pyjou-test", f"appconf{os.getpid()}"
old = QSettings(org, app)
old.setValue("recent", ["/u/trade/DayJournalNQ"])
old.setValue("askdelete", False)
old.sync()
p = appconf.libpath("dj", "settings")
s = appconf.settings(p, org, app)
check(os.path.isfile(p), "the settings file made")
check(s.value("askdelete") in (False, "false"), "a setting taken from the native ones")
s.setValue("buttonstyle", "icons")
s.sync()
text = open(p).read()
check("buttonstyle=icons" in text, "kept as name=value text")
old.clear()
old.sync()

# an old data folder moved in
olddir = os.path.join(D, "olddata")
os.makedirs(os.path.join(olddir, "indicators"))
open(os.path.join(olddir, "news.txt"), "w").write("2027-01-13 CPI\n")
d = appconf.datadir("dj", olddir)
check(os.path.isfile(os.path.join(d, "news.txt")) and os.path.isdir(os.path.join(d, "indicators")),
	"the old data moved in")
check(os.path.isfile(p), "next to the settings")

# a journal's settings
J = os.path.join(D, "DayJournalNQ")
os.makedirs(J)
json.dump({"name": "NQ", "symbol": "MNQ", "tvsymbol": "CME_MINI:MNQ1!", "auto": False},
	open(os.path.join(J, jconf.OLDFILE), "w"))
check(jconf.exists(J), "old settings seen")
r = jconf.read(J)
check(r == {"name": "NQ", "symbol": "MNQ", "tvsymbol": "CME_MINI:MNQ1!", "auto": False}, "old settings read")
check(os.path.isfile(os.path.join(J, jconf.FILE)) and not os.path.exists(os.path.join(J, jconf.OLDFILE)),
	"written as journal.txt, journal.json gone")
check("tvsymbol = CME_MINI:MNQ1!" in open(os.path.join(J, jconf.FILE)).read(), "name = value lines")
check(jconf.read(J) == r, "the same read again")
with open(os.path.join(J, jconf.FILE), "a") as f:
	f.write("# a comment\nauto = yes\n")
check(jconf.read(J)["auto"] is True, "edited by hand")

# the OCR cache
raw = {"day261016.png": {"mtime": 1792301498.6645553, "raw": [["Micro E-mini Nasdaq", 0.839], ["1W", 0.699]]}}
json.dump({"version": 1, "images": raw}, open(os.path.join(J, journal.OLDTAGSFILE), "w"))
j = journal.Journal(J)
j.loadcache()
check(j.cache.get("day261016.png") == raw["day261016.png"], "old OCR cache read")
check(os.path.isfile(os.path.join(J, journal.TAGSFILE)) and not os.path.exists(os.path.join(J, journal.OLDTAGSFILE)),
	"written as tags.txt, the dot file gone")
j2 = journal.Journal(J)
j2.loadcache()
check(j2.cache == raw, "tags.txt read back the same: " + str(j2.cache))

# the week profiles
prof = {"day261115weekprof.png": {"mtime": 1.5, "geom": None, "points": [[0, 1]], "adjusted": True}}
json.dump(prof, open(os.path.join(J, weekprof.OLDCACHE), "w"))
w = weekprof.Profiles(J)
check(w.cache == prof, "old profiles read")
w.save()
check(os.path.isfile(os.path.join(J, weekprof.CACHE)) and not os.path.exists(os.path.join(J, weekprof.OLDCACHE)),
	"written as weekprof.json, the dot file gone")
check(weekprof.Profiles(J).cache == prof, "read back the same")
check(not [n for n in os.listdir(J) if n.startswith(".")], "no dot files left: " + str(os.listdir(J)))

print("ALL OK" if ok else "FAILED")
sys.exit(0 if ok else 1)
