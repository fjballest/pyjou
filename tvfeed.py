#
# The latest candles of a symbol from TradingView's chart feed, as its web
# charts get them (the protocol tvdatafeed uses), with no more than the
# standard library: a small websocket client over ssl. TradingView sends
# at most about 5000 candles at once; so m1 reaches back three or four
# trading days. Without an account some symbols may be refused or late;
# with one, TV_USER=name and TV_PASS=password in ~/lib/tvbars (the file the
# tvbars script reads), else the login kept for TradingView in the system's
# store of logins: keychain, Credential Manager or Secret Service (accounts
# with 2FA or asked for a captcha can't log in so). For personal use; mind
# TradingView's terms. No widgets, so it runs on its own too:
#
#	python3 tvfeed.py CME_MINI:MNQ1! [minutes [candles]]
#
# prints the candles as CSV (time in seconds since 1970 UTC).
#
import base64
import json
import os
import random
import re
import shutil
import socket
import ssl
import string
import struct
import subprocess
import sys
import urllib.parse
import urllib.request

HOST = "data.tradingview.com"
MAXBARS = 5000
ROLLEPS = 1e-4	# back-adjustments closer than this are the same
ROLLRUN = 60	# candles a back-adjustment holds for to be a contract's

ANONYMOUS = "unauthorized_user_token"	# the token without a login
TVLOGIN = os.path.join("~", "lib", "tvbars")	# where the login is kept
TVSERVERS = ("www.tradingview.com", "tradingview.com")	# its names in the keychain
NOLOGIN = "without a login"	# in the error of a download that needs one (errmsg)
SESSIONUSER = "sessionid"	# the user name the browser's session is kept as

def tvbars():
	"""the TV_ settings of ~/lib/tvbars, the environment's first: {name: value}"""
	vals = {}
	try:
		with open(os.path.expanduser(TVLOGIN), encoding="utf-8") as f:
			for line in f:
				m = re.match(r"\s*(?:export\s+)?(TV_\w+)=(.*)", line)
				if m:
					vals[m.group(1)] = m.group(2).strip().strip("'\"")
	except OSError:
		pass
	vals.update((k, v) for k, v in os.environ.items() if k.startswith("TV_") and v)
	return vals

def credentials():
	"""(user, password) from the environment, ~/lib/tvbars or the
	keychain, else (None, None)"""
	vals = tvbars()
	user, pw = vals.get("TV_USER"), vals.get("TV_PASS")
	if not user or not pw:
		return keychain()
	return user, pw

def session():
	"""the cookie of a browser's session on TradingView (its sessionid,
	or the cookies as name=value; ...) from TV_SESSION in the environment
	or ~/lib/tvbars, else the keychain's (user SESSIONUSER), else None"""
	return tvbars().get("TV_SESSION") or keychain(SESSIONUSER)[1]

def keychain(user=None):
	"""(user, password) of TradingView, of that user if given, in the
	system's store of logins, else (None, None): none kept, or no such
	store here. The macOS keychain (security, an internet password for
	www.tradingview.com), the Windows Credential Manager (a generic
	credential tradingview.com, tradingview.com/sessionid for the session)
	or the Secret Service on Linux (secret-tool, kept with: secret-tool
	store --label=TradingView service tradingview.com user NAME)"""
	if sys.platform == "win32":
		return wincred(TVSERVERS[1], user)
	if shutil.which("security"):
		return maclogin(user)
	if shutil.which("secret-tool"):
		return secretlogin(TVSERVERS[1], user)
	return None, None

