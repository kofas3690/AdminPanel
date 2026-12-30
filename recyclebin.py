"""7.9.123: the File manager's recycle bin. binstore.py, sent to the server's own python3, does the work (see it for the
layout and what it refuses). Deleting puts items in the bin of whoever deletes: the account's, or root's with sudo on.
Root's bin is listed, restored from and emptied only with sudo; the account's own always as the account itself."""
import json
from pathlib import Path
from typing import List, Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
import fs
from auth import current_user
from audit import audit
from fs import Conn, PathsBody, conn_dep, who

router = APIRouter(prefix="/api/fs/bin")
PROGRAM = (Path(__file__).resolve().parent / "binstore.py").read_text()


def _run(c, args, mine, timeout=300):
    code, out, err = fs.run(c, ["python3", "-I", "-c", PROGRAM] + args, timeout=timeout, limit=4000000, plain=mine)
    line = out.strip().splitlines()[-1] if out.strip() else ""
    try:
        d = json.loads(line)
    except ValueError:
        d = None
    if not isinstance(d, dict):
        raise HTTPException(400, fs._why(err) or "The recycle bin did not answer")
    if "error" in d:
        raise HTTPException(400, str(d["error"])[:400])
    return d


@router.get("")
def listing(c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """{items: [{store: yours|root, bin, name, path, when, size, dir, days}], count, bytes, days, sudo}, the newest first."""
    out = {"items": [], "count": 0, "expired": 0, "days": 30, "sudo": fs.sudo_on(c)}
    for store in ["yours"] + (["root"] if out["sudo"] else []):
        d = _run(c, ["list"], store == "yours")
        out["items"] += [{**x, "store": store} for x in d["items"]]
        out["count"] += d["count"]
        out["expired"] += d["expired"]
        out["days"] = d["days"]
    out["items"].sort(key=lambda x: -x["when"])
    out["bytes"] = sum(x["size"] for x in out["items"] if x["size"] and x["size"] > 0)
    return out


@router.post("/put")
def put(body: PathsBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """{moved: [{path, bin, name}], failed: [{path, why, disk}], sudo}; disk: it can only be deleted for good."""
    paths = fs.deletable(c, body.paths)
    d = _run(c, ["put"] + paths, False)
    audit(panel_user, request.client.host, "fs_bin_put", target=who(c), paths=[x["path"] for x in d["moved"][:20]], count=len(d["moved"]), failed=len(d["failed"]))
    return {**d, "sudo": fs.sudo_on(c)}


class Item(BaseModel):
    model_config = ConfigDict(extra="forbid")
    store: Literal["yours", "root"]
    bin: str = Field(min_length=2, max_length=4096)
    name: str = Field(min_length=1, max_length=300)


class RestoreBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: List[Item] = Field(min_length=1, max_length=200)
    rename: bool = False                                 # beside what is there now, when something is


class PurgeBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: List[Item] = Field(default_factory=list, max_length=200)
    all: bool = False


def _split(c, items):
    """[(its own?, [bin, name, ...])] for each bin's owner."""
    if any("\0" in x.bin + x.name for x in items):
        raise HTTPException(400, "Not an item of the recycle bin")
    out = []
    for store in ("yours", "root"):
        args = [y for x in items if x.store == store for y in (x.bin, x.name)]
        if args and store == "root" and not fs.sudo_on(c):
            raise HTTPException(403, "Items deleted with sudo are in root's bin: turn on sudo first.")
        if args:
            out.append((store == "yours", args))
    return out


@router.post("/restore")
def restore(body: RestoreBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """{restored: [path], failed: [{name, why, there}]}; there: something is in its place now."""
    out = {"restored": [], "failed": []}
    for mine, args in _split(c, body.items):
        d = _run(c, ["restore", "1" if body.rename else "0"] + args, mine)
        out["restored"] += d["restored"]
        out["failed"] += d["failed"]
    audit(panel_user, request.client.host, "fs_bin_restore", target=who(c), paths=out["restored"][:20], count=len(out["restored"]), failed=len(out["failed"]))
    return out


@router.post("/purge")
def purge(body: PurgeBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """For good: these items, or all of the bins shown (root's too, only with sudo): {removed, failed}."""
    if body.all:
        todo = [(True, ["all"])] + ([(False, ["all"])] if fs.sudo_on(c) else [])
    elif body.items:
        todo = _split(c, body.items)
    else:
        raise HTTPException(400, "Choose what to delete")
    out = {"removed": 0, "failed": []}
    for mine, args in todo:
        d = _run(c, ["purge"] + args, mine, 840)
        out["removed"] += d["removed"]
        out["failed"] += d["failed"]
    audit(panel_user, request.client.host, "fs_bin_purge", target=who(c), all=body.all, removed=out["removed"], failed=len(out["failed"]))
    return out
