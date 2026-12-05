# Read-only host inspection and JSON validation. Never execute saved input.
keystone_runtime="$(bash "${EXPORTS_APP_DIR}/hooks/runtime-config" "${EXPORTS_APP_DATA_DIR}/network.json")" || return 1
export APP_KONINGKOFFIE_KEYSTONE_NETWORK_DEFINITION="$(jq -c .definition <<< "$keystone_runtime")"
export APP_KONINGKOFFIE_KEYSTONE_NETWORK_SERVICE="$(jq -c .attachment <<< "$keystone_runtime")"
export APP_KONINGKOFFIE_KEYSTONE_RUNTIME_INFO="$(jq -c .info <<< "$keystone_runtime")"
export APP_KONINGKOFFIE_KEYSTONE_CONFIGURED="$(jq -r .info.configured <<< "$keystone_runtime")"
export APP_KONINGKOFFIE_KEYSTONE_LAN_IP="$(jq -r '.info.network.lan_ip // ""' <<< "$keystone_runtime")"
export APP_KONINGKOFFIE_KEYSTONE_CONTROLLER_IP="$(jq -r '.info.network.controller_ip // ""' <<< "$keystone_runtime")"
unset keystone_runtime
