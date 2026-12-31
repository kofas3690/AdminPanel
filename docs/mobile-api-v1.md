# AdminPanel Mobile API, version 1

This is the contract the phone app builds on. It is served by the panel itself, under `/api/mobile/v1`, from panel **6.4.0**. The phone talks only HTTPS to the panel's address (nginx, port 8443) and pins its certificate; every request carries `Authorization: Bearer <token>` from pairing.

Endpoints that already existed before 6.4.0 (`/api/mobile/summary`, `/api/units`, `/api/updates`, ...) keep their shape. New work goes under `/api/mobile/v1`.

## 1. Versions and compatibility
- `api_version` is a whole number. Version 1 only ever gains things: new endpoints, new optional fields, new capability and feature flags. A change that would break an old app becomes version 2 under `/api/mobile/v2`, and v1 keeps working for at least one major panel release.
- `GET /api/mobile/v1/capabilities` is the first call after pairing and on every app start. It returns `min_api_version`, `min_app_version` and `server_version`. If the app is older than `min_app_version`, or the server's `api_version` is lower than the app needs, the app says so and offers nothing it cannot do.
- A server older than 6.4.0 answers that path with a plain `404 {"detail":"Not Found"}`. The app treats this as "panel too old for this app feature" and keeps the existing screens (dashboard, services, updates) working through the older endpoints.
- Apps ignore fields they do not know and tolerate missing optional fields.

## 2. Envelope and errors
Every v1 reply is JSON:

```json
{"ok": true,  "data": { ... }, "request_id": "9f2c...", "server_time": {"epoch": 1795066433, "iso": "2026-11-19T05:33:53Z"}}
{"ok": false, "error": {"code": "forbidden", "message": "..."}, "request_id": "9f2c...", "server_time": {...}}
```

| HTTP | `error.code` | Meaning for the app |
|---|---|---|
| 400 | `bad_request` | Show `message`. |
| 401 | `unauthorized` | Pairing revoked or expired: clear **only this server's** profile and show the revoked screen. |
| 403 | `forbidden` | Role or capability missing: show `message`, keep the screen, disable the action. |
| 404 | `not_found` | Item gone. |
| 409 | `conflict` | State conflict (for example a backup is already running). |
| 422 | `invalid_request` | The app sent something invalid; a bug, show `message`. |
| 429 | `rate_limited` | Back off; honour `Retry-After` if present. |
| 5xx | `server_error` | Retry with back-off; show "server error". |

Routing-level answers that never reach a v1 handler (an unknown path, a wrong method) keep the plain `{"detail": "..."}` shape. The app therefore reads `error.message` when present, else `detail`, else the HTTP status text.

## 3. Request ID, server time, caching
- Every reply has an `X-Request-ID` header, also in the body as `request_id`. If the app sends its own `X-Request-ID` (8 to 64 characters of letters, digits, `.`, `_`, `-`) the server keeps it, otherwise it makes one. Put it in the app's error report so it can be found in the server's logs.
- Times are `server_time.epoch` (seconds, UTC). Charts and event times use server time; the app may also show the phone-local equivalent. A phone clock that disagrees by more than a minute gets a small notice.
- Replies carry `Cache-Control: no-store`. Any caching is done deliberately by the app and labelled stale.

## 4. Idempotency (for anything that starts work)
Endpoints that start a job (run a backup, install updates, reboot, schedule a restart) take an `Idempotency-Key` header (8 to 64 characters). Same key and same body within 24 hours returns the first result with `Idempotent-Replay: true` and does not start a second job. Same key with a different body is `409 conflict`. The app makes one key per user action and reuses it when it retries. Each endpoint says in its own section when it supports this; none of the existing endpoints do yet.

## 5. Pagination
List endpoints return `{"items": [...], "next_cursor": "..." or null}`. `limit` defaults to 50 and is capped at 100 (`limits.page_max`). The cursor is opaque. Order is newest first. The app keeps at most 200 rows per list in its cache.

## 6. Capabilities
`GET /api/mobile/v1/capabilities` returns:

```json
{"api_version": 1, "min_api_version": 1, "min_app_version": "0.6.0", "server_version": "6.4.0",
 "identity": {"user": "boss", "role": "admin", "effective_role": "viewer", "via": "phone", "phone": {"id": "...", "read_only": true}},
 "capabilities": {"view": true, "service_actions": false, "updates_run": false, "restart_schedule": false, "backup_run": false, "reboot_now": false, "audit_view": false, "notifications": true},
 "features": {"notifications": true, "metrics_history": false, "backups": false, "audit": false, "maintenance": false, "server_status": false},
 "limits": {"page_default": 50, "page_max": 100, "idempotency_ttl_seconds": 86400}}
```

