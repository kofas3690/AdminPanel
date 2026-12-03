"""SSH key check (6.91.0). Keys are made here at run time (none is kept in the repo):
  * the SSH keys helper: lines with options, RSA sizes, weak keys, which options a new key may carry, the private half
    of a login key kept in ~/.ssh (passphrase or not, matched by fingerprint, for OpenSSH and PEM files), permissions,
    restrict, fixperms, delete-private, links ignored;
  * the SSH server helper: whether SHA-1 RSA is accepted and which file turns it on; off and forget;
  * the Security check's two new items; the routes (administrators change, others look); the pages; sudo rules."""
import base64, contextlib, hashlib, io, json, os, sys, tempfile, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, rsa
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

class Died(Exception):
    def __init__(self, msg, code): super().__init__(msg); self.code = code
def load(path):
    src = open(path).read()
    H = {"__name__": "helper"}
    exec(compile(src.rstrip()[: -len("main()")], path, "exec"), H)
    H["die"] = lambda msg, code=2: (_ for _ in ()).throw(Died(msg, code))
    return H, src
def out(fn, *a):
    b = io.StringIO()
    with contextlib.redirect_stdout(b):
        fn(*a)
    return b.getvalue()

# ---- keys, made now
def pub_line(k, comment):
    return k.public_key().public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH).decode() + " " + comment
def fp(line):
    return "SHA256:" + base64.b64encode(hashlib.sha256(base64.b64decode(line.split()[1])).digest()).decode().rstrip("=")
ed, ed2, ed3 = ed25519.Ed25519PrivateKey.generate(), ed25519.Ed25519PrivateKey.generate(), ed25519.Ed25519PrivateKey.generate()
r4096, r1024 = rsa.generate_private_key(65537, 4096), rsa.generate_private_key(65537, 1024)
P = {"ed_plain": ed.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH, serialization.NoEncryption()),
     "ed_pass": ed2.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH, serialization.BestAvailableEncryption(b"a-good-passphrase")),
     "rsa_pem": r4096.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()),
     "rsa_pem_pass": r4096.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.BestAvailableEncryption(b"a-good-passphrase")),
     "pkcs8_pass": ed3.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.BestAvailableEncryption(b"a-good-passphrase"))}
L = {"ed": pub_line(ed, "me@pc"), "ed2": pub_line(ed2, "deploy"), "rsa": pub_line(r4096, "guide"), "weak": pub_line(r1024, "old"), "ed3": pub_line(ed3, "other")}

# ---- the SSH keys helper
K, ksrc = load("packaging/live/sbin/adminpanel-sshkeys")
info = {n: K["private_info"](b) for n, b in P.items()}
check(info["ed_plain"] == (False, fp(L["ed"])) and info["ed_pass"] == (True, fp(L["ed2"])), f"OpenSSH files: {info['ed_plain']} {info['ed_pass']}")
check(info["rsa_pem"] == (False, fp(L["rsa"])), f"a PEM RSA file (BEGIN RSA PRIVATE KEY) is matched to its public key: {info['rsa_pem']} {fp(L['rsa'])}")
check(info["rsa_pem_pass"][0] is True and info["pkcs8_pass"][0] is True, "PEM files with a passphrase")
k = K["parse_full"](L["rsa"])
check(k["type"] == "ssh-rsa" and k["bits"] == 4096 and k["fingerprint"] == fp(L["rsa"]) and k["from"] == [] and not k["weak"], f"RSA 4096: {k}")
w = K["parse_full"](L["weak"])
check(w["bits"] == 1024 and "too short" in w["weak"], f"RSA 1024 is weak: {w}")
o = K["parse_full"]('from="127.0.0.1,::1",no-agent-forwarding,command="echo a, b" ' + L["ed"])
check(o["from"] == ["127.0.0.1", "::1"] and o["restricted"] and o["fingerprint"] == fp(L["ed"]) and "command=" in o["options"], f"options, with a quoted comma: {o}")
check(K["parse_full"]("# a comment") is None and K["parse_full"]("garbage line") is None and K["parse_full"]("ssh-ed25519 AAAAnotbase64!") is None, "junk is not a key")
check(K["split_options"]('no-pty,from="a b" ssh-ed25519 AAAA x') == ('no-pty,from="a b"', "ssh-ed25519 AAAA x"), "options end at the first space outside quotes")

