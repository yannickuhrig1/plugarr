*[Français](ROADMAP.md) · **English***

# Roadmap

Where PlugArr stands, what comes next, and why. Kept up to date after every
working session.

**Last updated: 25 December 2026** — published version: **0.16.1**

> **Current state (`main`)**: **0.14.0** adds French/English manual qBittorrent categories pointing directly to `/data/media/` plus the `games` library (PR #28), enables `CONSOLE_IMAGE_DNS01 = True` on `plugarr:0.13.0-admin` (PR #29), and upgrades **Prowlarr `3.2.1`** (PR #30), **Recyclarr `9.2.0`** (PR #31), and **Audiobookshelf `3.0.0`** (PR #32). Held for dedicated migrations: DroppedNeedle `v3.5.0` (`/api/v1` routes changed), Silo `build-3653` (omnibus image), and Radarr `7.1.2` (`lscr.io` tag not yet published).

---

## Requested for a future version

Three additions requested on 24 December 2026, to design and verify before implementation:

- [x] **Manage Prowlarr indexers from the admin console**: `#indexers` tab and `src/plugarr/admin_indexers.py` (`GET /api/indexers`, `POST /api/indexers/search`, `/api/indexers/add`, `/api/indexers/backup`, `/api/indexers/backup/import`) reusing `ProwlarrIndexers` and `import_prowlarr` without re-running the installer (backup credentials stay strictly server-side).
- [x] ***Cross-seed* management**: `cross-seed` service (`ghcr.io/cross-seed/cross-seed:6.13.10`, pinned multi-arch digest, verified against the real daemon `GET /api/ping` and `GET /api/status`), client and generator `src/plugarr/clients/cross_seed.py`, hardlink-compatible `/data/torrents/cross-seed` folder and `cross-seed-link` qBittorrent category, Torznab feeds from active Prowlarr torrent indexers, graph/topology/diagnostic integration.
- [ ] **Changing and renaming download directories and categories**: `BIBLIOTHEQUES` and `DATA_SUBDIRS` (`src/plugarr/layout.py`) currently hardcode `/data/torrents/<id>`, `/data/usenet/<id>`, and `/data/media/<id>`. Allow changing `DATA_ROOT` after installation, customizing/renaming subfolders (`/data/torrents/<name>`, `/data/usenet/<name>`, `/data/media/<name>`), and renaming existing qBittorrent categories and libraries — while keeping the single `/data` mount required for hardlinks — propagating updates consistently across `stack.yml` / `.env`, `docker-compose.yml`, download clients (qBittorrent, Transmission, SABnzbd), and *arr* root folders.

---

## MCP server and embedded AI assistant (PR 1–4)

- [x] **Unified tool core & `stdio` MCP** (`docs/adr/0002-ai-mcp.md`, `ai_tools.py`, `mcp_server.py`, `plugarr mcp`) with double redaction, line/byte caps, `get_service_logs`, and single-use `confirmation_token` for `apply_update`.
- [x] **Multi-OS AI key vault & `httpx` client** (`ai_vault.py`, `ai_client.py`, `ai_http.py`): DPAPI / Keychain / libsecret / env / session RAM, OpenAI-compatible & Anthropic adapters, local Ollama/LM Studio detection, and mandatory pause before any mutating tool.
- [x] **Consumer web UI & crash recovery** (`ai-panel.css`, `ai-panel.js`) embedded in `gestionnaire`, live `admin`, read-only `veille`, and `webwizard` error screens, with free "Copy redacted diagnostic" fallback.
- [x] **Multi-OS MCP auto-configuration, installers & Streamable HTTP `/mcp`** (`mcp_clients.py`, `mcp_http.py`, `plugarr.iss`, `docs/IA_ET_MCP.md`) with dedicated SHA-256 Bearer token and stdlib TOML patch validated by `tomllib.loads()`.

---

## Windows installer and PlugArr Administration (branch `installateur-windows`, 26 September)

The starting point: the executable wrote `stack.yml` and `.env`, with all their
secrets, to the folder where it was double-clicked, and nothing brought
together the installations of one computer.

- [x] **A single data folder**: `%LOCALAPPDATA%\plugarr`. A new installation
  started from the Windows executable goes to `instances\<name>`, unless
  `--project-dir` is explicit or a `stack.yml` already sits in the current
  folder. The interface preference leaves `%APPDATA%` (the old one is still
  read).
- [x] **Inno Setup installer**, per user, no UAC, in
  `%LOCALAPPDATA%\Programs\PlugArr`. Two executables on one shared
  `_internal`: `plugarr.exe` (console) and `plugarr-admin.exe` (window). Start
  menu shortcuts, optional PATH. Uninstalling never touches the data, and
  removes the console autostart if it pointed there. Tried on a real
  Windows 11 on 2026-09-26: install, reinstall over it with the manager open
  (closed then relaunched), uninstall, PATH restored exactly.
- [x] **Updating the installed version**: the manager downloads
  `PlugArr-Setup-x.y.z.exe`, verifies its SHA256 and installs it silently.
  `plugarr.exe` is still published for portable executables already out there.
- [x] **PlugArr Administration** (`plugarr manager`): local and remote
  installations, state, hosted console, start / stop, pack update, backup,
  diagnosis, moving an installation placed elsewhere.
- [x] **Remote installations remembered** after a successful SSH install
  (`distantes.yml`, no secret), SSH fingerprint checked at every sign-in,
  remote console through an SSH tunnel, secret kept on request with DPAPI.
- [x] **Remote** pack update through the remote-installation path: no new
  admin image needed.
- [x] Remote side tried against the Oracle VPS on 2026-09-26, read-only: wrong
  fingerprint refused, sign-in in 0.3 s, stack read back (17 services), 18
  containers out of 18 running, pack up to date, console reached through the
  tunnel (401 and its form, as expected), private key absent from the
  published state.
- [ ] A real remote pack update, the day an image moves forward on the VPS or
  the bench.
- [ ] First release published with the installer: check the whole chain from an
  installed version (banner, download, relaunch).
- [ ] Code signing (SignPath Foundation for open source, or Azure Trusted
  Signing, eligibility to check), then a winget manifest.

---

## Diagnose and adopt an existing stack (local work, 25 September)

- [x] `doctor` checks *arr* APIs, testable links, VPN routing, whether
  `torrents/` and `media/` share a filesystem, free disk space, and drift in
  `docker-compose.yml`/`.env`.
- [x] `doctor --repair` explains connection and incoming-port fixes and asks
  before applying each one. A plain diagnosis does not apply changes.
- [x] `doctor` turns its checks into consequence-oriented findings (finding,
  what it means for you, evidence, proposed fix): service unavailable, broken
  connection, import not hardlinked, BitTorrent client possibly outside the
  VPN, suspicious volume or disk, configuration drift. Same findings in the
  console, secrets masked.
- [x] Without `--repair`, `doctor` is strictly read-only: the test file and
  test hardlink give way to observations (roots present and writable-mounted,
  `torrents/` and `media/` on one filesystem, *arr* `config.xml` present). Each
  repair is read back, and the verdict comes from that read-back.
- [x] `adopt --dry-run` shows containers, images, ports, mounts, and operations.
  `--only` limits application to chosen steps after confirmation.
- [x] `doctor --deep-hardlinks` confirms existing hardlinks by inode, using a
  bounded read-only sample without treating missing evidence as a broken link.
- [x] Before wiring, `adopt` reads *arr* API versions and stops if an API fails
  or rejects its key.
- [x] Discover qBittorrent's port when Gluetun publishes its WebUI, checked
  against a read-only inventory from a real Unraid host.
- [ ] Check paths as seen inside each container and detailed API schema
  compatibility, beyond mount inventory and `system/status`.
- [ ] Validate this flow on real Unraid, Synology, and UGREEN hosts, then offer
  guided fixes for adopted stacks in the web interface.

---

## What works today

Sixteen services installed and **wired** in one pass, verified against real
instances at every release.

| | |
|---|---|
| **Download** | Transmission, qBittorrent, **SABnzbd** *(Usenet)* |
| **Library** | Sonarr, Radarr, Lidarr |
| **Indexers** | Prowlarr |
| **Media** | Jellyfin, Silo *(experimental)* |
| **Books** | Audiobookshelf |
| **Music** | DroppedNeedle *(replaces Lidarr)* |
| **Requests** | Seerr |
| **Automation** | autobrr, Recyclarr |
| **UIs** | Flood, qui |
| **Network** | Gluetun *(optional VPN)* |

The wizard covers **every** command line option: a test compares the signature
of `install` against what the wizard can set, and fails if a gap appears.

**PlugArr speaks French and English**, and the two languages at play no longer
get confused. PlugArr's own — wizard, command line, report, access page — is
chosen on the welcome screen or through `--lang`, and starts from the system's:
a French speaker finds it in French without setting anything, everyone else in
English. The **services'** language is asked separately, on the paths screen,
and applies to every application that can take it. You may want the tool in
English and your media library in French.

A phrase added in French and forgotten in the catalogue breaks nothing: it
would simply show up in French to someone who asked for English, with no error
and no warning. `scripts/audit_traductions.py` therefore collects all 639
displayable phrases and **fails if one is missing**, or if the catalogue holds a
dead entry. It runs in CI.

**Eight libraries** are created and organised: movies, shows, **anime**, music,
live performances, books, audiobooks and software. Each has its download folder,
its media folder and its qBittorrent category sending one to the other. Sonarr
gets a separate root folder for anime, as the TRaSH Guides recommend. Books and
audiobooks are now driven by Audiobookshelf; live performances and software still
hold manual downloads, waiting for Shelfarr, Shelfmark and the others.

**The whole configuration can be backed up and restored.** `plugarr backup`
archives the project directory, `CONFIG_ROOT` and **the Docker volumes** — Silo's
database is not under `CONFIG_ROOT`, and a backup that only archives folders
would miss it silently. Containers are stopped during the copy: a SQLite database
copied hot gives a file that looks valid and is unusable in practice. `DATA_ROOT`
is never touched. `plugarr restore` puts everything back, including somewhere
else, rewriting the paths. **Both directions also live in the wizard**, on its
first screen: that is the only place someone who double-clicks the executable
ever sees, and the installation to archive is found there on its own.

qBittorrent's **RSS reader** is enabled, automatic downloading included. PlugArr
adds neither feed nor rule: they depend on your trackers, exactly like the
indexers.

**An older installation catches up in one command.** `plugarr upgrade` migrates
`stack.yml` if its schema changed, brings the images in line with this
version's catalogue — **never moving backwards** from a version you chose
yourself — regenerates the artefacts, then replays the wiring.

The admin page (`plugarr serve`) gives the status of the services, starts them,
stops them, restarts them, reports available updates and applies them, shows the
credentials, **rotates a password or an API key while re-wiring everything that
depends on it**, and **installs a service missing from the initial
installation**.

---

## Digests recorded for the services to come

Verified against the registries on 4 September 2026, ready to be pinned. This is
not the work, it is its precondition: a service only enters the catalogue once it
is **wired and verified** against a real instance. Four of the five services
studied are now present: Seerr, Audiobookshelf, DroppedNeedle and Shelfarr.
Shelfarr remains marked as a test integration until it is validated on a real
installation.

| | pinned image |
|---|---|
| Shelfmark | `ghcr.io/calibrain/shelfmark:v1.3.15@sha256:96022903…` |

---

## Next up

**0.10.0: the watch and qBittorrent themes.** Two requests made in use, studied
below, and each has a first point to settle before writing a line:

- **the watch**: settled, the console first. Its "Watch" panel is ready
  (disks, throughput, VPN exit); the container will come later, with the
  image. For the record: level 1 can live in the console, on the host, with
  no image. See "Continuous watch, in a container";
- **qBittorrent themes**: VueTorrent is ready, pinned and offered in the
  wizard. theme.park is set aside for 0.10.0: measured, it does not survive a
  restart without Internet. See "Customising the interfaces".

**Shelfarr is integrated as a test version.** Its Compose services, Libation
companion, volumes and dependencies are generated. A real installation still
has to validate startup, and settings should only be automated if a public,
stable setup API can be verified. Shelfmark follows.

### What the pack update settled — shipped in 0.6.0

`stack.yml` had carried a `version: 1` field since the project's first line, and
**nothing read it**. That was not a matter of hygiene: pydantic ignores fields it
does not know, so an older version reading a newer `stack.yml` threw part of it
away — and the **first write destroyed it**, since `install`, `generate` and
password rotation all rewrite that file.

The loss was reproduced before being fixed:

    version read           : 2
    future field kept?     : False
    future field written?  : False

| | |
|---|---|
| `stack.yml` migrations, keyed on its version number | ✅ 0.6.0 |
| Apply a new catalogue's pinned digests to an older installation | ✅ 0.6.0 |
| Replay the wiring steps that changed since the installed version | ✅ through `wire`, see below |

**The third point did not ask for what it announced.** Keeping a register of
"steps that changed since version X" meant versioning every wiring step and
maintaining that table on every change — to gain nothing but execution time,
since `wire` is **idempotent** by construction and an already-applied step
simply reads itself back. So `upgrade` replays everything, and says so.

**No encrypted secrets file**, and the reason is mechanical rather than
philosophical: it is **Docker Compose** that reads the `.env`, not plugarr.
`POSTGRES_PASSWORD`, `SILO_SECRET_KEY` and the VPN credentials must be in
cleartext on disk at `up` time, or the stack does not start. Encrypting
`stack.yml` while `.env` sits in the clear next to it would be decorative. Real
encryption implies a passphrase typed at every start, which removes the automatic
startup shipped in 0.1.9. What protects you today: `chmod 600`, a generated
`.gitignore`, and secret masking in the log.

---

## Delivered recently

| | Status | Note |
|---|---|---|
| **Password rotation** | ✅ shipped in 0.1.7 | qBittorrent, Transmission and the *arr. Verified on an eleven-service stack: 25 links out of 25 realigned. |
| **API key rotation** | ✅ shipped in 0.1.8 | On the *arr. Trap verified against Sonarr 4.0.19: `PUT config/host` answers **202 Accepted** and changes nothing — the key read back is still the old one a minute later. Only rewriting `config.xml` followed by a restart works. |
| **Adding a service afterwards** | ✅ shipped in 0.1.8 | "Add a service" section on the admin page. Verified for real: a Sonarr-only stack, then Prowlarr added — 4 links wired, Sonarr's key and password untouched. |
| **Silo** | ✅ shipped in 0.1.11 | Media server with a Jellyfin-compatible API, **marked experimental**. Three containers — `pgvector/pgvector:pg18`, `redis:alpine` and `silo-server`, pinned by digest; Meilisearch is optional and is not installed. Account, **profile** and three libraries created and read back. Two traps measured, not assumed: its database must live in a **Docker volume** (host mount: migrations in **2935 s** against **5 s**), and its database password must be alphanumeric — one `?` in a `postgres://` and the container restarts in a loop. |
| **UI language** | ✅ shipped in 0.1.11 | Asked once in the wizard, applied everywhere. Every application expresses the same idea differently: Sonarr and Radarr want an integer, **Prowlarr wants the code** (`fr`), Jellyfin a culture and a country, Silo a code **per library**. The table of the *arr's 29 languages is published nowhere: recorded value by value against a Sonarr 4.0.19. An inconsistency was fixed along the way — PlugArr forced French on Jellyfin, hardcoded, and left everything else in English. |
| **VPN country list** | ✅ shipped in 0.1.8 | Clickable list, extracted from the **pinned** image. Trap found along the way: five providers expose no country — four classify by region, one by city. `SERVER_COUNTRIES` filtered nothing for them. |
| **VPN incoming port** | ✅ shipped in 0.8.0 | Four providers out of twenty-five allow it, and PlugArr then turns it on without asking: without it the client downloads perfectly well but only shares halfway. Three traps handled, none assumed — the wizard only offers locations that provide one (Gluetun refuses to **start** otherwise: at PIA it is the 55 US regions that are left out), a script follows the port when the provider changes it (Proton went from 45270 to 48406 between two days, with nothing saying so), and the check **reads the value back** from the client. Verdict kept separate from the protection one: a desynchronised port costs sharing, not exposure. |
| **Try the VPN configuration** | ✅ shipped in 0.8.0 | A throwaway Gluetun brought up with exactly what was entered, before building the stack. It accepts only **proof of exit**: a well-formed but wrong key "establishes" itself without a single packet going through, and Gluetun then returns an empty public address. Never blocking, but three refusals are certain and named — location with no server, unreadable key, rejected OpenVPN credentials. |
| **OpenVPN mode proven** | ✅ shipped in 0.8.0 | Until then only WireGuard had been tried for real. Verified on 2026-09-09 against a real ProtonVPN account: tunnel in 14 s, incoming port obtained. Three defects found on that occasion — `AUTH_FAILED` was not recognised, the 45 s wait had been measured on WireGuard while OpenVPN waits a firm 60 s on a silent server, and the timeout message spoke of a "key" in a mode where you enter a username. |
| **Local web wizard** | ✅ shipped in 0.9.0 | The terminal's full journey, in the browser: backup and restore, paths, VPN and tunnel test, quality profiles, summary, indexers after installation. The connection map shows what will be wired, then each link live. Server on `127.0.0.1` behind a session token. Exercised in a real browser and through a real end-to-end installation on Windows: 6 services, 18 links out of 18. |
| **Maintenance console** | ✅ shipped in 0.9.0 | Scheduled backups with rotation, history, alerts, testing and repairing one specific link, automatic update of `plugarr.exe` checked against its SHA-256 digest. |
| **Choosing the download client** | ✅ shipped in 0.9.0 | Two torrent clients installed, and the *arr **alternated** between them: all were declared at `priority: 1`, and Sonarr then applies round-robin. The preferred client goes to 1, the others move down and stay as fallback; qBittorrent by default, as for the incoming port. Asked in the web wizard, the TUI and through `--client-prefere`, only when it means something. An existing installation is only corrected in the faulty state, never over a manual setting. Verified in CI against a real Sonarr after the second wiring pass: qBittorrent at 1, Transmission at 2. `stack.yml` moves to version 3, so that an older version refuses the file instead of erasing this choice. |
| **Duplicate ports within the stack** | ✅ shipped in 0.9.0 | The preflight probed the **host**, and therefore could not see two PlugArr services on the same port: both "free", then `docker compose up` failed for the whole stack. Reproduced with a Silo stack then Jellyfin added through the web wizard, which published 8096 twice. The cause is fixed, and a blocking check now compares the plan with itself. |
| **Image download** | ✅ shipped in 0.9.0 | Three attempts instead of one. Recorded in CI: a registry drop (`read: connection reset by peer` at lscr.io) failed the whole installation. `pull` is idempotent, and a definitive error still surfaces with its message. |
| **Indexers taken from a Prowlarr backup** | ✅ ready for 0.10.0 | In the wizard's indexer panel after installation, or with `plugarr indexers import`. Only the indexer table is read; each one is added through the API, without touching the download client or the applications. Verified on the test bench: client and application fingerprints identical before and after. Prowlarr takes up to 100 s to reject an offline tracker: it now has 150 s. |
| **Setting up the phone from a file** | ✅ ready for 0.10.0 | Backups to restore in **nzb360** 24.4.1 (Sonarr, Radarr, Lidarr, Seerr, qBittorrent or Transmission, SABnzbd) and **qbRemote** 1.8.0 (AES-256 encrypted). One file for home and away: the app switches to the local address on the home Wi-Fi. Formats read from real backups, then every service validated on a real Android phone, including nzb360's switching toggle, without which the local address is never used. |
| **Keeping the phone's settings** | ✅ ready for 0.10.0 | Restoring replaces everything. PlugArr therefore starts from the user's backup and only adds its services: a PlugArr server added to qbRemote; in nzb360, a **separate "PlugArr" profile** that replaces nothing. Validated on the phone with real backups: other servers, Tautulli and profiles intact. |
| **Sending to the phone by QR code** | ✅ ready for 0.10.0 | A one-time link, ten minutes at most, on the server's private address. Validated by scanning with the phone camera. On Windows, the firewall asks for permission the first time, and the wizard says so. |
| **Watch in the console** | ✅ ready for 0.10.0 | Read-only panel, refreshed every 5 s: free space per disk (a disk shared by several folders is counted once), qBittorrent, Transmission and SABnzbd throughput through their own APIs, VPN exit read from Gluetun's control server. Throughput checked on the test bench with a real download (the Debian image): the figures follow qBittorrent's. VPN exit read on a real ProtonVPN tunnel (WireGuard), different from the home address; a failure is only kept 10 s, since Gluetun reports an empty address for a few seconds at startup. |
| **VueTorrent for qBittorrent** | ✅ ready for 0.10.0 | Optional in the web wizard, the TUI and `--qbittorrent-ui`. Mod pinned by tag and digest, `/modcache` cache as a volume: VueTorrent survives restarts without Internet. Tried on the test bench both ways: VueTorrent served and wiring intact, then back to the original interface. |
| **Seerr starts and connects** | ✅ ready for 0.10.0 | First real installation: Seerr restarted in a loop (`EACCES`). Its image ignores PUID/PGID: it now runs as PUID:PGID and is given its folder. Its API key, which it creates itself, is read during wiring for the phone apps. |

---

## Services to come

A service only enters the catalogue once it is **wired and verified** against a
real instance. The order below is the order of study.

| | What is left to do |
|---|---|
| **Plex** | A second media server. Its token comes from `plex.tv`, not from the local API: that is the point to verify before adding it. |
| **Notifiarr** | Centralised notifications. Every *arr registers with an API key. |
| **Bazarr** | Subtitles. Its configuration goes through a YAML file rather than an API — nothing verified yet. |
| **Wizarr** | Invitations and account management for Jellyfin, Plex and Emby. The most self-contained on the list: one container, and the wiring boils down to the media server and its key. |
| **Tautulli** | **Plex** monitoring and statistics. Cannot come before Plex. |
| **Jellystat** | Jellyfin statistics. Requires a **PostgreSQL** database in a second container, where the whole catalogue fits in one. |
| **Tracearr** | Playback tracking and account sharing detection. The `latest` image demands an external database and Redis; the `supervised` tag bundles everything into one container. |
| **Shelfmark** | `ghcr.io/calibrain/shelfmark`, **v1.3.15**, 60 releases. A search and request UI for books, with sources and clients brought by you. |
| **Whisparr v2 and v3** | Requested by a user, as an explicit opt-in. **Two distinct applications sharing one name**, not two versions: v2 derives from Sonarr (a site is a series, a scene an episode, ThePornDB metadata), v3 "Eros" from Radarr (a scene is a movie, StashDB metadata). v3 does not take over a library organised by v2, hence the point of offering both. Images recorded at hotio: `ghcr.io/hotio/whisparr`, tags `v2` (2.2.0) and `v3` (3.5.0), **both on port 6969**: one must be shifted for them to coexist. Their APIs differ the way Sonarr's and Radarr's do: two wirings, not one. To verify against a real instance before relying on it: that Prowlarr wires both (its connector targets `/api/v3`, which is the API version and not Whisparr's), that autobrr's `WHISPARR` type accepts v3, and that pre-seeding `config.xml` holds for each. |
| **Deluge** | Requested in use. A third BitTorrent client, alongside Transmission and qBittorrent. Image recorded at linuxserver: `lscr.io/linuxserver/deluge`, tag `2.2.0` (2026-08-24), with a **second `libtorrentv1` line** (`libtorrentv1-2.2.0-ls62`, 2026-09-07): two libtorrent libraries for the same Deluge version, so we will have to pick which one we pin and write down why. Web interface on **8112**, default password `deluge` — no port clash with the clients already in the catalogue. The trap is elsewhere: the *arr require **both the WebUI AND Label plugins to be active**, and without Label there are no categories at all, therefore no download tracking. That is the same blind spot as SABnzbd's empty category directories, and it belongs in pre-seeding, not in a README note. To verify against a real instance before relying on it: that the *arr connector authenticates with a password ALONE, without a username, unlike Transmission and qBittorrent; that the Label plugin can be enabled from a configuration file and not only from the interface; and what Deluge does with the incoming port, because `port_sync_clients` currently returns only **one** client (qBittorrent first) and Deluge will have to either join it or be excluded from port forwarding explicitly rather than by omission. |

**Readarr is not on the list**: the project has been archived since 27 June 2025.

### Distribution to study

- [ ] **Proxmox VE Helper-Scripts / Community Scripts** — Study adding PlugArr to the
  Proxmox community script catalogue to make it easier to install. Check the admission
  criteria, the right deployment mode and the script's maintenance before proposing
  anything.


---

## The PlugArr console

The only piece of work that is not simply another service. Today the wizard
installs and then steps aside; `plugarr serve` fills part of the gap, but remains
a command you have to launch.

| | Status |
|---|---|
| Service status | ✅ |
| Start, stop, restart | ✅ |
| See and apply updates | ✅ |
| Run the diagnostic | ✅ 0.1.11 |
| Force an update check | ✅ 0.1.11 |
| Rotate a password, with re-wiring | ✅ |
| Rotate an API key, with re-wiring | ✅ |
| Add a service missing from the installation | ✅ |
| Automatic startup, without launching a command | ✅ 0.1.9 |
| Watch in the console: disks, throughput, VPN exit | ✅ 0.10.0 |
| Continuous watch, in a read-only container | ⬜ after the console |
| Gluetun on the page: status, restart, update, server change | ⬜ to do |
| Console translated into English | ⬜ to do |

**Gluetun is missing from the page, and not in the same way for each function.**
Requested in use. What was recorded, before writing anything:

- **Its status is already there.** `status_payload` adds it when the VPN is on,
  and the diagnostic probes it like the others. What is missing is the **card**:
  `dashboard.py` builds its cards from `cfg.services`, which Gluetun does not
  enter. It is in the catalogue in no form at all — it exists only in the compose
  document, written by `_gluetun_block`.
- **Restarting it is refused.** `/api/action` checks `cfg.enabled(service)`,
  which answers no for Gluetun. The button does not exist, and if it did it would
  be rejected. This is the cheapest part of the lot.
- **Updating it has nothing to read.** Its tag is hardcoded in `compose.py`
  (`GLUETUN_TAG = "v3.41.3"`), not in a `ServiceInstance.image`. And
  `apply_update` reads exactly that image. Gluetun must therefore first be given
  a pinned image in the model, otherwise the console has no version to compare or
  to replace.
- **Changing servers does not go through its API.** Its control server exposes
  `GET/PUT /v1/vpn/status`, `GET /v1/vpn/settings`, `GET/PUT /v1/portforward`,
  `GET/PUT /v1/dns/status`, `GET/PUT /v1/updater/status` and
  `GET /v1/publicip/ip` — **no route changes the country or the server**. The
  environment has to be rewritten (`SERVER_COUNTRIES` and its per-provider
  variants), then the **container recreated**.

And there lies the trap not to wrap up prettily: recreating Gluetun takes down
everything running in `network_mode: service:gluetun`. The protected clients fall
with it. "Change server" is therefore not a harmless button next to "restart":
it interrupts every download, and the page must say so beforehand, not after.

Two distinct functions in fact hide behind the request, and confusing them in the
interface would be a mistake:

- **reconnect** — `PUT /v1/vpn/status {"status":"stopped"}` then
  `{"status":"running"}` brings the tunnel back up without recreating the
  container. When several locations are configured, this is the way to change
  server WITHIN the list already chosen, without touching the compose and
  without taking the clients down;
- **change location** — rewriting `stack.yml`, regenerating the compose,
  recreating the container. Expensive, and to be confirmed.

Two implementation constraints, finally. The control server's port 8000 is
**never published on the host**, deliberately: that is what makes the leak check
conclusive. The console will therefore have to reach it through `exec_in`, as
`vpncheck` already does, and not with an HTTP request from the host. And after
any server change, both the leak check AND the incoming-port synchronisation must
be replayed: `VPN_PORT_FORWARDING_UP_COMMAND` is only called when Gluetun obtains
a port, so a client recreated between two allocations keeps the old one.

**The live console speaks French, hardcoded.** `_LIVE_SCRIPT`, in
`dashboard.py`, writes its labels straight into the JavaScript: "en marche",
"arrêté", "tout est en ordre", "N contrôle(s) en échec". The HTML around it does
go through the catalogue. Someone who picked English therefore gets an English
page whose service states and diagnostic summary stay in French.

The safeguard cannot see it: `scripts/audit_traductions.py` collects calls to
`t()`, and those phrases are not calls. That is exactly why they could pile up
with nothing reporting it — the mechanism that protects everything else does not
reach here.

This is not a phrase to wrap but a script to route through the catalogue: the
labels must be set on the Python side, at render time, then read by the
JavaScript, or every line added to the script will raise the question again.

**Why not a container.** The question was settled by measuring it. The console
has to create, start and recreate containers, which means `POST
/containers/create` then `/start` in the Docker API. But a container you create
can mount the host's root and run as root: a socket proxy that allows those two
calls locks nothing away, and without them the console is useless. Locking it
inside one would therefore mean exposing an all-powerful service on the network
for nothing in return. That holds for WRITING; reading fits inside a
container at no risk — see "Continuous watch, in a container" below.

So it runs on the host, under the user's account, on `127.0.0.1`, and starts on
its own with `plugarr autostart`. The convenience sought is the same. And because
a console that changes passwords must authenticate itself seriously, `plugarr
admin-password` sets a password: hash only in `stack.yml`, expiring sessions,
rate-limited attempts.

**Administering a remote machine.** Asked for in use. The gap was not the
listening — `plugarr serve --host` already existed — but the STARTING: autostart
only knew Windows and *user* systemd, which waits for a login. On a server or an
LXC where nobody logs in, there was nothing.

- [x] `plugarr autostart --systeme`: a SYSTEM systemd unit, started with the
      machine. It runs as the account that owns `stack.yml`, not as root for
      convenience, and the command refuses to listen outside `127.0.0.1`
      without a password set. Checked on the bench on 2026-09-20: unit
      installed, console reached **from another machine** with a 401 and its
      form, then **the LXC really rebooted** — with no session at all, the
      console came back, and the 9 containers with it.
- [x] Along the way, an old defect: the command written into the unit resolved
      the interpreter's symlink, which steps out of a virtual environment. The
      service ran `/usr/bin/python3 -m plugarr` and answered "No module named
      plugarr", in a loop. It affected the per-session autostart too.
- [x] Administration container, as an explicit option (`--console-conteneur`,
      its own question in both wizards). The image gains a **second target**:
      by default the watch one, **with no Docker client at all** — even with
      the socket it could not use it, and the workflow checks that — and
      `--target admin`, published under a distinct tag, which adds the Docker
      client 29.8.1 and the compose plugin 5.5.1 (signed apt repo, pinned
      versions, key fingerprint verified). 263 MB against 393 MB. The container
      runs as **root** and that is stated everywhere: with the socket you can
      create a privileged container, so giving it an unprivileged account would
      be theatre. Checked on the bench on 2026-09-20 against the real
      installation: console reached with a 401, login, the real state of the 9
      services read from inside the container, then **Lidarr restarted through
      the socket**. The bench was put back as it was.
- [x] Steps written: `docs/ADMIN_DISTANTE.md`, three routes, from the safest to
      the most permissive. It ALSO says what is not verified: neither Unraid nor
      Synology is on the bench, so their own mechanisms appear as sourced leads,
      not as tested steps. On those machines, the verified route remains the
      console in a container.
- [ ] Try the Unraid route on a real Unraid: the user has one. That day, the
      User Scripts plugin becomes either verified steps or nothing at all.

---

## Continuous watch, in a container

Requested in use: "to monitor PlugArr, a container that is always up, in real
time", with disk space, RAM, CPU, GPU and bandwidth on the page.

**Planned for 0.10.0.** The first point to settle is the scope: a container
first requires a published image, whereas level 1 fits in the console, on the
host, without one. The former serves NAS boxes where nobody logs in, the
latter needs no image.

**Watching is not administering, and that is the whole difference.** The refusal
above is about writing: create, start, recreate. Reading needs none of those
rights, and can therefore live in a container. The console keeps its buttons on
the host; the watch would be a second service, read-only, unable to stop
anything.

**What the container actually buys.** Not "always up": `plugarr autostart`
already launches the console at every login, and the page refreshes every 5
seconds (`dashboard.py`, `setInterval(rafraichir, 5000)`). The gain lies
elsewhere, and it is real: `mecanisme()` only knows Windows and user systemd, and
returns "none" everywhere else. On a NAS where nobody logs in — Unraid, Synology,
a BSD — there is nothing at all today. A container with `restart: unless-stopped`
survives a reboot with no session, and can be consulted from a phone.

### The requested measurements, one by one

Measured on 12 September 2026, on Docker Desktop 29.7.2 (Windows, Linux engine).
Native Linux is the normal case and still has to be measured again on the bench.

- **Disk space: yes, and exact.** `df` on a bind mount returns the host disk's
  figures, not the image's: `C:\ 952.2G, 326.7G available` seen from inside the
  container, against 326.7 GB free reported by Windows at the same moment. Each
  watched root has to be mounted read-only; PlugArr already knows them
  (`layout.py`: torrents, usenet, media library, configuration). Several disks
  want several mounts, nothing can be guessed from the inside.
- **RAM: the figure would be wrong on Windows.** `/proc/meminfo` is not
  namespaced, so a container reads the host's values there — on Linux. On Docker
  Desktop that host is the WSL2 virtual machine: 15.2 GiB measured in the
  container against 31.1 GiB on the machine, half of it. To be shown on Linux, to
  be omitted or labelled as such elsewhere.
- **CPU: the count is right, the load only half so.** `nproc` returns 24 in the
  container, exactly the machine's 24 logical processors. But the usage read from
  `/proc/stat` is the VM's under Docker Desktop: it ignores whatever Windows does
  outside.
- **Per service, without the socket: possible, with one catch.** Mounting
  `/sys/fs/cgroup` read-only lets an unprivileged container read
  `docker/<id>/memory.current` and `cpu.stat` for EVERY container — verified.
  What the cgroup does not give is the name: there are only identifiers, and
  tying them to services needs either the socket or a mapping file written by the
  host, which goes stale on every recreation. That is the strongest argument for
  level 2: `docker stats` returns the name outright.
- **Bandwidth: not where you look for it.** `/proc/net/dev`, by contrast, IS
  namespaced per network namespace. On a bridge network the container only sees
  `lo` and its own `eth0` — verified. With `network_mode: host` it sees the host's
  `eth0` and every `veth`, hence the machine total; but it then leaves the stack's
  network, and a `veth` does not say which container it belongs to: the same
  mapping problem. The useful bandwidth here is elsewhere — the clients publish it
  themselves, and PlugArr already talks to them. Routes to confirm against a real
  instance before believing them: `/api/v2/transfer/info` on qBittorrent,
  `session-stats` on Transmission, the queue on SABnzbd.
- **GPU: three implementations, none portable, and nothing to measure today.**
  NVIDIA requires `nvidia-container-toolkit` on the host and a device
  reservation, then NVML inside the container. AMD is the cheapest:
  `gpu_busy_percent` in sysfs, one file to read. Intel is the hardest, usage
  going through the `i915` PMU, hence `CAP_PERFMON`; sysfs only gives the
  frequency. Under Docker Desktop, nothing. Above all: **PlugArr configures no
  GPU access at all** — `compose.py` only exposes `/dev/net/tun`, for Gluetun.
  Measuring hardware the stack does not use would be fitting the gauge before the
  engine. Jellyfin's hardware transcoding comes first, its measurement after.

### The entry cost, which is not on the page

**There is no PlugArr image.** The package installs through
`pipx install git+https://…`, it is not on PyPI, and `packaging/` only produces a
PyInstaller executable. A watch in a container therefore wants a published image
first, built by CI, in two architectures — `amd64` and `arm64`, without which ARM
NAS boxes stay outside — and pinned like everything else. That is the first line
of spending, before a single line of watching.

The other road is to write no watch at all: put an existing tool in the catalogue
and wire it, which is PlugArr's job. To verify before committing: Uptime Kuma
exposes no documented REST API for creating monitors, so the wiring would go
through socket.io or through writing its SQLite directly, two fragile roads.
Dozzle reads logs and asks for the socket.

### What remains to be done

- [x] Settle the scope for 0.10.0: level 1 first, in the console, on the
      host. The container follows, with the image.
- [x] Build a multi-architecture, pinned `plugarr` image (`Dockerfile`,
      `.github/workflows/docker.yml`): Python base by tag and digest,
      unprivileged account, amd64 and arm64 built on every push, start-up test
      first. Published to `ghcr.io/yannickuhrig1/plugarr` on the first version
      tag, never as `latest`. Tried on the test bench: 262 MB, starts, reports
      its version.
- [x] A `plugarr veille` command serving a READ-ONLY page
      (`veille_serveur.py`): no route that changes anything, the only button is
      "Log out". `--interne` inside a container of the stack: services by name
      on the Docker network, Gluetun over HTTP, **no Docker socket**. Service
      status is read at each service's own address (any response below 500
      proves it runs). Tried on the test bench in the image, `plugarr_plugarr`
      network, roots mounted read-only: 9 services, 3 throughputs and the disk
      read.
- [x] Level 1, no socket, in the console (`veille.py`, `/api/veille`):
      service status (already there), VPN exit through Gluetun's control
      server, free space per disk, throughput through the download clients.
      VPN exit read on a real ProtonVPN tunnel. Still to do: mount the roots
      read-only once the watch moves into a container.
- [x] Level 2 on the HOST, through the Docker command line (`runner.py`,
      `veille.conteneurs`): CPU, memory, restart count, OOM kill, exit code and
      health, per container. Chosen FIELDS, never the whole `docker inspect`:
      it returns the RESOLVED environment variables — verified — hence the
      WireGuard private key, the API keys and the passwords `.env` is meant to
      keep. Measured on the bench on 2026-09-20: 9 containers, 2.1 s per read
      (`docker stats` takes two spaced samples), hence a 10 s cache for a page
      that refreshes every 5 s. Table checked in a real browser, both in the
      console and on the standalone page.
- [x] Level 2 in a CONTAINER: read-only Docker view behind a proxy
      (`tecnativa/docker-socket-proxy` v0.5.0, pinned by tag and digest), as an
      explicit option (`--veille-docker`, a question in both wizards). The
      proxy sits on an **internal** network, with no way out, that the watch
      alone can reach. Measured on the bench on 2026-09-20: the list and the
      stats answer 200, `POST .../stop` and `POST /containers/create` answer
      403, `GET /images/json` answers 403, and the network has no outbound
      route. **What the proxy does not protect**: `CONTAINERS=1` also opens
      `GET /containers/{id}/json`, which returns the RESOLVED environment
      variables — measured, 200. The restraint therefore lives in `veille.py`,
      which asks only for the list and the stats. Restart counts and OOM kills
      exist only in that inspection: they stay readable on the host and absent
      in the container, an empty column rather than one more secret inside a
      reachable process.
      **End-to-end test on the bench**, with an image built from the branch:
      eleven containers shown with CPU and memory, figures checked against the
      host's `docker stats` (jellyfin 156.4 MiB on both sides, sabnzbd
      75.71 MiB). The proxy's log settles it better than re-reading the code:
      one request for the list, eleven for the stats, **none for
      `/containers/{id}/json`**. None of the sixteen secrets in `stack.yml`
      appear in the response; the reduced file keeps only the five the watch
      actually uses. Page checked in a real browser: the restart column shows
      "—", no `null`, no `NaN`, no exception.
      **A defect this test found, and fixed**: the stats were fetched one after
      another, and `stream=false` does not return an instant measurement — the
      daemon waits for its second CPU sample. Eleven containers cost 21.2 s,
      and the page stayed empty throughout. The stats now go out in parallel
      (`MESURES_SIMULTANEES`): 2.1 s with a cold daemon, 2.4 s from login to a
      filled table in the browser. Two tests hold the parallelism and its cap;
      the first does fail, at 2.7 s, if the code goes back to sequential.
      **Published images checked** (`preview.4`, both of them, pinned by index
      digest): the three containers start, 12 containers with CPU and memory,
      2.2 s cold, a proxy log of 12 stats calls and 1 list call without a
      single request to the secret-bearing route, and the console from the
      `-admin` variant restarted Lidarr through the socket.
