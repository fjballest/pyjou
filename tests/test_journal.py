#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_journal.py
# The OCR is faked, so easyocr isn't needed.
#
import os
import shutil
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()	# no real recent list or journals

from PySide6.QtGui import QImage, QColor
from PySide6.QtTest import QTest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QPlainTextEdit

import journal
import libfiles
import json
from search import Search
from tags import cleantags

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

# where journals are looked for
top = tempfile.mkdtemp()
docs = os.path.join(top, "Documents")
journal.documents = lambda: docs
journal.UDIRS = (os.path.join(top, "u"),)
os.makedirs(os.path.join(docs, "trade", "DayJournalDAX"))
os.makedirs(os.path.join(docs, "DayJournalNQ"))
os.makedirs(os.path.join(docs, "trade", "other"))
check(journal.tradedir() == os.path.join(docs, "trade"), "no u directory: trade in the documents")
check([os.path.basename(x) for x in journal.defaultjournals()] == ["DayJournalDAX", "DayJournalNQ"],
	"journals in the documents")
os.makedirs(os.path.join(top, "u", "trade", "DayJournalES"))
check(journal.tradedir() == os.path.join(top, "u", "trade") and
	[os.path.basename(x) for x in journal.defaultjournals()] == ["DayJournalES"], "u/trade when there is a u")
journal.UDIRS = ()

# names
e = journal.parsename("day261014.png")
check(e and e.day == date(2026, 10, 14) and not e.week, "day name")
e = journal.parsename("day261011weekprof.png")
check(e and e.week and e.day == date(2026, 10, 11) and e.weekmonday() == date(2026, 10, 12), "a Sunday week profile is for the next week")
check(journal.parsename("day261014weekprof.png").weekmonday() == date(2026, 10, 12), "other week profiles are for their own week")

# a week across two months goes in one: the one with more days, the first on a tie
def wm(*ds):
	es = [journal.parsename(f"day{d:%y%m%d}.png") for d in ds]
	return journal.weekmonths(es)[date(2026, 11, 30)]
mon, tue, wed, thu = date(2026, 11, 30), date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)
check(wm(mon) == (2026, 11) and wm(mon, tue) == (2026, 11) and wm(mon, tue, wed) == (2026, 12), "a split week goes in the month with more of its days")
check(wm(mon, tue) == (2026, 11) and wm(tue, wed) == (2026, 12), "a tie stays in the month of its first day")
check(wm(mon, mon, tue) == (2026, 11), "a day counts once")
wp = journal.parsename("day261129weekprof.png")
check(journal.groupkeys(wp, {mon: (2026, 12)})[-1][0] == ("w", 2026, 12, mon) and
	journal.groupkeys(wp)[1][0] == ("m", 2026, 11), "the week profile goes with its week, or its Monday's month")
h = journal.parsename("htf220103.png")
check(h is not None and h.htf and h.day == date(2022, 1, 3) and not h.week, "HTF captures by their first day")
check(journal.parsename("htf220103b.png").htf and journal.parsename("htf220103weekprof.png") is None,
	"HTF letters, no HTF week profiles")
check(journal.capturename(date(2022, 1, 3), htf=True) == "htf220103.png", "HTF names")
check(journal.groupkeys(h)[0][0] == ("h",), "HTF captures go in their own group")
t = journal.parsename("htf2022rangos.png")
check(t.htf and t.stem == "2022rangos" and journal.groupkeys(t)[0][0] == ("h",), "HTF captures named by a title")
check(journal.htfstem(" NQ semanal / 2022 ñ?") == "NQ-semanal-2022-n" and journal.htfstem("220103") == "220103-",
	"names from titles fine for the shell, never read as dates")
es = [journal.parsename(n) for n in ("htf2022rangos.png", "htf2022rangosb.png", "htfrangos.png", "htf220103.png")]
journal.splitletters(es)
check([(e.stem, e.extra) for e in es] == [("2022rangos", ""), ("2022rangos", "b"), ("rangos", ""), ("", "")],
	"the letters of titled names")
