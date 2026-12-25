#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_indworker.py
# The indicators of the charts run in processes of their own (indworker.py),
# several at once (each script's on its own), as the six charts of the
# multi-TF view need them, with the same results as in the program, kept
# on disk; a run is stopped by cancel.
#
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

def main():
	os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
	import numpy as np
	from datetime import date
	from PySide6.QtCore import QCoreApplication
	app = QCoreApplication(sys.argv)
	import m15
	import query
	import indicators
	import indworker
	days = [n for n in range(query.dayn(date(2026, 3, 2)), query.dayn(date(2026, 3, 9))) if (n + 3) % 7 < 5]
	J = tempfile.mkdtemp()
	rows = []
	for k, n in enumerate(days):
		for c in range(23 * 60):
			wall = n * 86400 + (-6 * 3600) + c * 60
			t = wall - m15.nyoffset(wall + 5 * 3600)
			p = 1000 + 40 * np.sin((k * 1380 + c) / 300.0) + k
			rows.append([t, p, p + 1, p - 1, p + 0.25])
	rows = np.array(rows, dtype=float)
	m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 1)), rows)
	m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 15)), m15.resample(rows, 15))
	data, low = m15.Data(J), m15.Data(J, 1)
	src = tempfile.mkdtemp()
	script = os.path.join(src, "Avg.txt")
	with open(script, "w") as f:
		f.write('indicator("Avg", overlay = true)\nplot(ta.sma(close, 20))\nif barstate.islast\n    label.new(bar_index, high, "last")\n')
	upto = int(data.t[-1]) + 900
	todo = [("Avg", script, ("k", tf), {}) for tf in (1,)]
	out = indworker.run(J, len(data), 1, len(low), 1, upto, todo, 0)
	r = out[("k", 1)]
	check(r.error is None and r.labels and r.S is None, "a run in the worker's own data, sent back without its bars")
	check(indworker.run(J, len(data) + 1, 1, len(low), 1, upto, todo, 0) is None, "none when the data on disk isn't the one asked for")
	two = [("Avg", script, ("a", 1), {}), ("Long", script, ("b", 1), {})]
	out = indworker.run(J, len(data), 1, len(low), 1, upto, two, 0, {"Avg": 50, "Long": 200})
	job = indicators.Job(("d", 1), data, low, 1, upto, two)
	job.bars = {"Avg": 50, "Long": 200}
	indicators.withbars(job, out)
	check(out[("a", 1)].S.n == 50 and out[("b", 1)].S.n == 200, "each script on the bars set for it, given back in the program")
	indicators.KEEP = 100
	jobs = []
	for tf in (1, 3, 5, 15, 60, 240):
		jobs.append(indicators.Job(("d", tf), data, low, tf, upto, [("Avg", script, ("run", tf), {})]))
	run = indicators.runner()
	check(run.ctx is not None, "the runner can start processes")
	got = []
	run.done.connect(lambda: got.append(1))
	t0 = time.time()
	for j in jobs:
		run.submit(j)
	check(len(run.busy) == 6 and not run.jobs, "the six charts run in the processes, none in the thread")
	while len(got) < 6 and time.time() - t0 < 60:
		app.processEvents()
		time.sleep(0.01)
	check(all(("run", tf) in indicators._cache for tf in (1, 3, 5, 15, 60, 240)), f"all made, in {time.time() - t0:.1f}s")
	pids = sorted(p.pid for p in run.processes())
	check(2 <= len(pids) <= indicators.NPROCS,
		f"at once, in {len(pids)} of the {indicators.NPROCS} processes")
	got.clear()
	run.submit(indicators.Job(("d", 15), data, low, 15, upto - 900, [("Avg", script, ("again", 15), {})]))
	t0 = time.time()
	while not got and time.time() - t0 < 30:
		app.processEvents()
		time.sleep(0.01)
	check(("again", 15) in indicators._cache and sorted(p.pid for p in run.processes()) == pids,
		"a new cut: run again in the same processes")
	# the scripts of a chart each on its own, at once; their runs kept on disk
	slow = os.path.join(src, "Slow.txt")
	with open(slow, "w") as f:
		f.write('indicator("Slow", overlay = true)\nvar float s = 0\nfor i = 0 to 1500\n    s := s + math.sqrt(i + close)\nplot(s)\n')
	many = [(f"Slow{k}", slow, ("slow", k), {}) for k in range(indicators.NPROCS)]
	one = time.time()
	indicators.compute(indicators.Job(("d", 15, "one"), data, low, 15, upto, [("Slow", slow, ("solo", 0), {})]))
	one = time.time() - one
	got.clear()
	t0 = time.time()
	run.submit(indicators.Job(("d", 15, "many"), data, low, 15, upto, many))
	while len(got) < len(many) and time.time() - t0 < 60:
		app.processEvents()
		time.sleep(0.01)
	took = time.time() - t0
	check(all(t[2] in indicators._cache for t in many) and took < one * len(many) * 0.8,
		f"{len(many)} scripts of a chart at once: {took:.2f}s, one alone {one:.2f}s")
	check(indworker.readrun(J, ("slow", 1)) is not None and indworker.readrun(J, ("slow", 99)) is None,
		"each run kept on disk, in the journal")
	kept = indworker.readrun(J, ("slow", 1))
	check(kept.S is None and kept.plots and list(kept.plots) == list(indicators._cache[("slow", 1)].plots), "without its bars, as made")
	with open(indworker.runfile(J, ("slow", 1)), "wb") as f:
		f.write(b"not a run")
	check(indworker.readrun(J, ("slow", 1)) is None, "a file cut short: made again")
	indworker.forget(J)
	check(not os.listdir(os.path.join(J, indworker.CACHEDIR)), "Clear Indicator Cache forgets them")
	# the days around the one shown, run when the processes are free
	import dataview
	indicators.DIR = src
	day = data.days()[2]
	g = dataview.Geom(data, "d", day, 15)
	chart, at, todo = indicators.needed(data, None, g, 15, names=["Avg"])
	check(todo and not os.path.exists(indworker.runfile(J, todo[0][2])), "a day not run yet")
	got.clear()
	indicators.prefetch(data, None, g, 15, ["Avg"])
	t0 = time.time()
	while not got and time.time() - t0 < 30:
		app.processEvents()
		time.sleep(0.01)
	check(os.path.exists(indworker.runfile(J, todo[0][2])), "prefetched: kept on disk for when it is shown")
	run.busy[("busy",)] = None
	run.ahead = []
	other = dataview.Geom(data, "d", data.days()[3], 15)
	indicators.prefetch(data, None, other, 15, ["Avg"])
	check(not run.ahead, "not while charts shown wait for theirs")
	del run.busy[("busy",)]
	same = indicators.Job(("d", 1), data, low, 1, upto, [("Avg", script, ("thread", 1), {})])
	indicators.compute(same)
	a, b = indicators._cache[("run", 1)], indicators._cache[("thread", 1)]
	check(len(a.labels) == len(b.labels) and a.S.n == b.S.n and list(a.plots) == list(b.plots), "as they are made in the program")
	# a window moved stops its own runs only (Francisco, Dec 25: a multi-TF
	# window open made scrolling slow, its panes drawn again and again)
	import threading
	from types import SimpleNamespace
	other = m15.Data(J)
	mine = SimpleNamespace(chart=(id(data), "d", 1, 15), stop=threading.Event(), futures=[])
	theirs = SimpleNamespace(chart=(id(other), "d", 1, 15), stop=threading.Event(), futures=[])
	ahead = SimpleNamespace(chart=("prefetch", id(data), "d", 2, 15), stop=threading.Event(), futures=[])
	run.busy.update({mine.chart: mine, theirs.chart: theirs, ahead.chart: ahead})
	at = run.epoch.value
	indicators.cancel(data)
	check(mine.stop.is_set() and ahead.stop.is_set() and not theirs.stop.is_set() and list(run.busy) == [theirs.chart]
		and run.epoch.value == at, "a window's runs stopped, those of another window go on")
	indicators.cancel()
	check(theirs.stop.is_set() and not run.busy and run.epoch.value == at + 1, "all of them, without a window")
	procs = run.processes()
	indicators.shutdown()
	time.sleep(0.5)
	check(procs and all(not p.is_alive() for p in procs), "stopped on quitting")
	print("ALL OK")

if __name__ == "__main__":
	main()
