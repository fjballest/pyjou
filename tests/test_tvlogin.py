#
# tests: python3 tests/test_tvlogin.py
# without a login TradingView sends only daily candles of CME futures
# (CME_MINI_EOD:MNQ1!): tvfeed says where to keep the login; it reads
# it from ~/lib/tvbars, else from the system keychain; a browser's session
# (its sessionid cookie) goes first, for TradingView may refuse a password
# with no captcha; other errors are told as they come
#
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ["HOME"] = tempfile.mkdtemp()
os.environ.pop("TV_USER", None)
os.environ.pop("TV_PASS", None)

import io
import urllib.request

import tvfeed

realkeychain = tvfeed.keychain
KEYCHAIN = {}	# what the keychain has, not the real one: {user: password}

def fakekeychain(user=None):
	for u, pw in KEYCHAIN.items():
		if user in (None, u) and (user or u != tvfeed.SESSIONUSER):
			return u, pw
	return None, None

tvfeed.keychain = fakekeychain

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

EOD = ["cs_x", "s1", "s1", "unsupported resolution: CME_MINI_EOD:MNQ1!, 1"]

check(tvfeed.credentials() == (None, None) and tvfeed.token() == tvfeed.ANONYMOUS,
	"no login without ~/lib/tvbars")
msg = tvfeed.errmsg("CME_MINI:MNQ1!", "series_error", EOD, tvfeed.ANONYMOUS)
check("login" in msg and tvfeed.TVLOGIN in msg, "daily candles only: says where the login goes")
msg = tvfeed.errmsg("CME_MINI:MNQ1!", "series_error", EOD, "a token")
check("unsupported resolution" in msg, "logged in: TradingView's error as it is")
msg = tvfeed.errmsg("X:Y", "symbol_error", ["cs_x", "symbol_1", "invalid symbol"], tvfeed.ANONYMOUS)
check(msg == "TradingView: X:Y: symbol_error ['invalid symbol']", "other errors as they come")

os.makedirs(os.path.join(os.environ["HOME"], "lib"))
KEYCHAIN["kc"] = "kcpw"
check(tvfeed.credentials() == ("kc", "kcpw"), "the keychain's login without ~/lib/tvbars")
with open(os.path.expanduser(tvfeed.TVLOGIN), "w", encoding="utf-8") as f:
	f.write("TV_USER=someone\nexport TV_PASS='secret'\n")
check(tvfeed.credentials() == ("someone", "secret"), "~/lib/tvbars first, then the keychain")
check(tvfeed.session() is None, "no browser session kept")

PAGE = 'window.user = {"username":"me","auth_token":"tok123","pro":true};'
sent = []
urls = []

def fakeurlopen(req, timeout=None):
	sent.append(req.get_header("Cookie"))
	urls.append(req.full_url)
	return io.BytesIO(PAGE.encode())

urllib.request.urlopen = fakeurlopen
KEYCHAIN[tvfeed.SESSIONUSER] = "abc"
check(tvfeed.session() == "abc", "the session kept in the keychain")
check(tvfeed.token() == "tok123" and sent[-1] == "sessionid=abc", "the session's token, before the password")
check(urls[-1].endswith("/chart/"), "the token from the chart page (the home page no longer has it)")
with open(os.path.expanduser(tvfeed.TVLOGIN), "a", encoding="utf-8") as f:
	f.write("TV_SESSION=sessionid=x; sessionid_sign=y\n")
check(tvfeed.token() == "tok123" and sent[-1] == "sessionid=x; sessionid_sign=y", "the cookies of ~/lib/tvbars as they are")
PAGE = "<html>not signed in</html>"
try:
	tvfeed.token()
	check(False, "a session expired")
except OSError as e:
	check("sessionid" in str(e), "a session expired says to keep a new one")

# the system keychain as macOS's security and Linux's secret-tool
# answer, with made up ones (shell scripts: not on Windows)
SECURITY = """#!/bin/sh
case "$3" in www.tradingview.com) ;; *) exit 44;; esac
case "$*" in
*sessionid*-w) echo 'sid';;
*sessionid*) echo '    "acct"<blob>="sessionid"';;
*-w) echo 'pw word';;
*) echo 'keychain: "login.keychain-db"'; echo '    "acct"<blob>="me@x.org"';;
esac
"""
SECRETTOOL = """#!/bin/sh
case "$1 $3" in
"search tradingview.com") echo 'attribute.user = me'; echo 'attribute.service = tradingview.com';;
"lookup tradingview.com") test "$5" = me && printf 'linuxpw';;
*) exit 1;;
esac
"""

def fake(bindir, name, script):
	"""a made up tool name in bindir that runs script"""
	path = os.path.join(bindir, name)
	with open(path, "w", encoding="utf-8") as f:
		f.write(script)
	os.chmod(path, 0o755)
	return path

if sys.platform != "win32":
	bindir = tempfile.mkdtemp()
	path = os.environ.get("PATH", "")
	os.environ["PATH"] = bindir
	sec = fake(bindir, "security", SECURITY)
	check(realkeychain() == ("me@x.org", "pw word"), "the login read from the keychain")
	check(realkeychain("sessionid") == ("sessionid", "sid"), "the session read from the keychain")
	os.remove(sec)
	check(realkeychain() == (None, None), "none without a keychain")
	fake(bindir, "secret-tool", SECRETTOOL)
	check(realkeychain() == ("me", "linuxpw"), "the login read from the Secret Service")

	# kept: given on the input of security -i (not on its command line),
	# with quotes and backslashes in it, read back as it was
	os.remove(os.path.join(bindir, "secret-tool"))
	store = os.path.join(bindir, "store.json")
	fake(bindir, "security", f"""#!{sys.executable}
import json, shlex, sys
store = {store!r}
if sys.argv[1] == "-i":
	w = shlex.split(sys.stdin.readline())
	kept = dict((f, w[i + 1]) for i, f in enumerate(w) if f in ("-s", "-a", "-w"))
	json.dump(dict(server=kept["-s"], acct=kept["-a"], pw=kept["-w"], argv=sys.argv), open(store, "w"))
	sys.exit(0)
try:
	k = json.load(open(store))
except OSError:
	sys.exit(44)
if sys.argv[3] != k["server"]:
	sys.exit(44)
print(k["pw"] if sys.argv[-1] == "-w" else '    "acct"<blob>="%s"' % k["acct"])
""")
	check(realkeychain() == (None, None), "nothing kept yet")
	pw = 'a "quoted" \\ pass word'
	tvfeed.keychain = realkeychain
	got = tvfeed.savelogin("me@x.org", pw)
	check(got is None, f"the login kept in the keychain ({got})")
	check(realkeychain() == ("me@x.org", pw), "and read back as typed")
	import json
	check(pw not in " ".join(json.load(open(store))["argv"]), "the password never on a command line")
	check(tvfeed.savelogin("me", "a\nb") is not None, "a new line refused")
	tvfeed.keychain = lambda: KEYCHAIN
	os.environ["PATH"] = path

print("all ok")