check([e.name for e in sorted(es, key=journal.Entry.sortkey)][0] == "htf220103.png", "dated ones first")
check(sorted([journal.parsename("day261014.png"), h], key=lambda e: e.sortkey())[0] is h, "HTF captures first")
e = journal.parsename("day260916b.png")
check(e and e.extra == "b", "second snapshot name")
check(journal.parsename("day261399.png") is None and journal.parsename("x.png") is None, "not journal names")

# tags
raw = [("premarket trending (CPI 0830)", .9), ("PPI, vela dibujada en 1sec!!", .8),
	("toma liquidez en cuerpos en PMKT -0.5", .9), ("30.415,00", .99), ("m15", .7),
	("RTHOG ce 14 Oct", .9), ("xkcdq", .9), ("VENDER", .9), ("SMT M15 ES", .6), ("garbage", .1),
	("Toma", .9), ("judas tomando liquidez", .9)]
t = cleantags(raw)
print(t)
for w in ["premarket", "trending", "CPI", "PPI", "vela", "dibujada", "toma", "liquidez", "PMKT", "m15", "RTHOG", "SMT", "ES", "judas"]:
	check(w in t, f"tag {w}")
for w in ["en", "30.415,00", "0830", "Oct", "14", "xkcdq", "VENDER", "garbage", "Toma", "ce"]:
	check(w not in t, f"no tag {w}")

# a journal with fake images
d = tempfile.mkdtemp()
names = ["day261011weekprof.png", "day261012.png", "day261013.png", "day261014.png",
	"day261014b.png", "day261018weekprof.png", "day261019.png", "notes.txt", "other.png"]
for i, n in enumerate(names):
	if n.endswith(".png"):
		img = QImage(400, 300, QImage.Format.Format_RGB32)
		img.fill(QColor(30 * i, 100, 200))
		img.save(os.path.join(d, n))
	else:
		open(os.path.join(d, n), "w").write("x")
with open(os.path.join(d, "day261013.txt"), "w") as f:
	f.write("rebote limpio en el FVG")

fake = {
	"day261011weekprof.png": "weekly profile classic",
	"day261012.png": "judas swing EQLs",
	"day261013.png": "silver bullet",
	"day261014.png": "toma liquidez EQH",
	"day261014b.png": "second look",
	"day261018weekprof.png": "seek destroy",
	"day261019.png": "silver bullet EQL",
}
# a fake OCR process: answers with the texts in fake and logs what it read
fakedir = tempfile.mkdtemp()
fakejson = os.path.join(fakedir, "fake.json")
fakelog = os.path.join(fakedir, "calls")
fakeprog = os.path.join(fakedir, "fakeocr.py")
with open(fakeprog, "w") as f:
	f.write(f"""import json, os, sys
for line in sys.stdin:
	p = line.strip()
	fake = json.load(open({fakejson!r}))
	open({fakelog!r}, "a").write(os.path.basename(p) + "\\n")
	print(json.dumps({{"path": p, "raw": [[fake[os.path.basename(p)], 0.9]]}}), flush=True)
""")
def calls():
	return open(fakelog).read().split() if os.path.exists(fakelog) else []
def savefake():
	json.dump(fake, open(fakejson, "w"))
from util import ocrworker
ocrworker.ocrcommand = lambda: (sys.executable, [fakeprog])

savefake()
# the conditions and aliases a journal kept before 4.8 go to ~/lib/dayjournal, for every journal
with open(os.path.join(d, libfiles.CONDFILE), "w") as f:
	f.write("against = 0.4\n")
other = tempfile.mkdtemp()
with open(os.path.join(other, libfiles.CONDFILE), "w") as f:
	f.write("against = 0.3\n")
j = journal.Journal(d)
check(libfiles.read(libfiles.CONDFILE) == "against = 0.4\n" and not os.path.exists(os.path.join(d, libfiles.CONDFILE)),
	"a journal's conditions moved to the settings")
journal.Journal(other)
check(libfiles.read(libfiles.CONDFILE) == "against = 0.4\n" and os.path.exists(os.path.join(other, libfiles.CONDFILE)),
	"another journal's left in it, unused")
