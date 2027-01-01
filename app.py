import os
import psutil
from fastapi import Depends, FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles
from auth import router as auth_router, current_user
from sshkeys import router as sshkeys_router
from userunits import router as userunits_router
from storage_admin import router as storage_admin_router
from security import router as security_router
from paneladmin import router as paneladmin_router
from roles import RolesMiddleware
from ipallow import router as ipallow_router, IpAllowMiddleware
from auditview import router as auditview_router
from mobile import router as mobile_router
import mobileaudit                      # records for the phone (v1 router; must come before include_router)
import mobilepresets                  # command presets (v1 router; must come before include_router)
import mobiledistro                   # the server's distribution logo (v1 router; must come before include_router)
import mobilepush                     # push alerts info (v1 router; must come before include_router)
import mobiletemp                     # temporary read-only access (v1 router; must come before include_router)
import mobileapprovals                 # two-person approval (v1 router; must come before include_router)
import mobilemaint                      # maintenance windows (v1 router; must come before include_router)
import updatemaint                      # 7.9.58: updates start a maintenance window (adds /api/maintenance/auto; before include_router)
import mobileunits                      # service dependents (v1 router)
import mobilecontainers                 # 6.79.0: Docker containers on the phone (v1 router)
import mobilestacks                     # 6.89.0: stacks on the phone (v1 router)
import mobiletemplates                  # 6.90.0: app templates on the phone (v1 router)
import mobilehub                        # 7.9.105: the app store's Docker Hub on the phone (v1 router)
import mobilecbackups                   # 6.95.0: container and stack backups on the phone (v1 router)
import mobileoffsite                     # 7.0.0: the copy to another server on the phone (v1 router)
import mobilefiles                      # 7.9.129: the File manager on the phone (v1 router), and its web switch
import phonepower                       # 6.93.0: restart and shut down from the phone (v1 router), and its web switch
import mobilerestore                   # phone restore routes (6.31.0)
import mobilebackups                    # backup management routes on the v1 router (must come before include_router)
import mobilefreespace                   # free-space overview for the phone (v1 router; must come before include_router)
import mobilevpn                         # Quick VPN status for the phone (v1 router; must come before include_router)
import mobilepackages                    # software from the phone (v1 router; must come before include_router)
import updatecheck                       # is a newer AdminPanel out? (/api/selfupdate, and the phone call on the v1 router)
import termsnips                         # Terminal snippets (and the phone's look-only call on the v1 router)
import mobiledisks                       # disk health for the phone (v1 router; must come before include_router)
import mobileaptbusy                     # who is holding apt, for the phone (v1 router; must come before include_router)
import mobileselfupdate                  # update this server from the phone (v1 router; must come before include_router)
import mobilefleetsched                  # scheduled updates of the servers, on the phone (v1 router; must come before include_router)
import mobileclock                       # the clock, on the phone (v1 router; must come before include_router)
import mobilepanelport                 # 7.9.83: the panel's port on the phone (v1 router; before include_router)
import mobileweekly                    # 7.9.94: the weekly report on the phone (v1 router; before include_router)
import mobilecert                      # 7.9.79: a phone keeps its pairing through a new certificate (v1 router; before include_router)
import mobilesignin                    # 7.9.77: "Not me" for a new sign-in (v1 router; must come before include_router)
import mobileuptime                      # 7.9.42: uptime monitors, on the phone (v1 router; must come before include_router)
import mobilejournal                     # 7.9.46: the journal (Logs explorer), on the phone (v1 router; before include_router)
import mobilehangguard                   # 7.9.57: the Hang guard, on the phone (v1 router; before include_router)
import mobilefirstrun                    # 7.9.66: the setup checklist, on the phone (v1 router; before include_router)
import mobilemetrics                     # registers the performance-history route on the v1 router (must come before include_router)
import mobileevents                       # registers the alert-center routes on the v1 router (must come before include_router)
from mobileapi import router as mobileapi_router
from journal import router as journal_router
from fs import router as fs_router
from system import router as system_router
from units import router as units_router
from weeklyreport import router as weeklyreport_router
from services import router as services_router
from remote import router as remote_router
from logs import router as logs_router
from updates import router as updates_router
from firewall import router as firewall_router
from users import router as users_router
from terminal import router as terminal_router
import firstrun                         # 7.9.65: page tours and the setup checklist
import meters                           # 7.9.68: the Overview page's meters
from termsnips import router as termsnips_router
from storage import router as storage_router
from network import router as network_router
from fleet import router as fleet_router, health_router
from power import router as power_router
from alerts import router as alerts_router, start_watcher as alerts_start
from metrics import router as metrics_router, start as metrics_start
import ctrmetrics                        # 7.9.53: per-container CPU and memory for the Dashboard
from hardware import router as hardware_router
from logins import router as logins_router
from backup import router as backup_router
from processes import router as processes_router
from smart import router as smart_router, start as smart_start
from cron import router as cron_router
from clock import router as clock_router
from certs import router as certs_router, start as certs_start
from panelcert import router as panelcert_router      # 7.9.106: this panel's own certificate, to trust on your devices
from reboot import router as reboot_router
from kernel import router as kernel_router
from sudolog import router as sudo_router
from packages import router as packages_router
from diskusage import router as du_router
from shares import router as shares_router
from containers import router as containers_router
from containerversions import router as containerversions_router      # 7.9.107: newer versions of a container's image
from blocked import router as blocked_router
from listening import router as listening_router
from startup import router as startup_router
from distrologo import router as distro_router
from presetsadmin import router as presetsadmin_router
from presetsphone import router as presetsphone_router
from backupphone import router as backupphone_router
from autoupdates import router as autoupdates_router
from swap import router as swap_router
from seccheck import router as seccheck_router
from authkeys import router as authkeys_router
from logclean import router as logclean_router
from freespace import router as freespace_router
from websites import router as websites_router
from certrenew import router as certrenew_router
from weblogs import router as weblogs_router
from hosts import router as hosts_router
from compose import router as compose_router
from databases import router as databases_router
from images import router as images_router
from containericons import router as containericons_router
import imageupdates                    # 6.80.0: which containers have a newer image
import containerhealth                 # 6.84.0: alerts for containers in trouble
import uptime                          # 7.9.41: uptime monitors (websites, ports, ping, containers, services)
import uptimemaint                     # 7.9.49: maintenance windows for the uptime monitors
import hangguard                       # 7.9.48: hang guard (earlyoom, restart after a crash, the journal kept, the last boot)
import autoupdate                      # 6.88.0: automatic updates for chosen containers and stacks
import cbackups                        # 6.92.0: container and stack backups
import dockerclean                     # 6.97.0: Docker disk cleanup
import offsite                         # 6.99.0: copy the backups to another server
from vpnports import router as vpnports_router      # 6.81.0: container ports on the VPN only
from apptemplates import router as apptemplates_router      # 6.83.0: ready-made settings for well-known apps
from storeinstalled import router as storeinstalled_router      # 7.9.108: the app store's Installed tab
from updateall import router as updateall_router      # 7.9.109: its Update all
from gitrepo import router as gitrepo_router          # 7.9.122: Git in the File manager
from gitsignin import router as gitsignin_router      # 7.9.125
import sharelink                       # 7.9.132: a file shared by link
from comparer import router as comparer_router       # 7.9.134: two files side by side
from replacer import router as replacer_router        # 7.9.131: replace in files
from deploys import router as deploys_router          # 7.9.126: deploy on push
from recyclebin import router as recyclebin_router    # 7.9.123: the File manager's recycle bin
from dockerhub import router as dockerhub_router          # 7.9.102: Docker Hub as a source for new containers
from volumes import router as volumes_router
from dnetworks import router as dnetworks_router
from schedule import router as schedule_router
from signinnotice import router as signinnotice_router
from chatalerts import router as chatalerts_router
from aging import router as aging_router
from sysctl import router as sysctl_router
from selinuxpage import router as selinux_router         # 7.9.20
from containerhistory import router as ctrhistory_router  # 7.9.23
from sshdconf import router as sshd_router
from nettools import router as nettools_router

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

