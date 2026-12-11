"""7.9.9: `adminpanel-setup swap` adds a swap file on a small server (dnf was killed on a 1 GB AlmaLinux cloud server),
the full setup offers it, and the self-check warns. Runs setup's own functions with stub system programs."""
import os, re, subprocess, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
SETUP = (ROOT / "packaging/files/usr/sbin/adminpanel-setup").read_text()
SELF = (ROOT / "packaging/files/usr/sbin/adminpanel-selfcheck").read_text()
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)
lines = SETUP.split("\n")
def block(start, end):
    i = next(k for k, l in enumerate(lines) if l.startswith(start))
    j = next(k for k in range(i + 1, len(lines)) if lines[k].startswith(end))
    return "\n".join(lines[i:j])
FN = block("say()", "\n") if False else "\n".join(l for l in lines if l.startswith(("say()", "die()")))
FN += "\n" + block("# 7.9.9: a server with little memory", 'cmd="${1:-all}"')

def env(mem_kb=1000000, swaps=(), fs="ext4", free_mb=20000, swapon_ok=True, mkswapfile=True):
    d = Path(tempfile.mkdtemp()); b = d / "bin"; b.mkdir(); log = d / "log"
    def stub(n, body):
        (b / n).write_text("#!/bin/bash\n" + body + "\n"); (b / n).chmod(0o755)
    for n in ("mkswap", "restorecon", "chattr", "swapoff"):
        stub(n, f'echo "{n} $*" >> {log}')
    stub("swapon", f'echo "swapon $*" >> {log}; ' + ('printf "%s file 1048572 0 -2\\n" "$1" >> ' + str(d / "swaps") if swapon_ok else "exit 1"))
    stub("df", f'''case "$1" in -PT) echo "Filesystem Type 1M-blocks Used Available"; echo "/dev/x {fs} 1 1 {free_mb}";;
                 *) echo "Filesystem 1M-blocks Used Available"; echo "/dev/x 1 1 {free_mb}";; esac''')
    stub("btrfs", ('[ "$3" = --help ] && exit 0; ' if mkswapfile else "exit 1; ") + f'echo "btrfs $*" >> {log}; head -c 1024 /dev/zero > "${{@: -1}}"')
    stub("dd", f'echo "dd $*" >> {log}; for a in "$@"; do case "$a" in of=*) head -c 1024 /dev/zero > "${{a#of=}}";; esac; done')
    (d / "meminfo").write_text(f"MemTotal:       {mem_kb} kB\nMemFree: 1 kB\n")
    (d / "swaps").write_text("Filename\tType\tSize\tUsed\tPriority\n" + "".join(f"{p}\tpartition\t{k}\t0\t-2\n" for p, k in swaps))
    (d / "fstab").write_text("UUID=abc / ext4 defaults 0 1\n"); (d / "state").mkdir()
    fn = (FN.replace("SWAPFILE=/swapfile", f"SWAPFILE={d}/swapfile").replace("FSTAB=/etc/fstab", f"FSTAB={d}/fstab")
            .replace("MEMINFO=/proc/meminfo", f"MEMINFO={d}/meminfo").replace("PROCSWAPS=/proc/swaps", f"PROCSWAPS={d}/swaps"))
    def run(cmd, stdin=None):
        r = subprocess.run(["bash", "-c", f"set -euo pipefail; STATE={d}/state\n{fn}\n{cmd}"], capture_output=True, text=True,
                           env={"PATH": f"{b}:/usr/bin:/bin"}, input=stdin)
        return r.returncode, r.stdout + r.stderr, log.read_text() if log.exists() else ""
    return d, run

# 1. a 1 GB server with no swap, on ext4: the file is made, used, kept after a restart, and recorded as the panel's
d, run = env()
rc, out, log = run("step_swap")
check(rc == 0 and "Done: 1023 MB of swap" in out, f"adds 1024 MB by default: {out.strip()[-80:]}")
check("count=1024" in log and "mkswap " + str(d / "swapfile") in log and "swapon " + str(d / "swapfile") in log and "restorecon" in log, "dd, mkswap, restorecon, swapon")
check(oct((d / "swapfile").stat().st_mode & 0o777) == "0o600", "only root can read it")
check(f"{d}/swapfile none swap defaults 0 0" in (d / "fstab").read_text() and (d / "fstab").read_text().startswith("UUID=abc"), "added to fstab, the rest kept")
check((d / "state/swapfile").read_text().strip() == f"{d}/swapfile", "recorded as the panel's")
rc, out, _ = run("step_swap")
check(rc == 0 and "already has" in out and "nothing was added" in out, "a second run adds nothing")
rc, out, _ = run("step_swap show")
check(rc == 0 and "Memory: 976 MB. Swap: 1023 MB." in out and "The panel made" in out, "show")
rc, out, log = run("step_swap off")
check(rc == 0 and "swapoff " + str(d / "swapfile") in log and not (d / "swapfile").exists() and "swapfile" not in (d / "fstab").read_text()
      and not (d / "state/swapfile").exists() and "UUID=abc" in (d / "fstab").read_text(), "off: stops it, removes it and its fstab line, nothing else")
