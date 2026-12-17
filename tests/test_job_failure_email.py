"""7.9.40: the alert email for a failed job (7.9.29) shows the last lines its run wrote, so you can see why without
opening the panel. Email only: chat (Telegram, WhatsApp, ntfy) passes through other people's servers, so it keeps the
one-line alert. The lines are read once per check, as the Runs tab shows them (the container's own, or systemd's when it
wrote nothing), without terminal colours. If they cannot be read, the email still goes, as before."""
import json, os, sys, tempfile, types
os.environ["ADMINPANEL_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import alerts, containerhealth, containers, mailer, chatalerts
CID, RUN, OLD = "b" * 64, "1" * 32, "2" * 32
ALERT = {"kind": "container-health", "container": "nightly", "muted": False, "link": f"/container.html?id={CID}#runs", "job_id": CID,
         "id": "ctr-job:nightly", "severity": "warning", "title": "The job nightly failed its last run (code 2)",
         "detail": "Its run at Thu 2026-12-17 03:00:00 UTC did not end well. The Runs tab on its page shows each run and what it wrote."}
LINES = [{"t": 1, "text": "Started ap-nightly.service", "systemd": True}] + \
        [{"t": 2 + i, "text": f"copying part {i}", "systemd": False} for i in range(30)] + \
        [{"t": 40, "text": "\x1b[31mERROR\x1b[0m: disk full\x07", "systemd": False}, {"t": 41, "text": "ap-nightly.service: Failed with result 'exit-code'.", "systemd": True}]
calls = []
ST = {"runs": [{"run": RUN, "status": "failed"}, {"run": OLD, "status": "ok"}], "lines": LINES}
def fake_run(*a, timeout=100):
    calls.append(a)
    if a[0] == "runs":
        return types.SimpleNamespace(stdout=json.dumps({"name": "nightly", "runs": ST["runs"]}))
    if a[0] == "runlog":
        return types.SimpleNamespace(stdout=json.dumps({"name": "nightly", "lines": ST["lines"], "cut": 0}))
    raise AssertionError(a)
containers.run = fake_run

out = containerhealth.job_output(ALERT)
check(len(out) == 20 and out[-1] == "ERROR: disk full" and out[0] == "copying part 11", f"the last 20 lines it wrote, colours and control characters gone: {out[-2:]}")
check(not any("ap-nightly.service" in x for x in out), "systemd's own lines are left out when the container wrote something")
check(calls == [("runs", CID), ("runlog", CID, RUN)], f"the newest finished run: {calls}")
ST["lines"] = [LINES[0], LINES[-1]]
check(containerhealth.job_output(ALERT) == ["Started ap-nightly.service", "ap-nightly.service: Failed with result 'exit-code'."], "it wrote nothing: systemd's lines")
ST["runs"] = [{"run": "3" * 32, "status": "running"}, {"run": RUN, "status": "ok"}]
check(containerhealth.job_output(ALERT) == [], "its newest finished run ended well (fixed since): nothing")
ST["runs"] = [{"run": RUN, "status": "failed"}]; ST["lines"] = LINES
check(containerhealth.job_output(dict(ALERT, id="ctr-exited:web")) == [] and containerhealth.job_output(dict(ALERT, job_id="x")) == [], "only for a job alert with a container id")
def boom(*a, **k):
    raise RuntimeError("helper down")
containers.run = boom
check(containerhealth.job_output(ALERT) == [], "cannot be read: nothing, no error")
containers.run = fake_run

# compose: under the alert, email only
subj, text = alerts.compose([ALERT], {}, [], "testserver1", lines_for=lambda a: ["one", "two"])
check("    The last lines it wrote:\n    | one\n    | two\n" in text and text.index("failed its last run") < text.index("| one"), f"under its alert:\n{text}")
subj, text2 = alerts.compose([ALERT], {}, [], "testserver1")
check("last lines" not in text2, "without lines_for: as before")

# the real sender: email gets the lines, chat does not, read once for both
mailer.store["cfg"] = dict(mailer.DEFAULTS, enabled=True, host="mail.example.com", sender="p@example.com", to=["k@example.com"])
sent = {}
mailer.send = lambda subject, text, c=None: sent.__setitem__("email", text)
chatalerts.enabled_channels = lambda: ["telegram"]
chatalerts.ready = lambda name, cfg=None: True
chatalerts.send = lambda name, text: sent.__setitem__(name, text)
alerts.scan = lambda: ({}, [ALERT], [])
calls.clear()
check(alerts.notify_once() is True, "sent")
check("| ERROR: disk full" in sent["email"] and "The last lines it wrote" in sent["email"], "the email has its output")
check("disk full" not in sent["telegram"] and "failed its last run" in sent["telegram"], "Telegram has the alert only")
check(calls == [("runs", CID), ("runlog", CID, RUN)], f"read once: {calls}")
sent.clear(); calls.clear()
check(alerts.notify_once() is False and not sent and not calls, "the next check: nothing new, nothing read")
other = dict(ALERT, id="ctr-exited:web", kind="container-health", title="web stopped with an error", detail="")
alerts.scan = lambda: ({}, [ALERT, other], [])
alerts.notify_once()
check("web stopped" in sent["email"] and "last lines" not in sent["email"] and not calls, "another alert: no lines, nothing read")
src = open("containerhealth.py").read()
check('"job_id": cid,' in src, "the job alert carries its container id")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
