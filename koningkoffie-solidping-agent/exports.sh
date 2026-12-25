# The Docker group ID varies across Umbrel hosts. Only the proxy needs it.
export APP_KONINGKOFFIE_SOLIDPING_AGENT_DOCKER_GID=""
if [[ -S /var/run/docker.sock ]]; then
  APP_KONINGKOFFIE_SOLIDPING_AGENT_DOCKER_GID="$(stat -c '%g' /var/run/docker.sock)" || return 1
fi
