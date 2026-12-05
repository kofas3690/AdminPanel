"""Which family of Linux the panel runs on (7.2.0), so that code asks one place instead of looking for Debian's files.

"debian": Debian, Ubuntu and anything whose /etc/os-release names debian or ubuntu (the panel's home: every page works).
"fedora": Fedora and the RHEL family (RHEL, CentOS Stream, AlmaLinux, Rocky Linux): the same dnf, firewalld and
NetworkManager. Support comes one area per release (7.2.0 to 7.8.0); LATER lists the pages that do not work there yet
and the version that brings each, so the web panel hides them on that family instead of showing Debian commands that fail.
"other": anything else; treated as Debian, as before 7.2.0. Named osfamily, not platform, which is Python's own module."""
from pathlib import Path

OS_RELEASE = Path("/etc/os-release")
DEBIAN = {"debian", "ubuntu", "raspbian", "linuxmint", "pop"}
FEDORA = {"fedora", "rhel", "centos", "almalinux", "rocky", "ol"}

LATER = {
    "fedora": {},             # 7.7.0: every page works there now
}
_cache = {}


def release(path=OS_RELEASE):
    """The /etc/os-release fields, lower-cased where they are names."""
    out = {}
    try:
        for line in Path(path).read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    return out


def family(path=OS_RELEASE):
    if path in _cache:
        return _cache[path]
    r = release(path)
    names = {r.get("ID", "").lower(), *r.get("ID_LIKE", "").lower().split()} - {""}
    f = "debian" if names & DEBIAN else "fedora" if names & FEDORA else "other"
    _cache[path] = f
    return f


def later(fam=None):
    """{page: the version that brings it} for the pages that do not work on this family yet."""
    return dict(LATER.get(fam or family(), {}))


def install_command(fam=None):
    return "sudo dnf install" if (fam or family()) == "fedora" else "sudo apt install"


# 7.9.1: Debian's package names that Fedora and the RHEL family call something else. Pages and messages name the
# Debian package; on Fedora they show this name instead, and searching the Packages page for the Debian name finds it.
FEDORA_NAMES = {
    "docker.io": "moby-engine", "docker-compose-v2": "docker-compose", "docker-compose-plugin": "docker-compose",
    "nfs-common": "nfs-utils", "open-iscsi": "iscsi-initiator-utils", "multipath-tools": "device-mapper-multipath",
    "msmtp-mta": "msmtp", "util-linux-extra": "util-linux", "openssh-client": "openssh-clients",
    "iproute2": "iproute", "dnsutils": "bind-utils", "procps": "procps-ng", "apache2-utils": "httpd-tools",
    "python3-venv": "python3", "network-manager": "NetworkManager", "postgresql-client": "postgresql",
    "mariadb-client": "mariadb", "default-mysql-client": "mariadb",
}


def package_name(name, fam=None):
    """This family's name for a Debian package name."""
    return FEDORA_NAMES.get(name, name) if (fam or family()) == "fedora" else name


def install_hint(*names, fam=None):
    """"sudo apt install -y a b", or the dnf command with Fedora's names."""
    fam = fam or family()
    return install_command(fam) + " -y " + " ".join(package_name(n, fam) for n in names)
