# Validation record

Assessment date: 2026-12-05. Package: `koningkoffie-keystone`, Keystone 0.1.7 Intel AIO, source `05c5de70e377ec29c6b3874b0ec3a1b478966fbf`. Target supplied by the operator: physical Intel N150 Umbrel Home, umbrelOS 2.0.1, 16 GB RAM, same VLAN as Protect.

## Verified from upstream documentation and source

- Stable release, AIO startup/shutdown, PostgreSQL 17/pgvector, persisted `/data` paths, adoption-state storage, controller pins and certificate reuse.
- Exact configuration field/environment names checked against release source, not unreleased `main`.
- Upstream Docker Compose, Intel overlay, AI Port macvlan example, setup script, Home Assistant wrapper and Unraid template reviewed.
- Read-only unauthenticated dashboard, its client allowlist and liveness exception; MQTT username/password support without a TLS option; notifications originate from caption processing.
- Umbrel 2.0.1 app gateway prefers the default Umbrel network for a multihomed container; `app_proxy` is removed from runtime Compose; `GPU` permission supplies device mappings; update whitelist and movable-data behavior reviewed.
- N150 PCI ID `46D4` found in Intel's hardware support material, the selected compute-runtime source and Intel media-driver source. This does not verify the installed host kernel/firmware or actual inference/decoding.
- Apache-2.0 attribution and optional model-license limitations reviewed. Faces and automatic face-model download remain off.

## Verified locally

Environment: macOS arm64, isolated Python 3.12 environment and standalone Docker Compose 2.40.3 (download checksum verified). No Docker daemon or physical Intel GPU was available.

- Real Docker Compose parsing of both the package model and Umbrel's gateway-only runtime shape.
- YAML/manifest contract, app identifier, repository manifest-port conflicts, pinned image, explicit amd64 platform, two network paths, mounts, capabilities, required variables and shell/Python template syntax.
- Behavioral tests covering same-VLAN input validation, malformed/host/broadcast addresses, shell-injection rejection, moved data root exports, dashboard binding/allowlist enforcement, route rejection, exclusive config seeding, preserved user bytes, symlink rejection, persistent-path enforcement, partial/wrong-major database rejection, corrupt identity rejection, idle/error shutdown and selection of a non-default Intel render node.
- Default settings parsed by Keystone's actual release configuration loader, with every supplied YAML key and upstream environment variable checked against its schema/source.
- Read-only GHCR verification: version tag and index digest match, Linux amd64 manifest exists, published entrypoint is the expected AIO supervisor, OCI source revision matches the release. `latest-intel` was separately checked during research and matched, but is not used by the package.

The repository has no shared `npm run lint:apps` command. The new app-specific validator uses the actual Compose CLI plus explicit Umbrel 2.0.1 packaging checks. These are static checks, not a substitute for the official runtime testing workflow. CI has been added but has not been run on GitHub because no commit/push was authorized.

## Still requires physical acceptance

Every row of [ACCEPTANCE.md](ACCEPTANCE.md): fresh installation, network/source-IP behavior, browser authentication, UniFi discovery/adoption, actual Find Anything, GPU inference and decode, Jellyfin contention, Zoraxy coexistence, stop/restart/reboot recovery, real update, consistent backup/restore and optional Home Assistant delivery.

No package was deployed, no host was accessed or changed, and no existing app was modified. Do not describe this package as runtime-tested or production-accepted until those results are recorded.
