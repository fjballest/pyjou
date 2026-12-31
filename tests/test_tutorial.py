#
# headless tests of Help ▸ Tutorials: QT_QPA_PLATFORM=offscreen python3 tests/test_tutorial.py
# the lessons of doc/TUTORIAL.md read; every action, widget and check
# they name found in a window on the practice journal, so they can't go
# stale; a lesson followed: a step waiting for an action ends when it is
# triggered, one waiting for a change when it changes; the practice
# journal has its candles and is temporary (never a recent journal)
#
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QDialog
app = QApplication.instance() or QApplication([])
import sandbox
import actions
import m15
import mainwin
import practice
from util import ocrworker, tutor
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

def settle(n=20):
	for _ in range(n):
		app.processEvents()
		time.sleep(0.02)

# ---- the notation
ls = tutor.parse("""# t
## One
@practice
intro text
### First
@do Data View
do it
### Second
@point searchbox
@wait change search
""")
check(len(ls) == 1 and ls[0].practice and ls[0].intro == "intro text", "a lesson, its intro and @practice")
s1, s2 = ls[0].steps
check(s1.do == "Data View" and s1.text == "do it" and s2.point == "searchbox" and s2.wait == ("change", "search"),
	"its steps and what they wait for")
for bad in ("@wait soon x", "@do", "@jump x"):
	try:
		tutor.parse("## L\n### S\n" + bad)
		check(False, f"{bad} refused")
	except ValueError as x:
		check("TUTORIAL.md:3" in str(x), f"{bad} refused, with its line: {x}")
check(tutor.plain("&Studies…") == "studies" and tutor.plain("Keyboard Shortcuts (?)") == "keyboard shortcuts",
	"actions matched without &, … and (keys)")

# ---- the practice journal
practice.dir = os.path.join(tempfile.mkdtemp(), practice.NAME)
d = practice.make()
data = m15.Data(d)
check(len(data.days()) == practice.WEEKS * 5, f"the practice journal has {practice.WEEKS * 5} days of candles")
check(len(m15.Data(d, 1)) > 0, "and their m1")
check(practice.make() == d, "made once")
mine, practice.dir = practice.dir, None
check(mainwin.istemp(practice.where()), "it goes in the temporary directory by default")
practice.dir = mine

w = practice.show(None)
w.resize(1400, 850)
settle()
check(practice.isin(w) and w.datamode and w.child, "its window: in the data view, never the main one")

# ---- every lesson's names found
all = tutor.lessons()
check(len(all) >= 8, f"{len(all)} lessons")
check(sum(len(l.steps) for l in all) > 50, f"{sum(len(l.steps) for l in all)} steps")
bad = [p for l in all for p in tutor.problems(w, l, actions.TUTORCHECKS)]
check(not bad, "what the lessons name is in the window" + ("".join("\n\t" + b for b in bad)))
for l in all:
	for s in l.steps:
		if s.point and not tutor.isother(s.point):
			x = tutor.attrof(w, s.point)
			check(x is not None or tutor.actions(w, s.point), f"{l.title} / {s.title}: {s.point} found")
		if s.do:
			check(tutor.hint(w, s.do), f"{l.title} / {s.title}: where {s.do} is ({tutor.hint(w, s.do)})")

# ---- Help ▸ Tutorials
h = next(a.menu() for a in w.menuBar().actions() if a.text().replace("&", "") == "Help")
sub = next(a.menu() for a in h.actions() if a.menu() is not None and "Tutorials" in a.text())
check([a.text() for a in sub.actions() if a.text()][:len(all)] == [l.title for l in all], "a menu entry per lesson")

# ---- a lesson followed
lesson = next(l for l in all if l.title == "The data view")
t = tutor.start(w, lesson, actions.TUTORCHECKS, practice)
settle()
check(t.isVisible() and t.i == -1 and not t.practicebtn.isVisible(), "the lesson's intro, no practice button on it")
t.next()
settle(15)
check(t.done, "a step waiting for the data view, already on, is done")
t.go(2)	# The day before
pgup = QKeySequence("PgUp").toString(QKeySequence.SequenceFormat.NativeText)	# ⇞ on macOS
check(t.step().do == "Previous" and t.status.text() == "Your turn…" and pgup in t.where.text(),
	f"the step says where its action is: {t.where.text()}")
check(t.ring.target is not None, "the ring points at its button")
w.prevact.trigger()
check(t.done and "✓" in t.status.text(), "triggering the action ends the step")
t.nexttimer.timeout.emit()
check(t.i == 3, "and the next one comes")
t.go(4)	# Time frames
check(t.step().wait == ("change", "tf"), "a step waiting for a change")
settle(5)
check(not t.done, "not done before it")
w.setdatatf(1 if w.datatf != 1 else 15, "middle")
settle(15)
check(t.done, "done once the time frame changes")
t.go(len(lesson.steps))
check(t.title.text() == "Lesson done" and "Next Lesson" in t.nextbtn.text(), "the end of the lesson")
t.next()
check(t.lesson is not lesson and t.i == -1, "Next Lesson goes on to the next one")

# a modal dialog: the tutor goes over it, and back
dlg = QDialog(w)
dlg.setModal(True)
dlg.show()
settle(15)
check(t.parent() is dlg, "over a modal dialog, the tutor is its child")
dlg.hide()
settle(5)
check(t.parent() is None and t.isVisible(), "and back on its own once it is closed")
dlg.deleteLater()
settle(5)
t.close()
settle()
check(w not in tutor.tutors, "closed")

w.close()
settle()
check(not mainwin.recentjournals() or not any(practice.NAME in p for p in mainwin.recentjournals()),
	"the practice journal is never a recent one")
print("all ok")
