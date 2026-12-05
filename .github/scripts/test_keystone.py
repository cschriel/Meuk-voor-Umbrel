"""Behavioral tests for security boundaries, first-run persistence and upstream config."""
import ast
import dataclasses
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