# a home folder, with the helper's account and privilege drop stood in for (this test runs as an ordinary user)
home = tempfile.mkdtemp(); ssh = os.path.join(home, ".ssh"); os.makedirs(ssh)
K["account"] = lambda name: types.SimpleNamespace(pw_name=name, pw_dir=home, pw_uid=os.getuid(), pw_gid=os.getgid(), pw_shell="/bin/bash")
K["drop"] = lambda p: None
def write(name, data, mode=0o600):
    with open(os.path.join(ssh, name), "wb" if isinstance(data, bytes) else "w") as f:
        f.write(data)
    os.chmod(os.path.join(ssh, name), mode)
write("authorized_keys", "\n".join([L["ed"], L["ed2"], L["rsa"]]) + "\n", 0o644)
write("id_ed25519", P["ed_plain"]); write("id_ed25519.pub", L["ed"])
write("deploy", P["ed_pass"])
write("id_rsa.pem", P["rsa_pem"])
write("config", "Host x\n"); write("not_a_key", "hello")
os.symlink("/etc/passwd", os.path.join(ssh, "evil_link"))
os.chmod(home, 0o755); os.chmod(ssh, 0o755)
h = json.loads(out(K["cmd_health"], "kofas"))
pv = {x["file"]: x for x in h["private"]}
check(set(pv) == {"id_ed25519", "deploy", "id_rsa.pem"}, f"private keys found (links, config and other files skipped): {sorted(pv)}")
check(pv["id_ed25519"]["signs_in"] and pv["id_ed25519"]["passphrase"] is False and pv["deploy"]["passphrase"] is True and pv["id_rsa.pem"]["signs_in"], f"{pv}")
whats = sorted((p["level"], p["what"], p.get("file", "")) for p in h["problems"])
check(whats == [("warn", "authorized_keys", ""), ("warn", "home", ""), ("warn", "private", "id_ed25519"), ("warn", "private", "id_rsa.pem"), ("warn", "ssh", "")],
      f"what is wrong (a passphrase key is not): {whats}")
check("BEGIN" not in json.dumps(h) and "PRIVATE" not in json.dumps(h), "never any key itself")
os.chmod(home, 0o777)
check(any(p["level"] == "fail" and p["what"] == "home" for p in json.loads(out(K["cmd_health"], "kofas"))["problems"]), "a home others can write: SSH refuses the keys (fail)")
out(K["cmd_fixperms"], "kofas")
check((oct(os.stat(home).st_mode & 0o777), oct(os.stat(ssh).st_mode & 0o777), oct(os.stat(os.path.join(ssh, "authorized_keys")).st_mode & 0o777)) == ("0o750", "0o700", "0o600"),
      "fixperms: 750, 700, 600")
# restrict
out(K["cmd_restrict"], "kofas", fp(L["ed"]))
first = open(os.path.join(ssh, "authorized_keys")).read().splitlines()[0]
check(first.startswith('from="127.0.0.1,::1",no-agent-forwarding,no-X11-forwarding,no-port-forwarding ssh-ed25519 '), f"restricted: {first[:100]}")
try:
    K["cmd_restrict"]("kofas", fp(L["ed"])); check(False, "twice")
except Died as e:
    check("already works only from" in str(e), "already limited")
lst = json.loads(out(K["cmd_list"], "kofas"))
check(len(lst["keys"]) == 3 and lst["other_lines"] == 0 and lst["keys"][0]["from"] == ["127.0.0.1", "::1"], f"a key with options is listed: {lst}")
# add: options that only take power away; never command=; never weak
sys_stdin = sys.stdin
def add(line):
    sys.stdin = io.StringIO(line)
    try:
        return out(K["cmd_add"], "kofas")
    except Died as e:
        return "DIED " + str(e)
    finally:
        sys.stdin = sys_stdin
check("SHA256:" in add('from="127.0.0.1,::1",no-agent-forwarding,no-X11-forwarding,no-port-forwarding ' + L["ed3"]), "the panel's own restricted line is accepted")
check("take power away" in add('command="/bin/sh" ' + L["weak"]) and "weak" in add(L["weak"]), "command= and weak keys are refused")
check("already there" in add(L["ed3"]), "the same key twice")
# delete-private: only a login key's private half
out(K["cmd_delete_private"], "kofas", "id_rsa.pem")
check(not os.path.exists(os.path.join(ssh, "id_rsa.pem")), "the login key's private half is gone")
for bad in ("authorized_keys", "config", "not_a_key", "../x", "evil_link"):
    try:
        K["cmd_delete_private"]("kofas", bad); check(False, f"deleted {bad}")
    except Died:
        pass
