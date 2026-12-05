"""Actions that change or read this machine, written so that both the panel and `bridge.py` can call them.

Standard library only. Nothing here knows about web requests or about SSH; it takes plain values,
checks them, and either returns a result or raises ActionError(status, message).
"""
import os, shutil, subprocess

SYSTEMCTL = "/usr/bin/systemctl"
JOURNALCTL = "/usr/bin/journalctl"
MAX_LOG_LINES = 500
MAX_LOG_BYTES = 200 * 1024

ALLOWED = {
    "nginx": ["start", "stop", "restart", "enable", "disable"],
    "cron": ["start", "stop", "restart", "enable", "disable"],
    "ssh": ["restart"],          # never enable/disable: a mistake here could lock you out of the machine
}
# "enable" / "disable" only change whether the service starts at boot. They never start or stop it now.
BOOT_ACTIONS = ("enable", "disable")


# Reboot and shut down. Only these two, with these exact arguments (the sudo rule names them too).
POWER_ACTIONS = {"reboot": "reboot", "poweroff": "poweroff"}
BUSY = {"apt", "apt-get", "dpkg", "unattended-upgr", "dnf", "dnf5", "yum", "rpm", "dnf-automatic"}   # 7.3.0: and Fedora's      # process names that mean a software update is running
# Ubuntu keeps "unattended-upgrade-shutdown" running all the time, waiting for a shutdown signal. It has the
# same short process name as a real unattended upgrade but is not an update, so it is told apart by its command line.
IDLE_DAEMON = "unattended-upgrade-shutdown"


class ActionError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


def _run(args):
    return subprocess.run(args, capture_output=True, text=True, timeout=30)


def list_services():
    result = []
    for name, actions in ALLOWED.items():
        r = _run([SYSTEMCTL, "show", f"{name}.service",
                  "--property=LoadState,ActiveState,SubState,Description,UnitFileState"])
        props = dict(l.split("=", 1) for l in r.stdout.splitlines() if "=" in l)
        if props.get("LoadState") == "not-found":
            result.append({"name": name, "state": "not installed", "description": "", "actions": []})
        else:
            boot = props.get("UnitFileState", "")
            has_boot_buttons = any(a in BOOT_ACTIONS for a in actions)
            if boot not in ("enabled", "disabled"):       # static, masked, alias... : leave the boot state alone
                boot = boot or "unknown"
                shown = [a for a in actions if a not in BOOT_ACTIONS]
            else:                                          # offer only the button that changes something
                shown = [a for a in actions if a != ("enable" if boot == "enabled" else "disable")]
            result.append({
                "name": name,
                "state": f'{props.get("ActiveState")}/{props.get("SubState")}',
                "description": props.get("Description", ""),
                # Not shown for ssh: on Ubuntu 24.04 it starts through ssh.socket, so the service itself
                # reads "disabled" even though SSH comes up at boot. That would only worry people.
                "boot": boot if has_boot_buttons else "",
                "actions": shown,
            })
    return result


def act_service(name, action):
    """Starts, stops, restarts, enables or disables (at boot) one of the allowed services. Returns True, or raises ActionError."""
    if not isinstance(name, str) or not isinstance(action, str) or action not in ALLOWED.get(name, []):
        raise ActionError(403, "Not allowed")
    r = _run(["sudo", "-n", SYSTEMCTL, action, name])
    if r.returncode != 0:
        err = r.stderr.strip()
        if action in BOOT_ACTIONS and "password is required" in err:
            # An older sudo rule (copied before 1.2.0) does not know enable/disable yet.
            raise ActionError(500, "This machine's sudo rule is older. Run 'sudo adminpanel-setup remote-enable' there again")
        raise ActionError(500, err or "Command failed")
    return True


def update_running():
    """The name of the update process running (apt, apt-get, dpkg, unattended-upgr), or "" when none is.
    Stopping an update half way can break packages."""
    try:
        pids = [p for p in os.listdir("/proc") if p.isdigit()]
    except OSError:
        return ""
    for pid in pids:
        try:
            with open(f"/proc/{pid}/comm") as f:
                name = f.read().strip()
            if name not in BUSY:
                continue
            if name == "unattended-upgr":
                with open(f"/proc/{pid}/cmdline", "rb") as f:
                    if IDLE_DAEMON in f.read().decode("utf-8", "replace"):
                        continue
            return name
        except OSError:
            continue
    return ""