def savelogin(user, pw):
	"""keep the TradingView login in the system keychain, where
	credentials finds it: None, or why not. The password goes to the
	tool on its input, never on a command line (ps would show it)"""
	if "\n" in user + pw:
		return "a login can't have a new line"
	if shutil.which("security"):	# macOS: its interactive mode reads the command
		cmd = ["security", "-i"]
		text = (f"add-internet-password -U -s {TVSERVERS[0]} -r htps"
			f" -a {quoted(user)} -w {quoted(pw)}\n")
	elif shutil.which("secret-tool"):
		cmd = ["secret-tool", "store", "--label=TradingView", "service", TVSERVERS[1], "user", user]
		text = pw
	else:
		return f"no keychain here: put TV_USER=... and TV_PASS=... lines in {TVLOGIN}"
	r = subprocess.run(cmd, input=text, capture_output=True, text=True)
	if keychain(user) != (user, pw):
		return r.stderr.strip() or "the keychain didn't keep it"
	return None

def quoted(s):
	"""s as one word for security -i: in double quotes, \\ and " escaped"""
	return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'

def run(cmd):
	"""the output of cmd, or "" if it failed"""
	r = subprocess.run(cmd, capture_output=True, text=True)
	return r.stdout if r.returncode == 0 else ""

def maclogin(user=None):
	"""(user, password) kept for TradingView in the macOS keychain"""
	for server in TVSERVERS:
		cmd = ["security", "find-internet-password", "-s", server]
		find = cmd + ["-a", user] if user else cmd
		m = re.search(r'"acct"<blob>="(.*)"', run(find))
		pw = m and run(cmd + ["-a", m.group(1), "-w"]).rstrip("\n")
		if pw:
			return m.group(1), pw
	return None, None

def secretlogin(service, user=None):
	"""(user, password) kept for service in the Secret Service (Linux)"""
	cmd = ["secret-tool", "search", "service", service]
	if user:
		cmd += ["user", user]
	found = run(cmd)
	m = re.search(r"^attribute\.user = (.*)$", found, re.M)
	pw = m and run(["secret-tool", "lookup", "service", service, "user", m.group(1)]).rstrip("\n")
	if pw:
		return m.group(1), pw
	return None, None

