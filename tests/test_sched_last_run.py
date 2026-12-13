"""7.9.31: how the last run of a container on a schedule ended counts a run started by hand (the web's Start, the
phone's Run once now), not only one started by its timer. Found by apcheck.py on a real Ubuntu 26.04 (systemd 259): after a
run started by hand had failed with code 3, health said last "" and last_ok null, so the failed-run alert never came."""
import os, sys, tempfile, types
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

src = open("packaging/live/sbin/adminpanel-docker").read()
H = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-docker", "exec"), H)
H["TIMER_DIR"] = tempfile.mkdtemp()
open(os.path.join(H["TIMER_DIR"], "ap-job.timer"), "w").write(H["TIMER_HEAD"] + " (7.9.24): the schedule of the container job.\n[Timer]\nOnCalendar=*-*-* 04:17:00\n")
TIMER = {"NextElapseUSecRealtime": "Mon 2026-12-14 04:17:00 GMT", "LastTriggerUSec": "n/a", "ActiveState": "active"}
SVC = {"Result": "success", "ExecMainStatus": "0", "ActiveState": "inactive", "ExecMainStartTimestamp": ""}
def fake(*a, timeout=60):
    kv = TIMER if a[-1].endswith(".timer") else SVC
    return types.SimpleNamespace(returncode=0, stdout="".join(f"{k}={v}\n" for k, v in kv.items()), stderr="")
H["systemctl"] = fake
info = lambda: H["sched_info"]("job")

i = info()
check(i["last"] == "" and i["last_ok"] is None and i["running"] is False, f"never run: no last run, not known: {i}")
SVC.update(Result="exit-code", ExecMainStatus="3", ExecMainStartTimestamp="Sun 2026-12-13 22:31:54 GMT", ActiveState="failed")
i = info()
check(i["last"] == "Sun 2026-12-13 22:31:54 GMT" and i["last_ok"] is False and i["exit_code"] == 3,
      f"started by hand, failed (the timer never fired): last run and failed, code 3: {i}")
SVC.update(Result="success", ExecMainStatus="0", ExecMainStartTimestamp="Sun 2026-12-13 22:32:10 GMT", ActiveState="inactive")
i = info()
check(i["last"] == "Sun 2026-12-13 22:32:10 GMT" and i["last_ok"] is True, f"started by hand, ended well: {i}")
SVC.update(ActiveState="activating", ExecMainStartTimestamp="Sun 2026-12-13 22:40:00 GMT")
i = info()
check(i["running"] is True and i["last_ok"] is None, f"running now: not judged yet: {i}")
SVC.update(ActiveState="inactive", ExecMainStartTimestamp="", Result="success")
TIMER.update(LastTriggerUSec="Mon 2026-12-14 04:17:00 GMT")
i = info()
check(i["last"] == "Mon 2026-12-14 04:17:00 GMT" and i["last_ok"] is True, f"an older systemd without the service's start time: the timer's, as before: {i}")
check(H["sched_info"]("nobody") is None, "no timer of the panel's: none")

# 7.9.32: systemd's stamp of when a Persistent= timer last fired outlives the timer; found by apcheck.py, whose new
# apcheck-job got the last run of the one removed an hour before
H["STAMP_DIR"] = tempfile.mkdtemp()
stamp = os.path.join(H["STAMP_DIR"], "stamp-ap-job.timer")
open(stamp, "w").close()
H["sched_drop"]("job")
check(not os.path.exists(stamp), "removing a schedule removes its stamp")
check(not os.path.exists(os.path.join(H["TIMER_DIR"], "ap-job.timer")), "and its timer")
open(stamp, "w").close()
H["stamp_drop"]("job")
check(not os.path.exists(stamp), "a stamp left by an older panel goes before a new schedule of that name")
H["stamp_drop"]("job")
check(True, "no stamp: nothing to do, no error")
check("    stamp_drop(name)                                  # 7.9.32" in src, "sched_run drops it before making the timer")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