def check_power(action):
    """Raises ActionError unless a reboot or shut down may start now. Starts nothing."""
    if not isinstance(action, str) or action not in POWER_ACTIONS:
        raise ActionError(403, "Not allowed")
    busy = update_running()
    if busy:
        raise ActionError(409, f"A software update is running there ({busy}). Wait until it has finished.")
    r = _run(["sudo", "-n", "-l", SYSTEMCTL, "--no-block", POWER_ACTIONS[action]])
    if r.returncode != 0:
        # Checked before answering, because the real command only runs after the answer has been sent.
        raise ActionError(500, "This machine's sudo rule is older. Run 'sudo adminpanel-setup remote-enable' there again")


def run_power(action):
    """Asks systemd to start the reboot or shut down. --no-block returns as soon as the job is queued."""
    if not isinstance(action, str) or action not in POWER_ACTIONS:
        raise ActionError(403, "Not allowed")
    r = _run(["sudo", "-n", SYSTEMCTL, "--no-block", POWER_ACTIONS[action]])
    if r.returncode != 0:
        raise ActionError(500, (r.stderr or "").strip()[:200] or "Command failed")
    return True


# ---- software updates started by a central panel (6.61.0)
# Only the panel's own root helper, with only "update" or "upgrade". The sudo rule for it is separate and off until
# `sudo adminpanel-setup remote-updates on` is run on this machine, so a central panel cannot do this by default.
APT_HELPER = "/usr/local/sbin/adminpanel-apt"
APT_STATE = "/var/lib/adminpanel"
APT_UNIT = "adminpanel-apt-job.service"
UPDATE_KINDS = ("update", "upgrade")


def start_updates(kind):
    """Starts `apt-get update` or `apt-get -y upgrade` as this machine's own update job (the same one its Software
    updates page runs). Returns as soon as it has started; updates_job() follows it."""
    if not isinstance(kind, str) or kind not in UPDATE_KINDS:
        raise ActionError(403, "Not allowed")
    r = _run(["sudo", "-n", APT_HELPER, kind])
    if r.returncode == 0:
        return True
    err = (r.stderr or "").strip()
    if r.returncode == 3:
        raise ActionError(409, "An update job is already running there. Wait until it has finished.")
    if err.startswith("sudo:") or "password is required" in err:
        raise ActionError(403, "That machine does not let a central panel run updates. Run 'sudo adminpanel-setup remote-updates on' there to allow it.")
    raise ActionError(500, err[-200:] or "Could not start the update")


def _read(name, cap=200):
    try:
        with open(os.path.join(APT_STATE, name), encoding="utf-8", errors="replace") as f:
            return f.read(cap).strip()
    except OSError:
        return ""


def updates_job():
    """The state of this machine's update job: its number, kind, whether it is running, its exit status and the
    last lines it printed. Reads only files the job writes for everyone (mode 644) and asks systemd, without sudo."""
    try:
        size = os.path.getsize(os.path.join(APT_STATE, "apt-job.log"))
        with open(os.path.join(APT_STATE, "apt-job.log"), "rb") as f:
            f.seek(max(0, size - 8192))
            tail = f.read().decode("utf-8", "replace")
    except OSError:
        tail = ""
    lines = ["".join(ch for ch in l if ch == "\t" or ord(ch) >= 32)[:300] for l in tail.splitlines()[-15:]]
    r = _run([SYSTEMCTL, "is-active", APT_UNIT])
    rc = _read("apt-job.rc", 10)
    a = _run(["sudo", "-n", "-l", APT_HELPER, "upgrade"])          # 6.63.0: only asks whether it is allowed; runs nothing
    return {"id": _read("apt-job.id", 40), "kind": _read("apt-job.kind", 100), "running": r.stdout.strip() in ("active", "activating", "deactivating", "reloading"),
            "rc": int(rc) if rc.lstrip("-").isdigit() else None, "tail": lines, "busy": update_running(), "allowed": a.returncode == 0}


