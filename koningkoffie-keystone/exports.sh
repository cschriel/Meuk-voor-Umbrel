# Read data as JSON, never source operator input as shell code. This also follows
# Umbrel's movable data root. No Docker commands or writes run during exports.
keystone_network_json="$(bash "${EXPORTS_APP_DIR}/hooks/network-config" "${EXPORTS_APP_DATA_DIR}/network.json")" || return 1
export APP_KONINGKOFFIE_KEYSTONE_LAN_IP
export APP_KONINGKOFFIE_KEYSTONE_CONTROLLER_IP
APP_KONINGKOFFIE_KEYSTONE_LAN_IP="$(printf '%s' "$keystone_network_json" | jq -er .lan_ip)" || return 1
APP_KONINGKOFFIE_KEYSTONE_CONTROLLER_IP="$(printf '%s' "$keystone_network_json" | jq -er .controller_ip)" || return 1
unset keystone_network_json