- [ ] Container logs in the watch: to be weighed separately, a log can carry
      credentials (Gluetun writes its configuration at startup).
- [x] Expose the watch only behind authentication: same password as the
      console (`adminauth`), same limited sessions. Without a password it
      refuses to listen anywhere but 127.0.0.1 (checked in the container).
- [x] Set up an authentication file for Gluetun's control server
      (`gluetun_auth.py`). Measured on v3.41.3: `GET /v1/publicip/ip` still
      answered without authentication, but Gluetun warned on every call that
      the route would become protected, and its documentation says they are all
      private now. PlugArr sets an API-key role on the two routes it reads
      (public address, forwarded port) in `CONFIG_ROOT/gluetun/auth/`, already
      mounted: no compose change. The file belongs to PUID:PGID so the watch can
      read it; what runs inside Gluetun reads the key there. The disposable
      tunnel test gets its own key. Tried on the test bench: 401 without the
      key, 200 for the watch (host and container) and the forwarded port.
- [x] The watch is in the compose file (`veille_config.py`,
      `compose._veille_block`). `stack.yml` is 600 for the account that
      installs: the watch, running as PUID:PGID, could not read it
      (`PermissionError`, seen on the bench on 2026-09-20 while running the
      published image). Rather than opening that file or running this container
      as root, PlugArr writes a **reduced** configuration in
      `CONFIG_ROOT/veille/`, owned by it: no WireGuard private key, no OpenVPN
      credentials, no API keys of the services whose state alone is read. The
      service states its limits: `user: PUID:PGID`, read-only mounts and root
      filesystem, `no-new-privileges`, no socket, image pinned by tag and
      digest. Checked on the bench against the real installation: page 200, 401
      without a session, 9 services out of 9, the three clients read over the
      stack network, one disk, and zero containers, with no socket. The version
      guard did its job along the way: the first preview image read `stack.yml`
      up to 4 and refused 5, hence a second image.
