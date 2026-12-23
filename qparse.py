#
# The language of queries (see query.py, which runs them): tokens and a
# recursive descent Parser into tuples, the trees query.Run evaluates.
# No candles and no widgets here. GRAMMAR below is its grammar.
#
#	count day where day is uptrend
#	share day takes asia.low then asia.high tf 5
#
import re
from datetime import date, timedelta

# the grammar of the language, in the notation of all the grammars: 'x'
# is the text x, [a] is a or nothing, a* none or more of a, a+ one or
# more, a | b either, ( ) group and # starts a comment. Case is ignored.
# The manual and doc/DESIGN.md show it as it is here (tests/test_grammars.py).
GRAMMAR = """
line    := name ':=' [text]     # names text, for the queries after it
         | query
query   := ('count' | 'list') [units] [cond] clause*  # where cond
         | 'share' cond [over] clause*
         | 'dist' value [over] clause*
         | ('avg' | 'median' | 'min' | 'max' | 'sum') number [over] clause*
over    := ('of' | 'for') units  # what it is worked out over
units   := ('day' | 'week' | 'month' | 'year' | 'session' | 'macro') ['s']
clause  := 'by' key [',' key]
         | 'where' cond
         | 'in' span
         | ('on' | 'tf') tf
key     := 'weekday' | 'month' | 'monthname' | 'year' | 'quarter'
         | 'hour' | 'session' | 'macro' | value
span    := 'last' [digits] ('day' | 'week' | 'month' | 'year') ['s']
         | date ['..' date]
date    := yyyy | yyyy '-' mm | yyyy '-' mm '-' dd
tf      := digits | ('m' | 'h') digits | digits ('m' | 'h')  # m5, h1

# periods
period  := unit | weekday | sess | 'session' | 'macro' | monthnm
         | hour | window
         | ('prev' | 'next') [digits] period
         | period '.' period      # mon.asia: the Asia of Monday
unit    := 'year' | 'month' | 'week' | 'day'
weekday := 'mon' | 'tue' | 'wed' | 'thu' | 'fri'
sess    := 'asia' | 'london' | 'nyam' | 'nypm'
monthnm := 'jan' | 'feb' | 'mar' | 'apr' | 'may' | 'jun'
         | 'jul' | 'aug' | 'sep' | 'oct' | 'nov' | 'dec'
hour    := 'h' digits             # h9: 09:00 to 10:00
window  := clock '-' clock        # 08:30-10:00, from 18:00 to 17:00
clock   := h[h] ':' mm | hhmm

# gaps and fair value gaps
zone    := [period '.'] gap
         | period '.' ['last'] ['bull' | 'bear'] 'fvg' [fvgtf]
         | zone '.' ('q1' | 'q2' | 'q3' | 'q4')  # a quarter, from the bottom
gap     := 'rthog' | 'ndog' | 'nwog' | 'premarket'  # premarket: its range
fvgtf   := ['m'] digits | 'h' digits  # fvg5: found on m5 candles

# values
extreme := period '.' ('high' | 'low' | 'limit')  # a price, and when it
                                  # was made; limit: the high or the low
price   := extreme ['.' 'price']
         | period '.' ('open' | 'close' | 'mid' | 'ce' | 'dq' | 'uq')
         | zone '.' ('high' | 'low' | 'limit' | 'ce' | 'mid' | 'dq' | 'uq'
           | 'settle' | 'open')   # settle, open: of a gap
time    := extreme | (period | zone) '.' 'start'
number  := term (('+' | '-') term)*
term    := factor (('*' | '/') factor)*
factor  := digits ['.' digits] | '-' factor | '(' number ')' | price
         | period '.' ('range' | 'move' | 'rel' | 'swings')
         | period '.' ['bull' | 'bear'] 'fvgs' [fvgtf]  # how many
         | zone '.' ('size' | 'range')
         | time '.' ('hour' | 'minute')
         | ('hour' | 'minute') 'when' events  # of the moment the last
value   := number                             # of them happened
         | time '.' ('time' | 'day' | 'session' | 'date')
         | ('time' | 'day' | 'session' | 'date') 'when' events
         | period '.' ('dir' | 'cond' | 'away' | 'big')
         | zone '.' 'dir'         # up, down; of an FVG bull, bear
         | price '.' gap          # where it is in the gap: above,
                                  # q4 (the top quarter)...q1, below

# conditions
cond    := and ('or' and)*
and     := not ('and' not)*
not     := 'not' not | atom
atom    := '(' cond ')'
         | period                 # it has candles
         | period ['not'] state
         | period 'is' ['not'] (condnm | state)
         | value 'is' ['not'] (word | digits | group)  # what it is
         | (number | time) cmp (number | time)
         | price 'inside' (period | zone)
         | events
state   := 'trending' | 'uptrending' | 'downtrending'  # is trend...
         | 'consolidating' | 'ranging'         # is consolidation
         | 'choppy'                            # is chopping
         | 'reversing' | 'upreversing' | 'downreversing'  # is reversal...
         | 'away' | 'upaway' | 'downaway'      # is trendaway...
         | 'big' | 'upbig' | 'downbig'         # is bigtrend...
         | 'up' | 'down'                       # is up, is down
condnm  := 'uptrend' | 'downtrend' | 'upreversal' | 'downreversal'
         | 'consolidation' | 'chopping'  # its condition; consolidation
                                  # is either of these two
         | 'upaway' | 'downaway'          # trending away from its open
         | 'upbig' | 'downbig'            # a big trend
         | 'trend' | 'reversal' | 'trendaway' | 'bigtrend'  # either way
group   := 'trend' | 'reversal' | 'consolidation' | 'trendaway'
         | 'bigtrend'             # either of two, as above
         | 'inside' | 'upper' | 'lower'  # q1-q4, q3-q4, q1-q2
cmp     := '>=' | '<=' | '!=' | '==' | '=' | '>' | '<'
events  := event ('then' step)*  # each after the one before
         | extreme ('then' extreme)+  # the period takes one, then the next
event   := period does
step    := event | does           # by the period before
         | level                  # the same again, to this level
does    := ('takes' | 'soups') extreme
         | ('above' | 'below' | 'closes' ('above' | 'below')
           | 'touches' | 'rejects') price
         | 'fills' zone
level   := price | zone
name    := letter (letter | digit | '_')*  # defined with :=
text    := any characters             # a part of a query

# shorthands
# list day soups x        is  list day where day soups x: a cond after
#                             units starting with what follows a period
#                             (a verb, a state, is) is about them
# day soups asia.limit    is  day soups asia.high or day soups asia.low:
#                             each limit in an atom is the high or the low
# time when day takes asia.limit   the first of them that happened
"""

