# Physical Umbrel acceptance checklist

Status: **NOT RUN**. This checklist must be completed on the actual Intel N150 Umbrel before production acceptance. It is not executed by CI. Host access, deployment, network creation, reboot, optional feature activation and restore operations each require the operator's authorization. Use a maintenance window appropriate to the shared server, particularly for reboot and recovery.

## Record the environment

- Date, package version/digest and reviewed store commit.
- umbrelOS version (target 2.0.1), kernel, Docker Engine and Compose versions.
- Actual GPU PCI ID, kernel driver, firmware status and render/card node names/GIDs.
- Installed OpenVINO/ONNX Runtime/compute-runtime/media-driver/FFmpeg versions from the container.
- Protect/UniFi OS version, camera models/count and enabled camera features.
- Baseline memory/CPU usage, a representative Jellyfin transcode and existing Zoraxy route results.
- Actual network values in private notes, not in this repository. Confirm the Keystone IP is unused and excluded from DHCP allocation.

## Run and record every result

| # | Test | Required evidence | Result |
|---|---|---|---|
| 1 | Install directly from the community store without preparation | Setup page opens before configuration; no LAN network or database created yet; no changed existing networks/interfaces/firewall; image digest and amd64 verified | Not run |
| 2 | Save network settings in the browser, restart from Umbrel and allow initialization | App-owned macvlan is created with the selected IP; PostgreSQL and Keystone run under separate non-root UIDs; container healthy after models finish; no restart loop; data stays within the configured data root | Not run |
| 3 | Open from Umbrel over HTTP and HTTPS | Dashboard loads from home screen; unauthenticated browser must authenticate; no API whitelist; `Require Umbrel login` remains on | Not run |
| 4 | Verify isolation and first-run settings | LAN-IP:8088 is not listening; an unrelated Docker client's internal-IP:8088 request is rejected (except upstream `/healthz`); gateway reaches setup and setup reaches the upstream dashboard; configure a harmless declared feature setting and confirm it persists | Not run |
| 5 | Discover virtual AI Key | Protect sees the correct fixed LAN IP through UDP discovery; no internal Docker IP advertised | Not run |
| 6 | Adopt AI Key | Same device becomes adopted; management/certificate mechanisms remain enabled; record MAC and public certificate fingerprint without printing credentials | Not run |
| 7 | Find Anything | Trigger new known camera events and retrieve them with relevant text/image search; verify database TLS and password sync separately from adoption; unrelated LAN client cannot authenticate to PostgreSQL | Not run |
| 8 | Prove inference and decode acceleration separately | Run packaged doctor with real service groups; loaded CLIP uses OpenVINO GPU during actual search/indexing; optional AI Port test camera reports active VA-API decode; correlate GPU engines where tools already exist | Not run |
| 9 | Check Jellyfin under concurrent load | Representative playback/transcode completes without new failures; record latency/resource comparison | Not run |
| 10 | Check Zoraxy | Existing HTTP/HTTPS routes still work; host ports unchanged | Not run |
| 11 | Stop/start/restart Keystone through Umbrel | Both child processes shut down within grace period; PostgreSQL recovers cleanly; no abandoned containers | Not run |
| 12 | Confirm adoption persistence | Same virtual MAC, certificates and adoption state; Find Anything works without re-adoption; configuration/model caches retained | Not run |
| 13 | Reboot Umbrel in an approved window | Dedicated network is recreated automatically as needed; auto-start enabled; LAN IP unchanged; other apps recover normally | Not run |
| 14 | Verify automatic recovery | Dashboard, adopted device and search return; review startup logs/health and GPU providers after reboot | Not run |
| 15 | Exercise an actual Umbrel update | Save pre-update cold backup and package; update through Umbrel using reviewed package/version; no ad-hoc image pull/recreation | Not run |
| 16 | Confirm update persistence | Same adoption identity, pins, config bytes/secrets, database contents, optional settings and model caches; no re-adoption | Not run |
| 17 | Optional Home Assistant test | Explicitly enable caption processing and one notification transport; verify HA trace/payload, secret handling and appropriate transport encryption; return optional features to requested defaults | Not run |
| 18 | Back up and restore | With approved downtime and no duplicate identity running, restore a cold backup with its matching package; verify original MAC/adoption/search and settings; preserve numeric database ownership | Not run |

A machine reboot is not a Keystone-only action: it interrupts other applications. Do not run that test until authorized. Do not enable face downloads without resolving model rights. Decoding cannot be claimed tested merely because inference works or a capability probe is positive.

## Failure and recovery cases

Perform these against a disposable test copy of data, not the only production database:

- Missing or invalid network settings open the setup page, without executing JSON values as shell commands; saving and restarting creates the app-owned network.
- A wrong LAN route or missing bridge cannot expose the dashboard on the LAN address.
- Invalid YAML or a writable path outside `/data` leaves the container idle/unhealthy and stoppable.
- Incomplete PostgreSQL initialization, a non-17 database or corrupt saved identity is refused without automatic deletion, migration or identity regeneration.
- Rootless service diagnostics agree with actual GPU permissions. CPU fallback works when acceleration is explicitly disabled.
- A restore preserves `network.json` and Umbrel environment settings. Normal stop/update still works after restoration.
- After a stopped-app cold backup, restore succeeds. Do not present a backup file's existence as proof of recoverability.
- Uninstall only a disposable or intentionally retired installation. Confirm data removal behavior, automatic app-owned network removal; legacy external networks must remain untouched.

