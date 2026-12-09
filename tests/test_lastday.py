#
# headless test: QT_QPA_PLATFORM=offscreen python3 tests/test_lastday.py
# quitting and starting again shows the day shown when it quit
#
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp()
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
import mainwin
from util import ocrworker
import sandbox
d = tempfile.mkdtemp()
img = QImage(400, 300, QImage.Format.Format_RGB32); img.fill(QColor(240, 240, 230))
for n in ("day261005", "day261006", "day261007", "day261012", "htfrangos"):
	img.save(os.path.join(d, n + ".png"))
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])
app = QApplication(sys.argv)
w = mainwin.MainWindow(d); w.show(); app.processEvents()
ok = w.current.name == "day261012.png"
print("ok" if ok else "FAIL", "opens on the newest day")
w.show_(w.journal.find("day261006.png")); app.processEvents()
w.close(); app.processEvents()
w2 = mainwin.MainWindow(d); w2.show(); app.processEvents()
ok2 = w2.current is not None and w2.current.name == "day261006.png"
print("ok" if ok2 else "FAIL", "started again on the day shown when it quit")
w2.show_(w2.journal.find("day261012.png")); app.processEvents()
w2.close(); app.processEvents()
img.save(os.path.join(d, "day261013.png"))
w3 = mainwin.MainWindow(d); w3.show(); app.processEvents()
ok3 = w3.current is not None and w3.current.name == "day261013.png"
print("ok" if ok3 else "FAIL", "quit on the newest day, started on the newest one, newer")
ok2 = ok2 and ok3
w3.close()
print("ALL OK" if ok and ok2 else "FAILED", flush=True)
os._exit(0 if ok and ok2 else 1)