libfiles.write(libfiles.CONDFILE, "")
# captures go in the folder of their month, with their notes; others stay
check(sorted(os.listdir(os.path.join(d, "2610"))) == sorted([n for n in names if n.startswith("day")] + ["day261013.txt"])
	and sorted(x for x in os.listdir(d) if not os.path.isdir(os.path.join(d, x))) == ["notes.txt", "other.png"],
	"captures moved to the folder of their month")
check(journal.monthdir("day261117b.drw") == "2611" and journal.monthdir("day261117.png.tmp") == "2611"
	and journal.monthdir("htf2022rangos.png") == "" and journal.monthdir("tags.txt") == "", "the folder of each file")
check(len(j.entries) == 7 and j.path(j.find("day261013.png"), notes=True) == os.path.join(d, "2610", "day261013.txt"),
	"and found there")
os.makedirs(os.path.join(d, "2609"))
check(journal.tidy(d) == 0 and not os.path.exists(os.path.join(d, "2609")), "an empty month folder removed")
check([x.name for x in j.entries] == [n for n in names if n.startswith("day")], "entries in date order, week first")
check(j.find("day261013.png").notes.startswith("rebote"), "notes read")
e = j.find("day261013.png")
j.settitle(e, "  Weekly   2022-2026 ")
check(open(j.path(e, notes=True)).read().startswith("title = Weekly 2022-2026\nrebote") and e.notes.startswith("rebote"),
	"the title is the first line of the notes file")
j.savenotes(e, "other")
check(journal.Journal(d).find("day261013.png").title == "Weekly 2022-2026" and j.find("day261013.png").notes == "other",
	"saving notes keeps the title, which is read back apart")
j.settitle(e, "")
j.savenotes(e, "rebote")
check(journal.Journal(d).find("day261013.png").title == "", "no title, no title line")
check(j.weekof(j.find("day261014.png")).name == "day261011weekprof.png", "week of a day")
check([x.name for x in j.daysof(j.find("day261018weekprof.png"))] == ["day261019.png"], "days of a week")
check(j.nearest(date(2026, 10, 15)).name == "day261019.png", "nearest date after")
check(j.nearest(date(2026, 10, 30)).name == "day261019.png", "nearest date past the end")

# search
def found(expr):
	s = Search(expr)
	return [x.name[3:9] + ("w" if x.week else x.extra) for x in j.entries if s.match(x)]
for x in j.entries:
	j.settext(x, [(fake[x.name], .9)])
check(found("silver") == ["261013", "261019"], "search a tag")
check(found("eql") == ["261012", "261019"], "search ignores case and the final s")
check(found("EQ*") == ["261012", "261014", "261019"], "search with *")
check(found("silver !eql") == ["261013"], "search with not")
check(found("judas | seek") == ["261012", "261018w"], "search with or")
check(found("(silver bullet) | !(e*)") == ["261011w", "261013", "261014b", "261018w", "261019"], "search with groups")
check(found("rebote") == ["261013"], "search the notes")
check(found("") == [x.name[3:9] + ("w" if x.week else x.extra) for x in j.entries], "empty search")
for bad in ["(a", "a)", "|", "!", "a |"]:
	check(Search.error(bad) is not None, f"bad search {bad!r}")

# aliases
from search import parsealiases
al, bad = parsealiases("# comment\nEQLs: silver, judas*\n\nno colon here\nseek:\neql: rebote ; silver\n")
check(al == {"eql": ["silver", "judas*", "rebote"]} and bad == [4, 5], "aliases parsed")
def foundal(expr, al):
	s = Search(expr, al)
	return [x.name[3:9] + ("w" if x.week else x.extra) for x in j.entries if s.match(x)]
check(foundal("eql", al) == ["261012", "261013", "261019"], "a word finds its aliases")
check(foundal("Eqls", al) == foundal("eql", al), "aliases ignore case and the final s")
check(foundal("silver", al) == ["261013", "261019"], "an alias doesn't find its word")
check(foundal("eql !silver", al) == ["261012"], "aliases with not")
check(foundal("eq*", al) == found("EQ*"), "no aliases for a word with *")
check(j.aliases == {}, "no aliases file")
j.savealiases("eql: rebote")
check(open(libfiles.path(journal.ALIASFILE)).read() == "eql: rebote\n", "aliases saved")
check(journal.Journal(d).aliases == {"eql": ["rebote"]}, "aliases loaded")
j.savealiases("")
check(not os.path.exists(libfiles.path(journal.ALIASFILE)) and j.aliases == {}, "no aliases, no file")
j.savecache()
j2 = journal.Journal(d)
check(j2.find("day261019.png").tags == ["silver", "bullet", "EQL"] and not j2.needsocr(j2.find("day261019.png")),
	"tags cached")
