"""7.9.20: the File manager lists a folder one READDIR request at a time. paramiko's listdir_iter sent 50 at once and,
at the end of the folder, left the other answers unread; with OpenSSH 10's sftp-server (Kali, Python 3.14, paramiko
5.1.0) it then waited forever, so the File manager showed an empty folder and "The operation failed". Also: an SFTP
failure now says the server's own words, and is written to the panel's log."""
import os, sys, tempfile, logging
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
import paramiko
from paramiko.message import Message
from paramiko.sftp import CMD_OPENDIR, CMD_READDIR, CMD_CLOSE, CMD_HANDLE, CMD_NAME
import fs
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

class FakeSftp:
    """Answers like an SFTP server: one request, one answer; READDIR gives 2 names at a time, then EOF."""
    def __init__(self, names):
        self.left, self.sent, self.open = list(names), [], False
    def _request(self, t, *args):
        self.sent.append(t)
        if t == CMD_OPENDIR:
            self.open = True
            m = Message(); m.add_string(b"h1"); m.rewind() if hasattr(m, "rewind") else None
            return CMD_HANDLE, Message(m.asbytes())
        if t == CMD_READDIR:
            if not self.left:
                raise EOFError()
            batch, self.left = self.left[:2], self.left[2:]
            m = Message(); m.add_int(len(batch))
            for n in batch:
                m.add_string(n); m.add_string("-rw-r--r-- 1 x x 0 " + n)
                a = paramiko.SFTPAttributes(); a.st_mode = 0o100644; a.st_size = 1; a._pack(m)
            return CMD_NAME, Message(m.asbytes())
        if t == CMD_CLOSE:
            self.open = False
            return CMD_HANDLE, Message()
        raise AssertionError(t)

s = FakeSftp([".", "..", "a", "b", "c", "d", "e"])
got = [a.filename for a in fs.iter_dir(s, "/x")]
check(got == ["a", "b", "c", "d", "e"], f"every entry, without . and ..: {got}")
check(s.sent == [CMD_OPENDIR] + [CMD_READDIR] * 5 + [CMD_CLOSE], f"one READDIR at a time, then the folder is closed: {s.sent}")
s = FakeSftp(["a", "b", "c", "d"])
g = fs.iter_dir(s, "/x"); next(g); g.close()
check(s.sent[-1] == CMD_CLOSE and not s.open, "stopped early (a huge folder): the folder is still closed")
src = open("fs.py").read()
check("listdir_iter(p)" not in src.split("def list_dir")[1].split("def ")[0], "list_dir no longer uses paramiko's listdir_iter")

# the server's own words, and the log
seen = []
class H(logging.Handler):
    def emit(self, r):
        seen.append(r.getMessage())
fs.log.addHandler(H())
try:
    fs.fail(OSError("Operation unsupported"))
except Exception as e:
    check(e.status_code == 400 and e.detail.endswith("The SSH server said: Operation unsupported"), f"the server's words: {e.detail}")
try:
    fs.fail(OSError("Failure"))
except Exception as e:
    check("said" not in e.detail, "a bare Failure adds nothing")
check(seen and seen[0] == "File manager: OSError Operation unsupported", f"written to the panel's log: {seen}")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
