"""7.9.12: the Images, Volumes and Networks pages work with Podman. Their helpers choose the engine as adminpanel-docker
does and translate what Podman answers differently: image fields asked by name, volume sizes from Podman's table and
their users from each container's mounts, network details from Podman's own format (with its containers found from the
containers' side) and its default network counted as built in. A stand-in podman plays back real Podman 4.9.3 output."""
import json, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests/fixtures/podman"
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

FAKE = r'''#!/usr/bin/env python3
import sys, os
a = sys.argv[1:]
open(LOG, "a").write(repr(a) + " PATH=" + os.environ.get("PATH", "") + "\n")
def out(f): sys.stdout.write(open(os.path.join(FIX, f)).read())
j = " ".join(a)
if a[:2] == ["version", "--format"]: print("4.9.3")
elif a[:1] == ["images"]: out("images.txt" if a[-1].startswith('{"ID"') else "ps_raw.txt")
elif a[:2] == ["system", "df"] and "-v" in a: sys.exit(1) if "--format" in a else out("df_v.txt")
elif a[:2] == ["system", "df"]: out("df.txt")
elif a[:2] == ["volume", "ls"]: out("volume_ls.txt")
elif a[:2] == ["volume", "inspect"]: out("volume_inspect.txt")
elif a[:2] in (["volume", "create"], ["volume", "rm"], ["network", "create"], ["network", "rm"]): print(a[-1])
elif a[:2] == ["network", "ls"]: out("network_ls.txt")
elif a[:2] == ["network", "inspect"]: out("network_inspect.txt")
elif a[:1] == ["ps"] and a[-1] == "{{.ID}}": out("ps_ids.txt")
elif a[:1] == ["ps"] and a[-1] == "{{.ID}}|{{.Names}}|{{.Networks}}": out("ps_networks.txt")
elif a[:1] == ["ps"]: out("ps_raw.txt")
elif a[:1] == ["inspect"] and "{{.Image}} {{.Name}}" in a: out("image_users.txt")
elif a[:1] == ["inspect"] and "Mounts" in j: out("mounts.txt")
else: sys.exit(0)
'''

def helper(name):
    d = Path(tempfile.mkdtemp()); log = d / "log"
    pod = d / "podman"; pod.write_text(FAKE.replace("LOG,", repr(str(log)) + ",").replace("os.path.join(FIX,", "os.path.join(" + repr(str(FIX)) + ",")); pod.chmod(0o755)
    src = (ROOT / "packaging/live/sbin" / name).read_text()
    src = src.replace('DOCKER = "/usr/bin/docker"', f'DOCKER = "{d}/docker"', 1).replace('PODMAN = "/usr/bin/podman"', f'PODMAN = "{pod}"', 1)
    h = d / "h"; h.write_text(src)
    def run(*args):
        r = subprocess.run([sys.executable, "-I", str(h), *args], capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout, r.stderr, (log.read_text() if log.exists() else "")
    return run

# Images
run = helper("adminpanel-images")
rc, out, err, log = run("list")
d = json.loads(out)
im = d["images"][0] if d.get("images") else {}
check(rc == 0 and len(d["images"]) == 1, f"images: listed ({err.strip()[:80]})")
check(sorted(im.get("tags", [])) == ["localhost/spare:1", "localhost/testbox:1"] and im.get("size") == "2.14 MB" and im.get("used_by") == ["web1", "web2"]
      and im.get("digests", [""])[0].startswith("sha256:"), f"images: both names, size, digest and the containers using it: {im.get('used_by')}")
check("PATH=/usr/sbin:/usr/bin:/sbin:/bin" in log, "images: Podman gets /usr/sbin")

# Volumes
run = helper("adminpanel-volumes")
rc, out, err, log = run("list")
v = {x["name"]: x for x in json.loads(out)["volumes"]}
check(sorted(v) == ["vol1", "vol3"], f"volumes: listed {sorted(v)}")
check(v["vol1"]["links"] == 1 and v["vol1"]["size"] == "0B" and v["vol3"]["links"] == 0, "volumes: sizes and links from Podman's table")
check(v["vol1"]["used_by"] == ["web1"] and v["vol3"]["used_by"] == [], f"volumes: users from the containers' mounts: {v['vol1']['used_by']}")
check("'-v', '--format'" not in log, "volumes: never --format with -v (Podman refuses it)")
rc, out, err, log = run("create", "vol9", "boss")
check(rc == 0 and "'adminpanel.created-by=boss', 'vol9'" in log, "volumes: create, labelled with who asked")

# Networks
run = helper("adminpanel-dnetworks")
rc, out, err, log = run("list")
n = {x["name"]: x for x in json.loads(out)["networks"]}
check(sorted(n) == ["net1", "podman"], f"networks: listed {sorted(n)}")
check(n["net1"]["subnets"] == ["10.89.0.0/24 (gateway 10.89.0.1)"] and n["net1"]["containers"] == ["web2"] and not n["net1"]["builtin"],
      f"networks: subnet, gateway and containers: {n['net1']['subnets']} {n['net1']['containers']}")
check(n["podman"]["builtin"] and n["podman"]["containers"] == ["web1"], "networks: Podman's default network is built in")
rc, out, err, log = run("remove", "podman")
check(rc == 2 and "built-in network" in err and "'network', 'rm'" not in log, "networks: podman is never removed")
rc, out, err, log = run("remove", "net1")
check(rc == 2 and "still used by 1 container: web2" in err and "'network', 'rm'" not in log, "networks: one in use is never removed")
rc, out, err, log = run("create", "net8", "boss", "10.89.0.0/25", "no")
check(rc == 2 and "overlaps 10.89.0.0/24, which another network uses" in err, "networks: an overlapping range is refused")
rc, out, err, log = run("create", "net9", "boss", "172.30.5.0/24", "yes")
check(rc == 0 and "'--subnet', '172.30.5.0/24', '--internal', 'net9'" in log, "networks: create with a range, internal")

# with Docker, nothing changes: the stand-in is never asked
for name in ("adminpanel-images", "adminpanel-volumes", "adminpanel-dnetworks"):
    src = (ROOT / "packaging/live/sbin" / name).read_text()
    check('if ENGINE == "podman"' in src and "def _engine" in src and 'BUILTIN = ("bridge", "host", "none", "podman")' in src if name.endswith("dnetworks") else 'if ENGINE == "podman"' in src,
          f"{name}: the Podman parts only run with Podman")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