os.utime(journal.capturepath(d, "day261019.png"), (1, 1))
check(j2.needsocr(j2.find("day261019.png")), "changed image read again")
os.remove(os.path.join(d, journal.TAGSFILE))

# the window
import mainwin
import sandbox
app = QApplication(sys.argv)
w = mainwin.MainWindow(d)
w.show()
def waitocr():
	for _ in range(200):
		QTest.qWait(30)
		if w.ocrworker is None:
			return
	raise AssertionError("ocr never ended")
waitocr()
check(sorted(calls()) == sorted(fake), "every image read once")
check(os.path.exists(os.path.join(d, journal.TAGSFILE)), "tags saved")
check(w.current.name == "day261019.png", "starts at the last image")
check("silver" in w.tagslabel.text(), "tags shown")
w.step(-1)
check(w.current.name == "day261018weekprof.png", "previous")
w.toggleweek()
check(w.current.name == "day261019.png", "week to its first day")
w.toggleweek()
check(w.current.name == "day261018weekprof.png", "day to its week")
w.jump(False)
check(w.current.name == "day261011weekprof.png", "first")
w.calendarclicked(mainwin.QDate(2026, 10, 13))
check(w.current.name == "day261013.png" and "rebote" in w.notes.toPlainText(), "calendar goes to a day with its notes")
w.calendarclicked(mainwin.QDate(2026, 10, 16))
check(w.current.name == "day261019.png", "calendar goes to the next day with an image")

# groups
def isopen(*key):
	return w.groups[key].isExpanded()
check(sorted(k[0] for k in w.groups) == ["m", "w", "w", "y"], "a year, a month and two weeks")
check(isopen("y", 2026) and isopen("m", 2026, 10) and isopen("w", 2026, 10, date(2026, 10, 19)), "last week open")
check(isopen("w", 2026, 10, date(2026, 10, 12)), "the week before open too, as the last has one day")
check(w.groups[("w", 2026, 10, date(2026, 10, 12))].childCount() == 4, "week profile and days in their week, a row a day")
w.toggleall()
check(not any(g.isExpanded() for g in w.groups.values()) and w.allbtn.text() == "▸", "collapse all")
w.jump(False)
check(isopen("w", 2026, 10, date(2026, 10, 12)) and isopen("y", 2026) and w.list.currentItem() is w.items[w.current.name],
	"moving opens the group of the image")
w.toggleall()
check(w.allbtn.text() == "▸", "the triangle says some groups are still closed")
w.toggleall()
check(all(g.isExpanded() for g in w.groups.values()) and w.allbtn.text() == "▾", "expand all")
g = w.groups[("w", 2026, 10, date(2026, 10, 19))]
w.groupclicked(g, 0)
check(not g.isExpanded(), "clicking a group closes it")
w.applysearch()
check(not w.groups[("w", 2026, 10, date(2026, 10, 19))].isExpanded(), "groups stay as they were")
g = w.groups[("w", 2026, 10, date(2026, 10, 19))]
w.groupclicked(g, 0)
first = g.child(0)
check(g.isExpanded() and w.list.currentItem() is first and w.current is not None
	and w.current.name in first.data(0, mainwin.NAMESROLE), "clicking a closed group opens it and shows its first capture")
w.groupclicked(w.groups[("w", 2026, 10, date(2026, 10, 12))], 0)
w.toggleall()
w.groupclicked(w.groups[("y", 2026)], 0)
first = w.groups[("y", 2026)].child(0).child(0).child(0)
check(isopen("y", 2026) and isopen("m", 2026, 10) and w.list.currentItem() is first, "a closed year: its first month, week and capture")
w.toggleall()
w.jump(True)
check(w.groups[("w", 2026, 10, date(2026, 10, 12))].text(0).startswith("1. Week 12 Oct") and
	w.groups[("w", 2026, 10, date(2026, 10, 19))].text(0).startswith("2. Week 19 Oct"), "weeks numbered")
