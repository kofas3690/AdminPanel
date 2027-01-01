"""7.9.15: the File manager on Kali answered every folder with "Not connected as that account. Connect again.", and
Connect did not help. sshd refused new channels on the panel's connection ("Secsh channel 17 open FAILED: open failed:
Connect failed": its MaxSessions was reached), but the connection stayed in the pool, so Connect handed it back. Now a
connection that refuses a channel, drops or stops answering is closed and forgotten, run() always closes its channel,
and SFTP requests and commands give up after IO_TIMEOUT seconds instead of waiting for nginx's 504."""
import os, socket, sys
sys.path.insert(0, os.getcwd())
import paramiko
from fastapi import HTTPException
import fs

fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

class F:
    def __init__(self, data, hang=False):
        self.data, self.hang = data, hang
    def read(self):
        if self.hang:
            raise socket.timeout("timed out")
        return self.data
    def close(self): pass

class Chan:
    def __init__(self, client):
        self.client, self.closed, self.timeout, self.cmd, self.sub = client, False, None, None, None
    def settimeout(self, t): self.timeout = t
    def close(self): self.closed = True
    def recv_exit_status(self): return 0
    def invoke_subsystem(self, name): self.sub = name
    def exec_command(self, cmd): self.cmd = cmd
    def makefile_stdin(self, mode): return F(b"")
    def makefile(self, mode): return F(b"out", self.client.hang)
    def makefile_stderr(self, mode): return F(b"")

class Sftp:
    def __init__(self, ch):
        self.ch, self.err, self.closed = ch, ch.client.sftp_err, False
        ch.client.sftps.append(self)
    def get_channel(self): return self.ch
    def listdir_iter(self, p):
        if self.err:
            raise self.err
        return iter([])
    def close(self): self.closed = True
fs.SFTPClient = Sftp

class Transport:
    def __init__(self, client): self.client, self.open_timeouts = client, []
    def is_active(self): return not self.client.closed
    def open_session(self, timeout=None, window_size=None):
        self.open_timeouts.append(timeout)
        if self.client.open_err:
            raise self.client.open_err
        ch = Chan(self.client); self.client.chans.append(ch); return ch

class Client:
    def __init__(self, open_err=None, sftp_err=None, hang=False):
        self.open_err, self.sftp_err, self.hang, self.closed, self.chans, self.sftps = open_err, sftp_err, hang, False, [], []
        self.t = Transport(self)
    def get_transport(self): return self.t
    def close(self): self.closed = True

def conn(client):
    c = fs.Conn(client, "kali", "/home/kali", "tok")
    fs.pool[("tok", "kali")] = c
    return c

def http(fn):
    try:
        fn(); return None
    except HTTPException as e:
        return e

# 1. sshd refuses another session (what Kali's log showed): 409 with the reason, the connection closed and forgotten
cl = Client(open_err=paramiko.ChannelException(2, "Connect failed")); c = conn(cl)
e = http(lambda: fs.list_dir("/", False, c, "boss"))
check(e is not None and e.status_code == 409 and "refused another session" in e.detail, f"a refused channel says so: {e and e.detail}")
check(("tok", "kali") not in fs.pool and cl.closed, "and the connection is closed and forgotten, so Connect makes a new one")

# 2. the same through run() (df, du and the rest)
cl = Client(open_err=paramiko.ChannelException(2, "Connect failed")); c = conn(cl)
e = http(lambda: fs.run(c, ["df", "-Pk", "--", "/"]))
check(e is not None and e.status_code == 409 and ("tok", "kali") not in fs.pool and cl.closed, "run(): a refused channel drops the connection")

# 3. a command that stops answering: a time limit, the channel closed, the connection dropped
cl = Client(hang=True); c = conn(cl)
e = http(lambda: fs.run(c, ["du", "-sb", "--", "/"]))
check(e is not None and e.status_code == 409 and "stopped answering" in e.detail, f"a command that hangs ends with a message: {e and e.detail}")
check(cl.chans and cl.chans[0].closed and ("tok", "kali") not in fs.pool, "its channel is closed, and the connection dropped")

# 4. a normal command: its channel is always given back (the leak that filled sshd's MaxSessions)
cl = Client(); c = conn(cl)
for _ in range(15):
    code, out, err = fs.run(c, ["true"])
check(code == 0 and out == "out" and len(cl.chans) == 15 and all(ch.closed for ch in cl.chans), "15 commands: every channel closed")
check(("tok", "kali") in fs.pool and not cl.closed, "and a working connection is kept")

# 4b. 7.9.16: opening a session that never answers (Kali, after the connection went quiet): a 504 from nginx before
cl = Client(open_err=paramiko.SSHException("Timeout opening channel.")); c = conn(cl)
e = http(lambda: fs.list_dir("/", False, c, "boss"))
check(e is not None and e.status_code == 409 and "stopped answering" in e.detail and cl.t.open_timeouts == [fs.OPEN_TIMEOUT] and ("tok", "kali") not in fs.pool and cl.closed,
      f"a session that does not open: given up after {fs.OPEN_TIMEOUT} s, 409, the connection dropped")
check(fs.OPEN_TIMEOUT + fs.IO_TIMEOUT < 60, f"the panel answers before nginx's 60 s ({fs.OPEN_TIMEOUT} + {fs.IO_TIMEOUT})")
from pathlib import Path
ngx = Path("packaging/files/usr/share/adminpanel/nginx/adminpanel-upload.conf").read_text()
blk = ngx[ngx.index("location ~ ^/api/fs/(copy|move|delete|info|links)$"):]
check("proxy_read_timeout 900s" in blk and fs.run.__defaults__[0] < 900, "copy, move, delete and a folder's size: nginx waits 900 s, the panel 840 s")
cl = Client(); c = conn(cl)
with fs.sftp_for(c) as s:
    pass
check(cl.chans[0].sub == "sftp" and cl.chans[0].timeout == fs.IO_TIMEOUT and s.closed, "an SFTP session: the sftp subsystem, a time limit, closed after use")

# 5. an SFTP request that stops answering: a time limit on the SFTP channel, then dropped
cl = Client(sftp_err=socket.timeout("timed out")); c = conn(cl)
e = http(lambda: fs.list_dir("/", False, c, "boss"))
check(e is not None and "stopped answering" in e.detail and cl.sftps[0].ch.timeout == fs.IO_TIMEOUT and cl.sftps[0].closed
      and ("tok", "kali") not in fs.pool, f"SFTP: {fs.IO_TIMEOUT} s limit, closed, dropped")

# 6. an ordinary error (a missing folder) keeps the connection
cl = Client(sftp_err=FileNotFoundError()); c = conn(cl)
e = http(lambda: fs.list_dir("/nothere", False, c, "boss"))
check(e is not None and e.status_code == 404 and ("tok", "kali") in fs.pool and not cl.closed, "a missing folder: 404, the connection kept")
fs.pool.clear()
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