STATS = ["count", "share", "dist", "avg", "median", "min", "max", "sum", "list"]

class QueryError(Exception):
	"""a query that can't be read or run: pos is where in its text"""
	def __init__(self, msg, pos=None):
		super().__init__(msg)
		self.pos = pos

TOKEN = re.compile(r"""
	(?P<ws>\s+)
	|(?P<window>(?:\d{1,2}:\d{2}\s*-\s*\d{1,2}:?\d{2}|\d{1,2}:?\d{2}\s*-\s*\d{1,2}:\d{2}|\d{4}-\d{4})(?!\d))
	|(?P<date>\d{4}-\d{2}(-\d{2})?)
	|(?P<num>\d+(\.\d+)?)
	|(?P<op>\.\.|>=|<=|!=|==|[<>=().,+\-*/%])
	|(?P<word>[A-Za-z_][A-Za-z0-9_]*)
	""", re.X)

def tokens(text):
	out = []
	pos = 0
	while pos < len(text):
		m = TOKEN.match(text, pos)
		if not m:
			raise QueryError(f"what is “{text[pos]}”?", pos)
		kind = m.lastgroup
		if kind != "ws":
			v = m.group()
			out.append((kind, v.lower() if kind == "word" else v, pos))
		pos = m.end()
	out.append(("end", "", len(text)))
	return out

KEYWORDS = {"by", "where", "in", "tf", "on", "and", "or", "not", "is", "then", "when", "takes", "above",
	"below", "closes", "of", "for", "last", "soups", "touches", "inside", "rejects", "fills"}
# what a query counts, after of or for: days, weeks... (the word: its unit)
UNITWORDS = {w + s: w for w in ("year", "month", "week", "day", "session", "macro") for s in ("", "s")}
# the states a period is in, said after it (asia trending): what is reads
STATES = {"trending": "trend", "uptrending": "uptrend", "downtrending": "downtrend",
	"consolidating": "consolidation", "ranging": "consolidation", "choppy": "chopping",
	"reversing": "reversal", "upreversing": "upreversal", "downreversing": "downreversal",
	"away": "trendaway", "upaway": "upaway", "downaway": "downaway",
	"big": "bigtrend", "upbig": "upbig", "downbig": "downbig", "up": "up", "down": "down"}