rc, out, _ = run("step_swap off")
check(rc == 1 and "made no swap file here" in out, "off never removes a swap file the panel did not make")

# 2. sizes, space, existing files and refusals
d, run = env()
check(run("step_swap 2048")[0] == 0 and "count=2048" in run("true")[2], "a size in MB")
for bad in ("100", "99999", "1g", "-5"):
    rc, out, _ = run(f"step_swap {bad}")
    check(rc == 1 and ("usage" in out or "from 256 to 16384" in out), f"refuses size {bad}")
d, run = env(free_mb=1200)
rc, out, _ = run("step_swap")
check(rc == 1 and "needs 1536 MB" in out and not (d / "swapfile").exists(), "not enough free space: refused before writing")
d, run = env(); (d / "swapfile").write_text("someone's")
rc, out, _ = run("step_swap")
check(rc == 1 and "already exists" in out and (d / "swapfile").read_text() == "someone's", "an existing file is never overwritten")
d, run = env(swapon_ok=False)
rc, out, _ = run("step_swap")
check(rc == 1 and "refused" in out and not (d / "swapfile").exists() and "swapfile" not in (d / "fstab").read_text() and not (d / "state/swapfile").exists(),
      "the kernel refusing it: removed again, fstab untouched")

# 3. Btrfs (Fedora): made by btrfs itself, or with copy-on-write off
d, run = env(fs="btrfs")
rc, out, log = run("step_swap")
check(rc == 0 and "btrfs filesystem mkswapfile --size 1024m" in log and "\nmkswap " not in "\n" + log and "dd " not in log, "btrfs: btrfs filesystem mkswapfile")
d, run = env(fs="btrfs", mkswapfile=False)
rc, out, log = run("step_swap")
check(rc == 0 and "chattr +C" in log and log.index("chattr") < log.index("dd ") and "\nmkswap " not in "\n" + log, "older btrfs: chattr +C before writing")

# 4. low_memory and the offer in the full setup
for mem, swaps, want in ((1000000, (), True), (1000000, (("/dev/zram0", 900000),), False), (4000000, (), False)):
    d, run = env(mem_kb=mem, swaps=swaps)
    check((run("low_memory")[0] == 0) == want, f"low memory: {mem // 1024} MB, swap {bool(swaps)} -> {want}")
d, run = env()
rc, out, _ = run("offer_swap < /dev/null")
check(rc == 0 and "no swap" in out and "sudo adminpanel-setup swap" in out and not (d / "swapfile").exists(), "without a terminal: only says how")
d, run = env(mem_kb=4000000)
rc, out, _ = run("offer_swap")
check(rc == 0 and out.strip() == "", "a server with enough memory is not asked")
check("    all)\n        offer_swap\n" in SETUP and '    swap)           step_swap "$@" ;;' in SETUP and "adminpanel-setup swap [MB|show|off]" in SETUP, "the full setup offers it; `swap` is a command and in the help")
check('( step_swap 1024 ) ||' in SETUP, "a failed offer never ends the setup")

# 5. the self-check
part = SELF[SELF.index("# 7.9.9: little memory"):SELF.index("# 7.9.7: with")]
for mem, swaps, want in ((1000000, "", "WARN"), (1000000, "/swapfile file 1048572 0 -2\n", "PASS"), (8000000, "", "PASS")):
    d = Path(tempfile.mkdtemp()); (d / "m").write_text(f"MemTotal: {mem} kB\n"); (d / "s").write_text("Filename Type Size Used Priority\n" + swaps)
    sh = "ok() { echo PASS $*; }; note() { echo WARN $*; }\n" + part.replace("/proc/meminfo", str(d / "m")).replace("/proc/swaps", str(d / "s"))
    out = subprocess.run(["bash", "-c", sh], capture_output=True, text=True).stdout
    check(out.startswith(want) and (want == "PASS" or "sudo adminpanel-setup swap" in out), f"self-check, {mem // 1024} MB: {out.strip()[:70]}")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
