#
# headless test: python3 tests/test_grammars.py
# The grammars of the little languages, kept with their parsers (GRAMMAR),
# are shown as they are in doc/MANUAL.md and doc/DESIGN.md, and name every
# word of the tables the parsers read.
#
import os
import sys

top = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, top)

import qparse
import query
import search
from pine import parse as pineparse

# (what, its grammar, its tables of words)
GRAMMARS = [
	("queries (qparse.py)", qparse.GRAMMAR, [qparse.STATS, qparse.KEYWORDS, qparse.STATES,
		qparse.TIMEATTRS, query.UNITS,
		query.WEEKDAYS, query.MONTHS, query.SESSIONS, query.CONDS, query.AWAY, query.BIG,
		query.GROUPS, query.GAPS, query.ATTRS]),
	("searches (search.py)", search.GRAMMAR, []),
	("aliases (search.py)", search.ALIASGRAMMAR, []),
	("Pine (pine/parse.py)", pineparse.GRAMMAR, []),
]
DOCS = ["MANUAL.md", "DESIGN.md"]

ok = True
def check(c, what):
	global ok
	print(("ok " if c else "FAIL ") + what)
	ok = ok and c

for what, g, tables in GRAMMARS:
	g = g.strip("\n")
	for d in DOCS:
		with open(os.path.join(top, "doc", d), encoding="utf-8") as f:
			text = f.read()
		check(f"```\n{g}\n```" in text, f"{d} shows the grammar of {what}")
	words = [w for t in tables for w in t]
	missing = [w for w in words if f"'{w}'" not in g]
	check(not missing, f"the grammar of {what} names its words {missing or ''}")
print("ALL OK" if ok else "FAILED")
sys.exit(0 if ok else 1)
