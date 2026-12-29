#!/usr/bin/env bash
# For a disposable Linux Docker runner. Use an isolated app directory and
# loopback-only fake server address. No Umbrel credentials or cloud account.
set -euo pipefail
cd "$(dirname "$0")/../../koningkoffie-solidping-agent"
APP_DATA_DIR="$(mktemp -d)"
export APP_DATA_DIR
export COMPOSE_PROJECT_NAME="solidping-test-$$"
export COMPOSE_FILE="$APP_DATA_DIR/compose.yml"
source ./exports.sh
cleanup() {
  docker rm -f "$COMPOSE_PROJECT_NAME-probe" >/dev/null 2>&1 || true
  docker compose down -v --remove-orphans
}
trap cleanup EXIT
mkdir "$APP_DATA_DIR/data"
for template in *.template; do
  envsubst < "$template" > "$APP_DATA_DIR/${template%.template}"
done
ruby -ryaml -e '
  compose = YAML.load_file("docker-compose.yml")
  manifest = YAML.load_file("umbrel-app.yml")
  services = compose.fetch("services")
  proxy = services.delete("app_proxy")
  abort unless proxy["environment"]["APP_HOST"] == manifest["id"] + "_agent_1"
  abort unless services["agent"]["environment"]["SP_NODE_ROLE"] == "agent"
  # A fourth version component identifies an Umbrel-only packaging update.
  version = manifest.fetch("version").split(".").first(3).join(".")
  abort unless services["agent"]["image"].include?(":" + version + "@sha256:")
  settings = manifest.fetch("environment").to_h { |setting| [setting.fetch("name"), setting] }
  {"SP_AGENT_ALLOWED_NETWORKS" => "", "SP_AGENT_DISCOVERY_ENABLED" => "false", "SP_AGENT_DISCOVERY_CIDRS" => ""}.each do |name, default|
    abort unless settings.fetch(name).fetch("services") == ["agent"]
    abort unless settings[name].fetch("default") == default
    abort unless services["agent"]["environment"].fetch(name) == default
  end
  abort unless settings["SP_AGENT_DISCOVERY_ENABLED"]["options"] == ["false", "true"]
  abort unless services.all? { |_, s| !s.key?("ports") && s["image"].match?(/@sha256:[0-9a-f]{64}$/) }
  abort unless services.select { |_, s| s.fetch("volumes", []).any? { |v| v.start_with?("/var/run/docker.sock:") } }.keys == ["docker_proxy"]
  services["agent"]["environment"]["SP_AGENT_SERVER_URL"] = "http://127.0.0.1:49999"
  puts compose.to_yaml
' > "$COMPOSE_FILE"
docker compose config -q
docker compose up -d
docker compose exec -T agent /tools/busybox sh /start.sh health
docker compose exec -T agent /tools/busybox test -w /data
for i in {1..15}; do
  if docker compose exec -T agent /tools/busybox test -S /var/run/docker.sock &&
     docker compose exec -T status node -e 'fetch("http://127.0.0.1:8080/").catch(() => process.exit(1))'; then
    break
  fi
  sleep 1
done
docker compose exec -T status node -e '
  fetch("http://127.0.0.1:8080/").then(r => r.text()).then(text => {
    if (!text.includes("Waiting for agent")) throw Error("missing setup page");
  });
'
# Use the same UID and supplementary group as the real agent.
id="$(docker compose ps -q agent)"
docker run --rm --volumes-from "$id:ro" --network none --user 65532:65532 --group-add 1000 \
  "$(docker inspect -f '{{.Config.Image}}' "$(docker compose ps -q status)")" node -e '
  const http = require("node:http");
  const assert = require("node:assert/strict");
  function check(method, path, status, verify) {
    const req = http.request({socketPath:"/var/run/docker.sock",method,path}, res => {
      assert.equal(res.statusCode,status);
      let body = "";
      res.on("data", chunk => body += chunk);
      res.on("end", () => verify?.(body,res.headers));
    });
    req.end();
  }
  check("HEAD", "/_ping", 200, (_, h) => assert(h["api-version"]));
  check("GET", "/containers/json", 200, body => assert(JSON.parse(body).some(c => c.Id === process.argv[1])));
  check("GET", "/containers/"+process.argv[1]+"/json", 200, body => {
    const c = JSON.parse(body);
    assert(c.State.Running && c.Config.Image && !c.Config.Env && !c.Mounts);
  });
  check("GET", "/containers/"+process.argv[1]+"/logs", 403);
' "$id"
# Exercise the empty-list fallback after envsubst with no reachable server.
docker compose run -d --no-deps --name "$COMPOSE_PROJECT_NAME-probe" \
  -e SP_AGENT_ENROLLMENT_TOKEN=spe_dummy -e SP_AGENT_DISCOVERY_ENABLED=true agent
for i in {1..20}; do
  if docker logs "$COMPOSE_PROJECT_NAME-probe" 2>&1 | grep -q 'Starting deported agent'; then
    docker logs "$COMPOSE_PROJECT_NAME-probe" 2>&1 | grep -F 'LAN discovery disabled.'
    exit 0
  fi
  sleep 1
done
docker logs "$COMPOSE_PROJECT_NAME-probe"
exit 1
