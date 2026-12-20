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
line   := name ':=' [text]      # text named, for the queries after it
        | query
query  := ('count' | 'list') [cond] clause*  # a path alone is what is counted
        | 'share' cond clause*
        | ('dist' | 'avg' | 'median' | 'min' | 'max' | 'sum') expr clause*
clause := 'by' key [',' key]
        | 'where' cond
        | 'among' path
        | 'in' span
        | ('tf' | 'on') tf
key    := 'weekday' | 'month' | 'monthname' | 'year' | 'quarter'
        | 'hour' | 'session' | 'macro' | expr
span   := 'last' [number] ('day' | 'week' | 'month' | 'year') ['s']
        | date ['..' date]
date   := yyyy | yyyy '-' mm | yyyy '-' mm '-' dd
tf     := number | ('m' | 'h') digits | digits ('m' | 'h')
cond   := and ('or' and)*
and    := not ('and' not)*
not    := 'not' not | atom
atom   := '(' cond ')'
        | expr 'is' ['not'] (name | number)
        | expr cmp expr
        | expr 'inside' expr
        | expr verb expr ('then' step)*
        | expr ('then' step)+    # x then y: the period takes x, then y
        | expr                   # a period with candles, a number not 0
cmp    := '>=' | '<=' | '!=' | '==' | '=' | '>' | '<'
step   := [expr] verb expr       # who did it, the one before if not said
        | expr                   # did the same to this one
verb   := 'takes' | 'soups' | 'touches' | 'rejects' | 'fills'
        | 'above' | 'below' | 'closes' ('above' | 'below')
expr   := term (('+' | '-') term)*
term   := factor (('*' | '/') factor)*
factor := number | '-' factor | '(' expr ')'
        | '(' 'when' cond ')' attrs  # when its events happened
        | path
path   := ('prev' | 'next') [number] path
        | (window | name) attrs
attrs  := ('.' name)*
window := time '-' time          # a part of the day, from 18:00 to 17:00
time   := h[h] ':' mm | hhmm
name   := letter (letter | digit | '_')*  # not a keyword
text   := any characters          # a part of a query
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
	"below", "closes", "among", "last", "soups", "touches", "inside", "rejects", "fills"}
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
		q = {"by": [], "where": None, "in": None, "tf": None, "among": None}
		kind, v, _ = self.peek()
		if v not in STATS:
			self.fail("a query starts with " + ", ".join(STATS))
		self.k += 1
		q["stat"] = v
		if v == "share":
			q["what"] = self.cond()
		elif v in ("count", "list"):
			start = self.k
			q["what"] = self.path() if not self.at("where", "by", "in", "tf", "on", "") else None
			if q["what"] is not None and self.at("is", ">", "<", ">=", "<=", "=", "==", "!=", "inside", "and", "or", *VERBS):
				self.k = start	# list day is consolidation: the condition of what is listed
				q["where"] = self.cond()
		else:
			q["what"] = self.expr()
		while self.peek()[0] != "end":
			if self.take("by"):
				q["by"].append(self.key())
				while self.take(","):
					q["by"].append(self.key())
			elif self.take("where"):
				c = self.cond()
				q["where"] = c if q["where"] is None else ("and", q["where"], c)
			elif self.take("among"):
				q["among"] = self.path()
			elif self.take("in"):
				q["in"] = self.span()
			elif self.take("tf", "on"):
				q["tf"] = self.tf()
			else:
				self.fail("expected by, where, in or tf")
		if len(q["by"]) > 2:
			raise QueryError("at most two keys after by")
		return q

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
		if self.at("(") and not self.peek(1)[1] == "when":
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
		if self.take("is"):
			neg = self.take("not")
			kind, v, pos = self.peek()
			if kind not in ("word", "num"):
				self.fail("expected what it is")
			self.k += 1
			return ("is", a, v, neg)
		for op in (">=", "<=", "!=", "==", "=", ">", "<"):
			if self.take(op):
				return ("cmp", "==" if op == "=" else op, a, self.expr())
		if self.take("inside"):
			return ("inside", a, self.expr())
		if self.at(*VERBS):
			return self.seq(a)
		if self.at("then"):
			return self.seq(None, a)
		return ("true", a)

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
		if self.at("(") and self.peek(1)[1] == "when":
			self.k += 2
			s = self.cond()
			if s[0] != "seq":
				raise QueryError("when takes what happened: (when day takes asia.low)", pos)
			self.need(")")
			return ("when", s, self.attrs())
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

def parsehour(s):
	"""09:30 or 0930 in hours"""
	h, m = s.split(":") if ":" in s else (s[:-2], s[-2:])
	return int(h) + int(m) / 60

def parse(text):
	p = Parser(text)
	return p.query()
