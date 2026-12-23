import ipaddress, re, subprocess, threading, time
from typing import Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from auth import current_user
from audit import audit

router = APIRouter(prefix="/api/firewall")

HELPER = "/usr/local/sbin/adminpanel-ufw"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}

R_SIMPLE = re.compile(r"^ufw allow (\d{1,5})(?:/(tcp|udp))?$")
R_SRC = re.compile(r"^ufw allow from (\S+) to any port (\d{1,5})(?: proto (tcp|udp))?$")


class Rule(BaseModel):
    port: int = Field(ge=1, le=65535)
    proto: Literal["tcp", "udp"]
    source: Optional[str] = None

    @field_validator("source")
    @classmethod
    def check_source(cls, v):
        if v is None or not v.strip():
            return None
        try:
            return str(ipaddress.ip_network(v.strip(), strict=False))
        except ValueError:
            raise ValueError("source must be an IP address or a CIDR network")


# 7.9.85: what the helper reads is reused for a while. On firewalld every reading is many firewall-cmd runs, each asking
# polkit for permission, and polkitd grows with every question (6 GB after 11 days on one server). The VPN page (every
# 10 s while open), the VPN alerts and the Blocked page all read the firewall; a change made here forgets the readings.
READS = {"status", "added", "blocks", "vpnonly-status"}
READ_FOR = 120                  # seconds a reading is reused
_reads = {}
_read_lock = threading.Lock()


def _call(args):
    return subprocess.run(["/usr/bin/sudo", "-n", HELPER, *args],
                          capture_output=True, text=True, errors="replace", timeout=60, env=ENV, stdin=subprocess.DEVNULL)


def forget():
    with _read_lock:
        _reads.clear()


def run(*args):
    """The helper. A reading (READS) comes from the last 120 s; any other command forgets the readings."""
    if not args or args[0] not in READS:
        try:
            return _call(args)
        finally:
            forget()
    with _read_lock:                # one reading at a time: callers at the same moment share it
        hit = _reads.get(args)
        if hit and time.monotonic() - hit[0] < READ_FOR:
            return hit[1]
        r = _call(args)
        if r.returncode == 0:
            _reads[args] = (time.monotonic(), r)
        else:
            _reads.pop(args, None)
        return r


def must(r):
    if r.returncode != 0:
        raise HTTPException(400, (r.stderr or r.stdout).strip() or "Command failed")
    return r


def rule_cmd(rule):
    return [str(rule.port), rule.proto] + ([rule.source] if rule.source else [])


@router.get("")
def overview(user: str = Depends(current_user), fresh: bool = True):
    """The Firewall page reads afresh when it opens; the VPN page's view (network.firewall_view) reuses a recent reading."""
    if fresh:
        with _read_lock:
            _reads.pop(("status",), None)
            _reads.pop(("added",), None)
    status = must(run("status")).stdout
    m = re.search(r"^Status:\s*(\w+)", status, re.M)
    active = bool(m) and m[1] == "active"

    rules = []
    for line in must(run("added")).stdout.splitlines():
        line = line.strip()
        if not line.startswith("ufw "):
            continue
        item = {"raw": line, "port": None, "proto": None, "source": None}
        m1, m2 = R_SIMPLE.match(line), R_SRC.match(line)
        if m1:
            item["port"], item["proto"] = int(m1[1]), m1[2]
        elif m2:
            item["source"], item["port"], item["proto"] = m2[1], int(m2[2]), m2[3]
        item["manageable"] = item["proto"] is not None
        item["protected"] = item["port"] == 22
        rules.append(item)
    return {"active": active, "rules": rules, "status_text": status}


@router.post("/allow")
def allow(rule: Rule, request: Request, user: str = Depends(current_user)):
    r = run("allow", *rule_cmd(rule))
    audit(user, request.client.host, "firewall_allow", port=rule.port,
          proto=rule.proto, source=rule.source, ok=(r.returncode == 0))
    must(r)
    return {"ok": True}


@router.post("/delete")
def delete(rule: Rule, request: Request, user: str = Depends(current_user)):
    r = run("delete", *rule_cmd(rule))
    audit(user, request.client.host, "firewall_delete", port=rule.port,
          proto=rule.proto, source=rule.source, ok=(r.returncode == 0))
    must(r)
    return {"ok": True}


@router.post("/enable")
def enable(request: Request, user: str = Depends(current_user)):
    r = run("enable")
    # 7.9.72: the helper first allows SSH and this panel's own port when no rule lets them in, and names each one it added
    added = [l[len("added: "):].strip() for l in (r.stdout or "").splitlines() if l.startswith("added: ")][:10]
    audit(user, request.client.host, "firewall_enable", ok=(r.returncode == 0), **({"added": ", ".join(added)} if added else {}))
    must(r)
    return {"ok": True, "added": added}


# ---- connections the rules no longer allow (6.43.0)
# Removing a rule or blocking an address only stops new connections: ones already open keep working until they close.

def _json(r):
    import json
    must(r)
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise HTTPException(502, "The firewall helper gave an answer that could not be read.")


@router.get("/stale")
def stale(request: Request, user: str = Depends(current_user)):
    d = _json(run("stale"))
    me = request.client.host
    for s in d.get("stale", []):
        s["you"] = s.get("remote") == me
    return d


class EndStale(BaseModel):
    address: Optional[str] = Field(default=None, max_length=45, pattern=r"^[0-9A-Fa-f:.]+$")    # only this one (6.45.0)


@router.post("/stale/end")
def end_stale(request: Request, body: Optional[EndStale] = None, user: str = Depends(current_user)):
    """End them, except your own (ending it would only cut this page off; it still cannot reconnect)."""
    me = request.client.host
    try:
        ipaddress.ip_address(me)
        keep = me
    except ValueError:
        keep = "-"
    only = body.address if body and body.address else None
    if only is not None:
        try:
            ipaddress.ip_address(only)
        except ValueError:
            raise HTTPException(400, "Invalid address")
    r = run("end-stale", keep, *([only] if only else []))
    ok = r.returncode == 0
    d = _json(r) if ok else None
    audit(user, request.client.host, "firewall_end_stale", ok=ok, ended=(d or {}).get("ended"), target=only)
    must(r)
    return {"ok": True, **d}
