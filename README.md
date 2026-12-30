# KoningKoffie's appstore ☕

### Meuk voor Umbrel. A personal app store with an unnecessarily official name.

I wanted to make a resume. Naturally, I started by maintaining an app store.

**KoningKoffie** is a small community app store for [Umbrel](https://umbrel.com), containing things I wanted to run on my own hardware. The target audience is mostly me, but you're welcome to join the stakeholder meeting. Bring coffee. There is no agenda.

## The extensive catalogue

### Reactive Resume

Build a resume, pick a template, and export it as a PDF. Your accounts, resumes, and uploads stay on your Umbrel.

Finally, a way to tell employers you're good at prioritising without mentioning the infrastructure project you started to format your work history.

### Tdarr

Automate media transcoding and library health checks with configurable plugins and flows. Includes a server and a worker node, with Intel GPU support for Umbrel Home.

Because buying more storage would have been too straightforward.

### Checkmate

Monitor uptime, response times, and incidents for your websites and services. Includes Docker container monitoring and Capture for keeping an eye on your Umbrel's hardware.

An application that tells you when the other applications have stopped being applications. We have achieved management.

### Keystone

Add local AI search to UniFi Protect through a virtual AI Key, with optional AI Port, face and plate recognition, and speech features. Built for Intel Umbrel Home, with guided network setup in your browser.

For when remembering which camera saw something has become a task for another computer.

### Scrypted

Connect IP cameras and doorbells to Apple Home, Google Home or Alexa. Install the plugin for your camera brand, then choose where to watch the live feed.

The doorbell now rings on six devices. The parcel is still at the neighbour's.

### SolidPing Agent

Run SolidPing checks inside your home network. Monitor Docker, check internal services and see the connection status from Umbrel. Your existing SolidPing server handles alerts and history.

The one part of the monitoring department that needs to be in the office.

### Packaged versions

Each app's `umbrel-app.yml` records its packaged version.

| App | Version |
|---|---|
| Reactive Resume | [6.1.4](https://github.com/reactive-resume/reactive-resume/releases/tag/v6.1.4) |
| Tdarr | [3.14.00](https://github.com/HaveAGitGat/Tdarr/releases/tag/3.14.00) |
| Checkmate | [4.4.0](https://github.com/bluewave-labs/Checkmate/releases/tag/v4.4.0) |
| Capture (included with Checkmate) | [2.1.1](https://github.com/bluewave-labs/capture/releases/tag/v2.1.1) |
| Keystone | [0.1.15](https://github.com/seeARMS/keystone/releases/tag/v0.1.15) |
| Scrypted | [0.150.0](https://github.com/koush/scrypted/tree/v0.150.0) |
| SolidPing Agent | [0.80.0](https://github.com/solidping/solidping/releases/tag/v0.80.0) |

## Getting started

Add this repository to your community app stores in Umbrel:

```text
https://github.com/cschriel/Meuk-voor-Umbrel
```

Open **Koning Koffie** in the app store, choose an app, and install it. Open the installed app through Umbrel to get started.

The procurement process is now complete. Please file your imaginary receipt.

## A few useful setup notes

### Reactive Resume

- By default, register and sign in at `http://<Umbrel-IPv4>:3067`.
- If you use a reverse proxy, open the app's Umbrel settings under **Advanced → Environment variables**. Set `APP_URL` to the exact address you use, such as `https://resume.example.com`. Include any nonstandard port and omit the path. If the setting isn't listed, add it under **Custom variables** for the `server` service. Select **Apply and restart** and use that address for registration and sign-in. A different address can cause **Invalid Origin**.
- Email delivery and password recovery by email need additional SMTP configuration. For the AI assistant, connect your own provider in Reactive Resume under **Settings → AI**.

### Tdarr

- Add a library with a source folder under `/media`, which maps to Umbrel's shared downloads folder.
- Set the transcode cache to `/temp` and leave enough free disk space for it.
- Review your plugins or flow before starting: Tdarr can replace original media files. Enthusiasm is not a backup strategy.
- For Intel hardware encoding, choose a Quick Sync (QSV) or VAAPI plugin or flow. This package requires a host with `/dev/dri`; other hardware and external nodes need additional configuration.

Before updating Tdarr, pause processing and let active jobs finish, then stop the app through Umbrel and back up its `app-data/koningkoffie-tdarr/data` directory. After upgrading, confirm the **Umbrel** node connects and test a copied media file with your CPU/GPU plugins or flows before resuming normal processing. To roll back, restore the pre-upgrade data together with the previous package/image. Updates from 2.x to the current 3.x release cross a major version; do not assume data written by 3.x can be opened by 2.x. Access continues through Umbrel's login, with Tdarr's own authentication explicitly disabled for the internal node.

Tdarr 3.14.00 improves web interface loading times and masks more credentials in logs, reports and MCP responses. Check the new **Secret** switch on global and library variables that contain credentials.

If upgrading from before 3.13.00, review custom plugins and scripts first. Version 3.13.00 updated the plugin Node.js runtime to 24.22.3, changed some ExifTool GPS/time-zone metadata and removed npm, pip and unused build tools from the container. Optional MCP support is available through **Tools → MCP**. See the [release notes](https://tdarr.io/download/#release-notes).

### Checkmate

Create your administrator account on first launch. Use your Umbrel's local IPv4 address on port `52345`, and add monitors using addresses your Umbrel can reach.

For **Docker container monitoring**, add a Docker monitor with this host URL:

```text
unix:///var/run/docker.sock
```

For **hardware monitoring**, add a monitor in **Infrastructure** named **Umbrel**:

- **Capture endpoint:** `http://UMBREL-IP:59232/api/v1/metrics` — replace `UMBREL-IP` with your Umbrel's local IPv4 address.
- **Authorization secret:** the app password shown by Umbrel for Checkmate, without a `Bearer` prefix. This is the hardware monitoring key; your Checkmate login is the account you create yourself.

Email notifications need SMTP settings. Public status pages are visible to anyone who can reach the app on your network.

This package requires an x86-64 CPU with AVX or an ARMv8.2-A or newer CPU. Raspberry Pi 4 is not supported.

For diagnostics and backup or restore instructions, see the [Checkmate operations guide](koningkoffie-checkmate/OPERATIONS.md).

If you installed package `4.4.0`, update to `4.4.0.1` or later. The original package used an image built from Checkmate 4.3.0. The corrected image includes monitor groups.

When upgrading from Checkmate 4.1.x, back up first. The 4.2 series builds daily history summaries on first startup and applies your check-retention setting to old geo checks. Version 4.2.1 fixes Capture authentication for infrastructure monitors; no Capture settings change is needed. See the [4.2.0 migration notes](https://github.com/bluewave-labs/Checkmate/releases/tag/v4.2.0) and [4.2.1 fixes](https://github.com/bluewave-labs/Checkmate/releases/tag/v4.2.1).

### Keystone

- Requires Intel x86-64 Umbrel Home with umbrelOS 2.0.1 or later, UniFi Protect 7.3+ on the same VLAN, and a dedicated unused LAN IP. The Intel image does not support ARM devices.
- Open Keystone through Umbrel, enter Protect's address and the reserved Keystone IP, save, then restart the app through Umbrel. Keep **Require Umbrel login** enabled.
- Adopt the virtual AI Key in Protect and enable Basic Understanding for your cameras. Local Find Anything is enabled; optional recognition, AI Port, speech and event descriptions start disabled.
- Feature switches and tuning are available in **App Settings → Advanced → Environment Variables**. Credentials and additional options belong in the persistent configuration file.
- Before upgrading, stop the app and back up its complete data directory and Umbrel settings. Existing devices rejected by Protect 7.4.118+ need the [adoption migration](koningkoffie-keystone/README.md#protect-74118-adoption-migration), preserving TLS pins. Afterwards, verify adoption, Find Anything and any optional features you use.

Keystone is an unofficial community project, unaffiliated with Ubiquiti. This package has local configuration and setup tests; the 0.1.15 upgrade still needs testing on physical Umbrel hardware. See the [Keystone guide](koningkoffie-keystone/README.md) for network setup, model choices, backup and recovery, and the [acceptance checklist](koningkoffie-keystone/ACCEPTANCE.md) for on-device checks.

### Scrypted

- Open Scrypted from your Umbrel dashboard on a trusted LAN and create the administrator account immediately. On umbrelOS with local HTTPS, the default address is `https://umbrel.local:11080/`. Scrypted uses its own login. Umbrel handles TLS and forwards HTTP to Scrypted on port `11080`.
- If the first release opened a blank page, update to package `0.150.0.1` or later and reopen from the dashboard. Replace old bookmarks. The server and data directory are unchanged.
- Host networking lets cameras and smart home devices reach Scrypted directly. Keep TCP ports `10443` (Scrypted's native HTTPS), `11080` (console) and `10081` (debug) free and local. Use HTTPS for sign-in. Plugins can open additional ports.
- Install a camera plugin and check live video. If discovery picks the wrong address, set **Scrypted Server Address** to Umbrel's LAN IP. For pairing issues, see [HomeKit troubleshooting](https://docs.scrypted.app/homekit-troubleshooting.html). This package leaves Umbrel's mDNS service alone.
- The full image supports amd64 and arm64. GPU and USB passthrough are disabled. The optional paid NVR needs separate recording storage.

**Moving from Denny's store?** In the old Scrypted console, choose **Settings → Backup**, save the file securely, then stop the old app before installing this one. The two apps use different data directories and both need port `11080`. Choose **Settings → Restore** in the new console, check the server address and test your cameras before removing the old app. [Scrypted backups](https://docs.scrypted.app/maintenance/migration.html) exclude NVR recordings.

**Updating the store package.** In GitHub, choose **Actions → Update Scrypted → Run workflow** on `master`. The manual workflow checks the stable server and Docker tags, tests the container, then publishes the new version to this store. To check locally without writing files, run `python3 .github/scripts/update_scrypted.py --dry-run`. There is no scheduled Scrypted update or Watchtower container.

**Updating your installation.** Back up Scrypted, then apply the update in Umbrel. Verify sign-in, live video and any paired devices afterwards. For a full rollback, stop the app and save `app-data/koningkoffie-scrypted/data` before updating. Restore that copy with the matching old package if needed.

### SolidPing Agent

On umbrelOS 2.0 or later, create a private location in SolidPing. Open **App Settings → Advanced → Environment Variables** in Umbrel and save the one-time token in `SP_AGENT_ENROLLMENT_TOKEN`. Set `SP_AGENT_SERVER_URL` first if you run your own HTTPS server. Remove the token once connected. Keep **Require Umbrel login** enabled.

New agents need explicit permission for LAN checks. Set `SP_AGENT_ALLOWED_NETWORKS` to the networks you want to monitor. See [network access](koningkoffie-solidping-agent/README.md#network-access) for examples and the migration timeline.

Use `unix:///var/run/docker.sock` for Docker checks on that private location. The agent has access to a filtered proxy. Docker discovery works independently of [optional LAN discovery](koningkoffie-solidping-agent/README.md#optional-lan-discovery), which defaults to off. Read the [agent guide](koningkoffie-solidping-agent/README.md) for permissions, enrollment, recovery and on-device tests. This package still needs verification on Umbrel hardware.

## Support

There is no support department. There is a person with a browser, several open tabs, and a growing suspicion that this could have been simpler.

If something breaks, [open an issue](https://github.com/cschriel/Meuk-voor-Umbrel/issues). Include what you were trying to do, what happened, and any useful error messages. This converts the problem into a problem with a number, which is at least administratively satisfying.

## Contributing

Found something worth fixing? Pull requests are welcome.

Found a way to turn this into a subscription platform? Please close the tab.

## Credit where it's due

The actual applications are built by the people behind [Reactive Resume](https://github.com/reactive-resume/reactive-resume), [Tdarr](https://tdarr.io), [Checkmate](https://github.com/bluewave-labs/Checkmate), [Capture](https://github.com/bluewave-labs/capture), [Keystone](https://github.com/seeARMS/keystone), [Scrypted](https://github.com/koush/scrypted) and [SolidPing](https://github.com/solidping/solidping). Thanks to [Denny's Scrypted package](https://github.com/dennysubke/dennys-umbrel-app-store/tree/master/denny-scrypted) for the Umbrel example. [Umbrel](https://umbrel.com) provides the platform.

I provide the packaging, the coffee, and another place for a configuration error to occur.

---

Built for personal use. Documented with disproportionate confidence.
