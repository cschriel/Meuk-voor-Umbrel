# Validation record

Assessment date: 2026-12-18. Package: `koningkoffie-keystone`, version 0.1.15, Keystone 0.1.15 Intel AIO, source `77aa0e24b6909844ce8717140ebddfc526193de6`. Target supplied by the operator: physical Intel N150 Umbrel Home, umbrelOS 2.0.1, 16 GB RAM, same VLAN as Protect.

## 0.1.16 update verification (2027-01-01)

- Verified the official GHCR Intel image tag, index digest `sha256:ebfe9ed562fe1a93d2cd9f8973dbbe32afcc2392b9568a6d4ec416165ab142fe`, Linux amd64 child configuration, AIO entrypoint and exact source revision `447bbc79a562eb730934dd44045490fc93975f4f`. PostgreSQL remains 17; license, notice and icon match upstream.
- All 39 existing package tests passed against the release source, including configuration defaults, preservation, and localhost setup and gateway-proxy tests. The checksum-verified Docker Compose 2.40.3 rendered all four network states and preserved GPU/storage overrides. Manifest, YAML, template and live registry checks passed.
- The release adds optional pet recognition and media actions. Existing exact-peer dashboard allowlists, authentication gateway, credentials stripping, feature defaults and permissions remain unchanged. The package does not configure pet sharing, add media credentials or enable new features. Review upstream dashboard-access guidance before enabling optional media actions.

No physical Umbrel, live Protect, GPU or browser-login acceptance was performed; see the acceptance checklist.

## 0.1.15 update verification

- Verified the GHCR Intel tag and index digest `sha256:12da06caf77711aa95b9b83ba4cf3f1bdf15bc7a590a9f728b0aab5b3902b6dd`, Linux amd64 platform, AIO entrypoint and source revision.
- Compared v0.1.14 with v0.1.15. The AIO build now includes the bundled Keystone Perception library. The source tests load it from the same checkout. PostgreSQL remains at 17 and the AIO entrypoint and database initialization SQL are unchanged. The packaged license, notice and icon match the upstream files.
- All 39 tests passed on Python 3.14.9, including the 107 configuration defaults, saved configuration, persistent state and localhost HTTP/WebSocket checks. Docker Compose 2.40.3 rendered fresh, configured, invalid and legacy configurations and preserved GPU and storage overrides.

No Docker daemon or physical Umbrel was available. Protect adoption, GPU inference, transcription, stream recovery and the on-device upgrade still require the [acceptance checks](ACCEPTANCE.md). Earlier records describe previous releases.

## 0.1.14 update verification

- Checked stable GitHub releases for all store apps on 13 December 2026. Only Keystone has a newer release; Reactive Resume 6.1.2, Tdarr 3.12.00, Checkmate 4.2.1 and Capture 2.0.1 remain current.
- Verified the GHCR version tag and index digest `sha256:5c2e424073973b7622f54ab82e90233e8259237d7bb7b5827a10ee058f296072`, Linux amd64 child manifest/configuration, AIO entrypoint and OCI source revision against the exact release checkout. Child manifest and configuration content hashes were also verified.
- Compared the 0.1.13 and 0.1.14 Docker directory and configuration schema. Dockerfiles/AIO entrypoint are unchanged and bundled PostgreSQL remains version 17. All 107 advertised settings/defaults still match upstream. Bundled NOTICE, license and icon match the new release byte for byte.
- All 39 existing behavioral tests passed against 0.1.14, including real localhost HTTP/WebSocket setup and proxy tests, configuration preservation and persistent-state checks. The package validator passed fresh, configured, invalid and legacy Compose rendering, preservation of Umbrel GPU/storage patches, manifest/template checks and live image verification. Python 3.14.9 and standalone Docker Compose 2.40.3 from the previous checksum-verified validation environment were reused. Tests and registry verification ran outside the sandbox for loopback/network access.
- Updated package/image pins, exact CI source revision and upgrade documentation. Reviewed the upstream adoption-reset implementation and documented the Protect 7.4.118+ migration with TLS pins preserved, explicit maintenance entrypoint, stopped-app requirement and dry-run preview. The package does not automatically reset adopted identities or overwrite user YAML. Documented changed thumbnail ranking and notification payloads.

These are package/configuration checks. No Docker daemon, physical Umbrel, Protect adoption or GPU inference was available for this update. The documented maintenance-container reset and physical fresh-install/upgrade acceptance remain untested. Earlier release records below are historical.

