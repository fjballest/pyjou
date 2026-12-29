#
# headless test: python3 tests/test_orphans.py
# the indicators' processes end when the program that started them is
# gone, however it ended (Francisco, Dec 29: a quit left ten running).
#
import os
import signal
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import indworker

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

PARENT = """
import os, sys, time
sys.path.insert(0, %r)
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
import indworker
if __name__ == "__main__":
	ctx = multiprocessing.get_context("spawn")
	pool = ProcessPoolExecutor(2, mp_context=ctx, initializer=indworker.init, initargs=(None, os.getpid()))
	pids = {pool.submit(os.getpid).result() for _ in range(8)}
	print(" ".join(map(str, sorted(pids))), flush=True)
	time.sleep(60)
""" % os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

p = subprocess.Popen([sys.executable, "-c", PARENT], stdout=subprocess.PIPE, text=True)
pids = [int(x) for x in p.stdout.readline().split()]
check(pids and all(indworker.isalive(x) for x in pids), "its processes run: " + str(pids))
p.send_signal(signal.SIGKILL)	# no clean up at all
p.wait()
end = time.time() + 4 * indworker.ORPHANSECS + 2
while time.time() < end and any(indworker.isalive(x) for x in pids):
	time.sleep(0.2)
check(not any(indworker.isalive(x) for x in pids), "the program killed: they end by themselves")
check(not indworker.isalive(p.pid), "and so is it")
print("ALL OK")