# what the time of an event has (session when day takes asia.low)
TIMEATTRS = ("time", "hour", "minute", "session", "day", "date")
VERBS = {"takes", "above", "below", "closes", "soups", "touches", "rejects", "fills"}

# the tree: tuples
#	("num", x)  ("name", word)  ("path", base, [attrs])  base: ("unit", kind) ("rel", k, base) ("window", name, a, b)
#	("bin", op, a, b)  ("cmp", op, a, b)  ("is", a, value, neg)  ("and", a, b) ("or", a, b) ("not", a)
#	("seq", [(scope, verb, target, close)])  ("when", seq, [attrs])

class Parser:
	def __init__(self, text):
		self.text = text
		self.toks = tokens(text)
		self.k = 0

	def peek(self, off=0):
		return self.toks[min(self.k + off, len(self.toks) - 1)]

	def at(self, *values):
		kind, v, _ = self.peek()
		return v in values and kind in ("word", "op")

	def take(self, *values):
		if self.at(*values):
			self.k += 1
			return True
		return False

	def need(self, value, what=None):
		if not self.take(value):
			self.fail(f"expected {what or '“' + value + '”'}")

	def fail(self, msg):
		kind, v, pos = self.peek()
		raise QueryError(f"{msg}, not {('“' + v + '”') if v else 'the end'}", pos)

	def query(self):
		q = {"by": [], "where": None, "in": None, "tf": None, "unit": None, "what": None}
		kind, v, _ = self.peek()
		if v not in STATS:
			self.fail("a query starts with " + ", ".join(STATS))
		self.k += 1
		q["stat"] = v
		if v in ("count", "list"):
			q["unit"] = self.unit(False)
			q["where"] = self.listcond(q["unit"])
		elif v == "share":
			q["what"] = self.cond()
		else:
			q["what"] = self.expr()
		if q["unit"] is None and self.take("of", "for"):
			q["unit"] = self.unit(True)
		while self.peek()[0] != "end":
			if self.take("by"):
				q["by"].append(self.key())
				while self.take(","):
					q["by"].append(self.key())
			elif self.take("where"):
				c = self.cond()
				q["where"] = c if q["where"] is None else ("and", q["where"], c)
			elif self.take("in"):
				q["in"] = self.span()
			elif self.take("tf", "on"):
				q["tf"] = self.tf()
			else:
				self.fail("expected by, where, in or on")
		if len(q["by"]) > 2:
			raise QueryError("at most two keys after by")
		return q

	def listcond(self, unit):
		"""the cond after count or list [units], or None: list day soups
		x is list day where day soups x"""
		if self.peek()[0] == "end" or self.at(*CLAUSESTART):
			return None
		kind, v, pos = self.peek()
		if unit is not None and (self.at("is", "not", "then", *VERBS) or (kind == "word" and v in STATES)):
			self.k -= 1
			self.toks[self.k] = ("word", unit, self.toks[self.k][2])	# days: the unit, as a period
		return self.cond()

	def unit(self, need):
		"""days, weeks...: what is counted, as its unit (day); None if
		not said and not needed"""
		kind, v, pos = self.peek()
		if v in UNITWORDS and self.peek(1)[1] != ".":
			self.k += 1
			return UNITWORDS[v]
		if need:
			self.fail("expected what is counted: days, weeks, months, years, sessions or macros")
		return None

	def key(self):
		kind, v, _ = self.peek()
		if v in ("weekday", "month", "monthname", "year", "quarter", "hour", "session", "macro") and self.peek(1)[1] not in (".",):
			self.k += 1
			return ("key", v)
		return self.expr()

	def tf(self):
		kind, v, pos = self.peek()
		self.k += 1
		if kind == "num":
			return int(float(v))
		m = re.fullmatch(r"([mh])(\d+)|(\d+)([mh])", v) if kind == "word" else None
		if not m:
			raise QueryError("a time frame is m1, m5, h1 or a number of minutes", pos)
		unit, n = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
		return int(n) * (60 if unit == "h" else 1)

	def span(self):
		"""in 2025, in 2025-03, in 2024-03..2025-06, in last 6 months"""
		kind, v, pos = self.peek()
		if self.take("last"):
			kind, v, pos = self.peek()
			n = 1
			if kind == "num":
				n = int(float(v))
				self.k += 1
			kind, u, pos = self.peek()
			self.k += 1
			u = u.rstrip("s")
			if u not in ("day", "week", "month", "year"):
				raise QueryError("last how many days, weeks, months or years?", pos)
			return ("last", n, u)
		a = self.datelit()
		b = a
		if self.take(".."):
			b = self.datelit()
		return ("span", a[0], b[1])

	def datelit(self):
		kind, v, pos = self.peek()
		self.k += 1
		if kind == "num" and re.fullmatch(r"\d{4}", v):
			y = int(v)
			return date(y, 1, 1), date(y, 12, 31)
		if kind == "date":
			p = [int(x) for x in v.split("-")]
			if len(p) == 3:
				d = date(*p)
				return d, d
			y, mo = p
			return date(y, mo, 1), date(y + mo // 12, mo % 12 + 1, 1) - timedelta(days=1)
		raise QueryError("a date is 2025, 2025-03 or 2025-03-14", pos)

	# conditions
	def cond(self):
		a = self.andc()
		while self.take("or"):
			a = ("or", a, self.andc())
		return a

	def andc(self):
		a = self.notc()
		while self.take("and"):
			a = ("and", a, self.notc())
		return a

	def notc(self):
		if self.take("not"):
			return ("not", self.notc())
		return self.atom()

	def atom(self):
		if self.at("("):
			save = self.k
			self.k += 1
			try:
				c = self.cond()
				self.need(")")
				if not self.at("is", ">", "<", ">=", "<=", "=", "==", "!=", "+", "-", "*", "/", ".", "inside", *VERBS):
					return c
			except QueryError:
				pass
			self.k = save
		a = self.expr()
		state = self.state()
		if state is not None:
			return withlimits(("is", a, state[0], state[1]))
		if self.take("is"):
			neg = self.take("not")
			kind, v, pos = self.peek()
			if kind not in ("word", "num"):
				self.fail("expected what it is")
			self.k += 1
			return withlimits(("is", a, STATES.get(v, v) if kind == "word" else v, neg))
		for op in (">=", "<=", "!=", "==", "=", ">", "<"):
			if self.take(op):
				return withlimits(("cmp", "==" if op == "=" else op, a, self.expr()))
		if self.take("inside"):
			return withlimits(("inside", a, self.expr()))
		if self.at(*VERBS):
			return withlimits(self.seq(a))
		if self.at("then"):
			return withlimits(self.seq(None, a))
		return ("true", a)

	def state(self):
		"""a state said after a value (asia trending, mon not up): (what
		is reads, negated), or None"""
		neg = self.at("not") and self.peek(1)[1] in STATES and self.peek(1)[0] == "word"
		kind, v, _ = self.peek(1 if neg else 0)
		if kind != "word" or v not in STATES:
			return None
		self.k += 2 if neg else 1
		return STATES[v], neg

	def verb(self):
		"""takes, soups, touches, above, below, closes above, closes below: (verb, close)"""
		if self.take("closes"):
			if self.take("above"):
				return "above", True
			if self.take("below"):
				return "below", True
			self.fail("closes above or below")
		for v in ("takes", "soups", "touches", "rejects", "fills", "above", "below"):
			if self.take(v):
				return v, False
		self.fail("expected takes, soups, touches, rejects, fills, above or below")

	def seq(self, scope, target=None):
		"""scope takes x then y then scope2 above z: events, one after the other"""
		steps = []
		if target is not None:	# a bare “x then y”: takes, in the unit
			steps.append((None, "takes", target, False))
		else:
			v, close = self.verb()
			steps.append((scope, v, self.expr(), close))
		while self.take("then"):
			if self.at(*VERBS):
				v, close = self.verb()
				steps.append((steps[-1][0], v, self.expr(), close))
				continue
			x = self.expr()
			if self.at(*VERBS):
				v, close = self.verb()
				steps.append((x, v, self.expr(), close))
			else:
				s = steps[-1]
				steps.append((s[0], s[1], x, s[3]))
		return ("seq", steps)

	# expressions
	def expr(self):
		a = self.term()
		while self.at("+", "-"):
			op = self.peek()[1]
			self.k += 1
			a = ("bin", op, a, self.term())
		return a

	def term(self):
		a = self.factor()
		while self.at("*", "/"):
			op = self.peek()[1]
			self.k += 1
			a = ("bin", op, a, self.factor())
		return a

	def factor(self):
		kind, v, pos = self.peek()
		if kind == "num":
			self.k += 1
			return ("num", float(v))
		if self.take("-"):
			return ("bin", "-", ("num", 0.0), self.factor())
		if kind == "word" and v in TIMEATTRS and self.peek(1)[1] == "when":
			self.k += 2
			s = self.atom()
			if not isevents(s):
				raise QueryError(f"when takes what happened: {v} when day takes asia.low", pos)
			return ("when", s, [v] + self.attrs())
		if self.take("("):
			e = self.expr()
			self.need(")")
			return e
		return self.path()

	def attrs(self):
		out = []
		while self.take("."):
			kind, v, pos = self.peek()
			if kind != "word":
				self.fail("expected a name after the dot")
			self.k += 1
			out.append(v)
		return out

	def path(self):
		kind, v, pos = self.peek()
		if kind == "window":
			self.k += 1
			a, b = (parsehour(x.strip()) for x in v.split("-"))
			if a > b:
				a -= 24
			if a < -6 or b > 18:
				raise QueryError("a window of the day goes from 18:00 to 17:00", pos)
			base = ("window", v.replace(" ", ""), a, b)
		elif v in ("prev", "next"):
			self.k += 1
			k = 1 if v == "next" else -1
			if self.peek()[0] == "num":
				k *= int(float(self.peek()[1]))
				self.k += 1
			kind, w, pos = self.peek()
			if kind not in ("word", "window") or w in KEYWORDS:
				self.fail(f"expected a period after {v}")
			sub = self.path()	# prev day.high: the day before, then its high
			return ("path", ("rel", k, sub[1]), sub[2])
		elif kind == "word" and v not in KEYWORDS:
			self.k += 1
			base = ("name", v)
		else:
			self.fail("expected a period, like day, week, asia or mon")
		return ("path", base, self.attrs())

def withlimits(n):
	"""atom n with its limits (asia.limit) each the high or the low: n
	if it has none, else the or of every way of picking them"""
	vs = ways(n)
	return vs[0] if len(vs) == 1 else orof(vs)

def ways(n):
	"""every version of tree n, each limit in it the high or the low"""
	if isinstance(n, tuple) and n and n[0] == "path" and "limit" in n[2]:
		k = n[2].index("limit")
		return [v for side in ("high", "low") for v in ways(("path", n[1], n[2][:k] + [side] + n[2][k + 1:]))]
	if not isinstance(n, (tuple, list)):
		return [n]
	out = [[]]
	for x in n:
		out = [w + [y] for w in out for y in ways(x)]
	return [type(n)(w) for w in out]

def orof(ns):
	a = ns[0]
	for b in ns[1:]:
		a = ("or", a, b)
	return a

def isevents(n):
	"""whether n is what happened: a seq, or the or of seqs (limits)"""
	return n[0] == "seq" or (n[0] == "or" and isevents(n[1]) and isevents(n[2]))

OLDWHEN = re.compile(r"\(when\s+([^()]*?)\s*\)\.([a-z]+)")
OLDAMONG = re.compile(r"\bamong\s+(year|month|week|day|session|macro)\b(?!\.)")
OLDCOUNT = re.compile(r"^(count|list)\s+(?:(year|month|week|day|session|macro)\b(?!\.)\s*)?")
CLAUSESTART = ("where", "by", "in", "tf", "on", "of", "for")

def fromold(text):
	"""a query, or part of one, written before Dec 2026 in the words of now:
	(when e).session is session when e, among day is of days, count day
	takes x is count days where day takes x, list day is c is list days
	where day is c; one of now as it is"""
	t = OLDWHEN.sub(r"\2 when \1", text)
	t = OLDAMONG.sub(r"of \1s", t)
	m = OLDCOUNT.match(t)
	if m:
		stat, unit = m.group(1), m.group(2)
		rest = t[m.end():]
		first = rest.split(" ", 1)[0] if rest else ""
		if unit is None:
			if rest and first not in CLAUSESTART and first not in UNITWORDS:
				t = f"{stat} where {rest}"
		elif not rest or first in CLAUSESTART:
			t = f"{stat} {unit}s" + (" " + rest if rest else "")
		else:
			t = f"{stat} {unit}s where {unit} {rest}"
	return t

def parsehour(s):
	"""09:30 or 0930 in hours"""
	h, m = s.split(":") if ":" in s else (s[:-2], s[-2:])
	return int(h) + int(m) / 60

def parse(text):
	p = Parser(text)
	return p.query()
