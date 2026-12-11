#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_keyhelp.py
# ? in a window shows a popup with its keys: the drawing tools', the
# image's, its own moves and those of its menus; any key closes it; a ?
# typed in the notes, a search or a text box is just typed
#
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit
app = QApplication.instance() or QApplication([])
import mainwin
import sandbox
from util import keyhelp, ocrworker
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

from PySide6.QtGui import QColor, QImage
d = tempfile.mkdtemp()
img = QImage(1600, 900, QImage.Format.Format_RGB32)
img.fill(QColor(240, 240, 230))
img.save(os.path.join(d, "day261012.png"))
w = mainwin.MainWindow(d)
w.show()
QTest.qWaitForWindowExposed(w)
secs = dict(keyhelp.sections(w, w.view))
check({"Drawing", "Moving around", "File", "View"} <= set(secs), "its sections")
check(("L", "Line tool") in secs["Drawing"] and any(k == "M" for k, _ in secs["Drawing"]), "the tools' keys and the image's")
check(any(what == "Open Journal" for _, what in secs["File"]), "those of the menus, from their actions")
check(not any(what == "Keyboard Shortcuts" for s in secs.values() for _, what in s), "not itself")

def popup():
	p = getattr(w, "keyhelp", None)
	return p if p is not None and p.isVisible() else None

w.view.setFocus()
QTest.keyClick(w.view.viewport(), Qt.Key.Key_Question)
app.processEvents()
check(popup() is not None, "? on the image shows it")
QTest.keyClick(popup(), Qt.Key.Key_A)
app.processEvents()
check(popup() is None and w.view.tool == "select", "any key closes it, and does nothing else")
e = w.findChild(QLineEdit)
e.setFocus()
QTest.keyClicks(e, "a?")
app.processEvents()
check(popup() is None and e.text().endswith("a?"), "a ? typed in a field is typed")
from PySide6.QtCore import QPoint
w.view.settool("text")
QTest.mouseClick(w.view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(300, 300))
app.processEvents()
QTest.keyClicks(w.view.viewport(), "b?")
app.processEvents()
t = w.view.scene().focusItem()
check(popup() is None and t is not None and t.toPlainText() == "b?", "nor in a text box being written")
help = [m for m in (a.menu() for a in w.menuBar().actions()) if m is not None][-1]
check(any(a.text() == "Keyboard Shortcuts (?)" for a in help.actions()), "Help ▸ Keyboard Shortcuts")
print("ALL OK")
os._exit(0)