def wincred(target, user=None):
	"""(user, password) of the generic credential target (target/user if
	user is given) in the Windows Credential Manager"""
	import ctypes
	from ctypes import wintypes

	class CREDENTIAL(ctypes.Structure):
		_fields_ = [("Flags", wintypes.DWORD), ("Type", wintypes.DWORD),
			("TargetName", wintypes.LPWSTR), ("Comment", wintypes.LPWSTR),
			("LastWritten", wintypes.FILETIME), ("CredentialBlobSize", wintypes.DWORD),
			("CredentialBlob", ctypes.POINTER(ctypes.c_char)), ("Persist", wintypes.DWORD),
			("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
			("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR)]
	GENERIC = 1
	advapi = ctypes.windll.advapi32
	if user:
		target += "/" + user
	p = ctypes.POINTER(CREDENTIAL)()
	if not advapi.CredReadW(target, GENERIC, 0, ctypes.byref(p)):
		return None, None
	try:
		c = p.contents
		pw = ctypes.string_at(c.CredentialBlob, c.CredentialBlobSize).decode("utf-16-le")
		return c.UserName, pw
	finally:
		advapi.CredFree(p)

def token():
	"""a session token for TradingView: that of the browser's session(),
	else signed in with credentials(), else ANONYMOUS"""
	cookie = session()
	if cookie:
		return sessiontoken(cookie)
	user, pw = credentials()
	if not user or not pw:
		return ANONYMOUS
	req = urllib.request.Request("https://www.tradingview.com/accounts/signin/",
		data=urllib.parse.urlencode({"username": user, "password": pw, "remember": "on"}).encode(),
		headers={"Referer": "https://www.tradingview.com", "User-Agent": "Mozilla/5.0"})
	with urllib.request.urlopen(req, timeout=20) as r:
		d = json.load(r)
	t = (d.get("user") or {}).get("auth_token")
	if not t:
		why = d.get("error") or d.get("code") or "no token"
		raise OSError(f"TradingView login failed: {why} (it may want a captcha:"
			f" keep the browser's sessionid cookie as user {SESSIONUSER} instead)")
	return t

def sessiontoken(cookie):
	"""the token of the browser's session with that cookie (sessionid's
	value, or name=value; ...), from TradingView's chart page as it is sent
	to it (its home page no longer has it)"""
	if "=" not in cookie:
		cookie = "sessionid=" + cookie
	req = urllib.request.Request("https://www.tradingview.com/chart/",
		headers={"Cookie": cookie, "User-Agent": "Mozilla/5.0"})
	with urllib.request.urlopen(req, timeout=20) as r:
		page = r.read().decode("utf-8", errors="replace")
	m = re.search(r'"auth_token":"([^"]+)"', page)
	if not m:
		raise OSError("TradingView: the browser's session is not signed in (expired?):"
			" keep its sessionid cookie again")
	return m.group(1)

class WS:
	"""a websocket client, text frames only"""
	def __init__(self, host, path):
		proxy = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
		if proxy and not urllib.request.proxy_bypass(host):	# through it, with CONNECT
			u = urllib.parse.urlsplit(proxy if "//" in proxy else "http://" + proxy)
			raw = socket.create_connection((u.hostname, u.port or 8080), timeout=30)
			auth = ""
			if u.username:
				cred = base64.b64encode(f"{urllib.parse.unquote(u.username)}:{urllib.parse.unquote(u.password or '')}".encode()).decode()
				auth = f"Proxy-Authorization: Basic {cred}\r\n"
			raw.sendall(f"CONNECT {host}:443 HTTP/1.1\r\nHost: {host}:443\r\n{auth}\r\n".encode())
			resp = b""
			while b"\r\n\r\n" not in resp:
				c = raw.recv(4096)
				if not c:
					raise OSError("the proxy closed the connection")
				resp += c
			if b" 200" not in resp.split(b"\r\n")[0]:
				raise OSError("the proxy refused: " + resp.split(b"\r\n")[0].decode(errors="replace"))
		else:
			raw = socket.create_connection((host, 443), timeout=30)
		self.s = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
		key = base64.b64encode(os.urandom(16)).decode()
		self.s.sendall((f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
			f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\nOrigin: https://www.tradingview.com\r\n"
			"User-Agent: Mozilla/5.0\r\n\r\n").encode())
		head = b""
		while b"\r\n\r\n" not in head:
			c = self.s.recv(4096)
			if not c:
				raise OSError("TradingView closed the connection")
			head += c
		head, self.buf = head.split(b"\r\n\r\n", 1)
		if b" 101 " not in head.split(b"\r\n")[0]:
			raise OSError("TradingView refused the connection: " + head.split(b"\r\n")[0].decode(errors="replace"))

	def read(self, n):
		while len(self.buf) < n:
			c = self.s.recv(65536)
			if not c:
				raise OSError("TradingView closed the connection")
			self.buf += c
		b, self.buf = self.buf[:n], self.buf[n:]
		return b

	def send(self, text, op=1):
		data = text.encode() if isinstance(text, str) else text
		n = len(data)
		head = bytes([0x80 | op])
		if n < 126:
			head += bytes([0x80 | n])
		elif n < 65536:
			head += bytes([0x80 | 126]) + struct.pack(">H", n)
		else:
			head += bytes([0x80 | 127]) + struct.pack(">Q", n)
		mask = os.urandom(4)
		self.s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

	def recv(self):
		"""the next text message (pings answered on the way)"""
		msg = b""
		while True:
			b0, b1 = self.read(2)
			n = b1 & 0x7f
			if n == 126:
				n = struct.unpack(">H", self.read(2))[0]
			elif n == 127:
				n = struct.unpack(">Q", self.read(8))[0]
			mask = self.read(4) if b1 & 0x80 else None
			data = self.read(n)
			if mask:
				data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
			op = b0 & 0x0f
			if op == 9:
				self.send(data, 10)
				continue
			if op == 8:
				raise OSError("TradingView closed the connection")
			msg += data
			if b0 & 0x80 and op in (0, 1, 2):
				return msg.decode(errors="replace")

	def close(self):
		try:
			self.s.close()
		except OSError:
			pass

def frame(func, params):
	m = json.dumps({"m": func, "p": params}, separators=(",", ":"))
	return f"~m~{len(m)}~m~{m}"

def bars(symbol, minutes=1, n=MAXBARS, extended=False, backadjust=False):
	"""the last n candles of symbol (EXCHANGE:SYMBOL, e.g. CME_MINI:MNQ1!)
	of so many minutes: [(t, open, high, low, close, volume)], t the start
	of the candle in seconds since 1970 (UTC), oldest first. With
	backadjust, those of a continuous future before each change of
	contract are moved by the difference between the contracts, as
	TradingView's charts do with B-ADJ"""
	ws = WS(HOST, "/socket.io/websocket")
	try:
		cs = "cs_" + "".join(random.choices(string.ascii_lowercase, k=12))
		sess = "extended" if extended else "regular"
		sym = {"symbol": symbol, "adjustment": "splits", "session": sess}
		if backadjust:
			sym["backadjustment"] = "default"
		tok = token()
		for f, p in (("set_auth_token", [tok]),
				("chart_create_session", [cs, ""]),
				("resolve_symbol", [cs, "symbol_1", "=" + json.dumps(sym)]),
				("create_series", [cs, "s1", "s1", "symbol_1", str(minutes), min(int(n), MAXBARS)])):
			ws.send(frame(f, p))
		out = {}
		while True:
			text = ws.recv()
			for part in re.split(r"~m~\d+~m~", text):
				if not part:
					continue
				if part.startswith("~h~"):	# heartbeat: echo it
					ws.send(f"~m~{len(part)}~m~{part}")
					continue
				try:
					d = json.loads(part)
				except ValueError:
					continue
				m, p = d.get("m"), d.get("p") or []
				if m in ("symbol_error", "series_error", "critical_error", "protocol_error"):
					raise OSError(errmsg(symbol, m, p, tok))
				if m in ("timescale_update", "du") and len(p) > 1 and isinstance(p[1], dict):
					for row in (p[1].get("s1") or {}).get("s", []):
						v = row.get("v") or []
						if len(v) >= 5:
							out[int(v[0])] = (int(v[0]), *map(float, v[1:5]), float(v[5]) if len(v) > 5 else 0.0)
				if m == "series_completed":
					return [out[t] for t in sorted(out)]
	finally:
		ws.close()

def errmsg(symbol, m, p, tok):
	"""what to say of the error m (params p) TradingView sent for symbol.
	Without a login it sends only daily candles of some feeds (CME
	futures), naming the symbol with _EOD: say how to log in"""
	if tok == ANONYMOUS and "_EOD:" in json.dumps(p):
		return (f"TradingView: {symbol}: {NOLOGIN} it sends only daily candles;"
			f" keep the login for {TVSERVERS[1]} in the system keychain,"
			f" or put TV_USER=... and TV_PASS=... lines in {TVLOGIN}")
	return f"TradingView: {symbol}: {m} {p[2:] if len(p) > 2 else ''}".strip()

def closed(rows, minutes, now):
	"""rows from bars without the candle still going at time now (s, UTC):
	its prices aren't its last ones yet"""
	return [r for r in rows if r[0] + minutes * 60 <= now]

def iscontinuous(symbol):
	"""whether symbol is a continuous future (NQ1!, ES2!), one that rolls"""
	return re.search(r"\d!$", symbol or "") is not None

def rollsof(raw, adj):
	"""the changes of contract in candles raw, from bars, seen in those
	of the same times back-adjusted (adj): [(t, delta)], t the time of
	the first candle of the new contract and delta what the older ones
	are moved by. TradingView moves them by a difference (not a ratio),
	the same for all the candles of a contract; so a change is where one
	difference held for ROLLRUN candles gives way to another that holds
	as long. Shorter runs are not: a candle that changed between the two
	requests (the last one, going on), or a tick off"""
	got = dict((r[0], r[4]) for r in raw)
	runs = []	# [t of its first candle, difference, candles]
	for r in adj:
		if r[0] not in got:
			continue
		d = r[4] - got[r[0]]
		if runs and abs(runs[-1][1] - d) <= ROLLEPS:
			runs[-1][2] += 1
		else:
			runs.append([r[0], d, 1])
	held = [x for x in runs if x[2] >= ROLLRUN]
	return [(b[0], round(a[1] - b[1], 6)) for a, b in zip(held, held[1:]) if abs(a[1] - b[1]) > ROLLEPS]

def writecsv(path, rows):
	"""rows as a CSV TradingView would export: time,open,high,low,close,Volume"""
	with open(path, "w", encoding="utf-8") as f:
		f.write("time,open,high,low,close,Volume\n")
		for r in rows:
			f.write(f"{r[0]},{r[1]:.10g},{r[2]:.10g},{r[3]:.10g},{r[4]:.10g},{r[5]:.10g}\n")

GUESSES = {	# the continuous future on TradingView of a symbol of the journal
	"NQ": "CME_MINI:NQ1!", "MNQ": "CME_MINI:MNQ1!", "ES": "CME_MINI:ES1!", "MES": "CME_MINI:MES1!",
	"YM": "CBOT_MINI:YM1!", "MYM": "CBOT_MINI:MYM1!", "RTY": "CME_MINI:RTY1!", "M2K": "CME_MINI:M2K1!",
	"GC": "COMEX:GC1!", "MGC": "COMEX_MINI:MGC1!", "SIL": "COMEX_MINI:SIL1!", "CL": "NYMEX:CL1!", "MCL": "NYMEX:MCL1!",
	"FDAX": "EUREX:FDAX1!", "FDXM": "EUREX:FDXM1!", "FDXS": "EUREX:FDXS1!",
	"NQ100": "CME_MINI:NQ1!", "US100": "CME_MINI:NQ1!",
	# the European indices as CFDs: TradingView sends their futures only to accounts that pay for them
	"DAX": "PEPPERSTONE:GER40", "GER40": "PEPPERSTONE:GER40", "DE40": "PEPPERSTONE:GER40",
	"ESTX50": "PEPPERSTONE:EUSTX50", "FTSE": "PEPPERSTONE:UK100", "UK100": "PEPPERSTONE:UK100",
	"CAC": "PEPPERSTONE:FRA40", "FRA40": "PEPPERSTONE:FRA40", "IBEX": "PEPPERSTONE:SPA35",
	"AEX": "PEPPERSTONE:NETH25", "MIB": "CAPITALCOM:IT40",
}

def guess(symbol):
	"""TradingView's symbol for the journal's symbol (MNQ: CME_MINI:MNQ1!)"""
	s = (symbol or "").upper()
	if ":" in s:
		return s
	if s in GUESSES:
		return GUESSES[s]
	s = re.sub(r"(1!|[FGHJKMNQUVXZ]\d{1,4})$", "", s)
	return GUESSES.get(s, f"CME_MINI:{s}1!" if s else "")

if __name__ == "__main__":
	if len(sys.argv) < 2:
		print("usage: tvfeed.py EXCHANGE:SYMBOL [minutes [candles]]", file=sys.stderr)
		sys.exit(2)
	rows = bars(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1, int(sys.argv[3]) if len(sys.argv) > 3 else MAXBARS)
	print("time,open,high,low,close,Volume")
	for r in rows:
		print(f"{r[0]},{r[1]:.10g},{r[2]:.10g},{r[3]:.10g},{r[4]:.10g},{r[5]:.10g}")
