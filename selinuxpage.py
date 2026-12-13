"""SELinux (7.9.20): one page for SELinux on Fedora and the RHEL family. It shows the mode, what the panel itself
needs from SELinux (each with a fix), the folders containers use and whether they carry the container label, and the
denials of the last day or two in plain words, with the fix SELinux itself suggests where it has one.

A root helper does the work (adminpanel-selinux). It never turns SELinux off or changes the mode at boot: Permissive
lasts until the next reboot. Changes are for administrators (roles.ADMIN_WRITE) and are audited. Named selinuxpage, not
selinux, so it never hides the system's own selinux Python module."""
import json, re, subprocess
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from auth import current_user
from audit import audit

router = APIRouter(prefix="/api/selinux")

HELPER = "/usr/local/sbin/adminpanel-selinux"
SUDO = "/usr/bin/sudo"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}


class Fix(BaseModel):
    item: Literal["httpd", "proxyd", "webport", "wg"]


class Switch(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,79}$")
    on: bool


class Relabel(BaseModel):
    path: str = Field(min_length=2, max_length=1000, pattern=r"^/[^\n\r\x00]*$")


class Mode(BaseModel):
    mode: Literal["enforcing", "permissive"]


def run(*args, timeout=120):
    try:
        r = subprocess.run([SUDO, "-n", HELPER, *args], capture_output=True, text=True, errors="replace", timeout=timeout,
                           env=ENV, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "The SELinux helper took too long")
    if r.returncode != 0:
        raise HTTPException(400, ((r.stderr or r.stdout).strip() or "The SELinux helper failed")[:400])
    return r


@router.get("")
def status(user: str = Depends(current_user)):
    try:
        return json.loads(run("status").stdout)
    except ValueError:
        raise HTTPException(500, "The SELinux helper returned something unexpected")


def _do(user, request, action, target, *args, timeout=600, **extra):
    try:
        run(*args, timeout=timeout)
    except HTTPException as e:
        audit(user, request.client.host, action, target=target[:200], ok=False, error=str(e.detail)[:200], **extra)
        raise
    audit(user, request.client.host, action, target=target[:200], ok=True, **extra)
    return {"ok": True}


@router.post("/fix")
def fix(body: Fix, request: Request, user: str = Depends(current_user)):
    return _do(user, request, "selinux_fix", body.item, "fix", body.item)


@router.post("/switch")
def switch(body: Switch, request: Request, user: str = Depends(current_user)):
    return _do(user, request, "selinux_switch", body.name, "switch", body.name, "on" if body.on else "off", on=body.on)


@router.post("/relabel")
def relabel(body: Relabel, request: Request, user: str = Depends(current_user)):
    if re.search(r"(^|/)\.\.?(/|$)", body.path):
        raise HTTPException(400, "A full path is needed.")
    return _do(user, request, "selinux_relabel", body.path, "relabel", body.path, timeout=1900)


@router.post("/mode")
def mode(body: Mode, request: Request, user: str = Depends(current_user)):
    return _do(user, request, "selinux_mode", body.mode, "mode", body.mode, timeout=60)
