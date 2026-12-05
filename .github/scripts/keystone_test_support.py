"""Disposable fixtures for the host-read-only exports and Umbrel template phase."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

APP = Path(__file__).resolve().parents[2] / 'koningkoffie-keystone'
NETWORK = {'parent': 'test0', 'subnet': '192.0.2.0/24', 'gateway': '192.0.2.1',
           'lan_ip': '192.0.2.60', 'controller_ip': '192.0.2.10', 'managed': True}
HOST = {'addresses': ['192.0.2.2', '10.21.0.1'], 'interfaces': [
    {'parent': 'test0', 'subnet': '192.0.2.0/24', 'gateway': '192.0.2.1', 'host_ip': '192.0.2.2'}]}


def render_package(work, network=None):
    package = work / 'package'
    if not package.exists():
        shutil.copytree(APP, package)
    data = work / 'moved data'
    data.mkdir(exist_ok=True)
    if network is not None:
        (data / 'network.json').write_text(json.dumps(network))
    bins = work / 'bin'
    bins.mkdir(exist_ok=True)
    addresses = [{'ifname': 'test0', 'link_type': 'ether', 'addr_info': [
        {'family': 'inet', 'local': '192.0.2.2', 'prefixlen': 24}]},
        {'ifname': 'docker0', 'link_type': 'ether', 'addr_info': [
            {'family': 'inet', 'local': '10.21.0.1', 'prefixlen': 16}]}]
    routes = [{'dev': 'test0', 'gateway': '192.0.2.1'}]
    fixture = bins / 'ip'
    fixture.write_text('#!/bin/sh\ncase "$*" in\n "-j -4 route show default") cat <<\'END\'\n' + json.dumps(routes) +
                       '\nEND\n;;\n "-j addr show") cat <<\'END\'\n' + json.dumps(addresses) + '\nEND\n;;\n *) exit 1 ;;\nesac\n')
    fixture.chmod(0o755)
    environment = {**os.environ, 'PATH': str(bins) + os.pathsep + os.environ['PATH'],
                   'EXPORTS_APP_DIR': str(package), 'EXPORTS_APP_DATA_DIR': str(data),
                   'APP_DATA_DIR': str(package), 'APP_DATA_ROOT': str(data), 'GATEWAY_IP': '10.21.0.1'}
    exported = subprocess.check_output(['bash', '-c', 'set -euo pipefail; source "$1"; env -0', 'bash', str(package / 'exports.sh')], env=environment)
    environment.update(item.decode().split('=', 1) for item in exported.split(b'\0') if item)
    # Match envsubst: expand only variable syntax, without shell evaluation.
    # The templates are tested to contain only deliberately named variables.
    for template in package.glob('*.template'):
        rendered = re.sub(r'\$\{([A-Za-z_][A-Za-z_0-9]*)\}|\$([A-Za-z_][A-Za-z_0-9]*)',
                          lambda match: environment.get(match[1] or match[2], ''), template.read_text())
        template.with_suffix('').write_text(rendered)
    return package, data, environment
