# Keystone for Umbrel

Unlock local AI for UniFi Protect. This community package runs Keystone's virtual AI Key, local Find Anything search and optional AI Port on an Intel Umbrel Home.

**Install from the store, complete setup in your browser, then restart the app from Umbrel. No SSH or manual host network preparation is required.** Target: umbrelOS **2.0.1**, Linux amd64, Intel **N150 / Twin Lake**, 16 GB RAM, wired Ethernet and Protect on the same VLAN. Do not install this Intel image on ARM. Upstream requires Protect 7.3+; the installed Protect/camera versions still need acceptance testing.

**Validation status:** configuration, package and source-level tests have been run locally. Installation, browser access, adoption, Intel acceleration, reboot, upgrade and recovery have **not** been tested on a physical Umbrel. Follow [ACCEPTANCE.md](ACCEPTANCE.md) before relying on this package. This is not a claim of production runtime certification.

Keystone is an unofficial community project, not affiliated with, endorsed by or sponsored by Ubiquiti. Upstream: [seeARMS/keystone](https://github.com/seeARMS/keystone), [website](https://keystone.armstr.ng/). Code and the included 256×256 SVG mark come from release 0.1.16 under Apache-2.0; see [LICENSE.upstream](LICENSE.upstream) and [NOTICE.upstream](NOTICE.upstream). The manifest uses the version-pinned upstream icon URL, matching this store's existing convention.

## Architecture

Package revision **0.1.16** reuses the official upstream image for two containers: `server` runs Keystone and PostgreSQL 17/pgvector with the upstream supervisor; `setup` runs a small setup page and dashboard proxy using Python/aiohttp already present in that image. No custom image is built:

```text
ghcr.io/seearms/keystone-aio:0.1.16-intel@sha256:ebfe9ed562fe1a93d2cd9f8973dbbe32afcc2392b9568a6d4ec416165ab142fe
```

The release image is Linux amd64, based on source commit `447bbc79a562eb730934dd44045490fc93975f4f`. Standard `keystone` would require a separate PostgreSQL container. The AIO design keeps Protect's management and search endpoints on one address without a custom image.

```mermaid
flowchart LR
    Browser[User browser] -->|Umbrel login · host port 58088| Proxy[Umbrel 2.0.1 application gateway]
    Proxy -->|Internal Docker IP · HTTP 8088| Setup[Setup page and dashboard proxy]
    Setup -->|Internal Docker IP · HTTP 8088| KS
    Setup -->|Save network settings| Data
    Protect[UDM Pro · UniFi Protect] <-->|LAN IP · HTTPS 8080 · UDP discovery| KS
    Protect -->|Same LAN IP · TLS 5432| PG
    subgraph AIO[Official Keystone AIO container]
        KS[Keystone · optional AI Port on 443]
        PG[PostgreSQL 17 + pgvector]
        KS -->|Local Unix socket · adoption password sync| PG
    end
    AIO --> Data[Umbrel app data · config / state / postgres]
    KS -->|OpenVINO inference / optional VA-API decode| GPU[Intel N150 integrated GPU]
    Jellyfin[Jellyfin · unchanged] --> GPU
    KS -.->|Optional HTTPS webhook or MQTT| HA[Home Assistant / existing broker · separate host]
    Zoraxy[Zoraxy · unchanged] --- Existing[Existing reverse-proxy services]
```

After setup, the server joins the existing `umbrel_main_network` and an app-owned macvlan network, `koningkoffie-keystone_keystone_lan`. Compose creates/removes that network with the app. The setup container stays on the internal Umbrel network and accepts HTTP only from the Umbrel gateway. The upstream dashboard binds only to its internal address and allows only the setup container’s exact IP. Protect connects directly through macvlan; its traffic never passes through the HTTP proxy. No application ports are published onto the host IP.

Macvlan cannot normally communicate with the parent host's LAN IP. The second Docker connection supplies the dashboard path without a host-side macvlan shim. Do not point optional endpoints at Umbrel's LAN IP and assume macvlan will reach them; use an explicitly reachable Docker endpoint if integrating with a service on this same host. The separately hosted Home Assistant can use its LAN address normally.

Host networking would conflict with existing listeners; bridge-only publishing does not supply LAN broadcast discovery; ipvlan L2 is a possible future alternative requiring its own validation, while ipvlan L3 does not carry discovery broadcasts. No existing network or Zoraxy configuration is modified.

## Install and configure

1. Refresh the **Koning Koffie** community store and install **Keystone 0.1.16**. If the earlier installation failed before setup, refresh the store and retry; no network cleanup or SSH preparation is needed.
2. Open Keystone from the Umbrel home screen. Keep **Require Umbrel login** enabled. Before configuration, only the setup page runs; the backend waits without initializing PostgreSQL, device identity or model downloads.
3. Select the detected wired LAN. The package reads existing host IPv4 addresses and default routes to fill in the interface, subnet and gateway. It never creates a VLAN, changes an interface, changes the host firewall or alters another app’s network.
4. Enter the UDM Pro’s **Protect IP** and a distinct **unused Keystone IP** on that LAN. Choose an address outside DHCP allocation or already excluded. Verify existing assignments in your network’s client/IP records; a failed ping does not prove availability. The virtual AI Key MAC is not Docker’s Ethernet MAC, so a DHCP reservation for that identity does not allocate this address.
5. Click **Save network settings**, then use **Restart** in Keystone’s menu on the Umbrel home screen. Saving writes only persistent app settings. The restart applies them through Umbrel’s normal Compose lifecycle and creates the dedicated app network, restricted to the chosen single `/32` allocation.
6. Reopen Keystone. The setup container now forwards the dashboard, including API routes and WebSockets. Initial model downloads/compilation can take several minutes; inspect app logs in Umbrel if it remains unavailable. Allow outbound HTTPS to GHCR and upstream model hosts. No inbound internet access is required.

To revisit network settings, append `/umbrel-setup` to the app’s URL. Changes take effect after an Umbrel app restart. Keep the LAN IP stable once Protect has adopted the device. Application configuration, database and adoption files are never rewritten by the setup page.

Missing or invalid network settings return the app to setup instead of failing installation. If no eligible LAN is detected, check Umbrel’s wired connection and restart the app. The setup page validates addresses and rejects Umbrel’s own addresses, but cannot prove a LAN IP is unused on another machine. Docker network creation errors (for example an overlapping existing pool) still appear in Umbrel’s app logs and need investigation.

Implementation: read-only `exports.sh` generates JSON for `network-definition.yml.template`, `network-service.yml.template` and `runtime-info.json.template`. Compose `include` and `extends` add the network while leaving the main Compose file’s Umbrel GPU and moved-storage patches intact. Bundled empty `.yml` files allow initial Compose inspection before templates are rendered. These generated files are package artifacts; they are not user settings and should not be edited. The package relies on the Compose capabilities shipped with the targeted Umbrel release; the physical acceptance test must confirm them on the installed host.

Managed LAN attachments use a fixed, locally administered MAC derived from the static IPv4 (`02:4b` followed by its four octets). It stays the same across container restarts and recreation while the IP stays unchanged. This is separate from the virtual AI Key's saved adoption identity. Upgrading from 0.1.7.1 changes the Docker LAN MAC once; UniFi may retain earlier client entries. Multiple client entries alone do not prove that multiple containers are currently running. [Docker 28 changed generated MAC behavior](https://docs.docker.com/engine/release-notes/28/).

Before starting PostgreSQL/Keystone, the adapter checks Protect's configured control port (normally TCP 7442), including its TLS handshake, from the container's configured LAN IP. On failure it checks TCP 443 as an additional diagnostic, writes `network-status.json`, and retries in the same process after 15 seconds. The setup page displays the result and the controller's ARP neighbor state when available. It does not scan the LAN, change trust pins, bypass upstream authentication, or send credentials. These are timestamped startup measurements, not continuous monitoring. A successful probe is not proof of adoption, GPU operation or Find Anything.

If you see many UniFi clients for Keystone's IP, stop the old app version through Umbrel, update to 0.1.16, and open `/umbrel-setup` after starting it. Confirm the current client uses the fixed MAC. If Protect remains unreachable, use the displayed connection/neighbor results to investigate an IP conflict, filtering or controller availability; the package does not automatically change UniFi policies or remove client entries. A configured backend waiting for connectivity is intentionally unhealthy until its real services start.

The **Compare Docker networks** button on `/umbrel-setup` performs plain TCP checks to the active controller on 443 and 7442 from the setup container, which uses only Umbrel’s normal bridge. It displays those results alongside the latest timestamped server/macvlan startup report. It neither changes network configuration nor accepts arbitrary target addresses/ports. Bridge success with macvlan failure narrows the issue to the macvlan/source-IP path, but does not distinguish Docker/NIC behavior from source-specific filtering or stale gateway neighbor state. The two measurements are not simultaneous. The UI distinguishes TCP-established/TLS-timeout from a TCP-connect timeout.

Existing installations created with the earlier manual helper keep their external network and saved five-field `network.json`; no automatic migration or network deletion is attempted. Their setup page explains this legacy mode. Fresh browser setup writes `managed: true` and uses the app-owned network. The original external network’s lifecycle remains the operator’s responsibility only for those legacy installations.

## Configuration and defaults

The upstream dashboard displays status/history and now includes optional media and animal-review actions. Keep Umbrel login enabled, restrict browser access to trusted administrators, and do not expose the backend directly. The package does not enable pet recognition or sharing. Upstream recommends defining KEYSTONE_EVENT_CLIP_TOKEN before enabling access to media endpoints; the existing Umbrel proxy strips Authorization and must not be bypassed to reach token-protected endpoints. Authenticated dashboard users may submit media and incur charges if a vision provider is configured. The package’s `/umbrel-setup` page manages network settings only. Umbrel 2.0.1 exposes 107 feature and tuning controls under **Keystone → App Settings → Advanced → Environment Variables**. Boolean settings have true/false choices, enumerated settings have dropdowns, and other values have text fields. Save changes and let Umbrel restart the app. Saved environment overrides take precedence over YAML. Clearing a text field or selecting the dropdown's displayed default removes the override and returns control to the existing YAML; the displayed defaults describe a fresh installation, not custom YAML values.

Settings that upstream does not expose through environment variables, structured settings (such as per-camera context), and credentials remain in `data/config.yaml`. Umbrel 2.0.1 environment fields are plain text, so this package does not advertise password or API-key fields. The package seeds it once, never overwrites it during updates, and restricts it to root and Keystone's group (`0640`, GID 10001). Edit with an authorized administrative editor, then restart through Umbrel. Do not commit this file or copy secrets into the manifest. Use [the exact 0.1.16 schema](https://github.com/seeARMS/keystone/blob/v0.1.16/config.example.yaml); configuration on upstream `main` can include unreleased features.

| Feature | Initial setting |
|---|---|
| AI Key / local CLIP Find Anything | Enabled |
| Inference | `auto`, OpenVINO `AUTO:GPU,CPU`, FP16 GPU precision |
| Video decode | `auto`, Intel render node discovered at startup |
| Embedding model | fp32 weights, 2 CPU threads, lazy text encoder, idle unload after 300 seconds |
| Historical backfill | Disabled |
| AI Port, faces, plates, Enhance Face | Disabled |
| Speech transcription and smart audio | Disabled |
| Event descriptions / external AI | Disabled (`vision.provider: disabled`) |
| MQTT / webhooks | Disabled |
| Ollama / large vision-language models | Not installed |

The selected optional features can be enabled without reinstalling. The package keeps AI Key and local CLIP enabled. Networking, dashboard restrictions and persistence paths are enforced by the adapter rather than editable feature settings. All model/cache/gallery paths must stay under `/data`.

For all-software operation, set `KEYSTONE_ACCEL_ENABLED` to `false` in Umbrel settings. Selecting provider `cpu` alone changes inference, not video decoding. No hard CPU/RAM limits are imposed: model compilation and PostgreSQL need temporary headroom. Optional AI Port analysis defaults to one detection frame/second and two detector threads. Measure before increasing camera load.

**Face model licensing:** InsightFace pretrained weights are restricted to non-commercial research; household use is not automatically licensed. Face recognition and automatic face model download are both disabled. Obtain appropriate rights, then either supply the matching, upstream-checksummed weights or explicitly enable `KEYSTONE_FACES_AUTO_DOWNLOAD`. The package does not accept model terms for you. CLIP weights are MIT; optional LPR uses Apache-2.0/MIT models. See upstream NOTICE for the full list.

Keystone 0.1.16 also supports YuNet detection and SFace recognition. Select `faces.detector: yunet` and `faces.recognizer: sface` in `data/config.yaml` to use these optional OpenCV Zoo models; upstream identifies their licenses as MIT and Apache-2.0 respectively. The default InsightFace models and disabled face-download setting are unchanged. See [NOTICE.upstream](NOTICE.upstream) for attribution and model sources.

### Enable face recognition from Umbrel

1. Update to package **0.1.16** and open **App Settings → Advanced → Environment Variables**.
2. Set `KEYSTONE_FACES_ENABLED` to `true`. If compatible weights are not installed and you have the appropriate model rights, also set `KEYSTONE_FACES_AUTO_DOWNLOAD` to `true`.
3. Save and allow Umbrel to restart Keystone. The first use may need time to download and load models; check the dashboard and app logs for progress or errors.
4. In Protect, enable Face Recognition for the intended cameras: Legacy Camera Enhancement for compatible G4/G5 cameras, or face smart detections for AI Port cameras. `KEYSTONE_FACES_NATIVE_PROTECT` defaults to `true`. Protect can manage names in its Faces gallery without a manually populated Keystone gallery.

### Available settings

All names below have the `KEYSTONE_` prefix. Related controls are listed together in Umbrel.

| Group | Controls |
|---|---|
| `FACES_*` | Recognition, model downloads, native Protect integration, threads, match thresholds and name propagation |
| `LPR_*` | Plate recognition, native Protect integration, model downloads, detector/OCR selection, threads, confidence and plate/frame limits |
| `ENHANCE_*` | Face image enhancement, backend, downloads, preload, threads, output size/quality and idle unloading |
| `STT_*` | Speech transcription, local/remote backend, model, precision, downloads, language, threads, endpoint and time limits |
| `AIPORT_*` | Virtual AI Port, hostname, object detector, analysis rate/width and experimental camera clock |
| `AIPORT_AUDIO_VAD_*` | Speech detection, downloads, threads, thresholds, event timing and YAMNet verification |
| `AIPORT_AUDIO_ALARMS_*` | Alarm sound detection, downloads, threads, confidence, audio level and event timing |
| `AIPORT_PACKAGE_*` | Package detection, downloads, precision, confidence, CLIP verification, scan interval and threads |
| `VISION_*` | Event description provider, endpoint, model, keep-alive, timeout, frames/layout and cross-camera context |
| `EMBEDDINGS_*` | CLIP downloads, precision, threads, lazy loading, idle unloading and historical event processing |
| `ACCEL_*` | Acceleration on/off, inference/video providers, OpenVINO device/precision, CPU model overrides and GPU allocations |
| `WEBHOOK_URL`, `MQTT_*`, `LOG_LEVEL` | Notification destinations, MQTT port/username/topic and diagnostic verbosity |

AI Port audio/package controls require AI Port and suitable camera streams. Transcription and face enhancement are separate capabilities from speech detection and face recognition. Optional vision descriptions require a reachable model service; selecting a provider does not install Ollama or another service. Remote vision/transcription sends frames/audio to the selected endpoint. Notification delivery depends on event description processing.

The settings list covers the supported environment controls for these features, not every field in upstream YAML. YAML-only options include custom prompts, per-camera context, face detector/recognizer selection, AI Port detector threads and GPU-loss restart tuning. AI Key/local CLIP, listener addresses, network identity, persistent paths and enrollment/database plumbing remain package-managed. Platform-specific CoreML/MIGraphX settings do not apply to this Intel package. Enabling optional features together increases resource use; enable and verify the ones you need.

## Network and adoption

| Direction | Port | Purpose / default |
|---|---|---|
| Protect → Keystone LAN IP | TCP 8080 | AI Key management HTTPS; required |
| Protect → Keystone LAN IP | TCP 5432 | PostgreSQL/pgvector over TLS; required for Find Anything |
| Protect ↔ Keystone LAN IP | UDP 10001 | Discovery; responses return to Protect's ephemeral source port |
| Protect → Keystone LAN IP | TCP 443 | AI Port adoption; no listener while AI Port is disabled |
| Umbrel gateway → setup internal IP → server internal IP | TCP 8088 | Setup/dashboard; exact-peer allowlists on both hops |
| User → Umbrel host | TCP 58088 | Umbrel-authenticated app launch, HTTP/HTTPS |
| Keystone → Protect | TCP 7442 / 7443 / 7444 | Control, search, media/callbacks |
| Keystone → Protect | TCP 443 | Optional integration API/camera names |
| Keystone → Protect | TCP 7550 / 7551 / 7447 | Optional AI Port media and RTSP |
| Keystone → DNS/model hosts | DNS and HTTPS | Resolution and initial model downloads |
| Keystone → HA/broker | User-selected endpoint | Optional notifications only |

`KEYSTONE_CONTROLLER_HOST` is the Protect console's real address. `KEYSTONE_DEVICE_ADVERTISE_IP` is Keystone's fixed LAN IP, never its Docker bridge address. `KEYSTONE_WEB_BIND_HOST` is independently set to its internal Docker IP. `KEYSTONE_CONTROLLER_TRUSTED_PEERS` permits additional **source** addresses for both adoption and PostgreSQL; it does not change the controller destination. This package accepts only exact additional IPs (`/32` or `/128`), not whole trusted subnets. Leave the list empty for this same-VLAN setup unless the actual source is different and verified.

1. Open **UniFi Protect → UniFi Devices** and discover the new AI Key.
2. Adopt it. Upstream preserves Protect's enrollment protocol, initial factory enrollment behavior and rotated credentials. There is no package-created static database password.
3. Enable **Basic Understanding** in Protect's Intelligence settings and select the intended cameras. On Protect 7.4, upstream notes that toggling Basic Understanding off/on and applying, or choosing Selected Only, may be needed. Labels differ on 7.3; see [upstream instructions](https://github.com/seeARMS/keystone/blob/v0.1.16/docs/content/docs/after-adoption.mdx).
4. Trigger a new camera event and search for it in Find Anything. Existing historical events are not backfilled by default. AI Port is optional for third-party/legacy cameras; native smart-detection cameras can use AI Key alone.
5. Check adoption and search separately. Successful adoption does not prove PostgreSQL access or valid embeddings.

Cross-VLAN deployment is deliberately not accepted by this package's network validator. Upstream requires a UDP relay or an announce to Protect's actual ephemeral discovery port; changing `advertise_ip` alone does not solve discovery. Routing/source-IP rules and the package's LAN-route check must be reviewed before supporting another topology. No relay, VLAN or controller changes are installed automatically.

## Intel N150 verification

N150 is Twin Lake, PCI GPU ID `8086:46D4`. Intel's [i915 support table](https://dgpu-docs.intel.com/legacy/supported-hardware/i915-driver-gpus.html) explicitly lists Twin Lake; its kernel guidance is not proof of your installed kernel/firmware. That ID also appears in Keystone's [compute runtime 26.09.37435.1](https://github.com/intel/compute-runtime/blob/26.09.37435.1/shared/source/gen12lp/adln/device_ids_configs_adln.h) and Intel's [media driver](https://github.com/intel/media-driver/blob/intel-media-25.2.3/media_driver/linux/gen12/ddi/media_sysinfo_g12.cpp). The official Intel image bundles OpenVINO, ONNX Runtime's OpenVINO provider, VA-API userspace drivers and FFmpeg. Actual versions and operation should be recorded during acceptance testing.

Umbrel's `GPU` manifest permission injects `/dev/dri` access; manual mappings are removed by the 2.0.1 installer. Keystone's entrypoint adds the numeric groups of all render/card device nodes before dropping privileges. The adapter chooses an Intel render node by sysfs vendor ID, without assuming `renderD128`. You can explicitly set `acceleration.ffmpeg_device` if multiple Intel GPUs exist. The GPU remains shared with Jellyfin/Tdarr; there is no PCI passthrough or exclusive assignment.

After installation, run the packaged diagnostic path as an authorized operator:

```sh
sudo docker exec koningkoffie-keystone_server_1 \
  python3 /opt/umbrel-keystone/bootstrap.py doctor
```

This reconstructs enforced networking and runs upstream `keystone doctor` under UID/GID 10001 with the same device-group policy as the service. Root-only diagnostics or `docker exec --user 10001` without supplemental groups can give misleading results.

Verify all of the following independently:

- Host kernel binds the actual GPU to i915 (or an explicitly supported alternative), exposes render/card nodes, and has no GPU/firmware reset errors. Record `uname -r`, `lspci -nnk` if available, `/sys/class/drm/renderD*/device/{vendor,device}`, device ownership and relevant kernel logs. Do not change kernel options or drivers automatically.
- The dashboard's acceleration details list `OpenVINOExecutionProvider`, an Intel GPU and loaded model providers. Run a real embedding/search task. Seeing only the provider library or `/dev/dri` is insufficient; `AUTO` can select CPU.
- With AI Port explicitly enabled for a test camera, verify its **actual** decode backend says VA-API while frames are processed. Initial decode readiness is only a capability probe. AI Key-only operation need not show sustained video-decode activity.
- If `intel_gpu_top` is already available, an authorized administrator can use `sudo intel_gpu_top` to correlate render/compute and video-engine activity with those jobs. Installing monitoring tools or running additional privileged containers is outside this package. Dashboard per-model/camera diagnostics and logs remain available without a monitoring stack.
- Run a Jellyfin transcode at the same time and compare playback, dropped frames, latency and resource usage. Confirm Zoraxy's existing routes still work. Check `docker stats --no-stream` and disk growth over representative events; no N150 performance numbers are claimed here.

Inference and video decode have separate CPU fallbacks. Upstream 0.1.16 isolates unsafe OpenVINO device probing and bounds GPU-loss restarts before falling back to CPU. Do not respond to a GPU problem by granting privileged mode or changing device permissions globally.

## Home Assistant, MQTT and webhooks

Home Assistant is optional. No broker is installed. In 0.1.16, notifications are emitted from **caption processing**, not a universal camera-event feed. With descriptions disabled, enabling a notifier alone does not guarantee delivery. Configure an optional vision endpoint deliberately and test a newly captioned event; this may send imagery to that endpoint. Leave the provider disabled to keep the default entirely local without VLM services.

An HTTPS Home Assistant webhook is the preferred secure supported path when the endpoint has a certificate trusted by the container. Store the secret webhook URL in `config.yaml`; do not disable certificate validation. Upstream also supports `notifier.webhook_headers` for endpoint authentication where applicable. A Home Assistant automation can use:

```yaml
alias: Keystone notification received
triggers:
  - trigger: webhook
    webhook_id: REPLACE_WITH_YOUR_LONG_RANDOM_SECRET
    allowed_methods: [POST]
    local_only: true
actions:
  - action: persistent_notification.create
    data:
      title: Keystone camera event
      message: "{{ trigger.json.description }}"
```

Set `notifier.webhook_url` to your reachable Home Assistant `/api/webhook/<secret>` URL. Keep `local_only: true`; no internet port forwarding is required. Restart Keystone, trigger a captioned event and check the Home Assistant automation trace and notification. Payload fields include `cameraId`, `eventId`, `description`, `tags`, `attributes`, `identities`, `people` and a millisecond timestamp. If Home Assistant only exposes plain HTTP, this is unencrypted LAN delivery; HTTPS requires a separately configured trusted endpoint.

For an existing MQTT broker, configure `notifier.mqtt_host`, `mqtt_port`, `mqtt_username`, `mqtt_password` and `mqtt_topic_prefix` in the protected YAML file. Use a dedicated account allowed only to publish `keystone/events/+` (or your chosen prefix). Topic: `keystone/events/<cameraId>`; messages are not retained. Test with Home Assistant's MQTT listener on `keystone/events/#`, then add a trigger:

```yaml
triggers:
  - trigger: mqtt
    topic: keystone/events/+
actions:
  - action: persistent_notification.create
    data:
      title: Keystone MQTT event
      message: "{{ trigger.payload_json.description }}"
```

**Upstream limitation:** the 0.1.16 MQTT client has username/password support but no TLS context option. Optional snapshots and transcripts are disabled by default; only enable them with trusted subscribers. Setting port 8883 does not enable TLS. Do not send sensitive credentials/event data across an untrusted network with it. Use HTTPS webhooks or a separately reviewed transport solution when encryption is required. Neither integration is enabled automatically.

## Storage, security and operations

| Path inside `/data` | Contents |
|---|---|
| `network.json` | Browser-saved LAN settings and managed-network flag |
| `network-status.json` | Replaceable startup diagnostics; contains no credentials |
| `config.yaml` | Persistent user configuration and optional secrets |
| `postgres/` | PostgreSQL 17 database, indexes/embeddings, TLS key/cert, role credentials |
| `state/device-state.json`, `state/device.crt`, `state/device.key` | AI Key virtual MAC, adoption state, credentials and certificate |
| `state/aiport/` | Optional AI Port identity and adoption/camera state |
| `state/controller-*.sha256`, `state/controller-*.pem` | Controller trust pins/certificates |
| `state/models/`, `state/ov_cache/` | Downloaded models and compiled OpenVINO cache |
| `state/faces/`, `state/activity.sqlite3*` | Optional face gallery and local history |

The image download is approximately **818 MB compressed**. Default fp32 CLIP weights require approximately **1.6 GB**, plus the unpacked image, OpenVINO compilation cache, database/history and future growth. Reserve several additional GB and measure usage; no fixed long-term database size is promised. Optional LPR adds approximately 25 MB; other features require their own models. No large vision-language model is downloaded.

The AIO image uses root briefly for ownership/setpriv and separate non-root service users thereafter. Capability additions are limited to ownership/access, UID/GID switching, process termination and binding AI Port's low port. The Python binary has upstream file capabilities, so blindly adding `no-new-privileges` can break the privilege transition/port binding. No NET_ADMIN, SYS_ADMIN, host Docker socket or privileged mode is used.

PostgreSQL preserves upstream TLS 1.2+, SCRAM and controller-specific `pg_hba.conf` rules. Its TCP socket is reachable from networks attached to the container; unrelated clients are rejected by PostgreSQL, not by a new host firewall. The setup page trusts only the exact host gateway; the upstream dashboard trusts only the setup container’s exact internal IP. The proxy strips browser cookies and Authorization headers before forwarding to upstream. Setup writes require a per-process CSRF token and same-origin requests. The setup process runs as UID/GID 1000 with a read-only container filesystem, no Docker socket and `no-new-privileges`. Its bounding set retains only `NET_BIND_SERVICE` because upstream Python carries that file capability; this avoids an executable-capability mismatch even though setup listens on unprivileged port 8088. A small pre-start hook sets ownership/mode only on the app’s data directory so UID 1000 can save settings; it never recursively changes database ownership. `/healthz` is an upstream non-sensitive liveness exception, still bound only to the internal address. A compromised host remains trusted.

Controller TLS uses upstream trust-on-first-use pins and mutual TLS. First enrollment must occur on the trusted LAN; subsequent pin mismatches must be investigated, not bypassed. Do not reset adoption, remove identity files or loosen controller trust to solve ordinary connectivity errors. Leave Umbrel remote sharing/Tor/internet publishing disabled for this sensitive app; this package does not enable them or override device-wide remote-access preferences. Keep logs private: upstream logs can contain camera metadata.

Use Umbrel's Start, Stop, Restart and Update controls. Umbrel autostarts enabled apps after reboot. The AIO supervisor coordinates both processes, and the package allows two minutes for shutdown. `unless-stopped` covers upstream exits including zero-status child exits; a deliberate configuration failure waits idle without a restart loop. Before setup the backend reports a healthy waiting state; after setup its health check verifies dashboard liveness and PostgreSQL readiness, **not adoption, usable search or GPU acceleration**. A 15-minute start period accommodates initial downloads; Docker does not automatically restart a merely unhealthy container.

## Troubleshooting

| Symptom | Check |
|---|---|
| Install fails before containers start | Confirm package 0.1.16, amd64, image download, free host UI port and the actual Umbrel app logs; no pre-created network is required |
| Settings saved but setup still appears | Restart the app from Umbrel to apply the saved network settings |
| Restart fails creating a network | Inspect the actual Compose error in Umbrel logs; check for overlapping Docker IPAM pools or unavailable parent interfaces; never prune unrelated networks |
| Setup-required / unhealthy | Logs identify route, YAML, ownership, database or saved-identity problem; fix and restart in Umbrel |
| Dashboard inaccessible | Keep login enabled; check both attached networks and internal bind; do not expose 8088 on `0.0.0.0` |
| Offline after Protect 7.4.118+ upgrade | Follow the adoption migration above if logs report a rejected non-Ubiquiti identity; preserve TLS pins |
| AI Key not discovered | Same VLAN, wired parent, distinct LAN IP, UDP 10001 and Protect's ephemeral reply port; switch must permit multiple MACs |
| Adopted but Find Anything empty | New camera events/Intelligence settings, controller source IP, PostgreSQL TLS/password sync and CLIP model readiness |
| Unauthorized adoption source | Verify the actual console source; allow only that exact IP if required, never a subnet or arbitrary NAT gateway |
| CPU despite GPU visibility | Run packaged doctor, check actual model provider and device groups; distinguish decode from inference |
| Host endpoints unreachable | Macvlan parent isolation; use a reviewed reachable endpoint over the Docker path, not a new host shim |
| TLS pin mismatch | Investigate controller replacement/certificate change and compare fingerprints before any deliberate re-trust |
| Database or identity incomplete | Restore a consistent backup. The package refuses automatic destructive reinitialization |
| Notifications absent | Default captions are disabled; inspect notifier configuration, generated captions and HA/broker traces |

For a managed installation, open `/umbrel-setup`, save the new network settings and restart the app through Umbrel. Restart removes the previous app-owned network before creating the replacement. Plan for a brief interruption and verify Protect connectivity afterward. Existing identity/database files remain untouched. App data moves are supported: exports follow `EXPORTS_APP_DATA_DIR` and the setup volume follows Umbrel’s storage patch. Legacy externally managed networks are preserved and cannot be converted through this form.

## Back up and restore

The simplest reliable backup is a **cold copy** of the whole data directory while Keystone is stopped in Umbrel. A live filesystem copy of PostgreSQL or SQLite is not a consistent backup. Store backups outside app data, with restrictive permissions and encryption where appropriate. Include the installed package version/digest and Umbrel's app `settings.yml`/environment override files, which live beside `data` and can contain sensitive settings. Record the dedicated network parameters as well.

After stopping in Umbrel, set the actual current data path and a backup file path on your chosen backup storage:

```sh
umask 077
KEYSTONE_DATA=/absolute/path/to/current/keystone/data
KEYSTONE_ARCHIVE=/absolute/path/to/backups/keystone-pre-update.tar
sudo tar --numeric-owner --acls --xattrs -cpf "$KEYSTONE_ARCHIVE" -C "$KEYSTONE_DATA" .
sudo chmod 600 "$KEYSTONE_ARCHIVE"
```

For an additional logical PostgreSQL backup **while the app is running**, use the local peer-authenticated socket. Keep both files secret (globals contain role password hashes):

```sh
umask 077
sudo docker exec koningkoffie-keystone_server_1 \
  setpriv --reuid=postgres --regid=postgres --init-groups -- \
  pg_dumpall -h /run/postgresql -U postgres --globals-only > keystone-globals.sql
sudo docker exec koningkoffie-keystone_server_1 \
  setpriv --reuid=postgres --regid=postgres --init-groups -- \
  pg_dump -h /run/postgresql -U postgres -Fc unifi-protect > keystone-search.dump
```

Logical database dumps do not include Keystone's identity/certificates/configuration. Always retain a complete cold backup for straightforward recovery. Do not restore globals blindly into an already initialized database; a cross-major migration needs a separate reviewed restore procedure.

Restore with the app stopped. Preserve the current directory separately, extract the complete cold archive into a new empty directory using root and `tar --same-owner --acls --xattrs`, then put it at the app's configured data location. Restore the matching package/settings, keeping the original LAN IP. For managed installations, Compose recreates the dedicated network from saved settings on start; a legacy external network must already exist. Do not recursively chown PostgreSQL to UID 1000 or 10001. Start through Umbrel and verify AI Key/AI Port MACs, adoption, certificate fingerprints, Find Anything and optional settings before resuming normal operation. Never run two instances simultaneously with the restored identity.

Uninstalling in Umbrel removes app data and the app-owned network; back up first. Only legacy externally managed installations retain `koningkoffie-keystone-lan`. Never use a global Docker network prune. Remove the virtual device from Protect only if intentionally retiring it; doing so changes adoption state.

## Updates and rollback

Version **0.1.16** improves AI Port retry and filtering behavior, adds opt-in pet recognition and per-camera enhancement/transcription controls. Pet recognition and sharing start disabled. Before upgrading, use direct non-redirecting vision API URLs and valid rtsp:// or rtsps:// camera URLs without spaces. Verify any certificate-pin recovery fingerprint independently. Keep the authenticated gateway and existing exact-peer allowlists. The Intel image still includes PostgreSQL 17. The update preserves existing YAML and all 107 Umbrel settings.

- Under `cameras.<camera-id>` in `data/config.yaml`, set `confidence_threshold` for one camera or detection type, `face_scan_rotations: [90]` for sideways faces, or `substream_discovery: false` for cameras with limited RTSP sessions. Extra face scans increase inference work.
- Speech transcription stays off by default. To use the Intel GPU, provide a local OpenVINO GenAI Whisper export under `/data`, set `stt.model_dir` to its container directory and set `stt.backend: openvino` in YAML before enabling transcription. Clear any saved backend override in Umbrel. ONNX remains the default. See the [speech configuration guide](https://github.com/seeARMS/keystone/blob/v0.1.16/docs/content/docs/features/speech-and-audio.mdx).

### Protect 7.4.118+ adoption migration

Protect 7.4.118+ refuses virtual AI Key/AI Port identities with non-Ubiquiti MAC prefixes. Fresh and unadopted devices generate compatible identities automatically. Previously adopted devices keep their identity; installations on older Protect releases do not need a reset. The virtual device identity is separate from the package's fixed macvlan network MAC: do not change the managed network MAC to perform this migration.

For an existing device refused after the Protect upgrade:

1. Take a complete cold backup and save the old package/settings, then update Keystone to 0.1.16. Stop the app through Umbrel before resetting adoption.
2. Clear or update any manually pinned non-Ubiquiti `device.mac` or `aiport.mac` in `data/config.yaml`.
3. Run upstream `keystone reset-adoption --keep-tls-pins` against the stopped installation's `/data/state`, using the new image. This intentionally removes virtual device identity/adoption files while preserving controller TLS pins, downloaded models, the face gallery, activity history and search data. The ordinary package entrypoint runs the supervisor, so a maintenance container must explicitly override it as shown below.
4. Start through Umbrel, adopt the new AI Key and optional AI Port in Protect, re-pair AI Port cameras, and remove old offline device cards. Verify Find Anything and enabled features.

For an administrator using the Umbrel host shell, set the actual data path (including any Umbrel storage move), then preview the reset with this isolated maintenance container. The app must remain stopped:

```sh
KEYSTONE_DATA=/absolute/path/to/current/keystone/data
sudo docker run --rm --network none --read-only \
  --user 10001:10001 --cap-drop ALL --cap-add NET_BIND_SERVICE \
  --security-opt no-new-privileges:true \
  --mount "type=bind,src=${KEYSTONE_DATA},dst=/data" \
  --env KEYSTONE_CONFIG= --entrypoint keystone \
  ghcr.io/seearms/keystone-aio:0.1.16-intel@sha256:ebfe9ed562fe1a93d2cd9f8973dbbe32afcc2392b9568a6d4ec416165ab142fe \
  reset-adoption --state-dir /data/state --keep-tls-pins --dry-run
```

After checking the preview and backup, repeat with `--yes` in place of `--dry-run`. Clearing `KEYSTONE_CONFIG` makes this maintenance command use only the explicit state directory; inspect any pinned MACs in YAML separately before restarting. The retained bind capability allows the image's Python executable to start; no network or PostgreSQL service is started. This command has been reviewed against release source but still requires physical acceptance on Umbrel. See the [upstream migration guide](https://github.com/seeARMS/keystone/blob/v0.1.16/docs/content/docs/troubleshooting.mdx#protect-7-4-118-mac).

If upgrading from before 0.1.14, also review these changes.

- AI Port thumbnails now prefer person, animal, package and vehicle in that order. Set `aiport.thumbnail_priority: []` in YAML to restore confidence-only ranking.
- Enabled webhook/MQTT notifications include camera names and source event timestamps; HTTP webhooks may include a size-limited inline JPEG thumbnail. Review any consumers and the event data they retain. Notifications remain disabled by default.
- Verify VA-API decoding and stream resolution changes with the cameras you use. Event frames are cached in bounded memory; no new persistent data mount is required.

For upgrades from 0.1.11 or earlier, also review the 0.1.13 changes:

- The first upgrade from 0.1.11 can still show AI Port reconnect warnings for about two minutes while Protect releases the old stream. The new version backs off and recovers automatically; subsequent shutdowns close streams earlier.
- Intel OpenVINO automatic device selection now avoids compiling the CPU plugin when a GPU or NPU is available, and releases failed sessions before loading a fallback. Existing `acceleration.provider: cpu` or `acceleration.openvino_device: GPU` workarounds in YAML are preserved; review them if you want to retry automatic acceleration. Verify real inference and video decoding separately.
- New optional settings belong in `data/config.yaml`: `aiport.camera_motion_events: auto` enables supported ONVIF/Scrypted motion alarms; `aiport.motion_crops` (1–4) adds wildlife analysis with extra inference cost. Both remain disabled by default. Russian search uses `search.language: ru` with translation enabled.
- `lpr.reader: openai` enables an optional second plate read through a separately configured vision endpoint, sending plate crops to that endpoint. Credentials stay in YAML. `stt.window_seconds` can provide approximate cue times for timestamp-free transcription models. Neither feature is enabled by this update.

When upgrading from releases older than 0.1.11, also review:

- ONVIF-paired AI Port cameras now open a second RTSP session for the camera's H.264 substream. If a camera has session limits or stutters, set `aiport.substream_discovery: false` in `data/config.yaml` and restart Keystone. Verify Protect's main, Medium and Low views after upgrading.
- The default historical-event queue increases from 32 to 50, matching one Protect batch. Historical backfill remains disabled by default; an explicit saved queue limit still takes precedence.
- `controller.trusted_peers` in YAML now also applies to bundled PostgreSQL. Review any existing entries before upgrading; the package's fresh default remains an empty list.
- For optional Dutch search, add `search.language: nl` and `search.translation.enabled: true` using nested YAML mappings in `data/config.yaml`. The default dictionary backend runs locally. `de`, `fr` and `auto` are also supported; English remains the default. See the [release configuration](https://github.com/seeARMS/keystone/blob/v0.1.16/config.example.yaml).
- Optional local captions can be configured in YAML with `vision.provider: openvino` and `vision.model: qwen3-vl-2b`, `qwen3-vl-4b` or `qwen3-vl-8b`. Clear any saved Umbrel provider/model overrides first. The model downloads on first use and needs additional memory, storage and compute; captions remain disabled by default. Test resource use alongside other apps before enabling them routinely.

Take a cold backup before upgrading, then verify existing adoption, search and enabled features using [ACCEPTANCE.md](ACCEPTANCE.md).

1. Review [stable releases](https://github.com/seeARMS/keystone/releases), Dockerfiles/entrypoint, config schema, database version/migrations, security advisories and model licenses. Compare the release tag, not `main`.
2. Verify the real `X.Y.Z-intel` tag in GHCR and its amd64 platform, source revision and index digest. Versioned Intel tags must be verified each time.
3. Update Compose's tag/digest, manifest version/release notes, validation provenance constants and CI's exact source revision together. Review new defaults without overwriting users' YAML. Runtime helpers must remain top-level `*.template`, `exports.sh` or inside `hooks/`, because those are updated by Umbrel. Documentation/icon files are repository references, not executable update dependencies.
4. Run the local checks below and the physical fresh-install/update acceptance tests. Take a pre-update cold backup and save the old package first. Publish only after review; users then update through Umbrel. No Watchtower or unattended image updater is included, and existing app update workflows are unchanged.
5. Confirm the expected virtual MAC/adoption, valid TLS pins, settings, search and GPU behavior after update/restart. Identity should remain unchanged unless the Protect 7.4.118+ migration was deliberately performed.

Rollback requires the previous package **and a compatible pre-update data backup** when migrations may have occurred. Do not assume PostgreSQL or Keystone schemas can be downgraded. Stop the app, preserve the failed state for diagnosis, restore the matching pre-update data/settings, make the old package available through the approved store/test procedure, and start through Umbrel. Do not test an old image against the only copy of a migrated database. PostgreSQL-major changes are intentionally blocked by the current startup guard until the package's migration strategy is updated.

## Validation and sources

Run from the repository root with Python 3.12+, Bash, jq and a Docker Compose CLI. A daemon is not required for these checks:

```sh
python3 -m venv /tmp/keystone-validation
/tmp/keystone-validation/bin/pip install -r .github/scripts/requirements-keystone-validation.txt
git clone --depth 1 --branch v0.1.16 https://github.com/seeARMS/keystone.git /tmp/keystone-validation-source
git -C /tmp/keystone-validation-source rev-parse HEAD
# Must be 447bbc79a562eb730934dd44045490fc93975f4f.
KEYSTONE_UPSTREAM_SOURCE=/tmp/keystone-validation-source \
  /tmp/keystone-validation/bin/python -m unittest discover -s .github/scripts -p 'test_keystone*.py' -v
/tmp/keystone-validation/bin/python .github/scripts/validate_keystone.py --check-image
git diff --check
```

Set `COMPOSE_COMMAND` to a standalone Compose CLI path if necessary. The workflow performs static/configuration checks and localhost HTTP setup/proxy tests, with read-only repository permissions. It never deploys, commits or publishes. [ACCEPTANCE.md](ACCEPTANCE.md) records the remaining physical checks.

Architectural references: upstream [Compose](https://github.com/seeARMS/keystone/blob/v0.1.16/docker-compose.yml), [Intel overlay](https://github.com/seeARMS/keystone/blob/v0.1.16/docker-compose.intel.yml), [AI Port macvlan](https://github.com/seeARMS/keystone/blob/v0.1.16/docker-compose.aiport.yml), [setup script](https://github.com/seeARMS/keystone/blob/v0.1.16/scripts/setup-compose.py), [AIO entrypoint](https://github.com/seeARMS/keystone/blob/v0.1.16/docker/aio-entrypoint.sh), [Home Assistant wrapper](https://github.com/seeARMS/keystone/blob/v0.1.16/home-assistant/keystone/run.py), [Unraid template](https://github.com/seeARMS/keystone/blob/v0.1.16/unraid/keystone.xml), [Umbrel 2.0.1 lifecycle](https://github.com/getumbrel/umbrel/blob/2.0.1/packages/umbreld/source/modules/apps/legacy-compat/app-script), [gateway routing](https://github.com/getumbrel/umbrel/blob/2.0.1/packages/umbreld/source/modules/lan-ingress/lan-ingress.ts).

Reviewed upstream limitations include [GPU startup crashes](https://github.com/seeARMS/keystone/issues/105) and [device groups](https://github.com/seeARMS/keystone/issues/112), addressed upstream; [macvlan deployment reports](https://github.com/seeARMS/keystone/issues/86); and unresolved [multiple-AI-Key search availability](https://github.com/seeARMS/keystone/issues/141) and [Protect feature visibility](https://github.com/seeARMS/keystone/issues/153). Do not promise multi-key failover, Deep Understanding, universal camera compatibility or measured N150 performance.