## 0.1.13 update verification

- Verified the GHCR version tag and index digest `sha256:748a2faf81aabe076a11fd6478c962c4091e6c7cb1495c475bd69a1d4d84506b`, Linux amd64 child manifest/configuration, AIO entrypoint and OCI source revision against the exact release checkout.
- Reviewed changes from 0.1.11. The Dockerfiles and AIO entrypoint are unchanged, bundled PostgreSQL remains version 17, and configuration additions preserve the existing advertised defaults. The upstream aiohttp minimum increased to 3.12.8; the validation dependency is already 3.14.5. Bundled NOTICE, license and icon still match the release.
- All 39 existing behavioral tests passed against 0.1.13, including real localhost HTTP/WebSocket setup and proxy tests, all 107 advertised settings/defaults, existing configuration preservation and persistent-state checks.
- The package validator passed fresh, configured, invalid and legacy Compose rendering, preservation of Umbrel GPU/storage patches, manifest/template checks and live image verification. Python 3.14.9 and checksum-verified standalone Docker Compose 2.40.3 were used on macOS arm64. HTTP tests and registry verification ran outside the sandbox for loopback/network access.
- Updated package/image pins, exact CI source revision and upgrade documentation. New ONVIF motion events, wildlife motion crops and remote plate reading remain opt-in through YAML; no existing user configuration is overwritten. Documented the first-upgrade stream reconnect delay and preserved Intel acceleration workarounds.

These are package/configuration checks. No Docker daemon, physical Umbrel, Protect adoption or GPU inference was available for this update; fresh-install and upgrade runtime acceptance remain outstanding. The 0.1.11 record below is historical.

## 0.1.11 update verification

- Verified the GHCR version tag and index digest `sha256:7fb8834923eb8c00181c878f119c3ab6418ebec6e91bdef4f98a5b3512551543`, Linux amd64 child manifest, AIO entrypoint and OCI source revision against the exact release checkout.
- Reviewed changes from 0.1.10 in the AIO entrypoint, PostgreSQL peer handling, configuration schema, Intel installer and model support. The Dockerfiles are unchanged and bundled PostgreSQL remains version 17. YAML trusted peers now also apply to PostgreSQL. The Intel installer adds a drivers-only mode for native installs; the image also gains the optional OpenVINO GenAI dependency.
- All 39 existing behavioral tests passed against 0.1.11, including real localhost HTTP/WebSocket setup and proxy tests, all 107 advertised settings/defaults, existing configuration preservation and persistent-state checks. The HTTP tests required execution outside the sandbox to permit loopback listeners.
- The package validator passed fresh, configured, invalid and legacy Compose rendering, preservation of Umbrel GPU/storage patches, manifest/template checks and live image verification. Python 3.12.16 and standalone Docker Compose 2.40.3 were used on macOS arm64.
- Updated the displayed historical-event queue default from 32 to 50 to match upstream. Backfill, AI Port, translation and captions remain disabled by default; existing configuration is preserved. Documented the second RTSP session for ONVIF substreams and its opt-out. The bundled NOTICE, license and icon match this release. No published upstream security advisories were listed at review time.

These are package/configuration checks. No Docker daemon, physical Umbrel, Protect adoption or GPU inference was available for this update; fresh-install and upgrade runtime acceptance remain outstanding. Historical operator reports below concern earlier package versions.

## Verified from upstream documentation and source

- Stable release, AIO startup/shutdown, PostgreSQL 17/pgvector, persisted `/data` paths, adoption-state storage, controller pins and certificate reuse.
- Exact configuration field/environment names checked against release source, not unreleased `main`.
- Upstream Docker Compose, Intel overlay, AI Port macvlan example, setup script, Home Assistant wrapper and Unraid template reviewed.
- Read-only unauthenticated dashboard, its client allowlist and liveness exception; MQTT username/password support without a TLS option; notifications originate from caption processing.
- Umbrel 2.0.1 app gateway prefers the default Umbrel network for a multihomed container; `app_proxy` is removed from runtime Compose; `GPU` permission supplies device mappings; update whitelist and movable-data behavior reviewed.
- N150 PCI ID `46D4` found in Intel's hardware support material, the selected compute-runtime source and Intel media-driver source. This does not verify the installed host kernel/firmware or actual inference/decoding.
- Apache-2.0 attribution and optional model-license limitations reviewed. Faces and automatic face-model download remain off.

## Verified locally