Record failures and exact observed behavior. Umbrel reporting `ready`, Docker reporting `healthy`, an image pull or a login page alone is insufficient to pass this checklist. Do not mark “production accepted” while any applicable row remains untested.

Additional setup checks: reject host/occupied/DHCP addresses appropriately (availability requires operator confirmation); save a correction and restart; verify selected IP and adoption state after reboot/update; verify moved app storage; ensure login and CSRF protections remain effective.

For 0.1.7.2: record the managed LAN MAC before/after restart, update and reboot; it must remain fixed for the same static IP. On a disposable test instance, make the configured controller unavailable and verify that connection attempts retry without container/PostgreSQL churn, the setup page reports current startup results, Stop works promptly and recovery starts upstream once control TLS is reachable. Check whether any additional UniFi client entries correspond to actual concurrent devices or retained history before declaring an IP conflict resolved.

For 0.1.7.3: click Compare Docker networks on the configured setup page. Record bridge and LAN results with their timestamps. Confirm targets match the active controller, setup remains gateway-protected, settings stay unchanged, and source-specific filtering is not misreported as a proven Docker fault.


For 0.1.7.4: verify the expanded native Umbrel environment settings appear after updating. Enable faces and face-model downloads only with appropriate model rights, save, and confirm the restart applies both values. Verify model loading and camera recognition separately. Exercise one other optional feature, restore its default, and confirm its prior YAML value is used again. Check that network/adoption state and previously saved settings survive the update. Keep heavy optional features disabled unless needed.

For 0.1.9: take a complete cold backup and save the prior package/settings before upgrading from 0.1.7.x. Verify bundled PostgreSQL 17 starts with the existing data, Protect retains the same adopted identity, Find Anything returns results and all previously enabled features still work. Confirm the `/metrics` dashboard route remains behind the same gateway and peer restrictions. If AI Port is enabled, verify snapshots, tracking and recovery after a camera restart. Optional YuNet/SFace model selection requires a separate recognition check; do not infer recognition quality from configuration tests.

For 0.1.10: take a complete cold backup and save the 0.1.9 package/settings before upgrading. Verify PostgreSQL starts with existing data after the runtime-role changes, Protect retains its adopted identity, and Find Anything and all enabled features work. If AI Port is enabled, verify live view, snapshots and reconnects with the shared RTSP session. If plate recognition is enabled, verify stationary-plate suppression (default one hour; `lpr.stationary_cooldown_seconds: 0` disables it). Check state ownership and face-cache access after restart. Optional LAION embeddings and caption filters require separate acceptance if explicitly configured. These checks have not been run on physical hardware.

For 0.1.11: take a complete cold backup and save the 0.1.10 package/settings before upgrading. Verify PostgreSQL starts with existing data, Protect retains its adopted identity, and Find Anything and all enabled features work. Review any existing `controller.trusted_peers` entries because YAML peers now also apply to PostgreSQL. If AI Port is enabled, verify detection timestamps, reconnects and main/Medium/Low live views; ONVIF substreams use a second RTSP session, which can be disabled with `aiport.substream_discovery: false` for cameras with session limits. If historical backfill is enabled, verify live jobs continue and review the new default queue limit of 50. If plate recognition is enabled, check stationary-plate suppression across noisy reads. Optional translated search and OpenVINO captions require separate acceptance if explicitly configured, including model persistence and resource use. These checks have not been run on physical hardware.

For 0.1.13: take a complete cold backup and save the 0.1.11 package/settings before upgrading. Verify PostgreSQL, adoption identity, Find Anything and enabled features with existing data. Verify Intel inference startup memory and VA-API decode/transcoding separately, including any saved CPU/GPU workarounds. If AI Port is enabled, allow about two minutes for Protect to release the old stream on the first upgrade, then check reconnect recovery, detection timestamps under load and face alarms. Optional ONVIF/Scrypted motion events, wildlife crops, remote plate reading, transcription windows and Russian search require separate acceptance only when explicitly configured. Confirm additional inference load and any remote endpoint use before relying on those features. These checks have not been run on physical hardware.

For 0.1.14: take a complete cold backup and save the 0.1.13 package/settings. On Protect below 7.4.118, verify existing adopted identities remain unchanged. On Protect 7.4.118+, verify fresh adoption uses a Ubiquiti-OUI identity; for a refused older identity, test the documented stopped-app maintenance reset preview and reset with `--keep-tls-pins`, re-adoption, AI Port camera pairing and old-card removal. Verify controller pins, search data, face gallery and models survive; the managed macvlan MAC must remain fixed. Check VA-API fallback, live stream timing/resolution changes, optional face scans, thumbnail priorities and notification consumers. Physical acceptance has not been run.

For 0.1.15, save a cold backup and the 0.1.14 package and settings. Verify adoption, search, camera settings and existing models after updating. With AI Port enabled, test video recovery during a video stall with uninterrupted audio and check repeated alerts. If used, verify motion captions, per-camera overrides and Intel GPU transcription with a local Whisper export. Physical acceptance has not been run.