check(os.path.exists(os.path.join(ssh, "authorized_keys")) and os.path.islink(os.path.join(ssh, "evil_link")), "nothing else is touched")
os.unlink(os.path.join(ssh, "authorized_keys")); write("authorized_keys", L["rsa"] + "\n")
try:
    K["cmd_delete_private"]("kofas", "id_ed25519"); check(False, "a key that does not sign in here (a deploy key) is kept")
except Died as e:
    check("Only the private half" in str(e) and os.path.exists(os.path.join(ssh, "id_ed25519")), "a key that does not sign in here (a deploy key) is kept")
check(all(f"/usr/local/sbin/adminpanel-sshkeys {c} *," in open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-sshkeys").read()
          for c in ("restrict", "health", "fixperms", "delete-private")), "sudo rules")

# ---- the SSH server helper
S, _ = load("packaging/live/sbin/adminpanel-sshd")
etc = tempfile.mkdtemp()
main = os.path.join(etc, "sshd_config"); open(main, "w").write("Include /etc/ssh/sshd_config.d/*.conf\nPasswordAuthentication yes\n")
d99 = os.path.join(etc, "99-allow-rsa.conf"); open(d99, "w").write("PubkeyAcceptedAlgorithms +ssh-rsa\n")
S["MAIN"] = main; S["DROPIN"] = os.path.join(etc, "00-adminpanel.conf")
S["glob"] = types.SimpleNamespace(glob=lambda pat: [d99, S["DROPIN"]] if os.path.exists(S["DROPIN"]) else [d99])
eff_on = {"pubkeyacceptedalgorithms": ["ssh-ed25519,rsa-sha2-512,rsa-sha2-256,ssh-rsa"]}
st = S["sha1_state"](eff_on)
check(st == {"accepted": True, "files": [d99], "managed": False}, f"SHA-1 on, and the file: {st}")
calls = []
S["apply_change"] = lambda mutate, key, expect: (calls.append((key, expect)), mutate(cur))
cur = {}
out(S["cmd_sha1"], "off")
check(cur == {"pubkeyacceptedalgorithms": S["NO_SHA1"]} and S["NO_SHA1"] == "-ssh-rsa,ssh-rsa-cert-v01@openssh.com", f"off writes this page's own line: {cur}")
exp = calls[0][1]
check(exp("ssh-ed25519,rsa-sha2-512,rsa-sha2-256") and not exp("ssh-ed25519,rsa-sha2-512,ssh-rsa"), "and checks that sshd really refuses ssh-rsa")
S["write_file"](cur)
check(S["saved"]() == {"pubkeyacceptedalgorithms": S["NO_SHA1"]} and S["sha1_state"]({"pubkeyacceptedalgorithms": ["rsa-sha2-512"]})["managed"], "kept in its file, read back")
out(S["cmd_sha1"], "forget")
check(cur == {}, "forget removes it")
os.unlink(S["DROPIN"])
try:
    S["cmd_sha1"]("forget"); check(False, "forget without a line")
except Died as e:
    check("nothing to forget" in str(e), "nothing to forget")
check(S["sha1_state"]({"pubkeyacceptedalgorithms": ["ssh-ed25519,rsa-sha2-512"]})["accepted"] is False, "refused")
open(d99, "w").write("PubkeyAcceptedAlgorithms -ssh-rsa\n")
check(S["sha1_state"](eff_on)["files"] == [], "a line that removes ssh-rsa does not count")
check("/usr/local/sbin/adminpanel-sshd sha1 off, /usr/local/sbin/adminpanel-sshd sha1 forget," in open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-sshd").read(),
      "sudo rules: exactly off and forget")

# ---- the Security check
A, _ = load("packaging/live/sbin/adminpanel-audit")
open(d99, "w").write("PubkeyAcceptedAlgorithms +ssh-rsa\n")
A["glob"] = types.SimpleNamespace(glob=lambda pat: [d99])
A["sshd_setting"] = lambda k: "ssh-ed25519,rsa-sha2-512,ssh-rsa" if k == "pubkeyacceptedalgorithms" else None
i = A["check_ssh_sha1"]()
check(i["status"] == "warn" and d99 in i["detail"] and i["where"] == "/sshd.html", f"sha1: {i}")
A["sshd_setting"] = lambda k: "ssh-ed25519,rsa-sha2-512" if k == "pubkeyacceptedalgorithms" else None
check(A["check_ssh_sha1"]()["status"] == "ok", "sha1 off: ok")
answers = {("users",): {"users": ["kofas", "web"]},
           ("health", "kofas"): {"problems": [{"level": "warn", "what": "private", "text": "~/.ssh/id_rsa.pem is the private half..."}]},
           ("health", "web"): {"problems": []}}