Environment for the current update: macOS arm64, isolated Python 3.14.9 environment and standalone Docker Compose 2.40.3 (download checksum verified). No Docker daemon or physical Intel GPU was available. Earlier package validation used Python 3.12.

- Real Docker Compose parsing of fresh, configured, invalid-settings and legacy-external-network models, including Umbrel’s gateway-only shape. Template regeneration preserves simulated native GPU and moved-storage patches.
- YAML/manifest contract, app identifier, repository manifest-port conflicts, pinned image, explicit amd64 platform, two network paths, mounts, capabilities, required variables and shell/Python template syntax.
- 39 passing behavioral tests, including localhost HTTP setup/save, CSRF and gateway-peer rejection, legacy preservation, WebSocket/dashboard forwarding, unavailable-backend fallback, atomic network persistence and template transitions.
- Behavioral tests covering same-VLAN input validation, malformed/host/broadcast addresses, shell-injection rejection, moved data root exports, dashboard binding/allowlist enforcement, route rejection, exclusive config seeding, preserved user bytes, symlink rejection, persistent-path enforcement, partial/wrong-major database rejection, corrupt identity rejection, idle/error shutdown and selection of a non-default Intel render node.
- Additional regressions cover source-bound connection errors/TLS failures, retry-in-place and recovery, atomic report storage, neighbor selection and stale-report rejection. The Compose validator checks the deterministic managed-network MAC.
- Default settings parsed by Keystone's actual release configuration loader, with every supplied YAML key and upstream environment variable checked against its schema/source.
- Read-only GHCR verification: version tag and index digest match, Linux amd64 manifest exists, published entrypoint is the expected AIO supervisor, OCI source revision matches the release. The package does not use `latest-intel`.

Browser visual checks were not run for this revision; rendered layout and browser JavaScript interaction still need visual testing. HTTP handlers and proxy behavior were exercised through real localhost connections.

The repository has no shared `npm run lint:apps` command. The new app-specific validator uses the actual Compose CLI plus explicit Umbrel 2.0.1 packaging checks. These are static checks, not a substitute for the official runtime testing workflow. CI runs these checks on pushes and pull requests. The physical lifecycle remains unverified.

## Still requires physical acceptance

Every row of [ACCEPTANCE.md](ACCEPTANCE.md): fresh installation, network/source-IP behavior, browser authentication, UniFi discovery/adoption, actual Find Anything, GPU inference and decode, Jellyfin contention, Zoraxy coexistence, stop/restart/reboot recovery, real update, consistent backup/restore and optional Home Assistant delivery.

This revision has not been deployed to Umbrel by the agent. The user’s initial attempt to install 0.1.7 directly from the store failed because the old package required prior network preparation; revision 0.1.7.1 removes that prerequisite. No host was accessed or changed by the agent, and no existing app was modified. Do not describe this package as runtime-tested or production-accepted until those results are recorded.

The operator’s 0.1.7.1 logs show PostgreSQL starts, then Keystone exits while fetching Protect’s control TLS certificate (`No route to host` / timeout). The operator also reports many UniFi clients sharing the selected IP with different MACs. Revision 0.1.7.2 fixes the missing explicit LAN MAC and pre-start connectivity retry; the cause of the original network reachability failure and possible IP conflict still requires on-device evidence. No successful adoption or physical MAC-stability test is claimed.

Revision 0.1.7.3 adds an authenticated, CSRF-protected Docker bridge comparison on the existing setup page. Local tests verify a real loopback TCP success/refusal, fixed controller/port targets, unchanged settings and separation of TCP versus TLS timeout display. The operator reports successful same-LAN ICMP to the stable Keystone MAC and successful TCP 7442 from a Mac to Protect; these do not prove outbound TCP from macvlan works. No Docker executable/daemon is available in this local session, so Docker-path runtime comparison remains for the operator.


Revision 0.1.7.4 exposes 107 non-secret feature and tuning environment settings in Umbrel. Tests compare every displayed default with the effective package configuration and exercise every offered boolean/enum choice through the pinned upstream configuration loader. This validates configuration parsing, not model execution. Optional feature defaults and the persistent YAML file are unchanged; face recognition and face-model downloads remain off until enabled by the operator. Umbrel's native settings rendering, model downloads, optional inference and applying/reverting overrides still require operator testing.

The operator subsequently reported successful TCP 7442 connectivity and a working app after changing Keystone's IP from a conflicting UniFi honeypot address to a reserved address. This is operator-reported evidence, not an agent-run physical acceptance test.
