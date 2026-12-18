"""Behavioral tests for security boundaries, first-run persistence and upstream config."""
import ast
import dataclasses
import errno
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "koningkoffie-keystone"
UPSTREAM = Path(os.environ["KEYSTONE_UPSTREAM_SOURCE"])
sys.path.insert(0, str(UPSTREAM / "src"))
sys.path.insert(0, str(UPSTREAM / "packages/keystone-perception/src"))
from keystone.config import Config, load_config

loader = importlib.machinery.SourceFileLoader("keystone_umbrel_bootstrap", str(APP / "bootstrap.py.template"))
spec = importlib.util.spec_from_loader(loader.name, loader)
bootstrap = importlib.util.module_from_spec(spec)
loader.exec_module(bootstrap)

NETWORK = {"parent": "test0", "subnet": "192.0.2.0/24", "gateway": "192.0.2.1",
           "lan_ip": "192.0.2.60", "controller_ip": "192.0.2.10"}
ENV = {"KEYSTONE_CONTROLLER_HOST": NETWORK["controller_ip"],
       "KEYSTONE_DEVICE_ADVERTISE_IP": NETWORK["lan_ip"], "UMBREL_KEYSTONE_GATEWAY": "10.21.0.1", "UMBREL_KEYSTONE_WEB_PROXY": "koningkoffie-keystone_setup_1"}


class NetworkTests(unittest.TestCase):
    def validate(self, config):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "network.json"
            path.write_text(json.dumps(config))
            return subprocess.run(["bash", str(APP / "hooks/network-config"), str(path)], capture_output=True, text=True)

    def test_same_vlan_and_gateway_controller_same_ip_supported(self):
        for config in [NETWORK, {**NETWORK, "controller_ip": NETWORK["gateway"]}]:
            result = self.validate(config)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), config)

    def test_rejects_bad_addresses_broad_inputs_and_shell_injection(self):
        cases = [{**NETWORK, "lan_ip": value} for value in ["192.0.2.0", "192.0.2.255", "192.0.2.1", "192.0.2.10", "192.0.2.999", "192.0.02.60", "$(touch /tmp/keystone-must-not-run)", "192.0.2.60\nOTHER=1"]]
        cases += [{**NETWORK, "controller_ip": "198.51.100.10"}, {**NETWORK, "subnet": "192.0.2.1/24"}, {**NETWORK, "subnet": "0.0.0.0/0"}, {**NETWORK, "parent": "x;id"}, {**NETWORK, "unknown": "value"}]
        for config in cases:
            with self.subTest(config=config):
                self.assertNotEqual(self.validate(config).returncode, 0)

    def test_exports_use_moved_data_root_and_do_not_mutate_shell(self):
        with tempfile.TemporaryDirectory() as temporary:
            data = Path(temporary) / "moved data"
            data.mkdir()
            (data / "network.json").write_text(json.dumps(NETWORK))
            result = subprocess.run(["bash", "-c", 'set -euo pipefail; before="$PWD:$-"; source "$1"; test "$before" = "$PWD:$-"; printf "%s %s" "$APP_KONINGKOFFIE_KEYSTONE_LAN_IP" "$APP_KONINGKOFFIE_KEYSTONE_CONTROLLER_IP"', "bash", str(APP / "exports.sh")], env={**os.environ, "EXPORTS_APP_DIR": str(APP), "EXPORTS_APP_DATA_DIR": str(data)}, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "192.0.2.60 192.0.2.10")

    def test_listeners_and_allowlist_ignore_unsafe_overrides(self):
        with patch.object(bootstrap, "source_address", side_effect=["10.21.0.15", "192.0.2.60"]), patch.object(bootstrap.socket, "socket"), patch.object(bootstrap.socket, "gethostbyname", return_value="10.21.0.20"):
            result = bootstrap.network_environment({**ENV, "KEYSTONE_WEB_BIND_HOST": "0.0.0.0", "KEYSTONE_WEB_ALLOWED_CLIENTS": "0.0.0.0/0"})
        self.assertEqual(result["KEYSTONE_WEB_BIND_HOST"], "10.21.0.15")
        self.assertEqual(result["KEYSTONE_WEB_ALLOWED_CLIENTS"], "10.21.0.20/32")
        self.assertEqual(result["KEYSTONE_DEVICE_BIND_HOST"], "192.0.2.60")
        self.assertEqual(result["KEYSTONE_AIPORT_BIND_HOST"], "192.0.2.60")

    def test_missing_bridge_or_wrong_controller_route_fails_closed(self):
        for routes in [["192.0.2.60"], ["10.21.0.15", "10.21.0.15"]]:
            with patch.object(bootstrap, "source_address", side_effect=routes):
                with self.assertRaises(bootstrap.ConfigurationError):
                    bootstrap.network_environment(ENV)


