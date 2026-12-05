"""Websites on Fedora and the RHEL family (7.7.0): sites from /etc/nginx/conf.d, a note for a site folder that SELinux
does not let nginx read (with the two commands that label it), Fedora's certbot timer, and every page shown."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
d = Path(tempfile.mkdtemp()); os.environ["ADMINPANEL_DATA"] = str(d)
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

def load(path):
    ns = {"__name__": "helper"}
    exec(compile(Path(path).read_text().rsplit("\nmain()", 1)[0], path, "exec"), ns)
    return ns

ng = load("packaging/live/sbin/adminpanel-nginx")
conf = d / "conf.d"; conf.mkdir()
(conf / "adminpanel.conf").write_text("server { listen 8443 ssl; ssl_certificate /etc/adminpanel/cert.pem; location / { proxy_pass http://127.0.0.1:8000; } }\n")
(conf / "blog.conf").write_text("server { listen 80; server_name blog.example.org; root /home/kofi/blog; }\n"
                                "server { listen 80; server_name www.example.org; root /var/www/www; }\n")
ng["DIRS"] = (str(d / "none"), str(conf))
ng["AVAILABLE"] = str(d / "none")
labels = {"/home/kofi/blog": "user_home_t", "/var/www/www": "httpd_sys_content_t"}
ng["root_label"] = lambda p: labels.get(p, "")
enf = d / "enforce"; enf.write_text("1\n"); ng["SELINUX_ENFORCE"] = str(enf)
import io
def listing():
    real = sys.stdout; sys.stdout = io.StringIO()
    try:
        ng["cmd_list"](); return json.loads(sys.stdout.getvalue())
    finally:
        sys.stdout = real
out = listing()
by = {(s["names"] or ["(panel)"])[0]: s for s in out["sites"]}
check(set(by) == {"(panel)", "blog.example.org", "www.example.org"} and by["blog.example.org"]["file"] == "conf.d/blog.conf", f"sites from conf.d {sorted(by)}")
n = by["blog.example.org"]["selinux"]
check("labelled user_home_t" in n and "semanage fcontext -a -t httpd_sys_content_t '/home/kofi/blog(/.*)?'" in n and "restorecon -R '/home/kofi/blog'" in n, f"a home folder gets the note: {n}")
check(by["www.example.org"]["selinux"] == "" and by["(panel)"]["selinux"] == "", "a web folder, and a proxy, get none")
check(out["selinux"] is True, "the page is told SELinux enforces")
enf.write_text("0\n")
check(all(s["selinux"] == "" for s in listing()["sites"]), "permissive or off: no notes")
check(ng["selinux_note"]("$document_root") == "" and ng["selinux_note"]("relative/x") == "", "variables and relative paths are not judged")
labels["/srv/o'dd"] = "var_t"
check("'/srv/odd(/.*)?'" in ng["selinux_note"]("/srv/o'dd"), "a quote in a path cannot break out of the suggested command")
check("os.getxattr(path, \"security.selinux\")" in Path("packaging/live/sbin/adminpanel-nginx").read_text(), "the label is read, never changed")

cb = load("packaging/live/sbin/adminpanel-certbot")
state = {}
def fake(*a, timeout=30):
    return subprocess.CompletedProcess(a, 0, state.get(tuple(a[1:]), "inactive") + "\n", "")
cb["run"] = fake
state[("is-active", "certbot-renew.timer")] = "active"
check(cb["timer_state"]() == "active", "Fedora's certbot-renew.timer counts")
state.clear(); state[("is-enabled", "certbot-renew.timer")] = "enabled"
check(cb["timer_state"]() == "enabled", "enabled but waiting counts too")
state.clear(); state[("is-active", "certbot.timer")] = "active"
check(cb["timer_state"]() == "active", "Debian's certbot.timer as before")
state.clear()
check(cb["timer_state"]() == "inactive", "neither: inactive")

import osfamily
check(osfamily.later("fedora") == {}, "every page is shown on Fedora")
sc = Path("packaging/files/usr/sbin/adminpanel-selfcheck").read_text()
check("its page comes to Fedora in a later version" not in sc, "the self-check asks every helper on Fedora")
check("selinux" in Path("static/page/websites.js").read_text(), "the page shows the note")

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