- `role` is the person's role; `effective_role` is what this phone may do (a read-only phone is a viewer, even for an admin).
- A capability is decided by asking the panel's own permission function about a fixed request, so it cannot disagree with what the panel enforces. The app shows a button only when its capability is true, **and the server checks again on every request**; hiding buttons is never the security.
- `features` say whether the server has the endpoints of a feature yet. The app shows a feature only when its flag is true **and** the capability it needs allows it. `notifications` is true from 6.5.0 and `metrics_history` from 6.6.0; the others stay false until their release.
- Current meaning: `service_actions` start, stop or restart a service; `updates_run` run apt update or upgrade; `restart_schedule` schedule or cancel a restart; `backup_run` start a backup; `reboot_now` reboot immediately (never true for phones today); `approval_request` / `approval_decide` (since 6.10.0, see section 15); `audit_view` (since 6.9.0 true for an admin's phone, never for operators, viewers or read-only phones) read the audit log (never true for phones today); `notifications` read the alert center and manage this phone's own read marks and registration (true for every valid role, read-only phones included, because it only changes that phone's own state).

## 7. One event model
Polling, push, the alert history, the audit log and the incident timeline all use the same event shape, so a thing that happened is described once:

```json
{"id": "evt_000123", "type": "service_failed", "severity": "critical",
 "title": "nginx failed", "detail": "exited with status 1",
 "target": {"kind": "service", "name": "nginx.service"},
 "deep_link": {"screen": "service", "params": {"name": "nginx.service"}},
 "created": 1795066433, "actor": null, "result": null, "request_id": null}
```

- `id`: unique per server and never reused. The app de-duplicates on **server profile ID + event `id`**.
- `severity`: `critical`, `warning`, `info`, `ok`. `type` is one of: `service_failed`, `service_recovered`, `backup_failed`, `backup_succeeded`, `backup_overdue`, `backup_grew` (since 6.30.0), `backup_missing` (since 6.32.0), `backup_damaged` (since 6.33.0), `vpn_down`, `vpn_unprotected`, `vpn_server_lost`, `vpn_link_lost`, `vpn_relay_broken`, `vpn_port_closed`, `vpn_problem` and `vpn_recovered` (since 6.41.0), `vpn_panel_open` (since 6.44.0), `security_updates`, `updates_installed`, `reboot_required`, `reboot_started`, `disk_high`, `cpu_high`, `memory_high`, `login_failed`, `phone_paired`, `phone_revoked`, `disk_health`, `certificate_expiring`, `alert`, `maintenance_started`, `maintenance_ended`, `service_action`, `updates_run`, `backup_run`, `schedule_set`, `apt_held` and `apt_free` (since 6.58.0, both with `screen` `updates`), `self_update_done` and `self_update_failed` (since 6.62.2, `screen` `updates`: this server updated from a phone), `fleet_update_done` and `fleet_update_failed` (since 6.62.2, no screen: a server updated from this server's Servers page), `fleet_update_skipped` (since 6.63.0, warning: a scheduled update found servers behind but could update none of them), `clock_wrong`, `clock_ntp_off` and `clock_unsynced` (since 6.65.0, warning: the clock is far from the hardware clock, network time is off, or not synchronized for 30 minutes; sign-in codes may fail), `fleet_clock` (since 6.67.0, warning, `target.name` is the server's name on the Servers page, `screen` `fleet`: a server listed on this server's Servers page has a clock more than 2 minutes from this server's, while this server's own clock is synchronized), `image_update` (since 6.80.0, warning, `screen` `containers`), `container_unhealthy`, `container_restarting` and `container_oom` (since 6.84.0, critical) and `container_exited`, `container_cpu_high` and `container_memory_high` (since 6.84.0, warning), `container_update_rolled_back` (since 6.88.0, warning: an automatic update did not stay up and the old version runs again), `container_backup_failed` (since 6.94.0, warning: the scheduled backup of a container or stack failed; `target.name` is the container's or stack's name), `container_job_failed` (since 7.9.29, warning: the last run of a container on a schedule failed; it stays until a run ends well, and replaces `container_exited` for such a container), and `container_auto_updated` (since 6.88.0, info), all with `target.kind` `container`, `target.name` the container's name and `screen` `containers` (section 35), and `backup_offsite_failed` (since 6.99.0, warning, `target.kind` `backup`, `screen` `backups`: copying the backups to another server failed, or the last good copy is over two days old; section 40), `uptime_down` (since 7.9.42, critical: an uptime monitor is down) and `uptime_certificate` (since 7.9.42, warning, critical in its last 3 days: a monitored website's certificate expires soon), both with `target.kind` `monitor`, `target.name` the monitor's id, `screen` `uptime` and `params` `{"id": ...}` (section 42), and and `backup_restore_key_kept` (since 7.1.0, warning, `target.kind` `backup`, `screen` `backups`: the key that reads the backups back from the other server was made over a day ago; remove its line there and forget it in the web panel). Since 7.9.87: `service_memory_high` (warning, critical when one service holds half the memory or more: a system service holds a quarter of the memory or more, or keeps growing as with a leak) and `service_memory_normal` (ok: it cleared, usually after a restart), both with `target.kind` `service`, `target.name` the service and `screen` `service` with `params` `{"name": ...}`. Since 7.9.127: `deploy_failed` (warning: the last deploy on push of a repository failed) and `deploy_remote_away` (warning: its remote could not be reached for an hour), both with `target.kind` `host`, `target.name` the repository's folder name and no `screen`. New types may appear; an unknown type is shown with its `title` and a generic icon.
- `target.kind`: `service`, `update`, `backup`, `host`, `phone`, `maintenance`, `vpn_server` (its `name` is the server's VPN address, since 6.41.0). `deep_link.screen`: `service`, `updates`, `backups`, `performance`, `audit`, `maintenance`, `vpn` (since 6.41.0), `disks` (since 6.55.0), `clock` (since 6.66.0), `fleet` (since 6.67.0: the app's Fleet overview). An unknown screen opens the alert detail.
- `actor` (`{"user": "...", "phone_id": "..."}` or null) and `result` (`ok`, `failed` or null) are filled for things a person did, which is what makes an event an audit entry. `request_id` links it to the request that caused it.
- Never in an event: tokens, passwords, certificate fingerprints, file contents. A push message carries only `id`, `type`, `severity` and `title`; the app fetches details over the pinned connection.

## 8. Mutating endpoints: authorization and audit
Every endpoint that changes something needs a capability on the server, an audit record with the request ID, and (client side) the confirmation from the design set.

| Endpoint | Capability | Audit event today | Idempotency |
|---|---|---|---|
| `POST /api/units/action` | `service_actions` | `unit_action` | planned |
| `POST /api/updates/run/{update\|upgrade}` | `updates_run` | `apt_started`, `apt_finished` | planned |
| `POST /api/schedule/set`, `/cancel` | `restart_schedule` | `reboot_schedule`, `reboot_schedule_cancel` | planned |
| `POST /api/backup/start` | `backup_run` | `backup_start` | planned |
| `POST /api/mobile/v1/backups/run` | `backup_run` | `backup_start` (with `via`, `phone`, `request_id`) | required, `Idempotency-Key` |
| `POST /api/mobile/v1/backups/cancel` | `backup_run` | `backup_cancel` | required, `Idempotency-Key` |
| `POST /api/mobile/v1/maintenance` | `maintenance` | `maintenance_start` (now) or `maintenance_schedule` (later) | required, `Idempotency-Key` |
| `POST /api/mobile/v1/maintenance/{id}/end` | `maintenance` | `maintenance_end` | required, `Idempotency-Key` |
| `POST /api/mobile/v1/approvals` | `approval_request` | `approval_request` | required, `Idempotency-Key` |
| `POST /api/mobile/v1/approvals/{id}/approve` | `approval_decide` | `approval_approve` (or `approval_refused`) | required, `Idempotency-Key` |
| `POST /api/mobile/v1/approvals/{id}/reject` | `approval_decide` | `approval_reject` | required, `Idempotency-Key` |
| `POST /api/mobile/v1/approvals/{id}/cancel` | `view` (requester only) | `approval_cancel` | required, `Idempotency-Key` |
| `PUT /api/mobile/v1/approvals/policy` | `approval_decide` | `approval_policy` | required, `Idempotency-Key` |
| `POST /api/mobile/v1/presets/{id}/run` | `presets_run` | `preset_run` (or `preset_refused`) | required, `Idempotency-Key` |
| `POST /api/mobile/v1/temporary` | `temp_access` | `phone_pair_started` (`kind: temporary`) | required, `Idempotency-Key` |
| `POST /api/mobile/v1/temporary/{id}/revoke` | `temp_access` | `phone_revoked` (`kind: temporary`) | required, `Idempotency-Key` |
| `GET /api/mobile/v1/push` | `push_info` | `push_view` | not needed |
| `POST /api/mobile/v1/push/test` | `push_info` | `push_test` (or `push_test_failed`) | required, `Idempotency-Key` |
| `GET /api/mobile/v1/distro` | `view` | none (read only) | not needed |
| `POST /api/mobile/unpair` | paired phone | `phone_revoked` | not needed |
| `POST /api/mobile/v1/notifications/read` | `notifications` | none (own read marks) | naturally repeatable |
| `POST` / `DELETE /api/mobile/v1/notifications/devices` | `notifications` | `notify_device_registered`, `notify_device_removed` | naturally repeatable |
| `PUT /api/mobile/v1/notifications/preferences` | `notifications` | `notify_prefs` | naturally repeatable |

Future endpoints (notifications, backups v1, maintenance, audit) are added in their own phase and must list themselves here with capability, audit event and idempotency before they ship.

## 9. Notifications (since 6.5.0)
The panel keeps a log of events (section 7). It watches its own alert engine and writes an event when something new goes wrong, a calmer `ok` event when a failed service recovers or a backup problem clears, and events for newly available security updates and a restart becoming necessary. The newest 2000 events, at most 30 days, are kept. The same problem is reported once, not on every check; a problem that gets worse (warning to critical) is a new event.

| Call | Meaning |
|---|---|
| `GET /notifications` | Newest first. Filters: `severity` (comma list of `critical,warning,info,ok`), `type` (comma list), `unread=true`. Paging: `limit` (1 to 100, default 50) and `cursor` (the previous reply's `next_cursor`). Each item has `read` for this phone. The reply also carries `unread`, `unread_critical` and `latest_seq`. |
| `GET /notifications?after=evt_000123` | **Poll mode**: oldest first, only events newer than that id. This is what the background check uses. `for_me=true` applies this phone's registered preferences. |
| `GET /notifications/unread-count` | `{"unread", "unread_critical", "latest_seq"}` for the badge. |
| `POST /notifications/read` | `{"ids": [...up to 200]}`, `{"up_to": "evt_000123"}` or `{"all": true}`. Unknown ids are ignored. Returns the new counts. |
| `POST /notifications/devices` | Register this phone: `{"provider": "poll", "platform": "android", "app_version": "0.7.0"}`. Registering again rotates `generation`. The reply lists `providers_available`: `poll`, and since 6.48.0 `unifiedpush` (see below). |
| `GET` / `DELETE /notifications/devices/me` | Read or remove this phone's registration. |
| `PUT /notifications/preferences` | `{"min_severity": "info" \| "warning" \| "critical", "types": [...] or null}`. Needs a registration first (409 otherwise). |

- Read marks, registration and preferences belong to one phone and are deleted when that phone is unpaired or revoked; a revoked phone's token stops working at once, so it receives nothing.
- `poll_interval_seconds` (900) is the server's suggested background check interval.
- **Instant alerts (since 6.48.0, `features.instant_alerts`).** A paired phone may register `{"provider": "unifiedpush", "endpoint": "https://ntfy.sh/up...?up=1", ...}` with the UnifiedPush address its ntfy app made. The moment the panel records an event this phone wants (not held, at least its `min_severity`, in its `types`), it POSTs `{"v": 1, "seq": N}` to that address: no alert text, only the newest event number. The phone then polls `after` as usual. At most one wake-up per phone every few seconds; events close together become one. The address must be on the Alerts page's push server or on ntfy.sh, https (http only when that push server is http), path `/` plus 8 to 64 letters, digits, `-` or `_`, query empty or `up=1`; anything else is a 400. An address the push server says is gone (404 or 410) is dropped and the phone is back to `poll`. The reply shows `push_server` (the host only), never the address. The event check runs every 30 seconds instead of 60 while any phone uses this. Browsers cannot register an address.
- Events never carry tokens, passwords, certificate fingerprints or file contents.
- A read-only phone and a viewer can read events and mark them read: it changes only their own state. Acting on what an event points to still needs the capability for that action, checked by the server.

## 11. Performance history (since 6.6.0)
The panel's sampler records one reading a minute for seven days (30 days since 7.9.43; `retention_seconds` says which; the phone's ranges are the four below, and 30d and a zoom window since 7.9.45, section 43) (CPU, memory, disk, network, and since 6.6.0 the one-minute load average and the hottest temperature sensor). `GET /metrics/history?range=1h|6h|24h|7d` (default `24h`) returns it ready to draw. Any other `range` is a 422 in the usual error envelope. Every role and a read-only phone may read it (it shows what the web Overview already shows); nothing can be written.

```json
{"ok": true, "data": {
  "range": "24h", "from": 1789000000, "to": 1789086400, "step_seconds": 360,
  "points": [{"t": 1789000200, "cpu": 31.2, "cpu_peak": 74.0, "mem": 62.1, "disk": 58.2, "load": 0.62, "temp": null, "errors": ["disk"]}],
  "summary": {"cpu": {"min": 3.1, "avg": 31.8, "max": 96.4, "samples": 1380}, "temp": null, "...": "mem, disk, load the same way"},
  "available": {"cpu": true, "mem": true, "disk": true, "load": true, "temp": false},
  "current": {"sample_at": 1789086380, "age_seconds": 20, "cpu": 29.0, "mem": 62.0, "disk": 58.2, "load": 0.5, "temp": null},
  "host": {"cores": 4, "uptime_seconds": 864000, "load_average": [0.5, 0.6, 0.7]},
  "thresholds": {"cpu": null, "load": null, "temp": null, "mem": {"warning": 90, "critical": null}, "disk": {"warning": 85, "critical": 95}},
  "coverage": {"samples": 1380, "expected": 1440, "ratio": 0.958},
  "collector": {"interval_seconds": 60, "last_sample_at": 1789086380, "stale": false, "samples_with_errors": 1, "failures_since_start": 0, "last_error": null},
  "retention_seconds": 2592000}}
```
- **Time is the panel's.** `from`, `to`, `t`, `sample_at` are Unix seconds on the panel's clock; the envelope's `server_time` says what "now" is there. The phone may show its local equivalent but must not compare these with its own clock to decide freshness: use `current.age_seconds` and `collector.stale`.
- **Bounded.** At most 241 points (the first and last buckets are partial); `step_seconds` is the bucket width (see the table below). A point's `t` is the start of its bucket and its values are bucket averages; `cpu_peak` is the highest one-minute CPU reading inside the bucket.
- **Gaps are real.** A bucket with no samples is simply absent: while the panel was stopped or the machine was off nothing was recorded. The app breaks the line where two points are more than two steps apart; it never interpolates.
- **Missing is `null`, never 0.** A machine without a temperature sensor (most VMs) has `temp: null` everywhere and `available.temp: false`. A reading that failed in one sample is `null` for that sample and the bucket lists the failing collector in `errors` (`disk`, `mem`, `load`, `temp`). Samples recorded before 6.6.0 have no load or temperature.
- **Summary is exact.** `min`/`avg`/`max` are computed from the raw one-minute samples in the range, so a short spike is not averaged away; `samples` says how many readings that metric had. A metric with none is `null`.
- **Stale data is labelled by the server too.** `collector.stale` is true when the newest sample is older than three intervals (the panel's sampler stopped or has never run); `failures_since_start` and `last_error` (an exception class name only) say whether the sampler itself failed.
- **Thresholds are display-only.** They are the panel's own alert settings (`mem` has a warning level only; CPU, load and temperature have none yet, so they are `null`). The phone cannot change them.

| Range | Window | `step_seconds` | Points (about) |
|---|---|---|---|
| `1h` | 1 hour | 60 | 60 |
| `6h` | 6 hours | 120 | 180 |
| `24h` | 24 hours | 360 | 240 |
| `7d` | 7 days | 2520 | 240 |

The width is the range divided by 240, rounded up to a whole minute, so a range never has more than 241 points. The app should still accept any count.

## 12. Backups (since 6.7.0)
All paths are under `/api/mobile/v1/backups`. Reading needs only `view` (every role, read-only phones included). Starting and cancelling need `backup_run` and an `Idempotency-Key` (section 4): a retry after a dropped connection replays the first answer with `Idempotent-Replay: true` and never starts a second job. Failed requests are not remembered, so retrying them really retries. Capabilities say `"backups": true`.

| Call | Meaning |
|---|---|
| `GET /backups` | Overall picture (below). |
| `GET /backups/history?limit=1..50` | Newest first: runs the helper recorded (success, failure, cancelled; last 30) plus copies that exist from before it kept a history. `count` is the total. |
| `GET /backups/copies` | Copies that exist now (name, size, `t`, `age_seconds`), newest first. |
| `GET /backups/copies/{name}` | One copy: position (`position` of `of`), whether the next run removes it, and the run that made it when known. Unknown or malformed names are 404. |
| `POST /backups/run` | 202 `{started, state}`. 409 when a backup is running or just starting, or the destination is not connected. |
| `POST /backups/cancel` | 200 `{cancelled: true}`. 409 when nothing is running, the run is still starting, or it was started from a terminal (only runs started by the panel or the timer can be stopped). |

`GET /backups` returns: `state` (`idle`, `starting`, `running`), `can_run` and `run_blocked_reason`, `enabled`, `config` (schedule, hour, keep, sources, `destination` = `{id, label, ready}`), `running` (`since`, `elapsed_seconds`, `partial_bytes`; null when idle), `last` (the most recent result, failures included), `last_success`, `health` (`level` ok | warning | critical | off, `title`, `detail`; the same rules as the alert center), `copies` (count, bytes, newest_t, oldest_t, disk_free_bytes, disk_total_bytes) and `retention` (`keep`, `next_run_removes_oldest`). A result has `t`, `age_seconds`, `ok`, `cancelled`, `name`, `size`, `started`, `seconds`, `error`, `warning`, `pruned`, `destination`, `available` (the copy still exists); unknown values are null.

Since 6.29.0 `GET /backups` also returns `config.left_out` = `{standard, chosen}` (the folder names every backup skips, such as `.vscode-server` and `.cache`, and the full paths the administrator chose to leave out in the web panel) and `size_trend` = `{points, growth}`. `points` are the sizes (`t`, `size`) of the last 10 successful copies, oldest first. `growth` is `null` until there are three copies; then `{newest, typical, ratio, jumped}`, where `typical` is the median of up to seven earlier copies and `jumped` is true when the newest copy is at least twice that and at least 50 MB bigger. An older panel simply lacks these fields.

What the phone never gets: host paths (the destination is a short label), share credentials, and anything inside a copy (copies are root-only). There is no checksum or restore from the phone: verifying can take an hour and restoring is a decision for the web panel. Cancelling removes only the unfinished file; finished copies and the last result stay as they were, so a cancel never raises a false "backup failed" alert. `starting` lasts at most 20 seconds, the time the helper needs to take its lock.

## 13. Maintenance windows and service dependents (since 6.8.0)
Capabilities: `features.maintenance` and `features.service_dependents` are true, and `capabilities.maintenance` is true for **admins only** (never for a read-only phone). Reading needs only `view`.

**What a window does.** During a window with `mute: true`, new alerts are still recorded (so nothing is hidden or lost) but are *held*: events carry `"muted": true`, they do not count in `unread` / `unread_critical`, and `GET /notifications?for_me=true` (what a phone's background check uses) leaves them out. The window's start and end are announced as events (`maintenance_started`, `maintenance_ended`, never held; the end says how many alerts were held). An alert that first appeared during a window and is still active when it ends is announced again, unheld. Older events keep `muted: false`.

| Call | Meaning |
|---|---|
| `GET /maintenance` | `{active, muting, upcoming[], past[] (last 10)}`. `muting` is true while an active window holds alerts. |
| `POST /maintenance` | Body `{minutes: 5..1440, start?: unix seconds (omit = now; at most 30 days ahead), reason?: <=120 chars, mute?: true}`. 201 with the window. 409 when it overlaps another window or too many are planned. 400 for a start in the past or too far ahead. Idempotency-Key required. |
| `POST /maintenance/{id}/end` | Ends the window in progress now, or cancels a planned one. 409 when already over, 404 when unknown. Idempotency-Key required. |
| `GET /units/dependents?name=nginx.service` | Units that depend on this one (systemd reverse dependencies, targets left out): `{name, dependents:[{name, active}], running, total, truncated}`, running first, at most 60 listed. Used for "3 running services depend on this". |

A window: `{id, state (scheduled | active | done | cancelled), start, end, planned_end, minutes, reason, mute, by, created, held, seconds_left}`. Times are the panel's clock. `held` is the number of alerts held so far (0 for planned or cancelled windows). The panel decides what is active; the phone only displays.

## 14. Records: audit, timeline, incidents (since 6.9.0)
Capabilities: `features.audit`, `features.timeline`; every call needs `capabilities.audit_view`, which is true for **admins only** (a read-only phone is a viewer and gets 403). The web audit page stays admin-only and unchanged; these calls are a redacted view for the phone.

**Redaction (done by the panel).** Only these detail fields pass: `name, unit, action, ok, via, phone, request_id, id, minutes, mute, was, start, role, metric, count, kind, result`; strings are cut to 120 characters and stripped of control characters; everything else (paths, commands, passwords, keys, codes, file contents, nested data) never leaves the panel. Every address comes with `ip_masked` (`203.0.113.x`, `2001:db8:1::x`) for exports.

| Call | Meaning |
|---|---|
| `GET /audit?actor&action&result&q&range|from&to&cursor&limit` | Newest first. `result` is `ok`, `failed`, `denied` or `info`. `range` is `1h`, `24h` (default), `7d` or `30d`; or `from` and `to` as Unix seconds (at most 30 days). `limit` 1 to 100 (default 50). `q` searches actor, action, label and target. Returns `items`, `next_cursor`, `matching`, `window`, `capped` (the panel stopped reading a very large log), and on the first page `actors` and `actions` (`{name, label}`) for the filter menus. |
| `GET /timeline?from&to` | Alerts (including held ones, `muted: true`) and notable actions in one chronology, **oldest first**, window at most 7 days (default the last 24 hours), at most 500 items (`truncated`). `sources` says `{alerts: {ok}, actions: {ok, note?}}`: a source that could not be read is named, never silently missing. |
| `GET /incidents` | Bursts of warning or critical alerts from the last 30 days: a gap of more than 30 minutes starts a new one. Newest first, at most 20: `{id, start, end, title (first critical alert), count, critical, held, targets[], ongoing}`. Maintenance announcements are not incidents. |

An audit row: `{id, t, actor, action, label, target, result, via (phone | browser | null), phone, request_id, ip, ip_masked, detail}`. `id` is stable for a given log line. The cursor (`<t>.<id>`) continues strictly after the last row, so lines written while you page never shift or repeat a page. A timeline item: `{id, t, source (alert | action), type, severity, title, detail, target, actor, via, muted, result?}`.

Exports are built on the phone from these answers, so they carry no more than the screen does. There is no server-side export for the phone.

## 15. Two-person approval (since 6.10.0)
Capabilities: `features.approvals` is true. `capabilities.approval_request` is true for operators and admins on a full phone, `approval_decide` for admins on a full phone (a read-only phone is a viewer and gets neither). `approval_needed_updates` and `approval_needed_backup` say whether the policy makes that action approval-only for phones; when true, `updates_run` / `backup_run` are false and the app offers "Request approval" instead of the button.

**Model.** One account *requests* a risky action; a *different* administrator *approves* it; only then does the panel run it, under the approver's name. Nobody approves their own request (403, audited as `approval_refused`), a request expires after 10 minutes, there is at most one pending request per action (409) and at most 10 pending in all. The action is one of a fixed list, never free text: `reboot`, `poweroff` (since 6.93.0), `updates_install` (apt upgrade), `backup_run`. A phone can reboot or shut down **only** through an approval, unless an administrator switched on phone power in the web panel (section 38); then an administrator's full phone may also do it directly. The policy (`updates_install`, `backup_run`, default off) makes those two approval-only for phones; the web panel is not affected, and an unreadable policy counts as "approval needed".

| Call | Meaning |
|---|---|
| `GET /approvals` | `{pending[], recent[] (last 10), policy, ttl_seconds}`. Each item: `id`, `action`, `label`, `note`, `state` (`pending`, `done`, `failed`, `rejected`, `cancelled`, `expired`), `requester`, `created`, `expires`, `seconds_left`, `decider`, `decided`, `result`, `mine`, `can_approve`, `can_cancel`. |
| `POST /approvals` | Body `{action, note?: <=120 chars}`. 201 with the request. `label` is `Reboot HOST` or `Shut down HOST` for the power actions. |
| `POST /approvals/{id}/approve` | Runs the action now. 200 with state `done`; 409 with the reason when it cannot run (the request is then `failed`, for example while apt is running) or is no longer pending; 403 for your own request. Each request runs at most once. |
| `POST /approvals/{id}/reject` | Any approving admin; 409 when no longer pending. |
| `POST /approvals/{id}/cancel` | Only the requester. |
| `PUT /approvals/policy` | Body `{updates_install?: bool, backup_run?: bool}`; answers `{policy}`. |

Every step writes the audit log with the phone and request ID (`approval_request`, `approval_approve`, `approval_reject`, `approval_cancel`, `approval_refused`, `approval_policy`; the approved action also writes its usual entry, such as `power_action`, `apt_started` or `backup_start`). No alert is sent for a new request; the app looks at `GET /approvals` itself.

## 16. Command presets (since 6.11.0)
Capabilities: `features.presets` is true. `capabilities.presets_run` is true for operators and admins on a full phone (a read-only phone is a viewer).

**Model.** An administrator writes the presets in the root-owned file `/etc/adminpanel/presets.json` on the server (a default file with one preset, `check-disk`, is installed only when none exists). The phone can list them and run one **by ID**. It never sends a command or an argument. The root helper `adminpanel-presets` re-reads the file on every call, re-checks the entry and runs its stored argument list directly: no shell, a minimal environment, at most 25 seconds, output cut at 4000 characters with control characters removed. The file is refused when it is not owned by root or is writable by group or others; an entry whose program is not an absolute path to a root-owned executable that others cannot write is skipped (and counted in `skipped`).

A preset: `{"id": "check-disk", "label": "Check disk usage", "description": "...", "kind": "safe" | "changes", "argv": ["/usr/bin/df", "-h"], "timeout": 10, "note": "...", "admin_only": false}`. `id` is `a-z0-9`, `-` or `_`, up to 40 characters; at most 20 presets.

| Call | Meaning |
|---|---|
| `GET /presets` | `{presets[], skipped, max_seconds}`. Each preset: `id`, `label`, `description`, `kind`, `timeout`, `note`, `admin_only`, `can_run` (this account on this phone may run it). `argv` is never sent. 503 when the helper cannot answer. |
| `POST /presets/{id}/run` | 200 `{id, label, ok, code, output, seconds}`; `ok` false with the exit code when the command failed or timed out (124). 404 unknown ID, 403 for `admin_only` presets or an account that cannot run presets, 409 while another preset is running. Idempotency-Key required. |

Every run is in the audit log (`preset_run` with `id`, `ok`, phone and request ID; `preset_refused` for a refused admin-only preset). The output itself is not logged.

## 17. Temporary read-only access (since 6.11.0)
Capabilities: `features.temp_access` is true. `capabilities.temp_access` is true for admins on a **full** phone only.

An admin makes a pairing QR for someone else that gives **read-only** access (viewer: status, services, updates, alerts; no restart, install, backup, reboot, approval or audit) which ends by itself after 15 minutes, 1 hour or 24 hours. The time starts when the other phone pairs. The QR works once and for 10 minutes. At most 3 temporary accesses (paired or waiting) exist at once, and they do not count against a person's five permanent phones.

| Call | Meaning |
|---|---|
| `GET /temporary` | `{options: [15, 60, 1440], max, active[], waiting[]}`. Active: `id`, `name`, `by`, `created`, `expires`, `seconds_left`, `last_seen`. Waiting: `name`, `minutes`, `code_expires_in`. Ended accesses are removed here. |
| `POST /temporary` | Body `{minutes: 15 | 60 | 1440, name?: <=40 chars, address?}`. 201 `{code, expires_in, payload, qr, host, fingerprint, fingerprint_known, minutes, name, read_only: true}`, the same QR format as `/api/mobile/pair/start`. 409 at the limit. Idempotency-Key required. |
| `POST /temporary/{id}/revoke` | Ends one temporary access at once (404 for permanent phones and unknown IDs). Idempotency-Key required. |

An ended phone gets 401 like a revoked one. `GET /api/mobile/phones` marks such phones with `temporary` and `expires`. Audit: `phone_pair_started` and `phone_revoked` with `kind: temporary`, the phone and request ID; the pairing code and token are never logged. Unlike the web panel, this path does not ask for the account password and code again: the admin's own phone token, the app's fingerprint or screen-lock check, and the limits above protect it.

## 18. Push alerts (since 6.12.0)
Capabilities: `features.push` is true. `capabilities.push_info` is true for admins on a **full** phone only (the topic works like a password for reading alerts).

The panel sends alerts to a topic on an [ntfy](https://ntfy.sh) server; the ntfy Android app shows them at once, even when the AdminPanel app is closed. The settings are made on the web Alerts page (section "Push to the phone"); the phone only reads how to subscribe and can send a test.

| Call | Meaning |
|---|---|
| `GET /push` | `{configured, enabled, server, topic, has_token, link}`. `topic` and `link` are empty until push is set up. `link` is the ntfy app's address form (`ntfy://host/topic`, with `?secure=false` for a plain-http server). The access token is never returned. |
| `POST /push/test` | 200 `{sent: true}`; 409 when push is not set up; 502 with the reason when the ntfy server could not be reached or refused. Idempotency-Key required. |

Audit: `push_view`, `push_test`, `push_test_failed`. Alerts are sent by the same watcher as email, Telegram and WhatsApp, each channel keeping its own record of what it has announced.

## 10. Phone storage and migrations (rules for the app)
- Tokens live only in the platform's secure storage, never in ordinary preferences, URLs, logs, notifications or exports.
- Stored data carries an integer `schema`. Migrations run once at start, before anything reads profiles, are forward-only and safe to run twice, write the new record first and delete the old one only after the new one reads back correctly. An app that finds a schema newer than it knows stops and asks for an update instead of guessing.
- 401 on one server removes that server's profile and cache only.
- Adding fields to the server's replies never needs a migration; the app's parsers are tolerant.

## 19. Distribution logo (since 6.20.0)
Capabilities: `features.distro` is true. Any phone that may view can read it.

| Call | Meaning |
|---|---|
| `GET /distro` | `{name, logo}`. `name` is the short distribution name (for example `Ubuntu`). `logo` is `null` when the system has no logo, or `{type, data}` where `type` is `image/svg+xml` or `image/png` and `data` is the file as base64. Only files of at most 120 KB are sent. |

The panel ships no logo of its own: it uses what the system already has, or `/etc/adminpanel/logos/<id>.svg|png` (see `distrologo.py`). The app caches the answer for the session and falls back to its own icon when `logo` is `null` or cannot be drawn. No audit record (it reads nothing private).


## 20. Editing command presets from the phone (since 6.24.0)
Presets are commands the panel runs as root (section 16), so editing them from a phone is **off by default**. An administrator turns it on in the web panel (Command presets, "Let administrators edit these presets from the phone app"); that switch is a web-only route (`/api/presetsadmin/phone`) that phones can never reach. Capabilities: `features.presets_edit` is always true on 6.24.0 and later; `capabilities.presets_edit` is true only for an administrator on a full (not read-only) phone, and only while the switch is on. When it is false, both calls below answer 403.

| Call | Meaning |
|---|---|
| `GET /presets/manage` | `{presets, skipped, max, max_seconds}`. Each preset has `id, label, description, kind ("safe" or "changes"), argv (list of strings), timeout (1 to 25), note, admin_only`. Unlike `GET /presets`, the full command (`argv`) is included. |
| `PUT /presets/manage` | Body `{presets: [...]}` (the whole list, at most 20, same fields). Replaces the list atomically; 200 `{saved: n}`; 400 with the reason when the root helper refuses an entry (for example the program is not a full path, or is a shell or interpreter). Idempotency-Key required. |

The root helper checks every entry again (full path, no shell or interpreter, limits), exactly as for the web editor. Audit: `presets_save`, `presets_save_refused` (each with phone and request ID) and `presets_phone_edit` (the switch, from the web).

## 21. Free-space overview (since 6.27.0)
Capabilities: `features.freespace` is true. Any phone that may view can read it. It is read only: cleaning up stays on the web panel (Storage, Free up space), where only administrators can do it.

| Call | Meaning |
|---|---|
| `GET /freespace` | `{disk, ideas, removable_error}`. `disk` is `{total, free, used, percent}` for the root file system. `ideas` lists what could give space back, the ones that are `available` first and the biggest first. Each has `id` (`apt_cache`, `unused_packages`, `journal` or `grow_root`), `title`, `bytes`, `available`, `detail`, `where` (the web page to use) and, for `unused_packages`, `examples` (at most 8 package names). `removable_error` is a short reason when apt could not say what is unused, otherwise `null`. |

The answer is kept for 30 seconds on the server because the root helper asks apt. A helper that fails answers 400, 500 or 504 with a reason in the usual error envelope.

**Since 7.9.81 (`features.freespace_clean`):** three more ideas, `kits` (AdminPanel's own unpacked update kits), `crash` (crash reports in /var/crash) and `old_snaps` (old snap versions); each is listed only when there is something (so a server with none of them still sends the four ideas from before). Every idea has `cleanable`: true when this phone may clean it here. That is the safe ones, `apt_cache`, `kits` and `crash`, when there is something to clean, for administrators on a full phone (capability `freespace_clean`; admin-only on the web too).

| Call | Who | Answer |
|---|---|---|
| `POST /freespace/clean` `{what}` | `freespace_clean`; Idempotency-Key | `{result, freed_bytes, free}` |

`what` is `apt_cache`, `kits` or `crash`. Packages, snaps and the volume stay on the web panel. One cleanup at a time on a server (409 while another runs, also one started on the web). Recorded in the audit log as `freespace_apt_clean`, `freespace_kits_clean` or `freespace_crash_clean`, with the phone. The next `GET /freespace` reads the disk again.

The disk warnings the phone gets (`disk_high` events) gained two in 7.9.81: on disks of 8 GB or more, less than 1 GB free is a warning and less than 500 MB critical, whatever the percentage; and `/ is filling up: full in about N`, when the main disk grew by at least 2 points over the last day and would be full within 3 days at that rate (critical within 12 hours). Its target name is `/`.

- Since 7.9.90 (`features.freespace_forecast`): `GET /freespace/forecast`, for any phone that may view, returns `{percent, total, per_day, days_left, full_at, state, text, span, points}`. It says when the main disk would be full at the rate of the last 7 days. `state` is one of:
  - `filling`: `days_left` and `full_at` (Unix seconds) are set, within a year.
  - `steady`: not filling up, or slower than that.
  - `shrinking`.
  - `early`: fewer than 12 hours of readings.

  The summary (`GET /summary`) also carries `disk_forecast: {state, days_left, full_at}` since 7.9.91, worked out at most every 10 minutes, or null when it cannot be told. The app shows it on its Home disk gauge and home-screen widget within 30 days.

  `per_day` is bytes a day, negative when emptying. `points` is `[[t, percent]]` for the week, about 300 of them. `text` says it in one sentence.

## 22. Browsing and restoring backups from the phone (since 6.31.0)
Capabilities: `capabilities.restore` and `features.restore`. Restoring reads what is inside the backups, so it is **off by default**. An administrator turns it on in the web panel (Backups, "Let administrators browse and restore copies from the phone app"). Only an administrator on a full phone gets it, and an unreadable switch means off. Nothing here can put a file back over a live file: a restore copies files into a protected restored folder that only root can open, and the phone cannot download them. Putting a file back is done on the server's console (see the Backups page).

| Call | Meaning |
|---|---|
| `GET /backups/{name}/files?q=` | `{name, total, matched, truncated, files}`. `name` is the copy's file name (`adminpanel-backup-YYYYMMDD-HHMMSS.tar.gz`, 404 for anything else). `q` is an optional plain-text filter (200 characters). `files` has at most 1000 entries `{name, size, kind}` (`kind` is `f`, `d`, `l` or `o`). Reading a big copy can take a while |
| `POST /backups/{name}/restore` | Body `{paths}`: up to 50 paths inside the copy, or an empty list for the whole copy. Needs an Idempotency-Key. 200 `{folder, restored, skipped}`; 400 with the helper's reason (nothing matched, no room, already restored, three restored folders already exist); 409 when another restore is running |
| `GET /restores` | `{restores: [{name, files, size, t}], where}`, at most 10 |
| `POST /restores/{folder}/delete` | Deletes one restored folder. Needs an Idempotency-Key. 200 `{deleted}` |

The root helper checks every name and path again (no `..`, no links out of the folder, set-uid bits removed, free space checked first). A restore runs inside the request and can take minutes on a big copy: if the connection drops, look at `GET /restores` before trying again. Audit: `backup_restore` and `backup_restore_delete` (each with phone and request ID), and `backup_phone_restore` when the switch is changed in the web panel.

## 23. Checking a backup copy from the phone (since 6.34.0)
`features.backup_check`. The right is the one for starting a backup (`capabilities.backup_run`: operators and administrators on a full phone). A check reads one copy right through to see that it can still be restored; nothing is extracted and nothing is sent to the phone.

| Call | Meaning |
|---|---|
| `POST /backups/{name}/check` | Needs an Idempotency-Key. 200 `{name, ok, entries, checked_t}` for a good copy, or `{name, ok: false, error, checked_t}` for a damaged one (a damaged copy is an answer, not an error). 404 no such copy (or a name that is not a backup copy), 409 another check is running or the destination is not connected. A big copy can take minutes |

Every copy in `GET /backups/copies`, `GET /backups/copies/{name}`, and the `last`, `last_success` and history entries now carries `checked`: `{t, ok}` from the latest check (the daily scheduled check of the panel, the web page's Check button or this call), or `null` when it was never checked. A damaged copy also raises the alert `backup-copy-damaged` (event type `backup_damaged`, since 6.33.0). Audit: `backup_check`, with the phone and request ID.

## 24. Deleting a backup copy from the phone (since 6.35.0)
Capabilities: `capabilities.backup_delete` and `features.backup_delete`. A deleted copy is gone for good, so the right is **off by default**. An administrator turns it on in the web panel (Backups, "Let administrators delete backup copies from the phone app"), separately from the restore switch. Only an administrator on a full phone gets it, and an unreadable switch means off.

| Call | Meaning |
|---|---|
| `POST /backups/{name}/delete` | Body `{name}`: the copy's name again, so a stray call can never delete by accident (400 when it differs from the one in the path). Needs an Idempotency-Key. 200 `{deleted, remaining}`. 404 no such copy (or a name that is not a backup copy). 409 when it is the only copy (make a new backup first), a backup or a check is running, or the destination is not connected |

The panel refuses to delete the last remaining copy from the phone; the web page and the server's console are still free to. A copy deleted this way (or on the web page) is remembered as removed on purpose, so it is not reported as "a backup is missing" (6.35.1). Deleting a damaged copy clears the "backup copy is damaged" alert once no damaged copy is left. Audit: `backup_delete` (with phone and request ID), and `backup_phone_delete` when the switch is changed in the web panel.

## 25. Quick VPN status (since 6.39.0)
`features.vpn`. Any phone that may view can read it, as on the web page. It is read only: turning the VPN on, adding a device or a server and making a join code stay on the web panel (Networking, Configuration, VPN), because each asks for the password and 2FA code again and hands out keys.

| Call | Meaning |
|---|---|
| `GET /vpn` | `{state, kernel, up, pending, address, subnet, port, panel_url, via_vpn, devices, servers, hub, counts, problems, where}`. `state` is `hub` (this server runs the VPN), `member` (it joined another server's VPN), `off`, or `unavailable` (WireGuard is not installed). `address`, `subnet` and `panel_url` (this panel at its VPN address) are `null` unless the VPN is on. `via_vpn` is true when this request came through the VPN. `devices` and `servers` (a hub only, at most 250 each) are `{name, address, online, seen_ago, rx, tx, this_phone, panel_url}`: `online` means a handshake in the last 3 minutes, `seen_ago` is seconds since the last one (`null`: never connected), `this_phone` marks the device this request came from, and `panel_url` is set for servers only. `hub` (a member only) is `{endpoint, online, seen_ago}`. `counts` is `{devices, devices_online, servers, servers_online, max_devices, max_servers}`. `panel_access` (since 6.44.0, `null` unless the VPN is on) is `{vpn_only, pending, port}`: `vpn_only` is true when the panel's port is closed to everyone outside the VPN, false when it is open to others, `null` when the firewall could not be read; `pending` is true while such a change waits to be kept. The rules themselves are never sent. `problems` lists what is wrong, in the web page's order, each `{id, text, where}`; `id` is one of `pending`, `tunnel_down`, `never_connected`, `udp_closed`, `unprotected`, `rules_missing`, `forwarding_off`, `relay_rule_missing`, `signin_blocks` |

Never in the answer: keys (not even public ones), the sign-in address list, firewall rule text. `signin_blocks` is only reported to administrators, as on the web page. A status that cannot be read answers 502 with a reason in the usual error envelope.

Since 6.41.0 the VPN also raises alerts (on the Alerts page, by email, chat and push, and as events here): the tunnel not running (`vpn_down`, critical), the protection rules not active (`vpn_unprotected`, critical), a joined server silent for 10 minutes (`vpn_server_lost`), this server's link to the hub lost or never made (`vpn_link_lost`), forwarding or the relay firewall rule missing (`vpn_relay_broken`) and the UDP port blocked (`vpn_port_closed`). When one clears, an `ok` event `vpn_recovered` says so. All open the `vpn` screen. Phones and laptops going offline never raise an alert. A problem must last 2 to 5 minutes before it is reported, and nothing is reported while a network change waits to be kept.

Since 6.44.0, once "Allow only the VPN" was kept on a server, the alert `vpn-panel-open` (event `vpn_panel_open`, warning) is raised when its panel's port is open to others again for 3 minutes, for example after `sudo adminpanel-setup vpnonly off` or a rule added by hand. It clears (with `vpn_recovered`) when the port is closed again or someone presses Open to everyone again on the web page, which makes the open port the wanted state.

Since 7.9.75 a server's `panel_url` uses that server's own panel port, which an administrator sets on the hub's Quick VPN page (each server, Panel port) when the server's panel is not on the hub's port; before, every server's link used the hub's port. Each server also has `panel`: what the hub last found at that address over the VPN: `up` (an AdminPanel answered), `down` (nothing answered), `not_adminpanel` (something else answered), `checking` (the first check is running), or `null` (the server is not connected). Show a server whose `panel` is `down` or `not_adminpanel` with a note that its panel port may have changed.

## 26. Software (since 6.47.0)
`features.packages`. Install and remove software, with the same checks as the web Packages page.

| Call | Who | Meaning |
|---|---|---|
| `GET /packages?q=TERM` | anyone who may view | `{results: [{name, summary, installed, version}], capped, query}`: apt's search, at most 60. `TERM` is 2 to 40 letters, digits, spaces or `. + _ -` |
| `GET /packages/plan?action=install\|remove&name=NAME` | `packages_change` | `{action, name, add, remove, size}`: apt's own dry run, what the change would add and take away |
| `POST /packages/run` `{action, name}` | `packages_change`, Idempotency-Key | 202 `{id, action, name, job}`: the job started. Follow it with `GET /api/updates/job?id=ID&since=N`, the same job the Updates screen shows. 409 while another job runs; 400 with the reason when the root helper refuses (an install that would remove packages, or removing something the machine needs) |

`capabilities.packages_change` is true only for an administrator on a full (not read-only) phone, after an administrator ticked "Let administrators install and remove software from the phone app" on the web Packages page (off by default; the phone can never reach that switch), and while installing updates from a phone does not need a second administrator's approval. Otherwise plan and run answer 403 with the reason. Every change and refusal is audited (`apt_phone`, `apt_phone_refused`).

## 27. Is a newer AdminPanel out? (since 6.51.0, `features.panel_update`)

| Call | Who | Answer |
|---|---|---|
| `GET /panel-update` | anyone who may view | `{current, latest, newer, source, url, how, checked}`. `source` is `apt` (the server's APT repository offers it) or `github` (the latest release); `how` is the command to run on the server; `url` is the release page; `checked` is when the panel last looked (Unix time) or null |

Looking only: the phone cannot start a check or an update. When a newer version is found the first time, the panel also records one `info` alert of type `panel_update` with `screen` `updates`, so any app version shows it in Alerts.

## 28. Terminal snippets (since 6.54.0, `features.snippets`)

| Call | Who | Answer |
|---|---|---|
| `GET /snippets` | `capabilities.snippets`: an administrator on a full phone | `{snippets: [{id, name, cmd}], max}`: the Terminal snippets of the panel user this phone was paired as, in the order they were saved |

Look and copy only. Snippets are made, changed and deleted on the web panel's Terminal page; the phone has no Terminal, so nothing runs from it. A snippet is one line of up to 1000 characters; treat it as text, never as a link.

## 29. Disk health (since 6.55.0, `features.disk_health`)

| Call | Who | Answer |
|---|---|---|
| `GET /disks` | anyone who may view | `{checked, installed, disks: [{device, model, kind, size, status, reasons, temp, hours, cycles, wear}], counts}`: the panel's last SMART reading (hourly, the same as Storage > Health). `checked` is when it was read (Unix time), or null when there is no reading yet; `installed` is whether smartctl is there |

- `kind` is `nvme`, `ssd`, `hdd` or `disk`; `status` is `ok`, `warning`, `failing`, `asleep` (in standby, not woken) or `unavailable` (no SMART, usual for virtual disks). `reasons` are plain sentences, at most 6.
- `temp` is in °C, `hours` is power-on hours, `cycles` power cycles, `wear` the NVMe percentage used; each is a number or null. `size` is in bytes (0 when unknown). Serial numbers are never sent.
- Looking only: the phone cannot start a reading (it takes minutes and runs a root helper).
- A `disk_health` alert's `deep_link.screen` is `disks` since 6.55.0.

## 30. Who is holding apt (since 6.57.0, `features.apt_busy`)

| Call | Who | Answer |
|---|---|---|
| `GET /apt-busy` | anyone who may view | `{free, busy: [{pid, program, command, user, started_by, tty, seconds, locks, kind, stopped, hint}]}`: the programs using apt right now, oldest first, at most 16. `free` is true when nothing but the panel's own job is using it |

- `kind` is `panel` (the panel's own update job), `automatic` (automatic updates), `stopped` (paused with Ctrl+Z; it keeps the lock), `installing` (dpkg is running; do not stop it), `downloading`, `waiting` (most likely waiting for an answer in its terminal), `busy`, or `hidden` (holds a lock, but this server hides the program; only `pid` and `locks` are known).
- `tty` is the terminal the person typed in, such as `pts/2` (empty when none). `user` is who it runs as, `started_by` who owns that terminal. `seconds` is how long it has run, or null. `locks` names the apt locks it holds: `dpkg frontend`, `dpkg`, `package lists`, `downloads` (on Fedora: `rpm database`).
- Since 7.3.1 the answer also has `tool`: `apt`, or `dnf` on Fedora and the RHEL family, where the programs are dnf, dnf5, yum, rpm, dnf-automatic and PackageKit (`automatic` is dnf-automatic or PackageKit; `installing` holds the rpm database's lock). `hint` is one plain sentence on what to do.
- Looking only: it reads `/proc`. The phone can stop nothing, and nothing here deletes a lock file.
- Since 6.58.0 the panel records one `warning` event `apt_held` when a program has held apt for 30 minutes while it needs a person (`stopped`, `waiting`, or `busy` holding a lock), naming the program, terminal and what to do, and one `ok` event `apt_free` when it has ended. `panel`, `automatic`, `installing` and `downloading` never make an event: they end by themselves.

## 31. Release notes (since 6.60.0, `features.release_notes`)

| Call | Who | Answer |
|---|---|---|
| `GET /release-notes` | anyone who may view | `{current, checked, github_off, github_error, newer: [{version, published, url, notes, source}], this: {title, date, notes} or null}` |

- `newer`: the versions newer than `current`, newest first, at most 5. They come from GitHub's list of releases, read with each update check while GitHub is switched on (section 27), and from apt's candidate. `source` is `github` or `apt`; an apt-only version has empty `notes` and a link to its release page. `published` is a date like `2026-11-27`, or empty.
- `this`: this server's own version's notes, from the `RELEASE_NOTES.md` the package installs, or null.
- `notes` is plain text (often Markdown as written), at most 4000 characters, without control characters other than newlines and tabs. Show it as text, never as HTML.
- Looking only: the phone cannot start a check.

## 32. Update this server from the phone (since 6.62.0, `features.panel_update_run`)

| Call | Who | Answer |
|---|---|---|
| `GET /panel-update` (section 27) | anyone who may view | also `host`, `can_update`, `needs_approval`, `run` (below) |
| `POST /panel-update/run` `{confirm}` | `updates_run`, and only when installing updates is not approval-only for phones; Idempotency-Key | 202 `{started, message}` |
| `GET /panel-update/run` | anyone who may view | `run`: `{state, step, words, started, finished, from, version, error, by, tail}` |

- `confirm` is this server's host name (`host`), typed by the person; anything else is 400.
- It refreshes the package lists, then installs all updates (AdminPanel included), as this server's own update job. A failed refresh installs nothing. 409 when an update job or another phone update is already running.
- `can_update` is true when this phone may start it; `needs_approval` is true when its role could, but this server wants an approval first (ask with `POST /approvals` `updates_install`, section 15).
- `state` is `none`, `running`, `done` or `failed`. `step` is `update` or `upgrade`, and `words` says it in plain English. `from` is the version before; `version` is this panel's version now (after a done update, the new one). `tail` has the last lines the job printed, while running or after a failure.
- Installing AdminPanel restarts the panel, so a phone following it sees the server go away for a short while; keep asking `GET /panel-update/run`. The result survives the restart.

## 33. Scheduled updates of the servers (since 6.64.0, `features.fleet_schedule`)

| Call | Who | Answer |
|---|---|---|
| `GET /fleet-schedule` | anyone who may view | `{enabled, day, time, tz, next, days, last, machines, batch}` |
| `PUT /fleet-schedule` `{enabled, day, time}` | `fleet_schedule` (administrators on a full phone); Idempotency-Key | the same as GET |

- The schedule of this server's Servers page (6.63.0): at `day` (`daily`, `mon` ... `sun`) and `time` (`HH:MM`, this server's local time, zone `tz`), the servers that are behind, on the remote list and allowed are updated one after another, stopping at the first failure. `days` maps each `day` value to its English name.
- `next` is the next run as epoch seconds, or null when off. `last` is `{at, note, count}` of the last run, or null. `machines` is how many servers are on the remote list (with none, a schedule does nothing).
- `batch` is the update of several servers now or last: `{state: none|running|finished, at, names, note, scheduled}`.
- Each server's result also arrives as an alert (`fleet_update_done`, `fleet_update_failed`, `fleet_update_skipped`, section 7).

## 34. The clock (since 6.66.0, `features.clock`)

| Call | Who | Answer |
|---|---|---|
| `GET /clock` | anyone who may view | `{available, now, timezone, ntp, synced, service, rtc_offset, sources, problem, title, hint}` |
| `POST /clock/fix` `{action}` | `clock_fix` (operators and administrators on a full phone); Idempotency-Key | `{action, clock}`: `clock` is the same as GET, after the fix |

- The same as the Date & time page's warning box (6.65.0). `synced`: network time has confirmed the time. `service`: `chrony`, `systemd-timesyncd`, `ntpsec`, `ntp`, `openntpd` or empty. `rtc_offset`: seconds the clock is ahead of the hardware clock (negative: behind), or null when the hardware clock keeps local time or cannot be read. `sources`: `{usable, total}` time servers of chrony, or null without chrony.
- `problem`: empty, `off` (network time off), `far` (not synchronized and more than 2 minutes from the hardware clock) or `unsynced` (not synchronized for 30 minutes). `title` and `hint` say it in words, with the commands to type; empty when there is no problem.
- `action` `resync` restarts network time (with chrony it waits up to 20 seconds for a usable time server, then corrects the clock at once). `from-rtc` sets the clock from the hardware clock; it is refused (400, with the reason) while network time has synchronized the clock, or when the hardware clock's date is not between 2024 and 2100. A phone should ask before `from-rtc`.
- `available` is false where there is no `timedatectl` (a container); then nothing else means anything.
- The alerts `clock_wrong`, `clock_ntp_off` and `clock_unsynced` (section 7) open the `clock` screen since 6.66.0.

**Time servers (since 7.9.36, `features.clock_servers`).** The same as Time servers on the Date & time page (7.9.35).

| Call | Who | Answer |
|---|---|---|
| `GET /clock` | anyone who may view | also `servers` and `chrony` (below) |
| `POST /clock/servers` `{servers}` | `clock_servers` (administrators on a full phone); Idempotency-Key | `{servers, reached, clock}`: `clock` is the same as GET, after the change |

- `servers`: the panel's own time servers, used beside the system's own (plain NTP, UDP port 123); empty when there are none. `chrony`: chrony's time servers, up to 20, each `{name, state, words}`: `state` is chrony's mark (`*` in use, `+` usable, `-` usable but not chosen, `?` not reached, `x` seems wrong, `~` too variable) and `words` says it; empty without chrony.
- `POST /clock/servers` with 1 to 5 host names or addresses sets them (lower-cased); with `[]` it goes back to the system's own. A name that is not a host name or an address is refused (400); more than 5 is 422. The server waits up to 20 seconds for one to answer: `reached` is true when one did, false when none did yet, null when it cannot tell (systemd-timesyncd). A server without chrony or systemd-timesyncd refuses with 400 and the reason.
- Why: Ubuntu's chrony (25.10 and later) uses NTS time servers only, and NTS needs TCP port 4460 out. Where a network blocks it, no server is reached and the clock never synchronizes; `pool.ntp.org` usually is.

**Set the clock from the phone (since 7.9.74, `features.clock_set`).** The web's Fix the clock (7.9.70), with the phone's own clock in place of the browser's.

| Call | Who | Answer |
|---|---|---|
| `POST /clock/set` `{now}` | `clock_set` (administrators on a full phone); Idempotency-Key | `{offset, ntp, service, rtc, clock}` |

- `now`: the phone's clock in milliseconds since 1970, between 2024 and 2100 (422 outside). Closer than a minute to the server's clock: 409, and nothing is changed.
- The helper checks the time again, sets it, turns network time on where a time service is installed (`ntp`: `on`, or empty when there is none to turn on; `service` names it) and saves the time to the hardware clock (`rtc` true when that worked). `offset`: seconds the clock was moved (positive: forward). `clock` is the same as `GET /clock`, after the change.
- When to offer it: `GET /summary` has `time`, the server's clock in seconds. Take the middle of the time you sent the request and the time the answer came, and compare; past 2 minutes, show the warning (if the answer took more than 10 seconds, do not judge). A server clock hours off breaks package updates ("Release file is not valid yet"), sign-in codes and certificates.
- Recorded in the audit log as `clock_fix`, with the phone and how far the clock moved (such as `+21600 s`).

## 35. Docker containers (since 6.79.0, `features.containers`)

| Call | Who | Answer |
|---|---|---|
| `GET /containers?stats=0\|1` | anyone who may view | `{installed, running, error, version, containers, counts}` |
| `GET /containers/{id}` | anyone who may view | one container's details (below) |
| `GET /containers/{id}/logs?tail=100\|300\|1000&since=` | anyone who may view | `{lines, truncated, now}` |
| `GET /containers/logo/{icon}` | anyone who may view | `{name, logo}`: `logo` is `{type: "image/png", data}` (base64) or null |
| `POST /containers/{id}/action` `{action}` | `container_actions` (operators and administrators on a full phone); Idempotency-Key | `{action, container}`: `container` is its row after the action, or null |
| `GET /containers/{id}/history?rng=1h\|6h\|24h\|7d` (7.9.27, `features.container_history`) | anyone who may view | `{name, range, step, points, mem_limit, peak}` |
| `POST /containers/{id}/schedule` `{schedule}` (7.9.27, `features.container_schedule`) | `container_schedule` (administrators on a full phone); Idempotency-Key | `{schedule, container}` |
| `POST /containers/{id}/joblimits` `{timeout, retries, retry_wait}` (7.9.37, `features.container_joblimits`) | `container_schedule` (administrators on a full phone); Idempotency-Key | `{schedule, container}` |
| `POST /containers/{id}/recreate` (7.9.28, `features.container_recreate`) | `container_recreate` (administrators on a full phone); Idempotency-Key | 202 `{job}` |
| `GET /containers/jobs/{job}` (7.9.28) | `container_recreate` | `{id, title, status, lines, error, started, ended, result}` |
| `GET /containers/{id}/runs` (7.9.30, `features.container_runs`) | anyone who may view | `{name, runs}` |
| `GET /containers/{id}/runs/{run}` (7.9.30) | anyone who may view | `{name, run, lines, cut}` |
| `POST /containers/update-all` (7.9.33, `features.container_update_all`) | `container_update_all` (administrators on a full phone); Idempotency-Key | 202 `{...progress, containers, stacks}` (what it will update) |
| `GET /containers/update-all` (7.9.33) | anyone who may view | the progress |

- `containers`: rows `{id, name, image, state, status, health, project, ports, icon}`, running ones first, then by name. With `stats=1` each row also has `cpu` (percent of one core, or null), `mem` (Docker's text such as `640MiB / 2GiB`), `mem_pct` and `pids`; that takes Docker about two seconds, so ask for it only on the screen that shows it. `counts`: `{running, stopped, unhealthy}`.
- `installed` false: Docker is not installed. `running` false: its service is not running (`error` says why). Neither is an error.
- `update` (6.80.0): what the daily check found for its image: `update` (the registry has a newer version), `downloaded` (a newer one is on the server, not used yet), `current`, `unknown`, `pinned`, `local`, or empty before the first check. A container with `update` or `downloaded` also raises the event `image_update` (screen `containers`). Since 6.84.0 a container in trouble raises `container_unhealthy`, `container_restarting`, `container_oom`, `container_exited`, `container_cpu_high` or `container_memory_high` (section 7), also with screen `containers`.
- `state` is Docker's: `running`, `exited`, `created`, `paused`, `restarting` or `dead`. `health`: `healthy`, `unhealthy`, `starting` or empty (no health check). `project`: the Compose project, or empty.
- `icon`: the name of the app's logo, or null. Fetch it with `GET /containers/logo/{icon}`: the PNG as base64 inside the envelope, like the distribution logo (section 19), so it comes over the same pinned connection. `logo` is null when there is none to send (no internet, switched off on the Containers page, not a PNG, or over 200 KB): then show a plain icon. A logo does not change, so the phone may keep it.
- The details: `{id, name, image, icon, created, command, state, restarts, restart_policy, user, network_mode, memory_limit, cpus, compose_project, ports, networks, mounts, env_names, labels, privileged, size_rw}`. `state` is `{status, started, finished, exit_code, error, oom_killed, pid, health, failing_streak, health_log}`. `ports`: `{container, host_ip, host_port}`. `networks`: `{name, ip, gateway, ipv6, mac, aliases}`. `mounts`: `{type, name, source, destination, rw}`. `env_names` are the names of its variables only: values are never sent to a phone. `labels` is how many it has.
- `logs`: the last `tail` lines, each starting with Docker's time (`2026-12-02T10:00:00.123456789Z text`). To follow a log, ask again every few seconds with `since` = the `now` of the previous answer minus 1, and drop lines whose time is not later than the last line you have.
- `vpn` (6.82.0): on each list row, the Quick VPN addresses of its ports that are published on 127.0.0.1 and passed on from the VPN (the Containers page's *VPN only*), such as `["10.77.0.130:3001"]`; empty otherwise. In the details, each port has `vpn` (that address, or null), and `update` is `{status, ref, error}` from the daily image check, or null.
- `action`: `start`, `stop` or `restart`, as the Containers page's buttons, recorded in the audit log with the phone. A phone should ask before `stop` and `restart`. Creating, removing, recreating and the console are not offered on the phone.
- `open` (7.9.25): on each running list row and in the details, the Open buttons: `[{port, host, scheme, vpn}]`, one for each published TCP port. `host` empty means the address the phone reaches the panel at; a port on 127.0.0.1 only has none, unless the Quick VPN passes it on (then `host` is the VPN address and `vpn` is true). `scheme` is `https` for container ports 443, 8443 and 9443 (not code-server's 8443), else `http`. Empty for a stopped container.
- `schedule` (7.9.27): on each list row and in the details, for a container that runs on a schedule (made with the Run form's When, 7.9.24), else null: `{calendar, next, last, last_ok, running, on, exit_code}`. `calendar` is the systemd calendar time (such as `*-*-* 03:00:00`); `next` and `last` are systemd's own words (such as `Mon 2026-12-14 03:00:00 UTC`), empty when there is none; `last_ok` is true, false, or null before the first run; `running` is true while a run is going on; `exit_code` is the last run's, or null. Such a container is normally stopped between runs: show it as waiting, not as stopped.
- `recreate_blocked` (7.9.38, on `GET /containers/{id}`): what `POST /containers/{id}/recreate` would refuse, such as `devices` or `the host's processes`, from the same check; empty when nothing blocks it (and always for a service or a Compose container). Show it instead of the Recreate button. A panel before 7.9.38 sends none: Recreate itself still refuses with the reason.
- Time limit and retries (7.9.37, on the same `schedule`): `timeout` (minutes, 0 for none: a longer run is stopped), `retries` (0 to 3 tries after a failed run), `retry_wait` (minutes between tries, 0 without retries), `timed_out` (true when the last run was stopped by its time limit; then `last_ok` is false) and `retry_at` (when a booked retry starts, in systemd's words, else empty). A panel before 7.9.37 sends none of them: none means 0, false and empty. A run in `GET /containers/{id}/runs` stopped by its time limit has `reason` `timeout`.
- `POST /containers/{id}/joblimits`: `timeout` 0 to 1440, `retries` 0 to 3, `retry_wait` 1 to 120 (only used with retries); 422 outside that. A container not on a schedule is a 400. The time limit needs Docker, or Podman 4.5 or newer; otherwise the helper refuses with a 400 and the reason. The alert for a failed run waits until the last try.
- `history` (7.9.27): the details page's History tab. `points`: `{t, cpu, mem, rx, tx}`, oldest first, one every `step` seconds (60 for an hour, up to 2520 for seven days, averaged). `t` is Unix seconds; `cpu` is a percentage of the whole machine; `mem` bytes; `rx` and `tx` network bytes a second. A null is a gap (the container or the panel was stopped): draw a break, not a zero. `mem_limit` is its memory limit in bytes, or null without one; `peak` is `{cpu, mem}`, the highest single samples in the range. Kept by the container's name, so the history goes on after Recreate; kept seven days.
- `recreate` (7.9.28): the web's Recreate. The newest version of the container's image is downloaded and, if it is newer, the container is made again from it with the same settings (name, ports, volumes, variables, limits, restart, health check, schedule); if anything goes wrong the old container is put back. A container that runs on a schedule is made again without being started; one in the middle of its run is refused. A container of a Compose project is a 409: update its stack (section 36). Some settings cannot be carried over (the job fails with the reason, and nothing changes). It runs as a job: follow `GET /containers/jobs/{job}` every 2 seconds until `status` is `done` or `failed`; `lines` are its last 40 lines of output, `error` why it failed. When done, `result` is `{id, unchanged}`: `id` is the container's id now (a new one after a recreate: open that, as the old id is gone), and `unchanged` is true when there was no newer image (nothing was changed). Jobs live in the panel's memory: a 404 after the panel restarted means look at the list again. Recorded in the audit log with the phone (`phone_container_recreate`) besides the web's own `container_recreate` entry.
- `runs` (7.9.30): the runs of a container on a schedule (the web's Runs tab, 7.9.29), newest first, the last 50 in 31 days, from its service's systemd journal (one start of the service is one run). Each: `{run, start, end, seconds, status, exit_code, signal, reason, lines}`: `run` is its 32-character id; `start` and `end` Unix seconds (`end` is the last line so far while it runs); `status` is `running`, `ok`, `failed` or `unknown` (the journal no longer has how it ended: never shown as failed); for a failed run, `exit_code` (or null), `signal` (such as `KILL`, or empty) and `reason` (systemd's word, such as `exit-code`, `signal` or `timeout`); `lines` is how many lines it wrote. A container that does not run on a schedule is a 400. `GET /containers/{id}/runs/{run}` gives what that run wrote, oldest first: `lines` `[{t, text, systemd}]` (`t` Unix seconds with milliseconds; `systemd` true for systemd's own lines about starting and ending it), the last 500, each at most 500 characters; `cut` is how many lines before them are left out. A run the journal no longer has is a 400 that says so. The `container_job_failed` event (7.9.29) names the container: open its screen.
- `update-all` (7.9.33): every container (not of a stack) and every stack with a newer image in the last check (the `update` field) is updated, one after another, as the daily automatic update does (6.88.0): the newest image, then the new one is watched for a while (the web's Automatic updates setting, 90 seconds unless changed), and if it stops, restarts or turns unhealthy, the old one is put back ("rolled back"; it is then held, and not tried again until the registry has yet another version). Skipped, with why: a container that is not running (Recreate it on its own screen), a job in the middle of its run, a held update. A 409 while an update run is going on (this one or the daily one), or when there is no recent check (check on the web first); a 400 when nothing has a newer image. Follow `GET /containers/update-all` every 3 seconds until `on` is false: `{on, all, by, started, ended, total, current, done, skipped}`; `current` is what is being updated now (`container NAME`, `stack NAME`, or `checking the registries`); `done` has one `{kind, name, ok, rolled_back, why, t}` for each finished, in order; `skipped` `{name, why}`. `all` is false for the daily run. The progress is in the panel's memory: `{on: false, started: 0}` after a restart. Each success is also a `container_auto_updated` event ("NAME was updated"), each roll back the `container_update_rolled_back` alert.
- `schedule` (POST): a systemd calendar time (letters, digits, spaces and `*:,./~-`, at most 100) or `off`. systemd checks it; a time it does not understand is a 400 with its words. `off` ends the schedule; the container stays (Start runs it). Answers the new `schedule` (null after `off`) and the container's row. Recorded in the audit log with the phone.

## 36. Stacks (since 6.89.0, `features.stacks`)

Stacks are Compose projects written in the web panel's Stacks editor (Compose tab). They are for administrators on the web, because a stack's file can hold passwords, and so they are for administrators on a full phone here: `stacks_view` and `stack_actions` are true only for an administrator on a phone that is not read-only. The compose file is never sent to a phone, and a phone cannot write, edit or delete a stack.

| Call | Who | Answer |
|---|---|---|
| `GET /stacks` | `stacks_view` | `{installed, compose, stacks}` |
| `GET /stacks/{name}/logs?tail=100\|300\|1000&since=` | `stacks_view` | `{lines, truncated, now}`, as a container's log (section 35); each line is `SERVICE-N  \| TIME text`, such as `app-1  \| 2026-12-02T10:00:00.123456789Z started` |
| `POST /stacks/{name}/action` `{action}` | `stack_actions`; Idempotency-Key | 202 `{action, job}` |
| `GET /stacks/jobs/{id}` | `stacks_view` | `{id, title, status, lines, error, started, ended}` |

- `installed` false: Docker is not installed. `compose` false: Docker Compose is not installed, so stacks can be listed but not deployed. Neither is an error.
- `stacks`: rows `{name, status, running, containers_total, services, containers, icon, updates, by, saved, vpn, auto_update, auto_update_held}`, by name.
  - `status` is Compose's own words, such as `running(2)`, or empty when nothing of it exists in Docker (never deployed, or taken down).
  - `services`: `{service, image, ports, icon}` from the file as it was saved. `containers`: `{id, name, service, state, status, image, update}` of the containers Docker has for it now. A container's `id` opens its details and log with the calls of section 35.
  - `updates`: how many of its containers have a newer image (6.80.0).
  - `vpn`: the Quick VPN addresses of its ports that are on the VPN (6.87.0), such as `["10.77.0.130:3001"]`.
  - `auto_update`: it is updated automatically (6.88.0). `auto_update_held`: its last automatic update was rolled back and is held.
- `action`: `deploy` (`docker compose up -d`: makes again what changed), `update` (download the newest images, then `up -d`), or `down` (its containers and networks go; its volumes and folders stay). Each runs as a job: ask `GET /stacks/jobs/{id}` every few seconds until `status` is `done` or `failed` (`error` says why). A download can take minutes. A phone should ask before `down`. Every action is in the audit log with the phone (`phone_stack_deploy`, `phone_stack_update`, `phone_stack_down`) and as the web panel's own (`stack_deploy`, `stack_update`, `stack_down`).
- A job is kept by the panel while it runs and for a while after (the last 20 jobs); after the panel restarts it is gone (404).

## 37. App templates (since 6.90.0, `features.templates`)

The web panel's "From a template" (Containers page) on the phone: the panel's own templates, the ready app + database stacks, and the LinuxServer.io catalog. Starting containers and writing stacks are for administrators on the web, so `templates` is true only for an administrator on a full phone.

| Call | Who | Answer |
|---|---|---|
| `GET /templates` | `templates` | `{vpn, vpn_address, lsio, templates}` |
| `GET /templates/{id}` | `templates` | one template with its settings, filled in for this server |
| `POST /templates/{id}/run` `{name, ports, env}` | `templates`; Idempotency-Key | 202 `{job, name}` |
| `POST /templates/{id}/stack` `{name}` | `templates`; Idempotency-Key | 202 `{job, name, vpn_ports}` |
| `GET /templates/jobs/{id}` | `templates` | `{id, title, status, lines, error, container}` |

- `templates`: rows `{id, title, category, about, icon, source, kind, needs, stack_ok, in_use}`.
  - `source` is `panel` or `linuxserver.io`. `kind` is `container`, or `stack` for an app with its database (it can only be made a stack).
  - `needs`: what it cannot do without and a container from the form does not get (privileged mode, the host's network, a capability, a device...). With `needs`, it cannot be started; with `stack_ok` too, it can be made a stack.
  - `in_use`: names of containers that run its image already. `lsio`: `{count, updated, source}` of the LinuxServer.io list.
- `GET /templates/{id}` adds `image, docs, note, shm_mb, ports, volumes, env, extras` and `name` (a free name to suggest), `base`, `vpn`, `vpn_address`.
  - `ports`: `{host, container, proto, ip, web, moved, about}`. `host` is already moved off numbers in use (`moved`). `ip` is `""` (all addresses), `127.0.0.1` (this machine only) or `vpn` (only when Quick VPN is set up).
  - `volumes`: `{source, target, read_only, about}`; `{name}` in `source` is the container's name.
  - `env`: `{name, value, secret}`. PUID, PGID and TZ come filled in. A `secret` has an empty value: the phone makes a random password and shows it to copy (only its name is shown later).
  - `extras`: what its instructions mention but the template leaves out, in words.
- `run`: `ports` is one `{host, ip}` per template port, in order. `env` is `{NAME: value}` for any of its variables (every `secret` must have one). The rest is the template's. It goes through the same checks as the web's New container. The job ends with `container` (the new container's id, for section 35).
- `stack`: the stack file is written as the web's "Make it a stack" writes it (passwords made on the server, kept in the file, seen on the web panel), checked and saved, then deployed. A name that is already a stack is refused (409); a phone never replaces a stack.
- In the audit log with the phone: `phone_template_run`, `phone_template_stack`, besides the web's own entries.

## 38. Restart and shut down (since 6.93.0, `features.power`)

The server's own restart and shut down, as on the web's Overview page. A phone does it **directly** only when an administrator switched on "Let administrators restart and shut down this server from the phone app" in the web panel (Scheduled reboot page; off by default; the phone cannot change it). Then `capabilities.power_now` is true for an administrator on a full phone, and never for operators, viewers or read-only phones. Otherwise the phone asks for it through a two-person approval (section 15, actions `reboot` and `poweroff`).

| Call | Who | Answer |
|---|---|---|
| `GET /power` | `view` | `{host, allowed, can_now, can_request, update_running, reboot_required, pending}` |
| `POST /power/reboot`, `/power/poweroff` `{confirm}` | `power_now`; Idempotency-Key | 202 `{action, host, message}` |

- `host` is the server's name; `confirm` must be exactly that name (spaces around it are ignored), or 400.
- `allowed` is the web switch; `can_now` whether this phone may do it directly; `can_request` whether it may ask for an approval.
- `update_running` is the name of a running apt or dpkg process, or `""`. While it is not empty the call is refused with 409, and nothing starts.
- `pending`: the power requests waiting for approval, `{id, action}`.
- 500 when the server's sudo rule for it is missing; nothing starts.
- The command runs about 3 seconds after the 202, because the panel stops with the server. The phone then loses the connection: a restart comes back by itself after a few minutes, **a shut down does not** (start it from the provider's console or its power button). The phone should say so before asking for the name.
- In the audit log with the phone: `power_action`, `power_refused`, `power_failed`. Switching it on or off is `phone_power_setting`.

## 39. Container and stack backups (since 6.95.0, `features.container_backups`)

The backups of a container's Backups tab and a stack's Backups button in the web panel (6.92.0), and the state of their schedule on the Backups page (6.94.0). Backups are for administrators on the web, since a container's data can hold passwords and putting one back writes as root, so `capabilities.container_backups` is true only for an administrator on a full phone. Deleting a backup and changing the schedule stay in the web panel.

| Call | Who | Answer |
|---|---|---|
| `GET /container-backups` (`?kind=container&name=NAME` or `?kind=stack&name=NAME` for one) | `container_backups` | `{connected, dest, backups, schedule, last, failed, running}` |
| `POST /container-backups/run` `{kind, name, stop}` | `container_backups`; Idempotency-Key | 202 `{job}` |
| `POST /container-backups/restore` `{file, confirm}` | `container_backups`; Idempotency-Key | 202 `{job, kind, name}` |
| `GET /container-backups/jobs/{id}` | `container_backups` | `{id, title, status, lines, error, started, ended, result}` |

- `backups`: `{file, kind, name, when, size}`, newest first (at most 100). `connected` is false when the backup place (a share or a disk) cannot be reached; the list is then empty.
- `schedule`: `{enabled, time, days, keep, stop, containers, stacks}`, `days` 0 (Monday) to 6; with `kind` and `name`, also `chosen` (whether that one is in the schedule).
- `last`: the schedule's results, newest first (at most 20): `{t, kind, name, ok, why, file, size}`. `failed`: `{kind, name, t, why}` for each chosen one whose last scheduled backup failed (also the alert `container_backup_failed`). `running`: the schedule runs now.
- `run`: `stop` (default true) stops what runs while it is copied and starts it again after. The newest `keep` backups of that container or stack are kept.
- `restore`: `file` is one of `backups`; `confirm` must be the container's or stack's name (spaces around it are ignored), or 400. What is there now is moved aside (`FOLDER.before-restore-DATE`), not deleted; the containers are stopped meanwhile and started again. If it fails, everything is put back as it was.
- A job: `status` is `running`, `done` or `failed` (`error` says why); `result` is `{file, size}` for a backup that worked, else null. Ask every 2 seconds or so. One container backup or restore runs at a time; another one fails with "Another container backup or restore is running".
- In the audit log with the phone: `phone_container_backup`, `phone_container_restore`, besides the web's own `container_backup` and `container_restore`.

## 40. The copy to another server (since 7.0.0, `features.offsite`)

The "Copy to another server" section of the web panel's Backups page (6.99.0): the finished backups copied with rsync over SSH, once a day at a chosen hour, to a folder on another server. It logs in there with its own key, so on the web it is for administrators only, and `capabilities.offsite` is true only for an administrator on a full phone. A phone sees its state and the last copies, and can start a copy at once. Setting it up (the server, trusting its key after comparing the fingerprint, the key line to put there, the hour, on and off) stays in the web panel. The key and its line are never sent to a phone.

| Call | Who | Answer |
|---|---|---|
| `GET /offsite` | `offsite` | `{set_up, enabled, host, port, user, path, hour, mirror, bwlimit_kb, trusted, last, last_ok, history, stale, running, rsync}` |
| `POST /offsite/run` (no body) | `offsite`; Idempotency-Key | 202 `{job}` |
| `GET /offsite/jobs/{id}` | `offsite` | `{id, title, status, lines, error, started, ended, result}` |

- `set_up`: a server is set and its key is trusted; only then can a copy run (`run` answers 400 otherwise). `enabled`: the daily copy is on, at `hour` (0 to 23, the server's local time). `mirror`: backups removed here are removed there too (only files named like backups). `bwlimit_kb`: a speed limit in KB/s, 0 for none.
- `trusted`: `{key_type, fingerprint}` (SHA256) of the other server's key, or null.
- A copy (`last`, each of `history`, a job's `result`): `{t, secs, by, ok, sent_files, sent_bytes, deleted, total_bytes, files, error}`. `t` is when it started (Unix seconds), `by` who started it (`system` for the daily copy), `deleted` the files removed there, `total_bytes` and `files` what the folder holds now. `error` is in plain words when `ok` is false.
- `history`: the last copies, newest first (at most 10); `last` is the newest, or null. `last_ok`: when the last good copy started, 0 if never. `stale`: on, and no good copy for two days (also the alert `backup_offsite_failed`). `running`: a copy runs now (from the web, a phone or the daily copy). `rsync`: false if rsync is missing on this server.
- `run`: 409 if a copy runs already. A job: `status` is `running`, `done` or `failed` (`error` says why), `lines` the files sent and removed; `result` as above when it ended. Ask every 2 seconds or so.
- In the audit log with the phone: `phone_offsite_copy`, besides the web's own `offsite_copy`.

## 41. Fedora and the RHEL family (since 7.3.1)

The panel runs on Fedora, AlmaLinux and Rocky Linux too (since 7.2.0), where packages come from dnf instead of apt. Since 7.3.0 the Software updates, Packages, Restart required and Free space answers there have the same shapes as on Debian.

- `GET /capabilities` has `system: {family, package_tool}`: `family` is `debian`, `fedora` (with the RHEL family) or `other`; `package_tool` is `apt` or `dnf`. An older panel sends no `system`: take `apt`.
- Name the tool the server uses in the app's words (`dnf is free`, `sudo dnf install ...`).
- Package names on Fedora may have capital letters and `_` (`perl-Foo_Bar`); the panel checks them.
- Software updates: `suite` is the repository (`updates`, `fedora`); `security` is true when a security advisory covers the update. Upgrading runs `dnf -y upgrade` as the same job.
- The panel's own update (`/panel-update`): without the AdminPanel dnf repository, `how` names the release's `.rpm` and `sudo dnf upgrade`, and `can_update` is false. Since 7.8.0, with the repository set up (`/etc/yum.repos.d`, `[adminpanel]`), dnf's newest version is known, `how` is `sudo dnf upgrade --refresh adminpanel`, and `can_update` follows the phone's rights as on Debian.

## 42. Uptime monitors (since 7.9.42, `features.uptime`)
The web panel's Uptime page (7.9.41): monitors that check, every so often, that a website answers (`http`), a TCP port is open (`tcp`), a host answers ping (`ping`), or a container or service on that server runs (`container`, `service`). Each check is a heartbeat, kept 30 days. Adding, editing and removing monitors stay on the web.

| Call | Who | Answer |
|---|---|---|
| `GET /uptime` | anyone who may view | `{monitors, count, keep_days}` |
| `GET /uptime/{id}` | anyone who may view | one monitor |
| `GET /uptime/{id}/history?rng=` | anyone who may view | `{range, step, points}` |
| `POST /uptime/{id}/pause` `{paused}` | `uptime_manage` (administrators on a full phone); Idempotency-Key | the monitor |
| `POST /uptime/{id}/check` | `uptime_manage`; Idempotency-Key | the monitor, just checked; 409 while it is being checked |

- A monitor: `id` (12 hex characters), `name`, `kind`, `target` (the address, host:port, host, container or unit), `interval` (seconds between checks), `paused`, `status`, `msg` (the last check's words, such as `Status 200`, `Connection refused`, `It answered with status 503`), `last` (Unix seconds of the last check, or null), `ms` (its response time in milliseconds, or null: containers and services have none, and a failed check has none), `since` (when it came up, or when it first failed), `up24`, `up7d`, `up30d` (percent up, or null before any check), `avg24` (average response time when up, 24 hours), `cert_left` (days until a website's certificate expires, or null; negative when expired) and `beats` (the last 60 heartbeats, oldest first, each `[time, up, ms]`).
- `status`: `up`; `pending` (its last check failed, but not yet as many times in a row as it allows: show it as failing); `down` (an alert); `paused`; `waiting` (not checked yet). `count` gives how many of each.
- `history`: `range` is `1h`, `24h`, `7d` or `30d` (another is a 400); `step` is the bucket in seconds (at least 60, about 240 buckets); `points` `[{t, n, ok, ms}]`: the bucket's start, how many checks, the share up (0 to 1), and the average response time when up (or null). Buckets with no checks are left out: a gap is a gap.
- `uptime_manage` is false for an operator, a viewer and a look-only phone. A paused monitor is not checked and raises no alert. `check` checks it at once, also while paused.
- A panel before 7.9.42 has no `features.uptime`: do not show the screen.

## 43. The phone's Dashboard (since 7.9.45, `features.metrics_dashboard`)
The web Dashboard (7.9.43) on the phone's Performance screen. With this flag:
- `GET /metrics/history` (section 11) also takes `range=30d`, and `start` and `end` (Unix seconds, panel clock) in place of `range` for a window of 10 minutes to 30 days within the last 30 days: the phone's zoom. A window answers with `range: "window"`; anything else about it is a 400. Every answer has about 240 points, so over 30 days each is the average of 3 hours.
- `points`, `summary`, `available` and `current` also have `rx` and `tx`: network down and up, bytes a second, whole numbers. `thresholds` has them as null.
- `GET /metrics/monitors?range=` (or `start` and `end`, the same rules) gives the response time of every Uptime monitor that has one (`http`, `tcp`, `ping`) over that time, for anyone who may view: `{from, to, step_seconds, monitors: [{id, name, kind, status, points}]}`, each point `[t, ok, ms]`: the bucket's start, the share of checks that passed (0 to 1), and their average response time in milliseconds (null when none passed). Buckets with no checks are left out. `status` is as in section 42.
- A panel before 7.9.45 has no `features.metrics_dashboard`: offer only the four ranges, no zoom, and no network or monitors.

## 44. The journal (since 7.9.46, `features.journal`)
The web's Logs explorer (7.9.44) on the phone, read only, for anyone who may view (every signed-in user can read the web Logs page).
- `GET /journal?range=1h|6h|24h|7d|boot&priority=&ident=&q=&lines=` (defaults `24h`, every priority, 200 lines; 50 to 500). `priority` 0 to 7 keeps that level and worse, -1 everything. `ident` is a source from `/journal/sources`; `q` up to 100 characters, plain text, any case. Instead of `range`, `start` and `end` (Unix seconds) for a window of a minute or more. Answer: `{entries, cursor, lines, more}`; entries are the newest that match, **oldest first**, each `{t, p, u, m, c}`: time in milliseconds, priority 0 to 7, source, message (up to 2000 characters), cursor. `more` is true when there were at least `lines` of them (zoom into the chart for older ones).
- `after=<cursor>` with the same filters gives only entries newer than that cursor (live updates); `cursor` in the answer is the newest one's.
- `GET /journal/volume` with the same filters: `{from, to, step_seconds, total, partial, buckets}`, each bucket `[t, errors, warnings, other]` (priority 0 to 3, 4, 5 to 7), about 120 of them. Counting reads only each entry's time and priority and stops at 500,000 entries or 20 seconds: then `partial` is true and `total` is a lower bound.
- `GET /journal/entry?cursor=`: `{t, p, m, fields}`, `fields` a chosen few (unit, identifier, process, user, host, transport, container, code location and the like), never the command line or the environment. 404 when the entry is no longer in the journal.
- `GET /journal/sources`: `{sources: [names]}`, up to 500.
- Errors: a bad filter or window is a 400; an unknown range a 422; a search that takes too long a 504.

## 45. Maintenance windows (since 7.9.50, `features.uptime_maintenance`)
The web's maintenance windows (7.9.49) on the phone. During one, its monitors are not checked and raise no down alert.
- Every monitor in `GET /uptime` and `GET /uptime/{id}` has `maintenance`: `{id, title, until}` while it is in a window, else null. Its `status` is then `paused` and its `msg` names the window, so that apps without this section show it sensibly; an app with it shows "maintenance". `count` is as before (such monitors are counted as paused).
- `GET /uptime/maintenance` (view): `{windows, max, tz}`, on-now windows first, each `{id, title, kind, all, monitors, names, start, end, every, active, until, next, over}`. `kind` is `once` or `weekly`; `every` describes a weekly one in words ("Sun at 03:00 for 1 h"); `next` is `[start, end]` of its next time or null; `all` means every monitor, those added later too; `tz` is the server's time zone.
- `POST /uptime/maintenance` (`uptime_manage`, Idempotency-Key): `{title, minutes, monitors}` starts a window now, 5 to 1440 minutes, for the listed monitors or, with none, all of them. Answers the window. Planned and weekly windows are made on the web.
- `POST /uptime/maintenance/{id}/end` (`uptime_manage`, Idempotency-Key): ends a window now (a weekly one only this time); 409 when it is not on.
- Since 7.9.51 a whole-server maintenance window (section 13) that holds alerts puts every monitor in maintenance too. It is listed in `GET /uptime/maintenance` with `server: true`, `all: true` and an id of its own (`fffff` and the window's number in 7 hex digits), and is the window in each monitor's `maintenance` while it is on. `POST /uptime/maintenance/{id}/end` ends it, or cancels it before it starts, and then also needs the `maintenance` capability.

## 46. Disks and containers on the phone's graphs (since 7.9.54, `features.metrics_containers`)
- `GET /metrics/history` (sections 11 and 43) also has `dr` and `dw` in `points`, `summary`, `available` and `current`: bytes a second read from and written to the disks (whole disks only), whole numbers; `thresholds` has them as null. Recorded since 7.9.53.
- `GET /metrics/containers?range=` (or `start` and `end`, as section 43), for anyone who may view: `{from, to, step_seconds, containers, engine}`. `containers` holds the 8 busiest in that time, busiest first, each `{name, points}`, each point `[t, cpu, mem]`: the bucket's start, CPU in % of one core (so above 100 on more than one core), and memory in bytes; either may be null. `engine` is false where neither Docker nor Podman is installed. Recorded since 7.9.53, one reading a minute.

## 47. Hang guard (since 7.9.57, `features.hangguard`)
- `GET /hangguard`, for anyone who may view: `{boot, last_boot, protections, todo, memory_mb, swap_mb, watchdog}`.
  - `boot`: when this boot started (seconds).
  - `last_boot`: `{known, clean, start, end, boots, title, detail, kinds, signs}`, how the boot before this one ended. When it ended without shutting down, `title` and `detail` say so in words, `kinds` lists the signs found (`memory`, `lockup`, `hung`, `kernel`, `disk`), and `signs` holds the newest 10, each `{t, kind, m, u}` (`m` at most 300 characters). Otherwise `title` and `detail` are empty, and `kinds` and `signs` are empty lists. `known` is false when the journal has no earlier boot.
  - `protections`: always three, in this order, each `{id, title, on, available, detail, note}`: `earlyoom`, `restart` (restart 10 seconds after a kernel crash) and `journal` (keep the log across restarts). `available` is false for earlyoom when it is not installed, and `note` then says how to install it.
  - `todo`: the ids that are available and off.
  - `watchdog`: `{device, runtime}`.
- `POST /hangguard/{id}` `{on}` turns one protection on or off. `POST /hangguard/recommended` (no body) turns on everything in `todo`. Both need capability `hangguard_manage` (an administrator on a full phone) and an Idempotency-Key, and answer with the same body as the GET, read again after the change. An unknown id is 404; a helper failure is 400 with its message.

- Since 7.9.57, the alert after a boot that ended without shutting down (the web's Hang guard) arrives as `type` `server_stopped` (warning, `target.kind` `host`, `screen` `hangguard`), not the generic `alert`.

- Since 7.9.58, `GET /maintenance` (section 13) also has `auto`: the updates that start a window by themselves (`containers`, `system`, `manual`). Their windows have `by` `system` and a `reason` that names the update.

## 48. Maintenance during updates (since 7.9.59, `features.maintenance_auto`)
Since 7.9.58, updates start a whole-server maintenance window by themselves (section 13's windows, `by` `system`). Since 7.9.58, `GET /maintenance` also has `auto`, the ids of the sources that are on.
- `GET /maintenance/auto`, for anyone who may view: `{sources}`, always three, in this order, each `{id, title, on, window}`:
  - `containers`: the daily container and stack automatic updates (on by default);
  - `system`: the automatic system updates (on by default);
  - `manual`: updates an administrator starts (off by default).

  `window` is the window that source has on now (as in section 13), or null.
- `POST /maintenance/auto` `{containers, system, manual}`, all three booleans, sets them. It needs capability `maintenance` (administrators, never a read-only phone) and an Idempotency-Key, and answers with the same body as the GET. A missing field is 422.
- A window from an update ends 2 minutes after the update finishes, is not started while another window is on, and stops where a planned window begins. It can be ended with `POST /maintenance/{id}/end`, like any other.

## 49. The setup checklist (since 7.9.66, `features.setup`)
- `GET /setup` (`?fresh=1` checks again; otherwise the answer may be up to a minute old), for anyone who may view: `{items, done, total}`.
  - `items` are always in this order: `alerts`, `backups`, `updates`, `firewall`, `hangguard`, then the optional `phone`, `uptime`, `vpn`. Each is `{id, title, done, detail, optional, screen, web}`.
  - `done` is true, false, or null when it could not be checked. Show null as unknown, never as done.
  - `screen` is the app's screen for it (`backups`, `updates`, `hangguard`, `uptime`, `vpn`), or null. `web` is the web panel's page for it.
  - The `phone` item is done when asked from a phone.
  - `done` and `total` count the items that are not optional.

## 50. A panel that moved to another port (since 7.9.76, `features.panel_moved`)

An administrator can move the panel to another port on the web (Panel access, The panel's port) or with `sudo adminpanel-setup tls --port N`. The old port then keeps answering for 14 days, so phones follow without pairing again.

- `GET /api/mobile/summary` has `moved`: `{port, until}` when this request came in on the old port (`port` is the new one, `until` Unix seconds when the old one stops answering), else `null`. The panel knows the port a request came in on from nginx.
- The app then tries the same address with the new port, with the certificate it pinned (the certificate does not change with the port). When the panel answers there, the app uses it from then on. When it cannot reach it (a router forwards only the old port, or a cloud firewall blocks the new one), it says so and goes on using the old port until `until`; the person can type another address under Manage servers, Edit (app 0.75.3).
- The move itself is not possible from a phone.

## 51. New sign-in alerts and "Not me" (since 7.9.77, `features.signin_alerts`)

A sign-in to the web panel from an address, or a browser, that the account has not used before is an event `signin_new` (severity `warning`). So is one with a recovery code. An account's very first sign-in, and its first browser, are learned without one. An administrator can switch these events off on the Alerts page (Sign-in notices, "Tell paired phones"); the email and chat notices there are separate.

- `target`: `{kind: "account", name: ACCOUNT}`. `deep_link`: `{screen: "signin", params: {session, user, ip, device}}`. `session` is the session's short id (16 hex characters, as on the web Security page), never the session itself; `device` is the browser's short name, such as `Firefox on Windows`.
- **Who sees them:** an administrator's phone sees every account's; anyone else's phone sees only its own account's, in the list, the unread count and the push wake-up.
- `POST /signins/not-me` `{event}` (an `evt_` id; Idempotency-Key): ends that session at once. The account's own phones may (also a look-only one: it only takes access away); an administrator on a full phone may for any account (capability `signin_end_any`). Answers `{ended, account, ip, next}`: `ended` is false when it was already signed out; `next` says to change the password and recovery codes on the web panel. A sign-in this phone may not see is a 404; another account's without `signin_end_any`, 403. Recorded in the audit log as `session_revoked` with `reason: "not me"` and the phone.

## 52. A new certificate keeps the pairing (since 7.9.79, `features.cert_proof`)

A phone pins the panel's certificate when it pairs. When the panel makes a new one (`adminpanel-setup tls` does when the old one is about to expire or lacks one of the server's addresses), the phone sees another fingerprint and refuses the connection, as it should. It can then ask the panel to prove the new certificate is its own:

| Call | Who | Answer |
|---|---|---|
| `POST /cert/proof` `{phone_id, nonce}` | anyone (no sign-in: the phone does not trust this connection yet) | `{fingerprint, proof}` |

- `phone_id`: the phone's id from pairing (12 hex characters). `nonce`: 32 to 64 lower-case hex characters, new each time.
- `fingerprint`: the SHA-256 of the certificate this panel serves, upper-case hex, as in the pairing code.
- `proof`: HMAC-SHA256 in lower-case hex. Key: the SHA-256 of the phone's token, as lower-case hex text (the panel stores exactly this). Message: `adminpanel-cert-proof-v1|PHONE_ID|NONCE|FINGERPRINT`.
- The phone sends no token on this connection. It accepts the new certificate only when (1) `fingerprint` is the certificate it saw on this same connection and (2) `proof` is what it computes itself. Then it pins the new fingerprint and goes on as before. Anything else: it keeps refusing, and the person pairs again.
- Why this is safe: someone in between, with a certificate of their own, cannot make a proof for it without the key, and relaying the panel's own proof does not help (it names the panel's certificate, not theirs). A new nonce each time means an old answer cannot be replayed.
- A phone the panel does not know (unpaired, revoked, unused for 90 days, temporary access over): 404. Wrong phone ids count as failed attempts from that address (429 after 5 in 5 minutes). Each proof given is recorded in the audit log (`phone_cert_proof`).

## 53. The panel's port on the phone (since 7.9.83, `features.panel_port`)

What the web's Panel access page shows about the panel's port (7.9.76), and its Close the old port button.

| Call | Who | Answer |
|---|---|---|
| `GET /panelport` | any paired phone | `{port, old, until, here, moved}` |
| `POST /panelport/close-old` | `panelport_close` (administrators on a full phone); Idempotency-Key | the same, after closing |

- `port`: the port the panel listens on (null when the panel cannot tell, such as a panel run by hand). `old` and `until`: the port that still answers after a move, and until when (Unix seconds), or null. `here`: the port this request came in on. `moved`: as in the summary (section 50).
- Closing: 409 when no old port answers, and 409 while this phone itself still uses the old port, since it would cut itself off. The app moves to the new port by itself first, when Home loads. Recorded in the audit log as `panel_port_close_old`, with the phone. The panel closes the old port itself once its 14 days are over.
- Moving the panel to another port stays on the web panel (it needs the password and code, and a check from the new address).
- `old_users` (since 7.9.84, for administrators only, absent for others): what reached the panel on the old port since the move, most recent first, at most 50: `[{kind, name, user, ip, vpn, first, last, count}]`. `kind` is `phone` (`name` is the phone's name), `browser` (`name` like "Firefox on Windows"; `user` empty when not signed in, such as a bookmark on the sign-in page) or `server` (another AdminPanel server's Fleet or Quick VPN check). `vpn` is true for an address in the Quick VPN's networks. `first` and `last` are Unix seconds. Empty when no old port answers; forgotten when the old port closes or the panel moves again.

## 54. Known sign-in places and browsers (since 7.9.89, `features.signin_known`)

The addresses and browsers the phone's own account has signed in to the web panel from. A sign-in from one that is not known is a `signin_new` event (section 51).

| Call | Who | Answer |
|---|---|---|
| `GET /signins/known` | any paired phone, its own account | `{user, addresses, browsers}` |
| `POST /signins/known/forget {kind, value}` | any paired phone, also a look-only one; Idempotency-Key | the same, after forgetting |

- `addresses` and `browsers`: `[{value, first, last}]`, most recently seen first. `first` and `last` are Unix seconds. A browser is named like "Firefox on Windows". At most 50 of each.
- Since 7.9.95 (`features.signin_history`), the answer also carries `recent`: the account's last 30 sign-ins of the last 90 days, newest first. Each is `{t, ip, browser, new_address, new_browser, first, recovery, session}`, where `session` is `active` (still signed in) or `ended`.
- Since 7.9.97 (`features.signin_end_session`): an `active` row in `recent` also has `id`, 16 hex characters. `POST /signins/end {id, account?}` with an Idempotency-Key ends that web session and answers like `GET`. Any phone of the account may end its own, also a look-only one, as with Not me. Another account's needs `signin_known_any`. It is 404 when the session has already ended or is not one of that account's. It is recorded in the audit log as `session_revoked`, with the account and the phone.
- Since 7.9.99 (`features.signin_failed`), the answer also carries `failed`: the account's failed sign-ins of the last 90 days, newest first, at most 20. Each is `{first, last, ip, browser, kind, count, locked}`. Tries from the same address and browser, of the same kind and less than an hour apart, are one row. `kind` is `password` (wrong password) or `code` (the password was right and the code wrong, so someone has the password). `locked` is true when one of those tries started a lock-out. Only accounts that exist are recorded.
- Since 7.9.101 (`features.signin_password_known`), a `code` try is also an event at once: `signin_password_known`, severity `critical`, target `{kind: "account", name}`, deep link screen `signins` with params `{user, ip, device}`. It opens that account's sign-ins (an administrator's phone passes `account` for another account). At most one per account and address in ten minutes. Like `signin_new`, only administrators and the account itself see it. An administrator can switch it off on the Alerts page (Sign-in notices).
- Since 7.9.92, an administrator on a full phone (capability `signin_known_any`) can look at any account's lists. They pass `?account=NAME` to `GET /signins/known`, and `account` in the body of `forget`. Their answers also carry `accounts`, the names of every account. Others get 403 for another account, and an account that does not exist is 404. The audit row names the account.
- `kind` is `address` or `browser`. 404 when it is not in the list. Forgetting only makes the notices more watchful, so a look-only phone may do it too. It is recorded in the audit log as `signin_known_forgotten`, with the phone.

## 55. The weekly report (since 7.9.94, `features.weekly_report`)

The weekly report of 7.9.93: one message a week on the alert channels, with the disk forecast, services by memory, open alerts, the last backup and a waiting restart.

| Call | Who | Answer |
|---|---|---|
| `GET /weeklyreport` | any phone that may view | `{enabled, day, hour, days, channels, last, subject, text}` |
| `PUT /weeklyreport {enabled, day, hour}` | `weekly_report_manage` (administrators on a full phone); Idempotency-Key | the same |
| `POST /weeklyreport/send` | `weekly_report_manage`; Idempotency-Key | `{sent_to, last}` |

- `day` is 0 to 6, Monday first. `days` names them. `hour` is 0 to 23, server time. `last` is when it was last sent (Unix seconds), or null. `channels` lists the alert channels that are switched on. `subject` and `text` are what it would say now.
- Since 7.9.96 (`features.weekly_report_parts`): the answer also has `parts`, the chosen parts in order, and `part_names`, `{key: name}` for every part (`disk`, `services`, `alerts`, `backups`, `restart`, `updates`, `signins`). The `PUT` takes an optional `parts`. Leaving it out keeps the choice, and an unknown part is a 422. Settings from before 7.9.96 have every part.
- Send now with no channel switched on is a 400 that says so. Both changes are recorded in the audit log as on the web, with the phone. It is never sent twice within 6 days by itself; Send now always sends.

## 56. The app store's Docker Hub (since 7.9.105, `features.app_store`)

The web's app store (7.9.102, 7.9.103) on the phone, beside the templates of section 37. All calls need the `templates` capability (administrators on a full phone).

| Call | Answer |
|---|---|
| `GET /hub/browse` | `{results, categories, publishers, missing}`: the most pulled images of Docker and well-known publishers |
| `GET /hub/search?q=&page=` | `{results, count, page, more}` |
| `GET /hub/tags?repo=&page=` | `{repo, image, arch, tags: [{name, image, updated, size, archs, here}], page, more}` |
| `POST /hub/pull {image}` (Idempotency-Key) | 202 `{job}` |
| `GET /hub/image?image=` | `{image, downloaded, name, base, vpn, vpn_address, ports: [{container, proto}], volumes: [{target, folder}]}` |
| `POST /hub/run {image, name, ports, volumes, env}` (Idempotency-Key) | 202 `{job, name}` |
| `GET /hub/jobs/{id}` | `{id, title, status, lines, error, container}` |

- An image result is `{name, image, official, publisher, categories, updated, description, stars, pulls, page, icon}`. `image` is `docker.io/NAME` (official images `docker.io/library/NAME`); a tag's `image` adds `:TAG`, and only such names are downloaded or started.
- `here` is false for a tag not built for this server's processor (`arch`); the app does not offer it.
- `/hub/image` reads what the downloaded image declares. `ports` and `volumes` are empty until it is downloaded (`downloaded` false).
- `/hub/run` ports are `{host, container, proto, ip}` with `ip` `""` (all addresses), `"127.0.0.1"` or `"vpn"`; `volumes` are folders inside the container, kept under `/srv/apps/NAME/FOLDER`; `env` adds variables. It goes through the web's New container checks. Errors from Docker Hub are 502 or 503 with words to show.

## 57. Newer versions of a container's image (since 7.9.107, `features.container_versions`)

Both calls need `container_recreate` (administrators on a full phone, as Recreate).

| Call | Answer |
|---|---|
| `GET /containers/versions?refresh=` | `{containers: [{id, name, image, repo, tag, stack, fix, minor, major, newer}], checked, failed, arch}` |
| `POST /containers/{id}/version {tag}` (Idempotency-Key) | 202 `{job}`, followed with `GET /containers/jobs/{id}` (section 7.9.28's Recreate job) |

- Only containers whose image is on Docker Hub or LinuxServer.io (lscr.io/linuxserver) with a version tag (1, 1.29, 1.29.3, v2.1.0, with an optional ending such as -alpine). `fix`, `minor` and `major` are each `{tag, updated}` or null: the newest tag of that kind on the same track (the same shape and ending), built for this server's processor (`arch`).
- `stack` names the Compose project of a container that belongs to one: such a container is changed in its stack's file, not here (409).
- Change version makes the container again on that tag with the same settings, watches it for a minute and puts the old one back if it does not stay up. It is in the audit log as `phone_container_version`.
- Answers from Docker Hub are kept six hours per image; `refresh=true` asks again.

## 58. The app store's Installed tab (since 7.9.108, `features.store_installed`)

`GET /templates/installed` (capability `templates`) answers `{running, error, apps, counts: {apps, running, updates}}`. Each app is
`{id, name, image, state, status, health, stack, icon, title, about, category, template, source, update, newer, open}`:

- `source` is `panel` or `lsio` (matched to a template by its image: `title`, `about`, `category`, `template` come from it), `hub` (another Docker Hub image: `title` is its name) or `other`.
- `stack` is the Compose project of a stack's container ("" otherwise). Apps are grouped by stack, then by title.
- `update` is 6.80.0's status of its own tag (`update` when a newer build is waiting); `newer` is section 57's `{fix, minor, major}` when the image's versions were read in the last six hours, else null. This call never asks Docker Hub itself.
- `open` is the Open links of its published ports, as in the containers list.

## 59. Update all on the Installed tab (since 7.9.109, `features.store_update_all`)

Capabilities `templates` and `container_recreate` (a full phone of an administrator). It is section 35's Update all (the
automatic update, run now) with section 57's newer fix versions added, and it shares that run's lock: while one runs, the other
answers 409, and section 35's progress shows it too.

- `GET /templates/update-all` answers the plan, `{running, error, apps, skipped, checked, job}`. Each of `apps` is `{key, kind, how, id, name, title, icon, image, tag, why}`: `key` is `c:NAME` (a container) or `s:NAME` (a stack); `how` is `build` (a newer build of its own tag, updated as the automatic update does: watched for its wait, put back and held if it does not stay up), `stack` (a stack with a newer image) or `version` (a newer fix version: changed to `tag`, as Change version does). `skipped` is `{key, name, title, why}`: what the automatic update leaves out (not running, in its scheduled run, held), a stack's container with only a newer version, and an app whose only newer version is a minor or major one. `checked` is when the images were last checked (null when that is too old to trust). `job` is the id of an Update all that is running, or "".
- `POST /templates/update-all` with `{keys}` (1 to 30, from the plan) answers 202 `{job}`. The panel makes the plan again and updates only those of `keys` still in it, one at a time; 409 when none is, or when an update is running already. Idempotent.
- `GET /templates/update-all/{job}` answers `{id, title, status, lines, error, started, ended, current, steps}`: `status` is `running`, `done` or `failed` (failed when any step failed); `current` is `{step, of, name}` while running; each of `steps` is `{key, name, title, how, tag, ok, rolled_back, error}`. A step that fails leaves that app as it was and does not stop the others.

## 60. The File manager (since 7.9.129, `features.files`)

Capability `files`: an administrator on a full phone, and only while it is switched on in the web panel (File manager, Phone app; off by default). Without it every call is a 403. `capabilities.files` false with `features.files` true means it is switched off or not for this person.

As on the web, the phone first connects as a Linux account with that account's password. Everything then happens with that account's rights, and `account` (a query parameter of the GETs, a field of the rest) says which. A connection belongs to one paired phone and ends after 15 minutes without use, when the phone is unpaired, or when the switch is turned off. A 409 whose message ends in "Connect again." means there is none: connect and repeat.

| Call | Answer |
|---|---|
| `GET /files/accounts` | `{accounts: [{user, home, sudo, sudo_left}]}` connected now |
| `POST /files/connect {account, password}` | `{account, home}`; 403 a wrong password, 429 with `Retry-After` after three |
| `POST /files/disconnect {account}` | `{ok}` |
| `POST /files/sudo {account, on, password}` | `{sudo, sudo_left}`: seconds, at most 30 minutes |
| `GET /files/list?account=&path=&q=` | `{path, items, count, more, free, sudo}`: folders first, at most 1000 rows; `q` keeps names that contain it |
| `GET /files/read?account=&path=` | `{text, version, check, check_when}`; 413 over 256 KB, 415 not text |
| `GET /files/tail?account=&path=` | `{text, size, from}`: the last 200 KB of a text file of any size, only to look at |
| `PUT /files/write {account, path, text, version, force}` | `{saved: true, version, checked, note, reload, kept}`, or `{saved: false, check, output, message, force, version}` when a config check stopped it; 409 when the file changed since it was read |
| `POST /files/reload {account, path}` | `{ok, message, log}`, after a save whose answer had `reload` `{name, what}` |
| `POST /files/new {account, path, folder}` | `{path}` (Idempotency-Key) |
| `POST /files/rename {account, path, name}` | `{path}` (Idempotency-Key) |
| `GET /files/versions?account=&path=` | `{path, copies: [{id, when, size, where}], sudo, keep}`, newest first |
| `GET /files/versions/diff?account=&path=&id=` | `{same, added, removed, more, lines: [[op, text]]}`: `op` is `" "` in both, `"-"` only in that version, `"+"` only in the file now, `"@"` a gap |
| `GET /files/versions/text?account=&path=&id=` | `{text}`; putting it back is a `write` of it |
| `POST /files/bin/put {account, paths}` | `{moved: [{path, bin, name, store}], failed: [{path, why, disk}]}` (Idempotency-Key) |
| `GET /files/bin?account=` | `{items: [{store, bin, name, path, when, size, dir, days}], count, bytes, days, sudo}` |
| `POST /files/bin/restore {account, items: [{store, bin, name}], rename}` | `{restored: [path], failed: [{name, why, there}]}` (Idempotency-Key) |

- An item of a folder is `{name, type, link_dir, target, size, mtime, mode, owner, group}`; `type` is `dir`, `file`, `link` or `other`.
- Every save keeps the old version first, and the web's checks for configuration files apply with sudo on.
- Passwords are used for that one sign-in (and, for sudo, kept in the panel's memory for its 30 minutes). They are never stored, logged or sent back.
- Deleting for good, moving, copying, uploading, permissions and owners are not offered to phones.