class ConnectivityTests(unittest.TestCase):
    def test_failed_connections_report_reason_and_bind_selected_lan(self):
        for error, result in [(OSError(errno.EHOSTUNREACH, "hidden"), "no_route"),
                              (ConnectionRefusedError(errno.ECONNREFUSED, "hidden"), "refused"),
                              (TimeoutError(), "timeout")]:
            with self.subTest(result=result), patch.object(bootstrap.socket, "create_connection", side_effect=error) as connect:
                report = bootstrap.connection_probe("192.0.2.1", 7442, "192.0.2.60")
                self.assertEqual(report["result"], result)
                self.assertFalse(report["tcp_connected"])
                connect.assert_called_once_with(("192.0.2.1", 7442), timeout=3, source_address=("192.0.2.60", 0))

    def test_tls_failure_is_distinguished_from_network_failure(self):
        with patch.object(bootstrap.socket, "create_connection"), patch.object(bootstrap.ssl, "SSLContext") as context:
            context.return_value.wrap_socket.side_effect = bootstrap.ssl.SSLError("hidden")
            report = bootstrap.connection_probe("192.0.2.1", 7442, "192.0.2.60")
        self.assertTrue(report["tcp_connected"])
        self.assertEqual(report["result"], "tls_error")

    def test_wait_retries_in_same_process_then_recovers(self):
        config = Config()
        config.controller.host = "192.0.2.1"
        outcomes = [{"port": 7442, "result": "no_route"}, {"port": 443, "result": "no_route"},
                    {"port": 7442, "result": "timeout"}, {"port": 443, "result": "ready"},
                    {"port": 7442, "result": "ready"}]
        with patch("keystone.config.load_config", return_value=config), patch.dict(os.environ, ENV), \
                patch.object(bootstrap, "connection_probe", side_effect=outcomes), \
                patch.object(bootstrap, "publish_network_status") as publish, \
                patch.object(bootstrap, "neighbor_status", return_value={"resolved": False}), \
                patch.object(bootstrap.signal, "signal"), patch.object(bootstrap.time, "sleep") as sleep, \
                patch.object(bootstrap.os, "execv") as execute:
            bootstrap.wait_for_controller()
        self.assertEqual([call.args[0]["state"] for call in publish.call_args_list], ["waiting", "waiting", "starting"])
        self.assertEqual(sleep.call_count, 2)
        execute.assert_not_called()

    def test_report_is_atomic_and_does_not_change_adoption_or_database(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(bootstrap, "DATA", Path(temporary)), patch.object(bootstrap.os, "fchown"):
            data = Path(temporary)
            (data / "postgres").mkdir()
            (data / "state").mkdir()
            identity = data / "state/device-state.json"
            identity.write_text("preserve")
            bootstrap.publish_network_status({"state": "waiting", "controller_ip": "192.0.2.1"})
            report = json.loads((data / "network-status.json").read_text())
            self.assertEqual(report["state"], "waiting")
            self.assertIn("checked_at", report)
            self.assertEqual((data / "network-status.json").stat().st_mode & 0o777, 0o640)
            self.assertEqual(identity.read_text(), "preserve")
            self.assertEqual(list(data.glob('.network-status-*')), [])

    def test_neighbor_report_only_includes_configured_controller(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "arp"
            path.write_text("IP HW Flags MAC Mask Device\n192.0.2.1 0x1 0x0 00:00:00:00:00:00 * eth1\n192.0.2.8 0x1 0x2 aa:bb:cc:dd:ee:ff * eth1\n")
            self.assertEqual(bootstrap.neighbor_status("192.0.2.1", path), {"resolved": False, "interface": "eth1"})
            self.assertIsNone(bootstrap.neighbor_status("192.0.2.9", path)["resolved"])


class PersistenceTests(unittest.TestCase):
    def test_partial_or_wrong_major_database_is_not_reinitialized(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(bootstrap, "DATA", Path(temporary)):
            database = Path(temporary) / "postgres"
            database.mkdir()
            bootstrap.validate_existing_state()
            (database / "partial").write_text("preserve")
            with self.assertRaises(bootstrap.ConfigurationError):
                bootstrap.validate_existing_state()
            (database / "PG_VERSION").write_text("16")
            with self.assertRaises(bootstrap.ConfigurationError):
                bootstrap.validate_existing_state()
            (database / "PG_VERSION").write_text("17")
            with self.assertRaises(bootstrap.ConfigurationError):
                bootstrap.validate_existing_state()
            for name in ("postgresql.conf", "server.crt", "server.key"):
                (database / name).write_text("fixture")
            bootstrap.validate_existing_state()
            self.assertEqual((database / "partial").read_text(), "preserve")

    def test_corrupt_saved_identity_is_not_regenerated(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(bootstrap, "DATA", Path(temporary)):
            path = Path(temporary) / "state/device-state.json"
            path.parent.mkdir()
            path.write_text('{"mac": "020000000001", "adopted": true}')
            bootstrap.validate_existing_state()
            for value in ['{}', '{"mac": "invalid"}', '{"mac": "010000000001"}', 'broken']:
                path.write_text(value)
                with self.assertRaises(bootstrap.ConfigurationError):
                    bootstrap.validate_existing_state()
                self.assertEqual(path.read_text(), value)

    def test_seed_is_exclusive_and_preserves_existing_bytes(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(bootstrap.os, "chown"):
            source, target = Path(temporary) / "defaults", Path(temporary) / "config"
            source.write_bytes(b"notifier: {mqtt_password: first-secret}\n")
            bootstrap.seed_config(target, source)
            self.assertEqual(target.read_bytes(), source.read_bytes())
            target.write_bytes(b"notifier: {mqtt_password: user-secret}\n")
            source.write_bytes(b"updated defaults\n")
            bootstrap.seed_config(target, source)
            self.assertEqual(target.read_bytes(), b"notifier: {mqtt_password: user-secret}\n")
            self.assertEqual(list(Path(temporary).glob(".config-*")), [])

    def test_symlink_and_directory_config_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            target = directory / "config"
            target.symlink_to(directory / "missing")
            with self.assertRaises(bootstrap.ConfigurationError):
                bootstrap.seed_config(target)
            target.unlink()
            target.mkdir()
            with self.assertRaises(bootstrap.ConfigurationError):
                bootstrap.seed_config(target)

    def test_model_paths_cannot_escape_persistent_volume(self):
        config = load_config(APP / "config-default.yaml.template", use_env=False)
        bootstrap.require_persistent_paths(config)
        config.faces.gallery_dir = "/tmp/private-faces"
        with self.assertRaises(bootstrap.ConfigurationError):
            bootstrap.require_persistent_paths(config)

    def test_invalid_startup_waits_without_crash_loop_and_terminates(self):
        process = subprocess.Popen([sys.executable, str(APP / "bootstrap.py.template")], env={"PATH": os.environ["PATH"]}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            with self.assertRaises(subprocess.TimeoutExpired):
                process.communicate(timeout=0.5)
            process.terminate()
            _, stderr = process.communicate(timeout=3)
            self.assertEqual(process.returncode, 0)
            self.assertIn("Keystone setup required:", stderr)
            self.assertIn("Database and device services have not started", stderr)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


class UpstreamTests(unittest.TestCase):
    @staticmethod
    def environment_fields():
        tree = ast.parse((UPSTREAM / "src/keystone/config.py").read_text())
        entries = next(node.value.elts for node in ast.walk(tree)
                       if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
                       and node.target.id == "env_map")
        return {"KEYSTONE_" + item.elts[0].value:
                (item.elts[1].attr if isinstance(item.elts[1], ast.Attribute) else None,
                 item.elts[2].value) for item in entries}

    def test_settings_defaults_match_effective_package_configuration(self):
        manifest = yaml.safe_load((APP / "umbrel-app.yml").read_text())
        fields = self.environment_fields()
        with patch("keystone.config.detect_local_ip", return_value=NETWORK["lan_ip"]):
            config = load_config(APP / "config-default.yaml.template", use_env=False)
        names = [setting["name"] for setting in manifest["environment"]]
        self.assertEqual(len(names), len(set(names)))
        for setting in manifest["environment"]:
            with self.subTest(setting=setting["name"]):
                section, attribute = fields[setting["name"]]
                value = getattr(getattr(config, section) if section else config, attribute)
                expected = str(value).lower() if isinstance(value, bool) else ",".join(value) if isinstance(value, list) else str(value)
                self.assertEqual(setting["default"], expected)
                self.assertLessEqual(len(setting["note"]), 300)

    def test_settings_choices_override_yaml_in_actual_stable_release(self):
        manifest = yaml.safe_load((APP / "umbrel-app.yml").read_text())
        fields = self.environment_fields()
        for setting in manifest["environment"]:
            for value in setting.get("options", []):
                with self.subTest(setting=setting["name"], value=value):
                    with patch.dict(os.environ, {setting["name"]: value}, clear=True), patch("keystone.config.detect_local_ip", return_value=NETWORK["lan_ip"]):
                        config = load_config(APP / "config-default.yaml.template")
                    section, attribute = fields[setting["name"]]
                    actual = getattr(getattr(config, section) if section else config, attribute)
                    expected = value == "true" if isinstance(actual, bool) else value
                    self.assertEqual(actual, expected)

    def test_every_default_key_exists_in_upstream_schema(self):
        def verify(mapping, schema):
            fields = {field.name for field in dataclasses.fields(schema)}
            for name, value in mapping.items():
                self.assertIn(name, fields)
                if isinstance(value, dict):
                    verify(value, getattr(schema, name))
        verify(yaml.safe_load((APP / "config-default.yaml.template").read_text()), Config())

    def test_defaults_parse_in_actual_stable_release(self):
        config = load_config(APP / "config-default.yaml.template", use_env=False)
        self.assertTrue(config.device.enabled and config.embeddings.enabled)
        self.assertEqual(config.vision.provider, "disabled")
        self.assertEqual(config.embeddings.threads, 2)
        self.assertEqual(config.acceleration.provider, "auto")
        for feature in [config.aiport, config.faces, config.lpr, config.enhance, config.stt]:
            self.assertFalse(feature.enabled)
        self.assertFalse(config.faces.auto_download)
        self.assertFalse(config.aiport.audio_vad_enabled or config.aiport.audio_alarms_enabled)
        self.assertFalse(config.notifier.mqtt_host or config.notifier.webhook_url)

    def test_all_upstream_environment_names_exist(self):
        tree = ast.parse((UPSTREAM / "src/keystone/config.py").read_text())
        supported = {"KEYSTONE_CONFIG"}
        for node in ast.walk(tree):
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == "env_map":
                supported.update("KEYSTONE_" + item.elts[0].value for item in node.value.elts)
        manifest = yaml.safe_load((APP / "umbrel-app.yml").read_text())
        requested = {setting["name"] for setting in manifest["environment"]}
        for node in ast.walk(ast.parse((APP / "bootstrap.py.template").read_text())):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.startswith("KEYSTONE_"):
                requested.add(node.value)
        self.assertEqual(requested - supported, set())

    def test_prepare_preserves_config_and_selects_nondefault_intel_node(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "config.yaml"
            contents = (APP / "config-default.yaml.template").read_bytes()
            path.write_bytes(contents)
            protected = {**ENV, "KEYSTONE_CONFIG": str(path), "KEYSTONE_STATE_DIR": "/data/state", "KEYSTONE_DEVICE_BIND_HOST": "192.0.2.60"}
            with patch.dict(os.environ, protected, clear=True), patch.object(bootstrap, "CONFIG", path), patch.object(bootstrap, "network_environment", return_value=protected), patch.object(bootstrap, "seed_config"), patch.object(bootstrap.os, "chown"), patch.object(bootstrap.os, "chmod"), patch.object(bootstrap, "intel_render_node", return_value="/dev/dri/renderD129"):
                bootstrap.prepare()
                self.assertEqual(os.environ["KEYSTONE_ACCEL_FFMPEG_DEVICE"], "/dev/dri/renderD129")
                self.assertEqual(os.environ["KEYSTONE_CONTROLLER_TRUSTED_PEERS"], "")
            self.assertEqual(path.read_bytes(), contents)


if __name__ == "__main__":
    unittest.main()
