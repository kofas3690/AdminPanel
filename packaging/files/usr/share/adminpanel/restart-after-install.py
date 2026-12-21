"""7.9.56: restart the panel once the package install that updated it has finished.

The panel's Terminal page runs ssh inside the panel's own service. When an update was installed from that Terminal,
restarting the panel from the package's install script killed the Terminal's ssh, the server hung up the shell, and
the hang-up stopped apt or dnf halfway: the update was left half-installed and the panel down. So the install script
starts this in a unit of its own and returns at once; this waits until the package manager has let go of its locks,
then restarts the panel. An open Terminal page closes then, after the install is complete."""
import fcntl, os, subprocess, time

LOCKS = ["/var/lib/dpkg/lock-frontend", "/var/lib/dpkg/lock", "/var/lib/rpm/.rpm.lock"]
LONGEST = 30 * 60      # a package manager still busy after this long is not waiting on us: restart anyway


def free(path):
    """True when nobody holds the package manager's lock at path (apt, dpkg and rpm use POSIX locks)."""
    try:
        fd = os.open(path, os.O_RDWR)
    except OSError:
        return True    # no such lock on this system
    try:
        fcntl.lockf(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.lockf(fd, fcntl.LOCK_UN)
        return True
    except OSError:
        return False
    finally:
        os.close(fd)


def main(sleep=time.sleep, now=time.monotonic, run=subprocess.run, locks=LOCKS):
    sleep(2)
    start = now()
    while now() - start < LONGEST and not all(free(p) for p in locks):
        sleep(1)
    sleep(1)
    run(["systemctl", "try-restart", "adminpanel.service"], check=False)


if __name__ == "__main__":
    main()
