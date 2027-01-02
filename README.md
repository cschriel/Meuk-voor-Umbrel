# KoningKoffie's appstore ☕

### Meuk voor Umbrel. Yet another app store, run by a person who really should have finished his résumé.

I wanted to make a résumé. Naturally, I started maintaining an app store.

This is my personal, unofficial community app store for [Umbrel](https://umbrel.com). It contains applications I wanted to run on my own hardware, packaged so that installing them is slightly less of an adventure than doing everything by hand.

The repository is publicly readable, but it is a personal hobby project. There is no company, no support contract, no roadmap committee and, regrettably, no budget for a coffee machine.

## What's in the box?

| Application | What it does |
|---|---|
| Reactive Resume | Create, manage and export professional résumés on your own server. |
| Tdarr | Automate media transcoding and library health checks, including Intel hardware acceleration. |
| Checkmate | Monitor services, uptime, response times and Docker containers. Includes Capture for hardware metrics. |
| Keystone | Add local AI-powered search to UniFi Protect using a virtual AI Key. |
| Scrypted | Bring compatible cameras and doorbells into Apple Home, Google Home or Alexa. |
| SolidPing Agent | Run private network and Docker checks for an existing SolidPing account or server. |

### Reactive Resume

The application that started this entirely unnecessary adventure. Create a résumé, select a template and export to PDF. Your accounts, résumés and uploads are stored on your Umbrel. Optional AI functionality requires your own provider.

Finally, a way to demonstrate excellent prioritisation skills without explaining how the résumé project became an infrastructure project.

### Tdarr

A fully configurable transcoding and media-health-checking system, with a server and an internal worker named Umbrel. Intel Quick Sync or VAAPI can help reduce your media library's storage requirements.

Because buying a bigger hard drive would have been suspiciously straightforward.

### Checkmate

Monitor uptime, response times and incidents, with dashboards, notifications and status pages. A filtered Docker interface allows container monitoring, while Capture supplies host CPU, memory, disk and network metrics.

An application that tells you when the other applications have stopped being applications. We have achieved management.

### Keystone

A virtual AI Key for UniFi Protect, with local search and optional AI Port, face recognition, licence plate recognition and speech features. This package is intended for Intel Umbrel Home. Optional recognition features start disabled.

For when remembering which camera saw something has become an unreasonable expectation of the person who owns the cameras.

### Scrypted

Connect cameras and doorbells from different manufacturers to your smart home. Install the appropriate plugins, verify your streams and pair your chosen ecosystem.

The doorbell now rings on six devices. The parcel is still at the neighbour's.

### SolidPing Agent

A private monitoring agent for an existing SolidPing installation. It runs checks from inside your network and discovers Docker containers through a filtered proxy. Your SolidPing server keeps the dashboards, alerts and history.

The one member of the monitoring department that actually needs to be in the office.

## Versions

The table shows upstream application versions included in the store. A package may have an additional Umbrel-specific revision; its exact package version is recorded in its `umbrel-app.yml`. Capture is bundled with Checkmate, not a separate app.

| App | Version |
|---|---|
| Reactive Resume | [6.1.4](https://github.com/reactive-resume/reactive-resume/releases/tag/v6.1.4) |
| Tdarr | [3.14.00](https://github.com/HaveAGitGat/Tdarr/releases/tag/3.14.00) |
| Checkmate | [4.4.0](https://github.com/bluewave-labs/Checkmate/releases/tag/v4.4.0) |
| Capture (included with Checkmate) | [2.1.1](https://github.com/bluewave-labs/capture/releases/tag/v2.1.1) |
| Keystone | [0.1.16](https://github.com/seeARMS/keystone/releases/tag/v0.1.16) |
| Scrypted | [0.150.0](https://github.com/koush/scrypted/tree/v0.150.0) |
| SolidPing Agent | [0.81.0](https://github.com/solidping/solidping/releases/tag/v0.81.0) |

## Installation

1. Open the App Store on your Umbrel.
2. Add this URL as a community app store:

   ```text
   https://github.com/cschriel/Meuk-voor-Umbrel
   ```

3. Open **Koning Koffie**, choose an app and install it.
4. Launch the app through your Umbrel dashboard and follow its setup instructions.

Congratulations. You have completed the procurement process without a single meeting.

## Compatibility and setup

These packages are not universally compatible with every Umbrel device. Read the requirements below before installing, especially for applications that use hardware acceleration, host networking or access to local devices.

### Reactive Resume

- Register and sign in using `http://<Umbrel-IPv4>:3067` by default.
- For a reverse proxy or custom domain, set `APP_URL` in Umbrel's **Advanced → Environment variables** to the exact browser origin, without a path. Include a nonstandard port if needed. If necessary add it under **Custom variables** for the `server` service. Apply and restart, then use that same address to sign in. Otherwise you may receive **Invalid Origin**, a surprisingly accurate description of this project.
- Configure SMTP if you need email delivery or password recovery. Connect your own AI provider under **Settings → AI**.

### Tdarr

- Add a library under `/media` (Umbrel's shared downloads) and use `/temp` as the transcode cache. Keep sufficient free space.
- The package requires `/dev/dri`. For Intel hardware encoding, select QSV or VAAPI in the appropriate plugin or flow. External nodes require additional setup.
- **Tdarr can replace your original media files.** Test your configuration on a copy before processing the library. Enthusiasm is not a backup strategy.
- Before an upgrade, pause processing, let jobs finish, stop the app and back up `app-data/koningkoffie-tdarr/data`. Test the internal Umbrel node and a copied media file afterwards. Restore the matching old package and pre-upgrade data if rolling back. In particular, do not assume 3.x data works with 2.x.
- Review custom plugins when crossing the 3.13.00 upgrade (Node.js 24 runtime and removed build tools), and use the Secret flag for sensitive variables introduced in 3.14.00. See [Tdarr release notes](https://tdarr.io/download/#release-notes). Tdarr's internal authentication is disabled for its worker; access is through Umbrel's login.

### Checkmate

- Create an administrator account on first launch at your Umbrel's local IPv4 address, port `52345`.
- For Docker monitoring, use `unix:///var/run/docker.sock`. The filtered local socket permits container monitoring and bounded logs, not Docker mutations or arbitrary file reads.
- For hardware monitoring, create an **Infrastructure** monitor named **Umbrel**, with Capture endpoint `http://UMBREL-IP:59232/api/v1/metrics`. Replace the placeholder with your Umbrel IP. Use the app password shown by Umbrel as the authorization secret (no Bearer prefix). It is not your Checkmate login.
- Requires x86-64 with AVX or ARMv8.2-A or newer. Raspberry Pi 4 is not supported. S.M.A.R.T. collection is not included; temperature availability depends on the hardware.
- SMTP is needed for email notifications. Public status pages are visible to anyone who can reach the app.
- If you installed package `4.4.0`, upgrade to `4.4.0.1` or later for the corrected image. Back up before migrating from 4.1.x; 4.2 introduces daily history summaries and old geo-check retention changes. See the [4.2.0 migration notes](https://github.com/bluewave-labs/Checkmate/releases/tag/v4.2.0), [4.2.1 fixes](https://github.com/bluewave-labs/Checkmate/releases/tag/v4.2.1) and the [operations guide](koningkoffie-checkmate/OPERATIONS.md).

### Keystone

- Requires Intel x86-64 Umbrel Home, umbrelOS 2.0.1 or later, UniFi Protect 7.3+ on the same VLAN and a dedicated unused LAN IP. ARM hardware is not supported.
- Open the app, enter the Protect address and reserved Keystone IP, save and restart through Umbrel. Keep **Require Umbrel login** enabled. Adopt the virtual AI Key in Protect and enable Basic Understanding on the intended cameras.
- Local Find Anything is enabled; optional recognition, AI Port, speech and event descriptions start disabled. Feature switches are in **App Settings → Advanced → Environment Variables**; credentials and additional options belong in the persistent configuration file. Use recognition only where you have the appropriate model rights and permission.
- Stop and back up the complete data directory and Umbrel settings before upgrading. Existing devices rejected by Protect 7.4.118+ need the [adoption migration](koningkoffie-keystone/README.md#protect-74118-adoption-migration), preserving TLS pins. Verify adoption and search afterwards.
- Keystone is an independent community project, not affiliated with Ubiquiti. Package 0.1.16 has local setup tests but still requires physical Umbrel hardware verification. See the [setup guide](koningkoffie-keystone/README.md) and [acceptance checklist](koningkoffie-keystone/ACCEPTANCE.md).

### Scrypted

- Open Scrypted on a trusted LAN and create its administrator account immediately. The default local HTTPS address is `https://umbrel.local:11080/` on umbrelOS with local HTTPS.
- Scrypted handles its own login, while Umbrel terminates TLS on the console. Keep ports `10443`, `11080` and `10081` free and local. Do not forward them to the internet. Host networking is used for discovery; plugins may open additional ports.
- Install a camera plugin and verify the live stream. If discovery selects the wrong address, configure **Scrypted Server Address** to your Umbrel's LAN IP. See [HomeKit troubleshooting](https://docs.scrypted.app/homekit-troubleshooting.html).
- The full image supports amd64 and arm64. GPU/USB passthrough is disabled. Optional paid NVR functionality needs separate recording storage.
- If you encountered the original blank console, update to package `0.150.0.1` or later and reopen from the dashboard.
- Moving from Denny's store? Back up from **Settings → Backup**, stop the old app before installing this one (both need port 11080), then restore from **Settings → Restore**. Test before removing the old app. [Scrypted backups](https://docs.scrypted.app/maintenance/migration.html) do not include NVR recordings.
- Before updating, save the app's backup and stop it for a copy of `app-data/koningkoffie-scrypted/data`. After updating verify login, live feeds and paired devices; restore matching old data and package if necessary.
- Maintainers can run **Actions → Update Scrypted → Run workflow** on `master`, or check locally with `python3 .github/scripts/update_scrypted.py --dry-run`. There is no Watchtower container or scheduled Scrypted workflow in the repository.

### SolidPing Agent

- Requires umbrelOS 2.0+. Create a private location in SolidPing and enter the one-time token as `SP_AGENT_ENROLLMENT_TOKEN` under **App Settings → Advanced → Environment Variables**. If self-hosting SolidPing, set `SP_AGENT_SERVER_URL` to your trusted HTTPS server first. Remove the token once the agent is connected. Keep **Require Umbrel login** enabled.
- New agents need explicit LAN permissions via `SP_AGENT_ALLOWED_NETWORKS`. Allow only networks you administer. LAN discovery is disabled by default; Docker discovery works independently. Use `unix:///var/run/docker.sock` for Docker checks on that private location.
- The proxy filters sensitive container information and blocks Docker control operations. Only enroll with an organization you trust to check your network.
- See the [agent guide](koningkoffie-solidping-agent/README.md) for [network access](koningkoffie-solidping-agent/README.md#network-access), [optional discovery](koningkoffie-solidping-agent/README.md#optional-lan-discovery), enrollment and recovery. Hardware verification is still pending.

## Updates, testing and backups

I try to keep the packages current and use automated checks to catch packaging regressions before merging changes. Passing tests is not the same as running every app on every conceivable combination of hardware, network and optimism.

Package updates are published here; you decide when to install an update on your Umbrel. Read the relevant release notes, back up persistent data and check your installation afterwards. A rollback may require both the earlier package and its matching data backup.

This store does not silently upgrade your running apps. It also does not magically repair incorrect network settings, restore files you deleted, or remove the consequences of clicking **Yes** before reading the question.

## Warranty, support and other imaginary departments

**Warranty: up to the front door.** Unfortunately, this is a download, so there isn't even a front door.

This is an unofficial personal hobby project, provided as-is, with no guarantees of availability, compatibility, security, performance or fitness for your particular purpose. Use it at your own risk, keep backups and don't make it responsible for anything you cannot afford to lose. Nothing here changes the licences or terms of the upstream software.

There is no SLA. There is no 24/7 helpdesk. There is, however, a person with a browser, a limited quantity of free time and an increasingly questionable relationship with coffee.

If you find a problem with the packaging, [open an issue](https://github.com/cschriel/Meuk-voor-Umbrel/issues). Include the app and package version, your Umbrel model and OS version, what you expected, what happened and relevant logs with secrets removed. For application bugs unrelated to the package, use the relevant upstream project's issue tracker.

Useful pull requests are welcome. If your proposed improvement involves a pricing page, an enterprise sales team or a mandatory monthly stakeholder meeting, please reconsider your life choices.

## Credit where it's due

The actual applications are built by [Reactive Resume](https://github.com/reactive-resume/reactive-resume), [Tdarr](https://tdarr.io), [Checkmate](https://github.com/bluewave-labs/Checkmate), [Capture](https://github.com/bluewave-labs/capture), [Keystone](https://github.com/seeARMS/keystone), [Scrypted](https://github.com/koush/scrypted) and [SolidPing](https://github.com/solidping/solidping). [Denny's Scrypted package](https://github.com/dennysubke/dennys-umbrel-app-store/tree/master/denny-scrypted) provided a helpful example, and [Umbrel](https://umbrel.com) provides the platform.

They build the applications. I package them, document them and occasionally introduce a new opportunity for a configuration error.

---

Built for personal use. Maintained voluntarily. Documented with disproportionate confidence. ☕
