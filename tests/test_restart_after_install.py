"""7.9.56: an update installed from the panel's own Terminal page finishes. The install script used to restart the
panel itself, which killed the Terminal's ssh; the hang-up then stopped apt or dnf halfway and left the panel down.
Now the restart runs in a unit of its own and waits for the package manager's locks to be free."""
import fcntl, importlib.util, os, re, sys, tempfile
sys.dont_write_bytecode = True   # never leave a __pycache__ in packaging/files (the build refuses it)
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

P = "packaging/files/usr/share/adminpanel/restart-after-install.py"
spec = importlib.util.spec_from_file_location("rai", P)
rai = importlib.util.module_from_spec(spec); spec.loader.exec_module(rai)

d = tempfile.mkdtemp()
lock = os.path.join(d, "lock-frontend")
open(lock, "w").close()
check(rai.free(lock), "a lock nobody holds is free")
check(rai.free(os.path.join(d, "missing")), "a lock that does not exist on this system counts as free")

# hold the lock the way apt does (a POSIX lock) from another process, and see it as busy
r, w = os.pipe()
pid = os.fork()
if pid == 0:
    fd = os.open(lock, os.O_RDWR); fcntl.lockf(fd, fcntl.LOCK_EX)
    os.write(w, b"x")
    import time; time.sleep(3); os._exit(0)
os.read(r, 1)
check(not rai.free(lock), "a lock held by the package manager is busy")

# main waits while busy, then restarts exactly once
clock = [0.0]; calls = []; frees = iter([False, False, True])
rai.free = lambda p: next(frees)
rai.main(sleep=lambda s: clock.__setitem__(0, clock[0] + s), now=lambda: clock[0],
         run=lambda a, check: calls.append(a), locks=["x"])
check(calls == [["systemctl", "try-restart", "adminpanel.service"]], "it restarts the panel once the locks are free")
check(clock[0] >= 5, "after waiting while the install was still running")

# it gives up waiting after the longest time, and still restarts
clock[0] = 0; calls.clear(); rai.free = lambda p: False
rai.main(sleep=lambda s: clock.__setitem__(0, clock[0] + s), now=lambda: clock[0],
         run=lambda a, check: calls.append(a), locks=["x"])
check(len(calls) == 1 and clock[0] >= rai.LONGEST, "a package manager busy for 30 minutes does not keep the panel waiting forever")
os.waitpid(pid, 0)

for f in ("packaging/debian/postinst", "packaging/rpm/post.sh"):
    s = open(f).read()
    check("systemd-run --quiet --collect" in s and "restart-after-install.py" in s, f"{f} restarts the panel from a unit of its own")
    check(re.search(r"else\n\s+systemctl try-restart adminpanel.service \|\| true\n\s+fi", s) is not None, f"{f} still restarts directly when systemd-run fails")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
