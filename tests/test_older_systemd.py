"""7.9.7: systemd before 254 sets "no new privileges" for the unit's hardening when the service runs as its own user,
and then sudo cannot become root (found on AlmaLinux 9, systemd 252). The .deb and the .rpm add a drop-in there that
turns those options off, remove it on newer systemd and on removal, and the self-check reports the flag."""
import os, re, subprocess, tempfile
from pathlib import Path
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

unit = Path("packaging/files/usr/lib/systemd/system/adminpanel.service").read_text()
# the options that make systemd before 254 set "no new privileges" for an unprivileged service (its seccomp list)
NNP = ("LockPersonality", "MemoryDenyWriteExecute", "PrivateDevices", "ProtectClock", "ProtectHostname",
       "ProtectKernelTunables", "ProtectKernelModules", "ProtectKernelLogs", "RestrictAddressFamilies",
       "RestrictNamespaces", "RestrictRealtime", "RestrictSUIDSGID", "SystemCallArchitectures", "SystemCallFilter",
       "SystemCallLog")
used = [o for o in NNP if re.search(rf"^{o}=", unit, re.M)]
check("NoNewPrivileges=yes" not in unit, "the unit itself never asks for no new privileges")

def dropin(path):
    s = Path(path).read_text()
    m = re.search(r"cat > \"\$OLDSD\" <<'EOF'\n(.*?)\nEOF\n", s, re.S)
    return s, (m.group(1) if m else "")
deb, ddeb = dropin("packaging/debian/postinst")
rpm, drpm = dropin("packaging/rpm/post.sh")
check(ddeb and ddeb == drpm, "the .deb and the .rpm write the same drop-in")
for o in used:
    want = f"{o}=" if o == "SystemCallArchitectures" else (f"{o}=no")
    check(re.search(rf"^{re.escape(want)}$", ddeb, re.M) is not None, f"the drop-in turns off {o}, which the unit sets")
check(deb.index("OLDSD=") < deb.index("# 5. services") and rpm.index("OLDSD=") < rpm.index("# 5. services"),
      "written before daemon-reload and the restart")

# run the postinst's part with a fake systemctl and a fake root
part = re.search(r"(SDV=\$\(systemctl.*?\n\s*fi\n)", rpm, re.S).group(1)
for ver, present in (("252 (252-46.el9_4)", True), ("249 (249.11-0ubuntu3)", True), ("254 (254.5-1)", False), ("255 (255.4-1ubuntu8)", False)):
    t = Path(tempfile.mkdtemp())
    (t / "bin").mkdir(); (t / "bin/systemctl").write_text(f"#!/bin/sh\necho 'systemd {ver}'\necho '+PAM +AUDIT'\n"); (t / "bin/systemctl").chmod(0o755)
    root = t / "root"
    script = part.replace("/etc/systemd", str(root) + "/etc/systemd")
    pre = root / "etc/systemd/system/adminpanel.service.d"
    if not present:
        pre.mkdir(parents=True); (pre / "40-adminpanel-older-systemd.conf").write_text("old")
    r = subprocess.run(["sh", "-ec", script], env={"PATH": f"{t}/bin:/usr/bin:/bin"}, capture_output=True, text=True)
    f = pre / "40-adminpanel-older-systemd.conf"
    check(r.returncode == 0 and f.exists() == present and (not present or not pre.exists() or not any(pre.iterdir())) == (not present),
          f"systemd {ver.split()[0]}: drop-in {'written' if present else 'removed (and its empty folder)'}")
    if present:
        check(oct(f.stat().st_mode & 0o777) == "0o644", "  readable, not writable by others")

for p in ("packaging/debian/postrm", "packaging/rpm/postun.sh"):
    check("rm -f /etc/systemd/system/adminpanel.service.d/40-adminpanel-older-systemd.conf" in Path(p).read_text(), f"{p} removes it")
sc = Path("packaging/files/usr/sbin/adminpanel-selfcheck").read_text()
check("NoNewPrivs:" in sc and "sudo dnf reinstall adminpanel" in sc and "sudo apt install --reinstall adminpanel" in sc,
      "the self-check reports the flag and how to fix it")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