def _meminfo():
    out = {}
    with open("/proc/meminfo") as f:
        for line in f:
            k, _, v = line.partition(":")
            if k in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree"):
                out[k] = int(v.split()[0]) * 1024
    return out


def system_info():
    """Read-only facts about this machine, for the Remote services page."""
    osname = ""
    try:
        for line in open("/etc/os-release"):
            if line.startswith("PRETTY_NAME="):
                osname = line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    try:
        uptime = int(float(open("/proc/uptime").read().split()[0]))
    except (OSError, ValueError, IndexError):
        uptime = None
    try:
        m = _meminfo()
    except (OSError, ValueError):
        m = {}
    d = shutil.disk_usage("/")
    u = os.uname()
    return {"hostname": u.nodename[:100], "os": osname[:100], "kernel": u.release[:100], "uptime": uptime,
            "load": [round(x, 2) for x in os.getloadavg()], "cpus": os.cpu_count(),
            "mem_total": m.get("MemTotal"), "mem_available": m.get("MemAvailable"),
            "disk_total": d.total, "disk_used": d.used}


def service_logs(name, lines):
    """The last lines of the journal of one allowed service."""
    if not isinstance(name, str) or name not in ALLOWED:
        raise ActionError(403, "Not allowed")
    if not isinstance(lines, int) or isinstance(lines, bool) or not 1 <= lines <= MAX_LOG_LINES:
        raise ActionError(400, f"lines must be a number from 1 to {MAX_LOG_LINES}")
    r = _run([JOURNALCTL, "-u", f"{name}.service", "-n", str(lines), "--no-pager", "-o", "short-iso", "-q"])
    if r.returncode != 0:
        raise ActionError(500, "Could not read the journal on that machine")
    text = r.stdout
    if len(text.encode("utf-8", "replace")) > MAX_LOG_BYTES:
        text = text.encode("utf-8", "replace")[-MAX_LOG_BYTES:].decode("utf-8", "replace")
    return text


# ---- the clock, for a central panel (6.68.0)
# Reading is always allowed (it reads timedatectl, systemctl and chronyc, as anyone may). Restarting network time
# uses the root helper's "resync" only, and its sudo rule is separate and off until `sudo adminpanel-setup
# remote-clock on` is run on this machine. Setting the clock from the hardware clock is never offered this way: that
# needs someone at this machine to compare the hardware clock with a clock they trust.
TIME_HELPER = "/usr/local/sbin/adminpanel-time"


def clock_info():
    """This machine's clock, as its own Date & time page sees it (clockhealth.py next to this file), and whether a
    central panel may restart network time here."""
    try:
        import clockhealth
        i = clockhealth.info()
    except Exception:
        i = {"available": False}
    a = _run(["sudo", "-n", "-l", TIME_HELPER, "resync"])          # only asks; runs nothing
    src = i.get("sources") if isinstance(i.get("sources"), dict) else None
    return {"available": bool(i.get("available")), "ntp": i.get("ntp") is True, "synced": i.get("synced") is True,
            "service": str(i.get("service") or "")[:32], "rtc_offset": i.get("rtc_offset") if isinstance(i.get("rtc_offset"), int) else None,
            "sources": {"usable": int(src["usable"]), "total": int(src["total"])} if src else None,
            "problem": str(i.get("problem") or "")[:10], "title": str(i.get("title") or "")[:200], "hint": str(i.get("hint") or "")[:600],
            "allowed": a.returncode == 0}


def clock_resync():
    """Restarts network time here (with chrony: waits for a usable time server, then corrects the clock at once),
    then returns clock_info()."""
    try:
        r = subprocess.run(["sudo", "-n", TIME_HELPER, "resync"], capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        raise ActionError(504, "Restarting network time there took too long. Look again in a minute.")
    if r.returncode != 0:
        err = (r.stderr or r.stdout or "").strip()
        if err.startswith("sudo:") or "password is required" in err or "not allowed" in err:
            raise ActionError(403, "That machine does not let a central panel restart its network time. Run 'sudo adminpanel-setup remote-clock on' there to allow it.")
        raise ActionError(500, err[-200:] or "Could not restart network time there")
    return clock_info()
