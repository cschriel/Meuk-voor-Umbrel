# SolidPing Agent for Umbrel

This community package runs one [SolidPing private agent](https://docs.solidping.io/docs/features/private-locations) on an amd64 or arm64 Umbrel with umbrelOS 2.0 or later. It uses SolidPing Cloud by default. You can also use an existing self-hosted HTTPS server. The server stores check history and handles alerts. The package starts no SolidPing dashboard or database.

Only enroll with a trusted organization. People who can configure checks there can direct the agent to services reachable from your Umbrel. Check results and selected Docker metadata go to that server. No router port forwarding is required.

## Enroll

1. In SolidPing, open **Organization → Private locations** and create a location. Generate a single-use enrollment token for a Docker agent. Copy just the `spe_` value.
2. Install **SolidPing Agent** through Umbrel. Keep **Require Umbrel login** enabled. Open the app for instructions and connection status. An unconfigured agent waits without contacting SolidPing.
3. In Umbrel, go to **App Settings → Advanced → Environment Variables**. For a self-hosted deployment, set `SP_AGENT_SERVER_URL` to the trusted HTTPS base URL before saving the token. For Cloud, leave the default.
4. Save the token in `SP_AGENT_ENROLLMENT_TOKEN`. Reopen the app after the settings change. Confirm that **Umbrel** appears online in the correct private location.
5. Clear the enrollment token in Umbrel settings and save again. Verify that the same agent reconnects. A spent token has no further use. While configured, it is visible to administrators in settings and container configuration.

If the page stays disconnected, check the URL, outbound WebSocket connectivity and the token's expiry. Use a fresh token for a failed initial enrollment. The status page reads the agent's loopback health endpoint, which may take about 90 seconds to reflect a lost connection.

## Network access

In **App Settings → Advanced → Environment Variables**, set `SP_AGENT_ALLOWED_NETWORKS` to the complete list of networks checks may reach. For example, `public,192.168.1.0/24` permits internet checks and one LAN. Replace the example subnet with your own. Use just the subnet for LAN-only checks. Docker socket checks work independently.

With this setting blank, new agents default to public addresses only. Agents enrolled before 0.79 keep their previous access and show a warning. Set the networks you need before upgrading to the first release on or after July 1, 2027. See [SolidPing’s network access guide](https://github.com/solidping/solidping/blob/v0.79.1/web/docs/docs/features/private-locations.md).

## Create checks

Choose this private location in the SolidPing dashboard. Use LAN addresses for other devices. Loopback refers to the agent's own network namespace.

- **Docker engine** — Select Docker and enter `unix:///var/run/docker.sock`. Leave the container name and ID empty. Enable discovery on that check to suggest containers, including stopped ones.
- **Individual containers** — Use the same socket and specify the container name so the check survives recreation. If a Docker health check exists, SolidPing requires it to report healthy. You can enable restart-loop warnings. Set the daemon check as a dependency to reduce duplicate alerts.
- **Apps** — Pair the container check with an HTTP check on the application's own health endpoint. Check the expected response so an Umbrel login screen cannot count as success.
- **Host resources** — Choose `/data` as the disk path to measure the filesystem holding this app's data. CPU and memory figures depend on the host's Docker configuration. Other disks, host files and hardware sensors are not mounted.
- **Network** — Check your gateway, DNS resolver or other internal services. LAN discovery starts disabled. Browser checks require a separate Chrome service.

See the [check reference](https://docs.solidping.io/docs/features/check-types) for options. SolidPing automatically creates a location liveness check. Attach a notification policy so it can alert you if the agent goes offline.

## Optional LAN discovery

Configure discovery under **App Settings → Advanced → Environment Variables**. Leave LAN discovery off if you only need Docker discovery or checks for known devices.

| Setting | Default | Purpose |
|---|---|---|
| `SP_AGENT_DISCOVERY_ENABLED` | `false` | Allow the organization to request LAN discovery from this agent. |
| `SP_AGENT_DISCOVERY_CIDRS` | Empty | Limit LAN discovery to a comma-separated list of IPv4 network prefixes in CIDR notation. |

Use only networks you administer. Your SolidPing server receives discovery results. Discovery only scans addresses permitted by both `SP_AGENT_DISCOVERY_CIDRS` and `SP_AGENT_ALLOWED_NETWORKS`. The discovery list does not restrict ordinary checks.

Save both settings together. An empty list leaves discovery off so the agent can continue monitoring. SolidPing validates nonempty lists when enabled and can reject a malformed prefix at startup. If that happens, set the switch to `false` and save. The launcher will ignore the saved list until you enable discovery again.

## Docker access

Only the network-isolated proxy mounts Umbrel's Docker socket. The agent receives a separate Unix socket. The proxy permits daemon ping, container listing and inspection by name or ID. It strips commands, environment variables, labels, mounts, ports and health log output. It returns names, IDs, images, state, health, start times and restart counts. It blocks mutations, logs, stats and unrestricted Docker API requests. This package is independent of Checkmate.

## Updates and recovery

The agent version is pinned to the package. Update through Umbrel and check for server compatibility warnings under **Private locations**. Before updating, stop the app and back up the data directory and server URL securely. Keep `data/agent-keys.json` private. Only run one instance of an identity. Restore the original data and URL together. If the identity is lost, revoke it and enroll a replacement. Checks with sealed credentials may need their secrets entered again.

## Verification

Run `node --test .github/scripts/test-solidping.cjs` from the repository root for local tests. The Linux workflow also runs `.github/scripts/solidping-smoke.sh` on a disposable Docker runner with a dummy token and a loopback server address.

Before relying on alerts, verify enrollment on Umbrel, remove the token, restart and confirm the same agent returns. Check Docker and one known container, then test a deliberately nonexistent container name and expect a down result. Verify an HTTP check against a known LAN service. During a planned test, stop the agent, confirm the private-location alert and verify recovery after restarting.