- [x] In the wizard: the question and the port in the web wizard and in the
      TUI, `--veille/--sans-veille` and `--veille-port` on the command line, the
      line in both summaries, and carry-over on reinstall. Chain checked in a
      real browser, driving Chrome: the ticked box and the typed port reach the
      summary. Choosing which roots to watch is still to do: for now they are
      the installation's own.
- [x] Refresh settled: **5 seconds, by polling**, no SSE stream. Measured on
      the bench on 2026-09-20: a reply is 3.3 KB, and a read costs 0.3 s with
      the containers cached, 2.1 s otherwise — nearly all of it waiting, since
      `docker stats` only burns 30 ms of CPU per call (`times`, 10 calls in
      0.31 s). An SSE stream would save no work: behind it, the same APIs would
      still have to be polled, as they push nothing. The only true real time on
      the Docker side remains `/events`, and it requires the socket. What did
      get fixed: a read can last longer than the interval, and the page used to
      start a second one on top. The server does accept concurrent calls
      (measured: 3 at once), so it is up to the page to wait for the read in
      flight; the console and the standalone page now do.
- [ ] Measure it all again on native Linux: the figures above come from Docker
      Desktop.

---

## Choosing the download client

Requested in use: "when you install several download clients, ask which one the
link is created towards".

PlugArr asked nothing, and that was not neutral. The wiring plan declared
**every** client in **every** *arr, all with `priority: 1`. Sonarr's own
documentation is explicit: "Round-Robin is used for clients of the same type
(torrent/usenet) that have the same priority". Install two torrent clients and
episodes therefore landed **alternately** in one and the other. Nobody had asked
for that, and nothing said it was happening.

