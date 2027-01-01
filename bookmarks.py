#
# Bookmarks of a journal: names for a chart of the data (a day, a week,
# all the data, in a time frame, maybe with one study) or for a capture,
# kept in groups and subgroups in bookmarks.txt, in the journal's folder.
# A group is a line of its own, with what is in it below it, one tab in;
# a bookmark is a line "name = what it shows" (see parsetarget). This is
# the file and its tree; bookmarkwin.py, the menu and the form.
#
import os
from dataclasses import dataclass, field
from datetime import date

import m15

FILE = "bookmarks.txt"
HEADER = """# DayJournal bookmarks: a group is a line of its own, what is in it below
# it one tab in; a bookmark is "name = data kind day tf study" (a chart of
# the data: kind d, w, h, gw or g; - for no day, tf or study),
# "name = capture file" (a capture) or "name = query tf text" (a query
# of View ▸ Queries, run in tf)
"""
SEP = " = "		# between a bookmark's name and its target
NONE = "-"		# a part of a target there is not
DATA = "data"	# a target that is a chart of the data
CAPTURE = "capture"	# a target that is a capture
QUERY = "query"	# a target that is a query (query.py), run in the Queries window
DATAKINDS = ("d", "w", "h", "gw", "g")	# day, week, all the data, week's and month's global drawings
DAYFMT = "%Y-%m-%d"

@dataclass
class Mark:
	"""a bookmark: its name and the text of what it shows (parsetarget);
	a text not understood is kept as it is, to be written back"""
	name: str
	target: str

@dataclass
class Group:
	"""a group of bookmarks and groups"""
	name: str
	kids: list = field(default_factory=list)

def cleanname(n):
	"""name n as one line that reads back as the same name"""
	n = " ".join(str(n).split())
	return n.replace(SEP.strip(), "-") if n else ""

def datatarget(kind, day, tf, study):
	"""the text of a chart of the data: of kind (DATAKINDS) and day (None
	for all the data), in tf (None: any), with study (None: all its drawings)"""
	parts = [DATA, kind, day.strftime(DAYFMT) if day is not None else NONE,
		m15.tfname(tf) if tf else NONE, cleanname(study) if study else NONE]
	return " ".join(parts)

def capturetarget(name):
	"""the text of the capture of file name"""
	return f"{CAPTURE} {name}"

def querytarget(text, tf):
	"""the text of query text, run in tf"""
	return f"{QUERY} {m15.tfname(tf)} {' '.join(text.split())}"

def parsetarget(text):
	"""what target text shows: (DATA, kind, day, tf, study), (CAPTURE,
	name) or (QUERY, tf, text), day, tf and study None when not given;
	None when it is not understood"""
	what, _, rest = (text or "").strip().partition(" ")
	if what == CAPTURE and rest.strip():
		return (CAPTURE, rest.strip())
	if what == QUERY:
		tf, _, q = rest.strip().partition(" ")
		t = m15.parsetf(tf)
		return (QUERY, t, q.strip()) if t is not None and q.strip() else None
	if what != DATA:
		return None
	parts = rest.split(" ", 3)
	if len(parts) < 3 or parts[0] not in DATAKINDS:
		return None
	kind, d, tf = parts[:3]
	study = parts[3].strip() if len(parts) > 3 else NONE
	try:
		day = date.fromisoformat(d) if d != NONE else None
	except ValueError:
		return None
	if day is None and kind != "h":
		return None
	t = m15.parsetf(tf) if tf != NONE else None
	if tf != NONE and t is None:
		return None
	return (DATA, kind, day, t, study if study != NONE else None)

def parse(text):
	"""the bookmarks and groups of the text of a bookmarks file, as a list"""
	top = []
	stack = [(-1, top)]	# (indent, list) of the groups the lines go in
	for line in text.splitlines():
		body = line.lstrip("\t")
		if not body.strip() or body.startswith("#"):
			continue
		depth = len(line) - len(body)
		while stack[-1][0] >= depth:
			stack.pop()
		kids = stack[-1][1]
		if SEP in body:
			name, _, target = body.partition(SEP)	# names have no " = " (cleanname)
			kids.append(Mark(name.strip(), target.strip()))
		else:
			g = Group(body.strip())
			kids.append(g)
			stack.append((depth, g.kids))
	return top

def totext(nodes):
	"""the text of a bookmarks file with nodes"""
	lines = []
	def add(nodes, depth):
		for n in nodes:
			if isinstance(n, Group):
				lines.append("\t" * depth + cleanname(n.name))
				add(n.kids, depth + 1)
			else:
				lines.append("\t" * depth + cleanname(n.name) + SEP + n.target)
	add(nodes, 0)
	return HEADER + "".join(line + "\n" for line in lines)

def load(dir):
	"""the bookmarks of the journal in dir: [] when it has none"""
	try:
		with open(os.path.join(dir, FILE), encoding="utf-8") as f:
			return parse(f.read())
	except FileNotFoundError:
		return []

def save(dir, nodes):
	"""keep nodes as the bookmarks of the journal in dir (OSError if it can't)"""
	path = os.path.join(dir, FILE)
	tmp = path + ".new"
	with open(tmp, "w", encoding="utf-8") as f:
		f.write(totext(nodes))
	os.replace(tmp, path)

def grouppaths(nodes, above=()):
	"""the paths (tuples of names) of every group in nodes, in order"""
	got = []
	for n in nodes:
		if isinstance(n, Group):
			p = above + (n.name,)
			got.append(p)
			got += grouppaths(n.kids, p)
	return got

def groupof(nodes, path):
	"""the list of what is in the group of path (() for the top), the
	groups on it that are not there made"""
	for name in path:
		g = next((n for n in nodes if isinstance(n, Group) and n.name == name), None)
		if g is None:
			g = Group(name)
			nodes.append(g)
		nodes = g.kids
	return nodes

def marks(nodes):
	"""every bookmark in nodes, in order"""
	got = []
	for n in nodes:
		got += marks(n.kids) if isinstance(n, Group) else [n]
	return got

def parsepath(text):
	"""the path of a group written as names between slashes: "ICT / FVGs" """
	return tuple(cleanname(p) for p in text.split("/") if cleanname(p))

def pathtext(path):
	return " / ".join(path)
