"""7.9.55: adminpanel-setup tls keeps a certificate that still covers this machine's addresses. openssl writes IPv6
addresses in capitals and in full, so the old text match failed on every server with an IPv6 address: each
"tls --port N" made a new certificate, and every paired phone then refused the panel (certificate check failed)."""
import os, re, subprocess, sys, tempfile
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

setup = open("packaging/files/usr/sbin/adminpanel-setup").read()
fn = re.search(r"^cert_lacks_ips\(\) \{.*?^\}\n", setup, re.S | re.M).group(0)
d = tempfile.mkdtemp()
k, c = os.path.join(d, "k.pem"), os.path.join(d, "c.pem")
subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
                "-days", "1", "-keyout", k, "-out", c, "-subj", "/CN=x", "-addext",
                "subjectAltName=IP:127.0.0.1,IP:172.26.14.155,IP:2a05:d016:34e:4f00:9cd1:6d6:f57b:8f13,IP:fe80::1"],
               check=True, capture_output=True)
san = subprocess.run(["openssl", "x509", "-in", c, "-noout", "-ext", "subjectAltName"], capture_output=True, text=True).stdout
check("2A05:D016" in san, "openssl writes IPv6 in capitals (the reason for the bug)")

def lacks(*ips):
    return subprocess.run(["bash", "-c", fn + '\ncert_lacks_ips "$@"', "x", san, *ips]).returncode == 0

check(not lacks("127.0.0.1", "172.26.14.155", "2a05:d016:34e:4f00:9cd1:6d6:f57b:8f13"), "a lowercase IPv6 address matches the certificate")
check(not lacks("fe80::1%eth0"), "a short IPv6 address with a zone matches")
check(lacks("127.0.0.1", "10.77.0.130"), "a new address is noticed")
check(not lacks("not-an-ip"), "text that is not an address is ignored")
check("cert_lacks_ips \"$have_san\" $ips && regen=1" in setup, "step_tls uses the address comparison")
check('*"$ip"*) ;; *) regen=1' not in setup, "the old text match is gone")
check("Re-pair, and scan a new code" in setup, "a port change or new certificate tells you to re-pair phones")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
