"""Static package checks plus real Compose parsing; never starts containers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import urllib.request

import yaml

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "koningkoffie-keystone"


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def image_check(image):
    repository, tag_digest = image.removeprefix("ghcr.io/").split(":", 1)
    tag, digest = tag_digest.split("@", 1)
    token_url = "https://ghcr.io/token?scope=repository:" + repository + ":pull"
    with urllib.request.urlopen(token_url, timeout=30) as response:
        token = json.load(response)["token"]
    base = "https://ghcr.io/v2/" + repository + "/"

    def fetch(path):
        request = urllib.request.Request(base + path, headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json",
        })
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read()
        return json.loads(body), "sha256:" + hashlib.sha256(body).hexdigest()

    index, actual_digest = fetch("manifests/" + digest)
    require(actual_digest == digest, "Published index does not match pinned digest")
    tagged, tagged_digest = fetch("manifests/" + tag)
    require(tagged_digest == digest and tagged == index, "Version tag moved; review upstream provenance")
    amd64 = [item for item in index["manifests"] if item.get("platform") == {"architecture": "amd64", "os": "linux"}]
    require(len(amd64) == 1, "Missing linux/amd64 image")
    manifest, _ = fetch("manifests/" + amd64[0]["digest"])
    config, _ = fetch("blobs/" + manifest["config"]["digest"])
    require(config["architecture"] == "amd64" and config["os"] == "linux", "Unexpected image architecture")
    require(config["config"]["Entrypoint"] == ["tini", "--", "/app/docker/aio-entrypoint.sh"], "Upstream entrypoint changed")
    require(config["config"]["Labels"]["org.opencontainers.image.revision"] == "05c5de70e377ec29c6b3874b0ec3a1b478966fbf", "Unexpected upstream source revision")
    print("GHCR: version tag, digest, amd64, source revision and AIO entrypoint verified")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-image", action="store_true")
    args = parser.parse_args()
    manifest = yaml.safe_load((APP / "umbrel-app.yml").read_text())
    compose = yaml.safe_load((APP / "docker-compose.yml").read_text())
    require(manifest["id"] == APP.name, "Manifest ID/directory mismatch")
    require(str(manifest["manifestVersion"]) == "2.0", "Umbrel 2.0 framework required")
    require(manifest["storage"] == {"dataRoot": "data"}, "Movable persistent data root missing")
    require(manifest["permissions"] == ["GPU"], "Native GPU permission missing")
    require(manifest["dependencies"] == [], "Unexpected required app dependency")
    require(manifest["version"] == "0.1.7", "Unexpected package version")
    for key in ["name", "tagline", "description", "developer", "website", "repo", "support", "icon", "submitter", "submission"]:
        require(isinstance(manifest.get(key), str) and manifest[key], "Missing manifest field: " + key)
    port = manifest["port"]
    require(isinstance(port, int) and 1024 < port < 65536 and not 40000 <= port <= 49999, "Invalid host UI port")
    for path in ROOT.glob("*/umbrel-app.yml"):
        if path.parent != APP:
            require(yaml.safe_load(path.read_text())["port"] != port, "Conflicting app port: " + str(path))
    require(set(compose["services"]) == {"app_proxy", "server"}, "Unexpected service topology")
    require(compose["services"]["app_proxy"] == {"environment": {"APP_HOST": "koningkoffie-keystone_server_1", "APP_PORT": 8088}}, "Dashboard proxy/auth contract changed")
    server = compose["services"]["server"]
    require(server["platform"] == "linux/amd64", "Intel image requires linux/amd64")
    require(re.fullmatch(r"ghcr.io/seearms/keystone-aio:0\.1\.7-intel@sha256:[a-f0-9]{64}", server["image"]), "Image must be versioned and pinned")
    require(not any(key in server for key in ["ports", "network_mode", "privileged", "devices", "build", "container_name"]), "Unexpected host exposure or installer override")
    require(server["cap_drop"] == ["ALL"] and set(server["cap_add"]) == {"CHOWN", "DAC_OVERRIDE", "FOWNER", "SETUID", "SETGID", "KILL", "NET_BIND_SERVICE"}, "Unexpected capabilities")
    require(compose["networks"] == {"keystone_lan": {"external": True, "name": "koningkoffie-keystone-lan"}}, "Package must not manage network creation")
    require(set(server["networks"]) == {"default", "keystone_lan"}, "Both network paths are required")
    require(server["volumes"][0] == "${APP_DATA_DIR}/data:/data", "AIO state must persist in app data")
    for mount in server["volumes"]:
        require("docker.sock" not in mount and mount.startswith("${APP_DATA_DIR}/"), "Unexpected host mount")
    for setting in manifest["environment"]:
        require(setting["services"] == ["server"], "Settings target a nonexistent service")
        require("PASSWORD" not in setting["name"] and "API_KEY" not in setting["name"], "Secrets must not use UI environment fields")
    for path in APP.glob("*.template"):
        require("$" not in path.read_text(), "Unintended envsubst substitution in " + path.name)
        if path.name.endswith(".py.template"):
            compile(path.read_text(), path.name, "exec")
    for path in [APP / "exports.sh", *sorted((APP / "hooks").iterdir())]:
        subprocess.run(["bash", "-n", str(path)], check=True)
    # Match Umbrel's gateway-only app_proxy removal and external default network.
    command = shlex.split(os.environ.get("COMPOSE_COMMAND", "docker compose"))
    env = {**os.environ, "APP_DATA_DIR": "/tmp/keystone-static-app",
           "APP_KONINGKOFFIE_KEYSTONE_LAN_IP": "192.0.2.60",
           "APP_KONINGKOFFIE_KEYSTONE_CONTROLLER_IP": "192.0.2.10", "GATEWAY_IP": "10.21.0.1"}
    with tempfile.TemporaryDirectory(prefix="keystone-compose-") as temporary:
        work = Path(temporary)
        supplement = work / "umbrel.yml"
        supplement.write_text(yaml.safe_dump({
            "services": {"app_proxy": {"image": "unused/validation-only:0"}},
            "networks": {"default": {"name": "umbrel_main_network", "external": True}},
        }))
        invocation = command + ["-p", APP.name, "-f", str(supplement), "-f", str(APP / "docker-compose.yml"), "config", "--format", "json"]
        rendered = json.loads(subprocess.check_output(invocation, env=env, text=True))
        require(rendered["services"]["server"]["networks"]["keystone_lan"]["ipv4_address"] == "192.0.2.60", "LAN IP interpolation failed")
        for key in ["APP_KONINGKOFFIE_KEYSTONE_LAN_IP", "APP_KONINGKOFFIE_KEYSTONE_CONTROLLER_IP", "GATEWAY_IP"]:
            result = subprocess.run(invocation, env={**env, key: ""}, capture_output=True)
            require(result.returncode != 0, "Empty required variable accepted: " + key)
        runtime = {**compose, "services": {"server": server}}
        runtime["networks"] = {**compose["networks"], "default": {"external": True, "name": "umbrel_main_network"}}
        path = work / "runtime.yml"
        path.write_text(yaml.safe_dump(runtime))
        subprocess.run(command + ["-p", APP.name, "-f", str(path), "config", "--quiet"], env=env, check=True)
    if args.check_image:
        image_check(server["image"])
    print("Manifest contract, YAML, Compose/gateway rendering, mounts, capabilities, required settings and template syntax passed")


if __name__ == "__main__":
    main()
