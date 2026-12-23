"""Container ports on the Quick VPN only (6.81.0): the routes for the root helper adminpanel-vpnports.

Quick VPN keeps VPN devices to this server alone, and a port Docker publishes is forwarded into the container's own
network, which that isolation refuses. So a container that should be reached over the VPN publishes its port on this
machine only (127.0.0.1), and the helper listens on the VPN address with the same port and passes connections on. See
the helper for the details. Seeing the list is for everyone signed in; adding and removing are for administrators
(roles.ADMIN_WRITE), and both go in the audit log."""
import json, subprocess
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from auth import current_user
from audit import audit

router = APIRouter(prefix="/api/containers/vpnports")
SUDO = "/usr/bin/sudo"
HELPER = "/usr/local/sbin/adminpanel-vpnports"
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}


def run(*args, timeout=60):
    if args and args[0] != "list":     # 7.9.85: add and remove change the firewall: read it afresh after
        import firewall
        firewall.forget()
    try:
        r = subprocess.run([SUDO, "-n", HELPER, *args], capture_output=True, text=True, errors="replace", timeout=timeout, env=ENV,
                           stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "The VPN ports helper took too long")
    if r.returncode != 0:
        raise HTTPException(400, ((r.stderr or r.stdout).strip() or "The VPN ports helper failed")[:1000])
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise HTTPException(500, "The VPN ports helper returned something unexpected")


def info():
    """The list, or a VPN that is not there, without raising (for the New container form)."""
    try:
        return run("list", timeout=30)
    except HTTPException:
        return {"vpn": False, "address": "", "ports": []}


def add(port, user, ip):
    """Used by the route below and by New container's "VPN only"."""
    try:
        out = run("add", str(port), user, timeout=60)
    except HTTPException as e:
        audit(user, ip, "vpn_port_add", target=str(port), ok=False, error=str(e.detail)[:200])
        raise
    audit(user, ip, "vpn_port_add", target=str(port), ok=True)
    return out


class PortBody(BaseModel):
    port: int = Field(ge=1, le=65535)


@router.get("")
def listing(user: str = Depends(current_user)):
    return run("list", timeout=30)


@router.post("/add")
def add_route(body: PortBody, request: Request, user: str = Depends(current_user)):
    return add(body.port, user, request.client.host)


def remove(port, user, ip):
    """Used by the route below and by stacks (6.87.0: a port a stack put on the VPN goes with it)."""
    try:
        out = run("remove", str(port), timeout=60)
    except HTTPException as e:
        audit(user, ip, "vpn_port_remove", target=str(port), ok=False, error=str(e.detail)[:200])
        raise
    audit(user, ip, "vpn_port_remove", target=str(port), ok=True)
    return out


@router.post("/remove")
def remove_route(body: PortBody, request: Request, user: str = Depends(current_user)):
    return remove(body.port, user, request.client.host)
