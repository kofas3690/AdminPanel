/* The page tours (7.9.65), read by tour.js. One list of steps per page: el is where the card points (several
   selectors separated by |, the first one on the screen counts; none: a card in the middle), title and text are what
   it says (text may use <b> and <code>). A step whose part is not on the page at that moment is left out. */
window.ADMIN_TOURS = {
  index: [
    { title: "Welcome to AdminPanel", text: "This is the <b>Overview</b>: how this server is doing right now. A few cards show you around; <b>Next</b> goes on, <b>Skip</b> stops." },
    { el: "#setupcard", title: "Set up this server", text: "The few things worth doing on a new server, with a tick for each one that is done. <b>Set up</b> opens the page for it. Hide the list when you are done." },
    { el: ".cards", title: "Right now", text: "Processor, memory, disk and network use, live. A dial turns yellow and red as it fills up." },
    { el: "#hrange", title: "History", text: "The same over the last hour to 30 days. The <b>Dashboard</b> has bigger graphs you can zoom." },
    { el: "aside.side .nav|.burger", title: "Everything else is in the menu", text: "Pages are grouped: <b>System</b> for the server itself, <b>Tools</b> for updates, files and the terminal. The search box finds a page by what it does, like <code>disk full</code> or <code>password</code>." },
    { el: ".topbar .menu|.topbar .themebtn", title: "Your session", text: "The <b>Session</b> menu signs you out, and turns these tours off or on. It also shows a page's tour again." },
  ],
  dashboard: [
    { el: "#ranges", title: "Pick a time range", text: "From the last hour to the last 30 days. Every graph shows the same time." },
    { el: "#grid .pn", title: "Read a moment", text: "Hover over (or touch) a graph to read every graph at that moment. <b>Drag across</b> one to zoom all of them in." },
    { el: "#tologs", title: "What happened then?", text: "Opens the logs for the time the graphs show: see a spike, then read what the server said." },
    { el: "#ccpu", title: "Containers", text: "A line per container. <b>Click a container's name</b> under the graph to see, and set, when it raises an alert." },
  ],
  fleet: [
    { el: "#rows|table", title: "Your servers", text: "This server and the other AdminPanel servers you added, with whether each is up and its version." },
    { el: "#addbtn", title: "Add a server", text: "Add another server running AdminPanel to see and manage it from here." },
    { el: "#schedbox", title: "Update them together", text: "Install updates on all of them at a time you choose." },
  ],
  units: [
    { el: "#tabs", title: "Services and more", text: "Everything systemd runs: <b>Services</b>, and timers, sockets and the rest. The other pages of this group (containers, websites, scheduled jobs) are in the row above." },
    { el: "#q", title: "Find one", text: "Type part of a name or description. The filters next to it show only running, failed or enabled ones." },
    { el: "#rows tr|table", title: "Start, stop, restart", text: "Click a service to see its log and start, stop, restart, enable or disable it." },
  ],
  processes: [
    { el: "#stats", title: "What runs", text: "How many processes there are, and the load: how busy the processor has been over 1, 5 and 15 minutes." },
    { el: "#q", title: "Find a process", text: "By name, user, number or command. Click a column's title to sort, for example by CPU or memory." },
    { el: "table", title: "End a process", text: "Ordinary programs can be ended from here. To stop a service, use <b>Services</b> instead, so it does not start again by itself." },
  ],
  storage: [
    { el: "p.subtabs|.subtabs", title: "Storage pages", text: "<b>Disk usage</b> shows what takes the space, <b>Free up space</b> gives back space safely, and network shares and swap have pages of their own." },
    { el: "#tabs", title: "Disks in detail", text: "Disks and partitions, LVM, disk health (SMART), RAID, encryption and iSCSI, each on its own tab." },
    { el: "#mounts|table", title: "How full", text: "Each filesystem: how big, how much is used and free. A bar turns yellow and red as it fills up." },
  ],
  backups: [
    { title: "Backups", text: "Copies of this server's settings and the folders you choose, made on a schedule and kept on this machine or a network share. Without them, a mistake or a failed disk can lose them." },
    { el: "#now", title: "Back up now", text: "Makes a copy straight away. The schedule and what goes in a copy are set on this page." },
    { el: "#cbsched", title: "Containers too", text: "Back up chosen containers and stacks on a schedule, stopped while they are copied if you choose, so their data is whole." },
  ],
  hangguard: [
    { title: "Hang guard", text: "A server that runs out of memory, or whose kernel gets stuck, can stop answering until someone restarts it. This page keeps that from happening." },
    { el: "#lastcard", title: "How the last boot ended", text: "Whether the server last shut down cleanly or stopped without warning, with what its log shows." },
    { el: "#cards", title: "Three protections", text: "Free memory before the server freezes, restart by itself after a crash, and keep the log across restarts. <b>Turn on everything recommended</b> does all three." },
  ],
  hardware: [
    { title: "Hardware", text: "What this machine is made of: processor, memory, disks, temperatures, and PCI and USB devices." },
    { el: "#disktable|#disks", title: "Disks", text: "Each disk's type, size, model and how it is connected." },
    { el: "#refresh", title: "Read again", text: "Reads everything again, after you add or change something." },
  ],
  clock: [
    { el: "#clock", title: "The server's clock", text: "Logs, schedules and certificates all depend on it being right." },
    { el: "#ntpbtn|#ntpstate", title: "Network time", text: "Keeps the clock right by itself. It should be on." },
    { el: "#zone|#zfilter", title: "Time zone and name", text: "Change the time zone and this server's host name here." },
  ],
  network: [
    { title: "Network", text: "Live traffic, interfaces, routes and connections. The <b>VPN</b>, <b>Proxy</b>, <b>Hosts</b> and <b>Network tools</b> pages are in this group too." },
    { el: "#traffic", title: "Live traffic", text: "What goes in and out of an interface, now." },
    { el: "#cfilter", title: "Connections", text: "Which ports this server listens on, and who is connected." },
  ],
  firewall: [
    { el: "#info", title: "Firewall", text: "Whether it is on. With it on, only the ports you allow can be reached from outside." },
    { el: "#add", title: "Allow a port", text: "Add a rule for a port, for everyone or only from one address. The SSH rule (port 22) cannot be removed here, so you cannot lock yourself out." },
    { el: "table", title: "Rules", text: "What is allowed now. Blocked addresses (after repeated failed sign-ins) and open ports have pages of their own in this group." },
  ],
  certs: [
    { el: "table", title: "Certificates", text: "The HTTPS certificates on this server and when each one expires. An alert comes before one does." },
    { el: "#again", title: "Check again", text: "Reads them again, after you renew or add one. Renewal has its own page in this group." },
  ],
  users: [
    { title: "Accounts", text: "The Linux accounts on this server. Panel users, sign-in history, SSH keys, sudo and the security check are pages in this group." },
    { el: "#create", title: "Create a user", text: "A new Linux account with its own password." },
    { el: "#pw", title: "Set a password", text: "Change any account's password." },
  ],
  uptime: [
    { el: "#sum", title: "Uptime", text: "Watches that your websites, ports and other machines answer, every minute or as often as you choose, like Uptime Kuma." },
    { el: "#add", title: "Add a monitor", text: "A website (with an optional word it must show), a TCP port, or a ping. You are alerted when it goes down and when it is back." },
    { el: "#madd", title: "Planned work", text: "Schedule maintenance so a planned outage does not raise alerts." },
  ],
  logs: [
    { el: "#volc", title: "Logs over time", text: "Errors, warnings and the rest, as bars over time. <b>Drag across</b> the chart to zoom in on a busy moment." },
    { el: "#prio", title: "Filter", text: "Only errors, one program, or words you type. <b>Pause</b> stops new entries from moving the list." },
    { el: "#jbox", title: "An entry", text: "Click one for all its details, and <b>everything around this time</b> from every program." },
  ],
  alerts: [
    { el: "#list", title: "What is wrong now", text: "Disks filling up, memory, failed services, backups, certificates and more. The number also shows in the top bar on every page." },
    { el: "#maintenance", title: "Maintenance", text: "Before an update or a reboot, start a maintenance window: alerts are held, and anything still wrong is sent when it ends." },
    { el: "#save|#dw", title: "Settings, email and chat", text: "When to warn, and where alerts go: email, Telegram, WhatsApp or ntfy." },
  ],
  updates: [
    { el: "#upg", title: "Install updates", text: "Installs every update. <b>Refresh package lists</b> first finds out what is new." },
    { el: "#rbox", title: "Restart needed?", text: "Some updates need a restart. It says so here, and the top bar shows a button." },
    { el: "p.subtabs|.subtabs", title: "More", text: "Single packages, <b>automatic updates</b> (security updates by themselves) and a scheduled reboot are pages in this group." },
  ],
  deploys: [
    { el: "#list", title: "What deploys by itself", text: "Every repository on this server that pulls new commits by itself. The coloured word says how the last run went, and a failed one says why." },
    { el: "#accs", title: "Connect to use the buttons", text: "The list needs no connection. To look now, run again, go back or read the output, connect as the <b>Linux account</b> the deploy belongs to." },
    { title: "Set one up", text: "In the <b>File manager</b>, open the repository's folder, then <b>Git\u2026</b> and <b>Deploy</b>." },
  ],
  files: [
    { el: "#loginbox", title: "File manager", text: "Browse, upload, download and edit files as a Linux account. You see exactly what that account can see; <b>Use sudo</b> opens files that need root." },
  ],
  presets: [
    { title: "Command presets", text: "Commands you save once and run with a tap, here or from the phone app, like restarting a service or clearing a cache." },
    { el: "#add", title: "Add a preset", text: "Name it, give the command, and choose who may run it." },
  ],
  terminal: [
    { el: "#luser", title: "Terminal", text: "An SSH login to this server, in the browser. Type a Linux account's name, then <b>Connect</b>, and its own password when asked." },
    { el: "#keep", title: "Keep it running", text: "With this on, what you run goes on when the connection drops or the panel restarts for an update, and the page joins it again." },
    { el: "#tline", title: "On a phone", text: "Type or paste a command here and <b>Send</b>. The buttons below give Tab, Ctrl+C, arrows and the other keys a phone lacks." },
  ],
  containers: [
    { title: "Containers", text: "Docker or Podman containers: start, stop, see logs and graphs, update and back up. Images, volumes, networks and compose stacks have pages in this group." },
    { el: "#aubar", title: "Automatic updates", text: "Update chosen containers every day, and roll back by itself if one does not come up." },
    { el: "#hbar", title: "Container alerts", text: "Be told when a container is unhealthy, keeps restarting, runs out of memory, or stays busy." },
  ],
};
