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

# 7.9.1, found on Fedora 45: a site on port 8081 (transproxy_port_t) cannot start, and the note left that out
semanage_out = ("SELinux Port Type              Proto    Port Number\n\n"
                "http_cache_port_t              tcp      8080, 8118, 8123, 10001-10010\n"
                "http_port_t                    tcp      80, 81, 443, 488, 8008, 8009, 8443, 9000\n"
                "http_port_t                    udp      80, 443\n"
                "transproxy_port_t              tcp      8081\n")
fake = d / "semanage"; fake.write_text("#!/bin/sh\ncat <<'EOF'\n" + semanage_out + "EOF\n"); fake.chmod(0o755)
ng["SEMANAGE"] = str(fake)
lab = ng["port_labels"]()
check(lab[8081] == "transproxy_port_t" and lab[8443] == "http_port_t" and lab[10005] == "http_cache_port_t" and 80 in lab,
      "semanage's port list is read, ranges too")
check([ng["listen_port"](x) for x in ("8081", "[::]:8443", "127.0.0.1:8080", "127.0.0.1", "[::1]", "unix:/run/a.sock")]
      == [8081, 8443, 8080, 80, 80, None], "listen values give their port")
(conf / "test.conf").write_text("server { listen 8081; listen [::]:8081; server_name test.example.org; root /var/www/www; }\n"
                                "server { listen 7000; server_name seven.example.org; root /home/kofi/blog; }\n")
by = {(s["names"] or ["(panel)"])[0]: s for s in listing()["sites"]}
n = by["test.example.org"]["selinux"]
check(n.count("8081") == 2 and "transproxy_port_t" in n and "sudo semanage port -a -t http_port_t -p tcp 8081" in n,
      f"a port labelled for something else gets the note, once: {n}")
n = by["seven.example.org"]["selinux"]
check("labelled user_home_t" in n and "sudo semanage port -a -t http_port_t -p tcp 7000" in n, f"both notes when both are wrong: {n}")
check(by["blog.example.org"]["selinux"].count("SELinux") == 1 and by["(panel)"]["selinux"] == "", "ports 80 and 8443 are fine")
(conf / "test.conf").unlink()

# a reload nginx could not carry out is not reported as done
log = d / "error.log"; log.write_text("2026/12/05 12:00:00 [emerg] 1#1: an old error\n")
ng["ERROR_LOG"] = str(log)
ng["test"] = lambda: (True, "syntax is ok")
ng["NGINX"] = sys.executable
def reload_run(*a, timeout=30):
    with open(log, "a") as f:
        f.write(new_lines)
    return subprocess.CompletedProcess(a, 0, "", "")
ng["run"] = reload_run
def reload():
    real_o, real_e = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = io.StringIO(), io.StringIO()
    try:
        ng["cmd_reload"]()
        return 0, sys.stdout.getvalue()
    except SystemExit as e:
        return e.code, sys.stderr.getvalue()
    finally:
        sys.stdout, sys.stderr = real_o, real_e
new_lines = ("2026/12/05 12:21:09 [notice] 990#990: reconfiguring\n"
             "2026/12/05 12:21:09 [emerg] 990#990: bind() to 0.0.0.0:8081 failed (13: Permission denied)\n")
rc, msg = reload()
check(rc == 1 and "keeps running the old ones" in msg and "bind() to 0.0.0.0:8081 failed" in msg
      and "sudo semanage port -a -t http_port_t -p tcp 8081" in msg, f"a failed bind is reported, with the command: {msg}")
new_lines = "2026/12/05 12:22:28 [notice] 990#990: start worker processes\n"
rc, msg = reload()
check(rc == 0 and json.loads(msg)["ok"], "a good reload is ok, and old errors in the log are not counted")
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