A["run"] = lambda *a, timeout=15: types.SimpleNamespace(returncode=0, stdout=json.dumps(answers[a[1:]]))
i = A["check_ssh_keys"]()
check(i["status"] == "warn" and i["detail"].startswith("kofas: ~/.ssh/id_rsa.pem") and i["where"] == "/sshkeys.html", f"keys: {i}")
answers[("health", "web")] = {"problems": [{"level": "fail", "what": "home", "text": "The home folder can be changed by others"}]}
check(A["check_ssh_keys"]()["status"] == "fail", "a fail wins")
answers[("health", "web")] = answers[("health", "kofas")] = {"problems": []}
check(A["check_ssh_keys"]()["status"] == "ok", "all fine")
check("check_ssh_sha1, check_ssh_keys)" in open("packaging/live/sbin/adminpanel-audit").read(), "both are run")

# ---- the routes
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth, authkeys, sshdconf
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "op": {"hash": ph.hash("Op!pass12345"), "totp": "x", "role": "operator"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
ran = []
def fake(*args, stdin=None, timeout=30):
    ran.append(args)
    return types.SimpleNamespace(returncode=0, stdout=json.dumps({"user": "kofas", "home_mode": "750", "ssh_mode": "700", "authorized_keys_mode": "600",
                                                                  "problems": [], "private": []}) if args[0] == "health" else "ok")
authkeys.run = fake
sshdconf.run = lambda *a: (ran.append(a), types.SimpleNamespace(stdout="ok"))[1]
from app import app
web = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
assert web.post("/api/login", json={"username": "boss", "password": "Boss!pass123", "code": "123456"}).status_code == 200
op = TestClient(app, base_url="https://testserver", client=("203.0.113.8", 4444))
assert op.post("/api/login", json={"username": "op", "password": "Op!pass12345", "code": "123456"}).status_code == 200
F = fp(L["ed"])
check(op.get("/api/authkeys/health?name=kofas").status_code == 200, "anyone signed in may look")
for path, body in (("/api/authkeys/restrict", {"user": "kofas", "fingerprint": F}), ("/api/authkeys/fixperms", {"user": "kofas"}),
                   ("/api/authkeys/delete-private", {"user": "kofas", "file": "id_rsa.pem"}), ("/api/sshd/sha1", {"action": "off"})):
    check(op.post(path, json=body).status_code == 403, f"operators may not: {path}")
    check(web.post(path, json=body).status_code == 200, f"administrators may: {path}")
check(("restrict", "kofas", F) in ran and ("fixperms", "kofas") in ran and ("delete-private", "kofas", "id_rsa.pem") in ran and ("sha1", "off") in ran, f"helper calls: {ran}")
for path, body in (("/api/authkeys/delete-private", {"user": "kofas", "file": "../etc/shadow"}), ("/api/sshd/sha1", {"action": "on"}),
                   ("/api/authkeys/restrict", {"user": "kofas", "fingerprint": "x"})):
    check(web.post(path, json=body).status_code == 422, f"odd values refused: {body}")
import glob as G
check(any("sshkey_restrict" in open(p, errors="replace").read() and "sshd_sha1" in open(p, errors="replace").read()
          for p in G.glob(d + "/**", recursive=True) if os.path.isfile(p)), "audited")

# ---- the pages
kj, sj, kh = open("static/page/sshkeys.js").read(), open("static/page/sshd.js").read(), open("static/sshkeys.html").read()
check('"/api/authkeys/health?name="' in kj and '"/api/authkeys/restrict"' in kj and '"/api/authkeys/fixperms"' in kj and '"/api/authkeys/delete-private"' in kj, "the SSH keys page")
check("Only from this server" in kj and 'id="health"' in kh and "Works from" in kh, "where a key works from")
check('"/api/sshd/sha1"' in sj and "Turn SHA-1 off" in sj and 'id="sha1"' in open("static/sshd.html").read(), "the SSH server page")

print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