The case arises precisely when someone installs qBittorrent for its `qui` or
Flood interface while keeping Transmission, or the other way round: they have a
main client in mind, and PlugArr builds two of them as equals.

**Shipped in 0.9.0.** Verified in CI against a real Sonarr,
after the second wiring pass: qBittorrent at 1, Transmission at 2.

Where each point stands:

- [x] Ask for the **preferred** client in the wizard, only when several clients
      of the same protocol are selected. A question that is only asked when it
      means something.
- [x] Express it as priorities rather than as removals: the chosen client goes to
      `priority: 1`, the others move down. They stay declared and working, which
      keeps the fallback and erases nothing from an existing installation.
- [ ] Ask the same question for Usenet as soon as a second Usenet client appears:
      round-robin only applies between clients of the same protocol, so SABnzbd
      next to qBittorrent does not raise this problem. The rule already groups
      by protocol: the new client will only need to be listed in
      `downloadclients.ORDRE_AUTO`. Stays open until a second Usenet client
      exists to verify it.
- [ ] Study **per-indexer** assignment, which Prowlarr and the *arr offer as an
      advanced option ("Download Client - Select and specify which download
      client is used for grabs from this indexer"). It is finer than a global
      choice, and it is the only official way to route by source.

**One correction to the request.** Seerr is not part of this choice: it knows no
download client at all. It declares Sonarr and Radarr, and they are the ones
that download. The setting therefore belongs to the *arr and to Prowlarr, and
putting it anywhere else would have nothing to settle.

---

## Customising the interfaces

Requested in use: being able to replace a service's web interface, or give it a
theme, without leaving PlugArr.

**Delivered for 0.10.0: VueTorrent on qBittorrent.** theme.park is not
offered: measured below, it downloads the qBittorrent sources again from
GitHub every time the container is created, disappears on the first restart
without Internet even with the cache, and has its stylesheets loaded from
`theme-park.dev` on every page. The other services will only follow if a mod
meets these conditions.

Two mechanisms, both carried by linuxserver.io mods — therefore limited to the
catalogue's `lscr.io/...` images. Gluetun, Recyclarr, Seerr and Silo are not
among them and will stay out.

| | What remains to be done |
|---|---|
| **VueTorrent** | A replacement interface for qBittorrent, **v2.35.0** (2026-08-24). Mod recorded: `ghcr.io/vuetorrent/vuetorrent-lsio-mod:latest`, which works **only** with `lscr.io/linuxserver/qbittorrent`. The mod is not enough: two settings must follow INSIDE qBittorrent, `WebUI\AlternativeUIEnabled=true` and `WebUI\RootFolder=/vuetorrent`. Good news, that is exactly the shape pre-seeding already writes into `qBittorrent.conf` — so that is where it belongs, not in a manual step afterwards. |
| **theme.park** | Themes for the existing interfaces, without replacing them. Mod recorded: `ghcr.io/themepark-dev/theme.park:<app>`, driven by `TP_THEME` and, if needed, `TP_DOMAIN`, `TP_SCHEME`, `TP_ADDON`, `TP_COMMUNITY_THEME`. Covers Sonarr, Radarr, Lidarr, Prowlarr, Bazarr, Jellyfin, qBittorrent, Deluge and SABnzbd, among others — one mod per application, so one value per service and not a single global setting. |

**What it costs, and this is the point to settle before writing a line.** A mod
is an archive downloaded and extracted **when the container boots**, before its
init. Three consequences, none of them harmless:

- `DOCKER_MODS` targets `:latest`. The whole catalogue is pinned by tag, and Silo
  by digest, precisely so that an installation is reproducible. A mod on `latest`
  reopens the door we closed: two boots of the same compose may not give the same
  interface, and a regression in the mod arrives without us having changed
  anything;
- boot then requires the network. A container restarting without access to
  GitHub loses its theme, or fails, depending on the mod. A media stack must be
  able to restart offline;
- several mods on one service are separated by `|` in a single variable.
  VueTorrent and theme.park on qBittorrent is therefore `mod1|mod2` in
  `DOCKER_MODS`, and we will have to check what two mods touching the same
  interface do to each other.

The honest route is probably to pin the mod by tag like everything else, to offer
it as an explicit option rather than a default, and to write in the wizard what
it implies. Not to enable it silently because it looks nicer.

### Measured on 19 September 2026

On a disposable qBittorrent 5.2.3 on the test bench, `lscr.io/linuxserver/qbittorrent`,
with an internal Docker network to simulate having no Internet.

- **Pinning: possible for both.** The linuxserver mod loader (`docker-mods.v3`)
  accepts `repo:tag@sha256:…` and then downloads that exact version. VueTorrent
  publishes versioned tags (`2.35.0`); theme.park only floating per-app tags
  (`qbittorrent`), so only the digest freezes it. Verified:
  `vuetorrent-lsio-mod:2.35.0@sha256:f644…` is downloaded, installed, and
  qBittorrent serves VueTorrent.
- **Without Internet, qBittorrent does not break, but loses VueTorrent for good.**
  Container recreated offline: the mod is skipped ("not found in modcache,
  skipping"), qBittorrent serves its original interface, and **rewrites
  `WebUI\AlternativeUIEnabled=false`** since `/vuetorrent` is missing. Once the
  network is back the mod is there again but the interface stays the original
  one: a single outage is enough.
- **Measured fix: mount `/modcache` as a volume.** The loader keeps the mod
  archive there; recreated offline, the container applies it from that cache
  ("OFFLINE: … found in modcache") and VueTorrent stays, setting intact.
- **VueTorrent and theme.park exclude each other.** Together on a clean
  configuration, qBittorrent serves its original interface, themed: theme.park
  wins. It is one **or** the other, not both.
- **Why theme.park wins.** Its script rewrites `WebUI\AlternativeUIEnabled=true`
  and `WebUI\RootFolder=/themepark` at every start, after a
  `qBittorrent.conf.bak` copy made only once. It ships no interface: **every
  time the container is created it clones the qBittorrent sources from GitHub**
  (branch `release-<version>`, version read from the Alpine edge index, not
  from the image) and adds two stylesheets that the browser loads from
  `theme-park.dev` on every page.
- **Without Internet, theme.park is lost even with `/modcache`.** The mod is
  taken from the cache, but the clone fails: `/themepark` does not exist,
  qBittorrent serves its original interface and rewrites
  `WebUI\AlternativeUIEnabled=false`. The cache only protects VueTorrent.
- **Removing theme.park gives back the original interface.** Restarted without
  the mod, qBittorrent sets `AlternativeUIEnabled` to `false` by itself. What
  remains: `WebUI\RootFolder=/themepark`, inert, and `qBittorrent.conf.bak`.

### What remains to be done for 0.10.0

- [x] Find a pinnable version of each mod: by digest for both, and by
      versioned tag as well for VueTorrent.
- [x] Measure what qBittorrent does when it restarts without access to GitHub:
      see above. Rule kept: `/modcache` as a volume under `CONFIG_ROOT`, so
      VueTorrent survives an offline restart (theme.park does not, see above).
- [x] Check VueTorrent and theme.park together: they exclude each other, the
      wizard will offer one or the other.
- [x] Find what theme.park changes in `qBittorrent.conf` to win, and whether
      removing the mod gives back the original interface: yes, see above.
- [x] Set `WebUI\AlternativeUIEnabled` and `WebUI\RootFolder` when pre-seeding
      `qBittorrent.conf`. An installation that drops VueTorrent sets
      `AlternativeUIEnabled` back to `false`; an interface set by hand is left
      alone.
- [x] Offer it in the web wizard and the TUI, as an explicit option, with what
      it implies written on screen, and `--qbittorrent-ui` on the command line.
      VueTorrent only: theme.park is set aside, see above.

---

## What will not be done

**Choosing several Recyclarr profiles per service.** Recyclarr groups its
instances by `base_url` and **discards any group holding more than one** — that
is `SplitInstancesFilter`, read in its source code. Two profiles targeting the
same Sonarr, and it is not two profiles that get applied: it is **zero**. Root
templates are self-contained and do not compose; the only way through would be to
merge their YAML ourselves, exactly what this project refuses — the whole point is
that the content comes from the TRaSH Guides and not from us.

PlugArr now detects that situation and keeps only one, renaming the others rather
than deleting them.

---

## Log of notable fixes

| Version | |
|---|---|
| **0.11.1** | **PlugArr Administration made the screen flicker.** `plugarr-admin.exe` is a windowed executable, with no console: on Windows, every `docker` it launched therefore got its own window, opened and closed at once. The page reads the state every 4 seconds, two more windows on each reading. Reported the very day 0.11.0 came out. Calls to `docker` now pass `CREATE_NO_WINDOW`, and a test rejects any `subprocess` call that does not say whether it opens a window. Checked on the built executable by counting visible windows: four in 15 seconds before, none in 30 seconds after. **The tests could not see it**: they run from a terminal, whose console the launched program shares. |
| **0.9.0** | **The preflight froze for more than ten minutes on the default path.** `check_writable` probed with `tempfile.NamedTemporaryFile`, which on Windows catches `PermissionError` and retries up to ten thousand times whenever `os.access` says yes — which it wrongly does for `C:\`. And `C:/plugarr/data` has the drive root as its first existing ancestor on the very first installation. Once instant, the probe then refused that same path: a standard account cannot create a **file** at the root, but creates the **folder** just fine. The check now reproduces the real sequence of operations. **Found because the test suite itself no longer returned.** |
| **0.9.0** | **The console froze during a backup.** `do_GET` and `do_POST` ran under the lock `backup()` held for the whole archiving. Two locks now: state in short holds, long operations apart. Measured on a real stack: `/api/status` in 574 ms against 9,935 ms during a 49.8 MB backup. |
| **0.9.0** | **Every backup raised six false alerts.** A cold backup stops the stack; the status poll saw the stopped containers and cried "unavailable" about the operation the console had just started. Six alerts and twelve events per backup, against zero. |
| **0.9.0** | **Two torrent clients split the downloads in alternation.** All were declared at `priority: 1`, and Sonarr then applies round-robin. The preferred client goes to 1, the others stay as fallback; a manual setting is never overwritten. Verified in CI against a real Sonarr. |
| **0.9.0** | **A port published twice by the stack passed the preflight.** The check probed the host, where nothing listens yet. Reproduced by adding Jellyfin to a Silo stack: the web wizard restored Silo's 8096 over the shift already computed. |
| **0.9.0** | **A refused request arrived as a network drop.** The local servers answered without reading the body, and Windows cut the connection: "[WinError 10053]" instead of the 400, "Failed to fetch" in the browser. **Found by looking for why the suite failed one run in three**, on a different test each time. |
| **0.8.0** | **A desynchronised incoming port was reported and never fixed.** `doctor` said "the VPN opened 48406, the client listens on 45270", and the user was left with the problem and without the remedy. The case exists because setting the port is an **event**: Gluetun calls `VPN_PORT_FORWARDING_UP_COMMAND` when it obtains a port — verified on 2026-09-10, called one second after the attribution. A client recreated **between two attributions** therefore gets no call at all. `doctor` now replays the very script Gluetun runs — not a second implementation, which would end up diverging — then **reads back** before concluding. Idea taken from [brumatheus's proposal](https://github.com/yannickuhrig1/plugarr/issues/1), whose periodic poll covered that case. |
| **0.8.0** | **A mistyped VPN provider crashed the executable.** `--vpn-provider zorglub` surfaced a bare `ValidationError`: a pydantic traceback, a link to `errors.pydantic.dev`, and a last line reading "Failed to execute script 'launcher'" — announcing a crash to someone who merely made a typo. The useful sentence was already written by the validator — "fournisseur VPN inconnu de Gluetun … Choix possibles: …" — it was only drowned. **Found by exercising the 0.8.0 executable before publishing it**, not by re-reading the code. |
| **0.8.0** | **The screenshots depended on the machine that produced them.** The wizard looks for a previous installation, in the launch directory and in the user's registry: the summary generated here therefore showed the local path of a real installation — which went straight into a published SVG — and the carry-over also took its timezone from it. CI, which regenerates the screenshots and compares them against the repository, could not match. `freeze_environment()` now neutralises that lookup, and a test refuses any screenshot carrying a trace of the machine that made it. Verified: Windows and Linux now produce byte-identical files. |
| **0.8.0** | **An adopted download client was declared protected without anything having been checked.** The check looked for `{project}-{service}`; an adopted container keeps its own name. It therefore found nothing, `network_mode` returned `None`, and `None` means "container stopped" — that is, a **green** check on a client running outside the tunnel. No path produces that combination today: `adopt` never writes a VPN and `reprise` carries over neither `adopted` nor `container`. But `stack.yml` is read and edited, and a protection verdict must not depend on no path reaching it. The remedy shown now differs too: "regenerate the stack" gets you nowhere for a container `adopt` deliberately generates no compose for. |
| **0.8.0** | **The console counted a desynchronised port as lost protection.** The installation has always kept its two verdicts apart — a desynchronised port costs sharing, not exposure — but `/api/doctor` added everything into a single "N check(s) failed". Reading that next to a dropped tunnel makes you fear a leak where there is none. The two totals are now separate, and the report writes `PORT` rather than `ECHEC` on those lines. |
| **0.7.3** | **The `stack.yml` history was four times too short.** Five versions looked like they covered "a run of quick retries"; one real install of five services consumed FOUR on its own. `write_artifacts` is called three times by `install` — before seeding, after adopting the API keys, after wiring — then once more by `wire`. At five entries, two failed installs in a row pushed out the password that did work, which is exactly what this history exists to prevent. Raised to twelve, three full installs. The test locks the ratio between the two. |
| **0.7.3** | **The hashed-password warning contradicted itself two lines later.** PlugArr announced "Credentials kept: jellyfin, qbittorrent", then "their passwords cannot be read back: the ones it is about to announce will be refused". Both cannot be true, and the second offered to DELETE the configuration of services that were working — a dead loss to fix a problem that did not exist. The check now only looks at services whose credentials were NOT reused. Found by running a real reinstall on a five-service stack, in a Proxmox LXC. |
| **0.7.3** | A language test returned a different verdict depending on the machine. `test_la_langue_par_defaut_vient_du_systeme` replaced the environment variables but let `locale.getlocale()` answer whatever it liked: the `de_DE` case passed on a French box and failed on an English one. CI never saw it, its locale being empty. The machine locale is now simulated like everything else, and two more cases state what is expected of an English system and of a French one. |
| **0.7.3** | The "--vpn without a download client" warning lived under `if reprendre:` instead of `if vpn:`. It therefore fired on EVERY reinstall without a download client, talking about an option nobody had passed — and stayed silent in the only case where it helps, since `--repartir-de-zero` skipped the whole block. **Found by running the built executable**, not by re-reading the code. The test checks the structure of the function, not the wording of the message. |
| **0.7.3** | **PlugArr was destroying the only plaintext copy of its own passwords.** Seen on a real machine: Jellyfin account created on 4 September, `stack.yml` rewritten over the following days, and no way left to get into Jellyfin. Jellyfin, autobrr and qui store their password HASHED only — neither readable back nor resettable without it. It therefore existed in exactly one place, and `write_artifacts` overwrote it **three times per install**, one of them before `docker compose up` even ran: a failed install took away the password that did work. `stack.yml` now rotates over five versions, and wiring TRIES the passwords of past installations before reporting a refusal. |
| **0.7.3** | **`stack.yml` was only ever looked for in the current directory.** Anyone launching `plugarr.exe` from their desktop after first running it from `Downloads` started from scratch, silently, with fresh passwords their services then refused. The error message pointed at `--project-dir` — a command-line option, useless to someone who never opens a terminal. A per-user registry, holding ONLY paths, finds the original install wherever it is; the wizard says where it found it and writes its files there, because a Docker stack cannot live in two directories at once. |
| **0.7.3** | **The wizard could restore but not back up.** `plugarr backup` and the admin console had been archiving for a long time; the wizard had not. Yet it is the only thing someone who double-clicks an executable ever sees: they had a backup only if they already had one. The button sits on the first screen, next to "Restore", and the installation to archive is found on its own. Containers are stopped by default: an SQLite database copied live is corrupt without saying so. |
| **0.7.2** | **macOS had no profile at all, and inherited `/srv/data` — which macOS REFUSES to create.** Reported by a user on r/FrancePirate, screenshot included: `[Errno 30] Read-only file system: '/srv'`. Since Catalina the macOS root is a signed system volume, mounted read-only. `default_profile()` only knew `win32` and "everything else": **every** Mac user hit the wall on first run. The `macos` profile puts its paths under the home directory — the only place that is both writable AND shared by default by Docker Desktop. `/opt` would have been worse than `/srv`: writable, so `mkdir` succeeds, but not shared — the failure would only have surfaced at `compose up`. |
| **0.7.2** | **The preflight checked NOWHERE that it could write.** It only tested hardlinks, non-blocking: a fatal condition came out as a yellow warning, on a line about something else, the install went ahead anyway and died on its very first write with a bare errno. Nothing in `OSError : [Errno 30]` says what to change. `check_writable` is **blocking**, covers both roots, actually tries to write rather than trusting `os.access`, and names the remedy. Reproduced before the fix on a read-only tmpfs mount. |
| **0.7.2** | `--dry-run` announced "nothing written yet" and **wrote anyway**. Found while verifying the previous fix. The hardlink check does not guess, it tries — but trying needs two real directories, and it left them behind, along with their whole chain of parents. Yet `--dry-run` is PRECISELY the command you run to look without committing: comparing three locations left three trees behind, and a typo created a directory where the typo was. The cleanup removes only what the test created, and only if it stayed empty. |
| **0.7.2** | A `t()` was missing in `hardlink_supported`, and only one of its three exits: the user's screenshot showed an English table with **one** French line. The translation audit could not see it — it collects the `t("...")` calls present, never an absent one. A test sees it now. |
| **0.7.1** | **PlugArr did not know a newer version of ITSELF existed.** Reported from use: "I have just run 0.6 and it does not detect 0.7". That was right, and the gap was wide open: 0.6.0 shipped `plugarr upgrade`, which aligns the services' IMAGES on the catalogue **of the running binary** — so it assumed the latest binary had already been downloaded, and nothing anywhere said so. `__version__` was only ever displayed. `upgrade`, `doctor` and the console's "check for updates" button now query the latest release, in **one** request. |
| **0.7.1** | **The check is a CONVENIENCE, and behaves like one.** It never raises: PlugArr works perfectly offline, and a NAS behind a firewall must not see an error because it cannot reach GitHub. The nuance that matters: a failure yields "we do not know", **never** "no update" — confusing the two would leave someone on a stale version believing they were current. An exhausted hourly quota gets its own message. |
| **0.7.1** | The message announced "you have 0.7.0" to someone on 0.6.0: `cli` and `autoupdate` each read their own `__version__`. The result now carries the version the comparison was made against, and that is what gets displayed. **Found by reading the message produced**, not by re-reading the code. |
| **0.7.0** | **Reinstalling over an existing installation no longer loses everything.** Asked from use — "it should offer to keep the settings already there". It was worse than "not offered": `install` built its configuration from scratch and **never read the `stack.yml` present**. Measured: username `yannick` -> `plugarr`, Recyclarr profiles emptied, console password lost, and above all **the VPN silently disabled** — the install even displayed "No VPN is configured". Someone reinstalling to fix something else ended up with their torrent traffic in the clear. |
| **0.7.0** | **The carry-over fixes a much older defect.** qBittorrent, Jellyfin, autobrr and the others store their password HASHED only: PlugArr could not read it back, generated a new one, announced it, and the service refused it — that is the failure with incomprehensible messages from 0.1.11. But when PlugArr did the installing, the password is in ITS OWN `stack.yml`, and it never needed to read it elsewhere. Carrying the previous credentials over makes what is announced match what is in place. Hand-shifted ports follow too. |
| **0.7.0** | Carry-over **on by default** — losing a VPN in silence is worse than reusing without asking — but never silent: the summary lists what was carried over, service by service, and a "Start over" choice refuses it. An option given by hand always wins over inheritance, otherwise it would have no effect. `--repartir-de-zero` on the command line. |
| **0.7.0** | **A third exception-hierarchy trap**, after `BadZipFile` in 0.5.2: `yaml.YAMLError` inherits from `Exception`, not from `ValueError`. A corrupt `stack.yml` therefore surfaced the raw error instead of being treated as "unreadable, start fresh". Converted at the source in `migrations.lire`, as the previous time. Found by a test written before the fix. |
| **0.7.0** | **The username has its copy button**, on the access page and the console. Asked from use: it gets copied as much as the password — into a login form, right before it — and it alone had none. It stays displayed in the clear: it is not a secret, the button was what was missing. Verified in a browser, not only in the HTML. |
| **0.6.0** | **`plugarr upgrade`: an older installation catches up in one command.** Until now PlugArr could update ONE service; it could not update **its own installation** when PlugArr itself was what changed. Four steps, in this order because the order matters: migrate `stack.yml`, bring the images in line, regenerate the artefacts, replay the wiring. The wiring comes **last** — a step added since may depend on a newer image, never the other way round. |
| **0.6.0** | **It never moves a version backwards.** The deployed tag lives in `stack.yml` and not in the code, precisely so Sonarr can be updated without waiting for PlugArr, or deliberately held back. So `upgrade` only offers what moves FORWARD, compares numbers rather than strings — `4.9.5` comes before `4.16.1` — and **shows what it sets aside, with the reason**: a service skipped in silence gives the impression everything was aligned. |
| **0.6.0** | **`stack.yml` has always carried a version, and nothing read it.** That was not a matter of hygiene: pydantic ignores fields it does not know, so an older version reading a newer `stack.yml` threw part of it away, and the **first write destroyed it**. The loss was **reproduced before being fixed** — future field written, read back, gone — and PlugArr now refuses to read a file newer than itself rather than reading half of it. Migrations run on the RAW dictionary: after pydantic, "absent" and "default value" are indistinguishable. |
| **0.5.2** | **`plugarr restore` crashed on a file that is not an archive**, exiting on a raw Python traceback followed by "Failed to execute script 'launcher'". `zipfile.BadZipFile` inherits from `Exception`, **not** from `ValueError` or `OSError`: both callers, which caught those two, let it through. The conversion now happens inside `lire_manifeste`, once, rather than in each caller — a third one will benefit too. Found by running the PUBLISHED EXECUTABLE on a text file renamed to `.zip`; every test passed. |
| **0.5.2** | Two messages were still in French and only showed up there: `stack.yml introuvable. Lancez d'abord plugarr install`, and the archive contents table. Same method, same result: run the binary rather than re-read the code. |
| **0.5.1** | **The FAILURE path speaks English too.** 0.5.0 covered the whole happy path; what remained were the messages you only see when something breaks — "qBittorrent never became available", "the pre-seeded config.xml may have been overwritten", "NOT PROTECTED: the tunnel exits on YOUR own public address". They lived in fifteen client modules, `wiring.py`, `vpncheck.py` and the orchestrator, as `WiringError`s raised deep in the code. The catalogue deduplicates them: the same "X never became available" was serving nine call sites. **540 phrases** in total, against 377 in 0.5.0. |
| **0.5.1** | **The files written to disk, too.** `docker-compose.yml`, `.env`, `.gitignore`, `administration.cmd` and the automatic-startup script carried a French header. They are not on-screen messages, but they do get read: you open your `.env` to find a password. Still in French: two HTML templates and one JavaScript block — those are structures, not sentences, and translating them would mean maintaining two copies of a page. |
| **0.5.1** | **A lost plural, caught by a test.** Wrapping "2 deja configures" had dropped the French agreement. Two keys rather than one: French agrees, English does not change, and a single key would have forced one of the two languages to be wrong. |
| **0.5.0** | **PlugArr speaks English**, and two languages stop being confused. PlugArr's own — wizard, command line, report, access page, preflight — is chosen on the welcome screen or through `--lang`, and starts from the system's. The **services'** language is asked separately: you may want the tool in English and your media library in French. The second setting had existed since 0.1.11, but it was **alone**, and therefore ambiguous — the screen said "interface language" without saying whose. The translation key is the French phrase itself: a missing phrase falls back to French, understandable at worst, where a misspelled key would be displayed as-is. |
| **0.5.0** | **The widgets translate in passing.** Wrapping a hundred and fifty phrases by hand would have raised the question on every line written, and a forgotten phrase breaks nothing: it would show in French to someone who asked for English, with no error and no warning. `tui/widgets.py` and `report.py`'s console run their labels through the catalogue; the screens go on writing their phrases in the clear. The safeguard is mechanical: `scripts/audit_traductions.py` collects all **540 displayable phrases** and fails if one is missing, **or** if the catalogue holds a dead entry. It runs in CI, and it already caught one entry added twice. |
| **0.5.0** | **A defect only a real mount could reveal.** `Select` expects `(label, value)` and was getting `(value, label)`: the code `fr` then became illegal, and the wizard died while mounting the welcome screen. Every test passed. |
| **0.5.0** | **The screenshots now exist in both languages**, and the admin console finally has one. It is not a terminal screen — it is HTML served by `plugarr serve` — so `screenshots.py` could not produce it: it was the only visible part of the product with no image at all. `scripts/captures_administration.py` writes the page AND photographs it, with the same precautions as the other captures: illustrative secrets, a fixed address, and a **frozen date** — today's would make the file different on every run. |
| **0.4.0** | **DroppedNeedle enters the catalogue**, unblocked by SABnzbd as expected. It **replaces** Lidarr: music from request to filing. A note in this roadmap claimed its first account was created through the web UI — **that was false**, `POST /api/v1/auth/setup` exists. Two defects found while integrating it, neither visible any other way: its `auth_users` table lives in `/app/cache`, which the upstream compose does not mount, so the setup succeeded and then the login failed after a simple restart; and its SQLite database **refuses to start** on a Windows mount — "The upgraded library database could not be verified". Same remedy as Silo's database. |
| **0.4.0** | **Named Docker volumes are derived from the catalogue.** They were hardcoded in **five places** for Silo's PostgreSQL alone — compose, existing-state detection, reset, location message, backup. The second case made the scattering untenable: a `named_volumes` entry on the service record is now enough, and everything else follows from it. |
| **0.4.0** | **SABnzbd enters the catalogue.** Requested as a "replacement for DroppedNeedle", the premise deserved correcting: DroppedNeedle is not a bad choice, it is blocked by its download client, and **every** path to automated music acquisition goes through slskd or SABnzbd. Adding the client unblocks it without replacing it, and serves the whole stack: Sonarr, Radarr and Lidarr gain Usenet next to torrents. Usenet gets its **own directory tree** under `/data/usenet` — a torrent must keep seeding after the import, an NZB must not, and mixing them makes one delete what the other is still sharing. Four chained traps, each of them silent: its host whitelist rejects `http://sabnzbd:8080`; its API key was not generated; its pre-seeding did not run; and its factory categories have an **empty** directory, so "create if absent" left them unusable. Prowlarr, for its part, refuses to register without its own category. |
| **0.3.0** | **Seerr enters the catalogue.** The common successor to Jellyseerr and Overseerr. Its administrator account **is** the Jellyfin account — PlugArr generates none for it, that would be lying. It declares Sonarr and Radarr, anime folder included, then closes its setup **last**: the other way round would leave an instance that thinks it is ready and can request nothing. Its embedded OpenAPI specification **lies by omission**: `hostname` is the host alone and `port`, `useSsl`, `urlBase` are not declared even though the implementation reads them; `serverType` is mandatory although it is given as optional; and `minimumAvailability` only exists for Radarr. Three real attempts to find them, each behind a misleading message. |
| **0.3.0** | **The *arr credentials were not applied without a restart.** `PUT config/host` answers **202**, acknowledges, and changes nothing before the application comes back up — the same trap as for the API key. Ruled out along the way: this is not a special-character question, a purely alphanumeric password was refused the same way. The step now restarts the container and checks again. |
| **0.3.0** | **Audiobookshelf enters the catalogue.** It fills `books` and `audiobooks`, the two libraries PlugArr had been laying out since 0.1.12 with nobody reading them. Three traps recorded against a real instance: it takes **forty seconds** to start and answers 404 before that, which looks like a broken image; its SQLite database is read **with its `-wal` journal** or not at all, otherwise the `users` table looks empty while `/status` announces `isInit: true`; and `POST /init` answers 200 **with an empty body**, no token — where Silo's setup returns two. That last one gave 0 links out of 1 on the first real attempt. |
| **0.2.1** | **Restoring is done from the wizard.** It had first been left on the command line, on the grounds that a button would be dangerous — a weak argument, the command line has the same power. The real reason points at the right place: the admin console starts by reading a `stack.yml`, and on a freshly formatted machine there is none, since that is what the archive contains. A button there would have been unusable in the only case where it helps. The wizard, on the other hand, starts with nothing. An **Inspect the archive** button shows what it contains before overwriting anything, and replaces the confirmation. |
| **0.2.1** | **Full backup and restore.** Verified on a real stack rather than simulated: a marker placed in Sonarr, backup, **total destruction** — containers, volumes, folders — then a restore elsewhere. The marker came back, Silo returned *healthy* on the first try, and the re-wiring counted **12 links out of 12, zero created**: everything already existed. A button on the console; the restore stays on the command line, because it overwrites a configuration in place. |
| **0.2.0** | **arrsenal becomes PlugArr.** The name said "a pile of tools", which is what any *arr compose repository offers; what sets this project apart is that it **plugs them together**. 125 files. The hard part was none of the visible names: `discovery.py` recognises installed stacks by a **label**, never by their name, and renaming that label would have made every existing installation invisible — and therefore a candidate to be recreated over. Both markers are read, `plugarr.managed` and `arrsenal.managed`; only the first is written. The mechanical rename had also broken twenty-five French elisions: "qu'arrsenal sait faire" became "qu'PlugArr sait faire". |
| **0.2.0** | **The executable had no icon at all** — Windows gave it the generic one every console binary gets. Seven sizes from 16 to 256 px, generated by `scripts/icone.py` rather than committed as an opaque binary: transparent background, because a dark tile burned in becomes a black blob on a light taskbar; alpha channel derived from **chroma** rather than luminosity, which was eating the bottom of the purple descender. The wizard carries the brand colours. |
| **0.1.12** | **A library added to the catalogue did not reach existing installations.** `install` creates the directory tree, `wire` did not — and Sonarr flatly refuses a missing root folder: "Path '/data/media/anime' does not exist". Found while repairing a real stack right after anime was added. `wire` now guarantees the folders before wiring; the operation is idempotent and silent on an up-to-date installation. |
| **0.1.12** | **`plugarr wire` did not wait for the services to be ready, and answered with a Python traceback.** A fresh Sonarr spends a minute or more in its migrations: its port is published but nothing is listening behind it, and the wiring hit "Server disconnected without sending a response" — a message that sends you hunting for a network failure where there is only waiting. When the wait expired, the command ended on "Failed to execute script 'launcher'". `install` already handled both cases; `wire`, which is precisely the command you run to repair incomplete wiring, did not. |
| **0.1.12** | **Flood could not reach its download client under VPN.** Same cause as Prowlarr: Flood is not inside the tunnel, the client is and loses its DNS alias. Its password also left `docker-compose.yml`, where it sat in cleartext — the last secret to remain there after the WireGuard key. |
| **0.1.12** | **A tunnel that exits at your own address is now detected.** The first two checks declared it fine — the container *is* in the tunnel. Found on the test bench: a local WireGuard server translating addresses out through the home connection passed green. The tunnel's address is therefore compared against the machine's. Neither is ever logged. |
| **0.1.12** | **PlugArr now verifies that torrent traffic leaves through the tunnel.** It wrote `network_mode: service:gluetun` and considered the matter closed; yet that setting can be lost, and nothing would have said so. Two checks in `doctor` and behind the diagnostic button: the container's structure, then the real exit, asked of Gluetun's control server **from inside the client**. That test cannot pass by accident — only a container sharing Gluetun's network stack sees that `127.0.0.1`, verified both ways. No outside service is contacted, and the IP address is never logged. |
| **0.1.12** | **Prowlarr could not reach the download clients when the VPN was active.** A torrent client under VPN switches to `network_mode: service:gluetun` and loses its name on the network: `gluetun` is what must be targeted. `step_download_client` knew that, `step_prowlarr_download_client` hardcoded the service name. Sonarr, Radarr and Lidarr were wiring perfectly onto the same clients at the same moment, which made the failure unreadable. **Third divergence** between those two steps after the password and the key: they now read the same function. |
| **0.1.11** | **The admin console had had no JavaScript at all since 0.1.8.** The "add a service" confirmation message contained a string left open across two lines and three unescaped French apostrophes — invalid JavaScript, which took the whole script down with it. Start, stop, restart, rotate a key, apply an update: nothing responded. The HTML was perfectly well formed, though, and every Python test passed. Found by opening the page in a real browser; a test now checks that every `<script>` block has its quotes paired. |
| **0.1.11** | **Diagnostic and update check from the console.** Two buttons, requested from use. The update check already ran every fifteen minutes, but silently: there was no way to trigger it or to know when it had happened. The diagnostic existed only on the command line. |
| **0.1.11** | **A second installation overwrote the first.** Docker identifies a stack by its name, never by its directory, and that name was frozen to `plugarr`: installing a test stack next to a live one recreated the live one's six containers pointing elsewhere. The preflight was even reassuring — "port used by your own PlugArr stack" — which was true of the name and false of the installation. `--project-name` now exists, the wizard asks for it, and the preflight warns. |
| **0.1.11** | **Silo's database volume survived a reinstall.** PostgreSQL only applies `POSTGRES_PASSWORD` when it creates its database; on an already populated volume it ignores it silently. Reinstalling generated a new password, the volume kept the old one, and Silo restarted in a loop on "password authentication failed". The check only looked at disk. |
| **0.1.11** | **PlugArr promised a `.gitignore` it did not write.** The report and the access page announced that the credentials were "already in .gitignore"; no file was ever written. It is now. |
| **0.1.11** | **The WireGuard private key was written in cleartext in `docker-compose.yml`**, the only secret escaping the protected `.env`. It now goes through the `.env` like the others. |
| **0.1.11** | **The closing advice mentioned Prowlarr even when absent.** "Add your indexers in Prowlarr, they will flow down to Sonarr and Radarr" was displayed after a Silo-only installation, where none of the three applications existed. It now depends on what is installed. |
| **0.1.11** | Silo's database went through a mount onto the Windows disk: its first-start migrations took **49 minutes** instead of 5 seconds, and the installation gave up after 300 s while PostgreSQL was working perfectly. A Docker volume fixes both. Along the way, `config/silo-redis` stayed empty next to the `config/silo/redis` that Docker was creating itself. |
| **0.1.10** | **0.1.8 and 0.1.9 were uninstallable**: the VPN countries file made it neither into the executable nor into the package, and the wizard died on the VPN screen. A test now compares the real non-Python files against both packaging declarations, and the exe check walks through the wizard instead of just opening it. |
| **0.1.9** | The console starts on its own, on the host, and protects itself with a password. A cookie containing an accented character killed the request without authentication. |
| **0.1.8** | API key rotation, adding a service from the admin page, and a clickable VPN geographic filter. The same defect found three times: a service keeping the old secret with nothing saying so — autobrr, then Prowlarr's Application entry. |
| **0.1.7** | Recyclarr silently applied no profile at all as soon as a service ended up with two configuration files. Password rotation from the admin page. autobrr kept a download client's old password. |
| **0.1.6** | Three wizard crashes: a second indexer selected (`DuplicateIds`), an indexer error message containing an opening bracket, and fields becoming unreachable in a short window. An indexer's key no longer leaks to the screen or the log. |
| **0.1.5** | The VPN and the machine's address enter the wizard. Jellyfin kept an empty index: nothing triggered a scan after the libraries were created. A step that crashes no longer takes the whole wiring down with it. |
| **0.1.4** | Username of your choice, admin page reachable. |
| **0.1.3** | Explicit choice on an existing configuration, access page opened automatically. |

The full detail is in the [release notes](https://github.com/yannickuhrig1/plugarr/releases).