class NoCacheStatic(StaticFiles):
    """Always revalidate pages, so a deploy shows up straight away."""

    async def get_response(self, path, scope):
        r = await super().get_response(path, scope)
        r.headers["Cache-Control"] = "no-cache"
        return r

app.add_middleware(RolesMiddleware)
app.add_middleware(IpAllowMiddleware)
app.include_router(auth_router)
app.include_router(sshkeys_router)
app.include_router(userunits_router)
app.include_router(storage_admin_router)
app.include_router(security_router)
app.include_router(paneladmin_router)
app.include_router(auditview_router)
app.include_router(mobile_router)
app.include_router(mobileapi_router)
app.include_router(ipallow_router)
app.include_router(journal_router)
app.include_router(fs_router)
app.include_router(system_router)
app.include_router(units_router)
app.include_router(weeklyreport_router)
app.include_router(services_router)
app.include_router(remote_router)
app.include_router(logs_router)
app.include_router(updates_router)
app.include_router(firewall_router)
app.include_router(users_router)
app.include_router(terminal_router)
app.include_router(firstrun.router)
app.include_router(firstrun.setup_router)
app.include_router(meters.router)
app.include_router(termsnips_router)
app.include_router(storage_router)
app.include_router(network_router)
app.include_router(power_router)
app.include_router(alerts_router)
app.include_router(uptimemaint.router)
app.include_router(mobilemaint.web)                 # 7.9.52: the whole-server maintenance on the web
app.include_router(uptime.router)
app.include_router(hangguard.router)
app.include_router(ctrmetrics.router)
app.include_router(metrics_router)
app.include_router(hardware_router)
app.include_router(logins_router)
app.include_router(backup_router)
app.include_router(processes_router)
app.include_router(smart_router)
app.include_router(cron_router)
app.include_router(clock_router)
app.include_router(panelcert_router)
app.include_router(certs_router)
app.include_router(reboot_router)
app.include_router(kernel_router)
app.include_router(sudo_router)
app.include_router(packages_router)
app.include_router(du_router)
app.include_router(shares_router)
app.include_router(containerversions_router)
app.include_router(containers_router)
app.include_router(blocked_router)
app.include_router(listening_router)
app.include_router(startup_router)
app.include_router(distro_router)
app.include_router(presetsadmin_router)
app.include_router(presetsphone_router)
app.include_router(backupphone_router)
app.include_router(autoupdates_router)
app.include_router(swap_router)
app.include_router(seccheck_router)
app.include_router(authkeys_router)
app.include_router(logclean_router)
app.include_router(freespace_router)
app.include_router(websites_router)
app.include_router(certrenew_router)
app.include_router(weblogs_router)
app.include_router(hosts_router)
app.include_router(compose_router)
app.include_router(databases_router)
app.include_router(images_router)
app.include_router(containericons_router)
app.include_router(imageupdates.router)
app.include_router(containerhealth.router)
app.include_router(autoupdate.router)
app.include_router(cbackups.router)
app.include_router(dockerclean.router)
app.include_router(offsite.router)
app.include_router(phonepower.web)
app.include_router(mobilefiles.web)
app.include_router(vpnports_router)
app.include_router(storeinstalled_router)
app.include_router(updateall_router)
app.include_router(gitrepo_router)
app.include_router(gitsignin_router)
app.include_router(deploys_router)
app.include_router(replacer_router)
app.include_router(comparer_router)
app.include_router(sharelink.router)
app.include_router(sharelink.public)
app.include_router(recyclebin_router)
app.include_router(apptemplates_router)
app.include_router(dockerhub_router)
app.include_router(volumes_router)
app.include_router(dnetworks_router)
app.include_router(schedule_router)
app.include_router(signinnotice_router)
app.include_router(chatalerts_router)
app.include_router(aging_router)
app.include_router(sysctl_router)
app.include_router(selinux_router)
app.include_router(ctrhistory_router)
app.include_router(sshd_router)
app.include_router(nettools_router)