check(w.countlabel.text().endswith(", 2 weeks"), "the weeks counted")
check(w.items["day261014b.png"] is w.items["day261014.png"] and w.items["day261014b.png"].text(0) == "Wed 14  · CPI"
	and w.chiplabel(w.journal.find("day261014b.png")).startswith("b"), "a second image of a day, in the row of its day")
w.collapseto("w")
check(isopen("y", 2026) and isopen("m", 2026, 10) and isopen("w", 2026, 10, date(2026, 10, 19)) and
	not isopen("w", 2026, 10, date(2026, 10, 12)), "collapse to weeks, the last one open")
w.collapseto("m")
check(isopen("y", 2026) and isopen("m", 2026, 10) and isopen("w", 2026, 10, date(2026, 10, 19)) and
	not isopen("w", 2026, 10, date(2026, 10, 12)), "collapse to months, the last one open with its last week")
check(journal.weekno(date(2026, 11, 2), date(2026, 10, 12)) == 4, "weeks without images count")

# notes are kept until saved
w.jump(False)
w.notes.setPlainText("a classic week")
QTest.qWait(300)
p = journal.capturepath(d, "day261011weekprof.txt")
check(not os.path.exists(p) and w.windowTitle().endswith("(unsaved)") and w.saveact.isEnabled(), "notes are not saved as typed")
w.step(1)
w.step(-1)
check(w.notes.toPlainText() == "a classic week" and not os.path.exists(p), "and kept when leaving and coming back")
w.saveact.trigger()
check(open(p).read() == "a classic week" and not w.windowTitle().endswith("(unsaved)"), "Save writes them")
w.notes.setPlainText("now changed")
w.notes.setPlainText("a classic week")
check(not w.saveact.isEnabled(), "typed back as saved, nothing is pending")
w.notes.setPlainText("")
w.saveact.trigger()
check(not os.path.exists(p), "empty notes remove the file")

# search box
w.searchbox.setText("silver")
QTest.qWait(400)
check([x.name for x in w.shown] == ["day261013.png", "day261019.png"] and len(w.items) == 2, "search filters the list")
check(w.current.name in ("day261013.png", "day261019.png"), "the image shown is one found")
w.searchbox.setText("(silver")
QTest.qWait(400)
check(len(w.shown) == 2 and "missing" in w.searchbox.toolTip(), "a bad search keeps the last one")
w.searchbox.setText("")
QTest.qWait(400)
w.weeksbox.setChecked(False)
check(all(not x.week for x in w.shown), "weeks hidden")
w.weeksbox.setChecked(True)
w.tagclicked("judas")
check([x.name for x in w.shown] == ["day261012.png"], "clicking a tag searches it")
with open(libfiles.path(journal.ALIASFILE), "w") as f:
	f.write("judas: rebote\n")
w.reload()
check([x.name for x in w.shown] == ["day261012.png", "day261013.png"], "aliases file read on reload")
def editdlg():
	ed = w.textdlg.findChild(QPlainTextEdit)
	check(ed.toPlainText() == "judas: rebote\n", "aliases dialog shows the file")
	ed.setPlainText("judas: bullet")
	w.textdlg.accept()
QTimer.singleShot(200, editdlg)
w.editaliases()
check([x.name for x in w.shown] == ["day261012.png", "day261013.png", "day261019.png"], "aliases edited")
os.remove(libfiles.path(journal.ALIASFILE))
w.reload()
w.searchbox.setText("")
QTest.qWait(400)

# a new image shows up
shutil.copy(journal.capturepath(d, "day261019.png"), os.path.join(d, "day261020.png"))
fake["day261020.png"] = "new one"
savefake()
w.reload()
waitocr()
check(w.journal.find("day261020.png").tags == ["new", "one"], "new image tagged")
w.jump(True)
w.retag()
waitocr()
check(calls().count("day261020.png") == 2, "read tags again")
w.grab().save(os.path.join(sys.argv[1] if len(sys.argv) > 1 else d, "pyjou.png"))
w.close()
print("ALL OK")
