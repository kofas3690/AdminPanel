import os, subprocess, sys, tempfile, stat
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETUP = ROOT + "/packaging/files/usr/sbin/adminpanel-setup"
SELF = ROOT + "/packaging/files/usr/sbin/adminpanel-selfcheck"
text = open(SETUP).read()
# 1. both scripts set their own PATH (su without the dash lacks /usr/sbin)
for name, body in (("setup", text), ("selfcheck", open(SELF).read())):
    assert "export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" in body, name
# 2. nginx_start_failed explains an Apache-on-port-80 clash, using stub ss and journalctl
d = tempfile.mkdtemp()
def stub(name, body):
    p = d + "/" + name; open(p, "w").write("#!/bin/bash\n" + body + "\n"); os.chmod(p, 0o755)
stub("ss", "echo 'LISTEN 0 511 *:80 *:* users:((\"apache2\",pid=3725,fd=3))'")
stub("journalctl", "echo 'nginx: [emerg] bind() to 0.0.0.0:80 failed (98: Address already in use)'")
lines = text.split("\n")
def block(start, end_prefix):
    i = next(k for k, l in enumerate(lines) if l.startswith(start))
    j = next(k for k in range(i, len(lines)) if lines[k].startswith(end_prefix))
    return "\n".join(lines[i:j + 1])
fn = block("say()", "die()") + "\n" + block("nginx_start_failed()", "}")
default = d + "/default"; open(default, "w").close()
fn = fn.replace("/etc/nginx/sites-enabled/default", default)
def run():
    r = subprocess.run(["bash", "-c", fn + "\nnginx_start_failed 8443"], capture_output=True, text=True, env={"PATH": d + ":/usr/bin:/bin"})
    return r.returncode, r.stderr + r.stdout
rc, out = run()
assert rc == 1 and "apache2" in out and "port 80" in out and "rm" in out and "8443" in out and "emerg" in out, out
os.remove(default)
rc, out = run()
assert rc == 1 and "nginx -t" in out and "port 80" not in out.split("nginx -t")[0].split("WARNING")[-1], out   # no default site: only the generic hint
print("setup nginx failure message ok")