app.include_router(fleet_router)
app.include_router(health_router)
app.include_router(updatecheck.router)
import panelport                      # noqa: E402  7.9.76: the panel's own port, from the web
app.include_router(panelport.router)


@app.on_event("startup")
def _start_alert_mail():
    alerts_start()
    mobileevents.start()
    metrics_start()
    ctrmetrics.start()                # 7.9.53: one docker stats reading a minute, when Docker or Podman is there
    smart_start()
    certs_start()
    sharelink.start()
    updatecheck.start()
    imageupdates.start_watcher()      # 6.80.0: the daily check for newer container images
    containerhealth.start_watcher()   # 6.84.0: a look at the containers once a minute, for their alerts
    uptime.start()                    # 7.9.41: the uptime monitors' checks
    autoupdate.start_watcher()        # 6.88.0: the daily automatic updates, when they are on
    updatemaint.start_watcher()       # 7.9.58: a maintenance window while the system updates run
    cbackups.start_watcher()          # 6.94.0: the scheduled container and stack backups, when they are on
    offsite.start_watcher()           # 6.99.0: the daily copy to another server, when it is on
    import weeklyreport as _weeklyreport
    _weeklyreport.start()             # 7.9.93: the weekly report, when switched on
    import servicemem as _servicemem
    _servicemem.start()               # 7.9.87: each service's memory, every 10 minutes, for its alerts
    import panelport as _panelport
    _panelport.start_watcher()        # 7.9.76: the old port stops answering once its 14 days are over
    import remote as _remote
    _remote.start_schedule()          # 6.63.0: scheduled updates of the servers behind


@app.get("/api/stats")
def stats(user: str = Depends(current_user)):
    return {
        "cpu": psutil.cpu_percent(interval=0.5),
        "mem": psutil.virtual_memory().percent,
        "disk": psutil.disk_usage("/").percent,
    }


@app.get("/theme.js", include_in_schema=False)
def theme_js(request: Request):
    """7.9.1: the static theme.js, plus this machine's family and package names for a signed-in browser."""
    import json as _json, osfamily
    from pathlib import Path as _Path
    text = (_Path(__file__).parent / "static" / "theme.js").read_text()
    try:
        current_user(request)
        fam = osfamily.family()
    except Exception:
        fam = ""
    if fam:
        names = osfamily.FEDORA_NAMES if fam == "fedora" else {}
        osid = (osfamily.release().get("ID") or "").lower()      # 7.9.10: rhel, almalinux, rocky... (Docker comes from Docker there)
        podman = os.path.exists("/usr/bin/podman")              # 7.9.11: the Containers page works with Podman too
        text += "\nwindow.AP_PKG = " + _json.dumps({"family": fam, "names": names, "id": osid, "podman": podman}) + ";\n"
    return Response(text, media_type="application/javascript", headers={"Cache-Control": "no-cache"})


app.mount("/", NoCacheStatic(directory="static", html=True), name="static")
