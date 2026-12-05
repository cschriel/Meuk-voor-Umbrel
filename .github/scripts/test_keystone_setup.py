"""Exercise setup HTTP boundaries, persistence, proxying and lifecycle rendering."""
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import warnings
from unittest.mock import AsyncMock, patch

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from keystone_test_support import APP, HOST, NETWORK, render_package

warnings.filterwarnings('ignore', category=web.NotAppKeyWarning)
loader = importlib.machinery.SourceFileLoader('keystone_setup', str(APP / 'setup.py.template'))
spec = importlib.util.spec_from_loader(loader.name, loader)
setup = importlib.util.module_from_spec(spec)
loader.exec_module(setup)
INFO = {'configured': False, 'network': None, 'host': HOST, 'error': ''}
FORM = {'interface': 0, 'lan_ip': '192.0.2.60', 'controller_ip': '192.0.2.10', 'unused': True}


class SetupValidationTests(unittest.TestCase):
    def test_refuses_host_address_injection_and_unconfirmed_ip(self):
        for override in [{'lan_ip': '192.0.2.2'}, {'lan_ip': '192.0.2.1'}, {'lan_ip': '192.0.2.10'},
                         {'lan_ip': '192.0.2.255'}, {'lan_ip': '198.51.100.2'}, {'lan_ip': '192.0.02.60'},
                         {'lan_ip': '$(id)'}, {'controller_ip': '<script>'}, {'interface': -1},
                         {'interface': True}, {'interface': 500}, {'unused': False}, {'unused': 'yes'}]:
            with self.subTest(override=override), self.assertRaises(ValueError):
                setup.validate_network({**FORM, **override}, INFO)
        self.assertEqual(setup.validate_network(FORM, INFO), NETWORK)
        self.assertEqual(setup.validate_network({**FORM, 'controller_ip': '192.0.2.1'}, INFO)['controller_ip'], '192.0.2.1')

    def test_browser_and_shell_agree_on_managed_configuration(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'network.json'
            path.write_text(json.dumps(setup.validate_network(FORM, INFO)))
            result = subprocess.run(['bash', str(APP / 'hooks/network-config'), str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), NETWORK)

    def test_exports_first_install_configured_and_recovery(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            package, data, environment = render_package(work)
            self.assertEqual(environment['APP_KONINGKOFFIE_KEYSTONE_CONFIGURED'], 'false')
            self.assertEqual(json.loads((package / 'network-definition.yml').read_text()), {'networks': {}})
            setup.persist_network(NETWORK, data)
            package, data, environment = render_package(work)
            self.assertEqual(environment['APP_KONINGKOFFIE_KEYSTONE_CONFIGURED'], 'true')
            self.assertEqual(json.loads((package / 'runtime-info.json').read_text())['host'], HOST)
            definition = json.loads((package / 'network-definition.yml').read_text())
            self.assertEqual(definition['networks']['keystone_lan']['driver'], 'macvlan')
            (data / 'network.json').write_text('broken')
            package, data, environment = render_package(work)
            self.assertEqual(environment['APP_KONINGKOFFIE_KEYSTONE_CONFIGURED'], 'false')
            self.assertTrue(json.loads((package / 'runtime-info.json').read_text())['error'])
            self.assertEqual((data / 'network.json').read_text(), 'broken')

    def test_atomic_save_preserves_application_state_and_refuses_symlinks(self):
        with tempfile.TemporaryDirectory() as temporary:
            data = Path(temporary)
            (data / 'config.yaml').write_text('preserve secret')
            (data / 'postgres').mkdir()
            (data / 'postgres/PG_VERSION').write_text('17')
            setup.persist_network(NETWORK, data)
            self.assertEqual((data / 'network.json').stat().st_mode & 0o777, 0o600)
            setup.persist_network({**NETWORK, 'lan_ip': '192.0.2.61'}, data)
            self.assertEqual((data / 'config.yaml').read_text(), 'preserve secret')
            self.assertEqual((data / 'postgres/PG_VERSION').read_text(), '17')
            self.assertEqual(list(data.glob('.network-*')), [])
            (data / 'network.json').unlink()
            (data / 'network.json').symlink_to(data / 'config.yaml')
            with self.assertRaises(ValueError):
                setup.persist_network(NETWORK, data)
            self.assertEqual((data / 'config.yaml').read_text(), 'preserve secret')

    def test_connection_report_rejects_stale_network_and_escapes_values(self):
        with tempfile.TemporaryDirectory() as temporary:
            data = Path(temporary)
            report = {'controller_ip': NETWORK['controller_ip'], 'lan_ip': NETWORK['lan_ip'],
                      'state': 'waiting', 'checks': [{'port': 7442, 'result': 'no_route'}],
                      'checked_at': '<script>bad</script>', 'neighbor': {'resolved': False, 'interface': 'eth1'}}
            (data / 'network-status.json').write_text(json.dumps(report))
            info = {**INFO, 'configured': True, 'network': NETWORK}
            self.assertEqual(setup.read_network_status(info, data), report)
            text = setup.network_status_html(report)
            self.assertIn('No route to host', text)
            self.assertIn('without restarting', text)
            self.assertNotIn('<script>bad', text)
            self.assertIsNone(setup.read_network_status({**info, 'network': {**NETWORK, 'lan_ip': '192.0.2.61'}}, data))
            self.assertIsNone(setup.read_network_status(INFO, data))


    def test_tls_timeout_does_not_claim_tcp_connection_failed(self):
        report = {'controller_ip': NETWORK['controller_ip'], 'lan_ip': NETWORK['lan_ip'],
                  'checks': [{'port': 7442, 'tcp_connected': True, 'result': 'timeout'}]}
        self.assertIn('TCP connected; TLS timed out', setup.network_status_html(report))


    def test_html_escapes_saved_values(self):
        result = setup.page(INFO, {**NETWORK, 'controller_ip': '"><script>alert(1)</script>'}, 'nonce')
        self.assertNotIn('"><script>alert(1)', result)
        self.assertIn('&lt;script&gt;', result)


class SetupHTTPTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.data = Path(self.temporary.name)
        self.app = setup.create_app(INFO, '127.0.0.1', self.data)
        self.client = TestClient(TestServer(self.app))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()
        self.temporary.cleanup()

    async def test_install_opens_setup_and_save_requires_restart(self):
        response = await self.client.get('/')
        self.assertEqual(response.status, 200)
        self.assertIn('Connect to UniFi Protect', await response.text())
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        response = await self.client.post('/umbrel-setup/save', json=FORM, headers={'X-Setup-Token': self.app['token']})
        self.assertEqual(response.status, 200)
        self.assertIn('Restart Keystone', (await response.json())['message'])
        self.assertEqual(setup.saved_network(self.data), NETWORK)
        response = await self.client.get('/')
        self.assertIn('Settings saved.', await response.text())
        self.assertFalse((self.data / 'postgres').exists())
        self.assertFalse((self.data / 'config.yaml').exists())

    async def test_csrf_and_cross_origin_requests_cannot_change_configuration(self):
        for headers in [{}, {'X-Setup-Token': 'wrong'},
                        {'X-Setup-Token': self.app['token'], 'Origin': 'https://other.invalid'}]:
            response = await self.client.post('/umbrel-setup/save', json=FORM, headers=headers)
            self.assertEqual(response.status, 403)
            self.assertFalse((self.data / 'network.json').exists())

    async def test_comparison_requires_csrf_and_active_configuration(self):
        response = await self.client.post('/umbrel-setup/compare')
        self.assertEqual(response.status, 403)
        response = await self.client.post('/umbrel-setup/compare', headers={'X-Setup-Token': self.app['token']})
        self.assertEqual(response.status, 409)

    async def test_comparison_only_probes_active_controller_and_never_changes_settings(self):
        app = setup.create_app({**INFO, 'configured': True, 'network': NETWORK}, '127.0.0.1', self.data)
        client = TestClient(TestServer(app))
        await client.start_server()
        original = json.dumps(NETWORK)
        (self.data / 'network.json').write_text(original)
        try:
            with patch.object(setup, 'bridge_probe', new_callable=AsyncMock) as probe:
                probe.side_effect = [{'port': 443, 'tcp_connected': True, 'result': 'connected', 'source_ip': '10.21.0.20'},
                                     {'port': 7442, 'tcp_connected': True, 'result': 'connected', 'source_ip': '10.21.0.20'}]
                response = await client.post('/umbrel-setup/compare', json={'host': '198.51.100.55', 'port': 22}, headers={'X-Setup-Token': app['token']})
                self.assertEqual(response.status, 200)
                report = await response.json()
                self.assertIn('Docker bridge TCP check', report['summary'])
                self.assertEqual([call.args for call in probe.await_args_list], [(NETWORK['controller_ip'], 443), (NETWORK['controller_ip'], 7442)])
            self.assertEqual((self.data / 'network.json').read_text(), original)
        finally:
            await client.close()

    async def test_bridge_probe_opens_real_tcp_and_reports_refusal(self):
        server = TestServer(web.Application())
        await server.start_server()
        port = server.port
        try:
            result = await setup.bridge_probe('127.0.0.1', port)
            self.assertTrue(result['tcp_connected'])
            self.assertEqual(result['source_ip'], '127.0.0.1')
        finally:
            await server.close()
        result = await setup.bridge_probe('127.0.0.1', port)
        self.assertFalse(result['tcp_connected'])
        self.assertEqual(result['result'], 'refused')


    async def test_unrelated_container_cannot_spoof_gateway(self):
        other = TestClient(TestServer(setup.create_app(INFO, '10.21.0.1', self.data)))
        await other.start_server()
        try:
            response = await other.get('/', headers={'X-Forwarded-For': '10.21.0.1'})
            self.assertEqual(response.status, 403)
        finally:
            await other.close()

    async def test_legacy_config_is_preserved(self):
        saved = {k: v for k, v in NETWORK.items() if k != 'managed'}
        (self.data / 'network.json').write_text(json.dumps(saved))
        response = await self.client.post('/umbrel-setup/save', json=FORM, headers={'X-Setup-Token': self.app['token']})
        self.assertEqual(response.status, 400)
        self.assertEqual(setup.saved_network(self.data), saved)

    async def test_oversized_setup_request_is_rejected(self):
        response = await self.client.post('/umbrel-setup/save', json={**FORM, 'lan_ip': 'x' * 10000}, headers={'X-Setup-Token': self.app['token']})
        self.assertEqual(response.status, 413)
        self.assertFalse((self.data / 'network.json').exists())

    async def test_dashboard_proxy_and_websockets_preserve_routes_without_credentials(self):
        upstream = web.Application()

        async def endpoint(request):
            if request.path == '/ws':
                socket = web.WebSocketResponse()
                await socket.prepare(request)
                async for message in socket:
                    await socket.send_str(message.data)
                return socket
            self.assertNotIn('Cookie', request.headers)
            self.assertNotIn('Authorization', request.headers)
            return web.json_response({'path': request.path_qs}, headers={'Set-Cookie': 'upstream=not-forwarded'})

        upstream.router.add_route('*', '/{path:.*}', endpoint)
        server = TestServer(upstream)
        await server.start_server()
        client = TestClient(TestServer(setup.create_app({**INFO, 'configured': True, 'network': NETWORK}, '127.0.0.1', self.data, str(server.make_url('')).rstrip('/'))))
        await client.start_server()
        try:
            response = await client.get('/api/status?check=1', headers={'Cookie': 'umbrel=secret', 'Authorization': 'Bearer secret'})
            self.assertEqual(response.status, 200)
            self.assertEqual(await response.json(), {'path': '/api/status?check=1'})
            self.assertNotIn('Set-Cookie', response.headers)
            async with client.ws_connect('/ws') as socket:
                await socket.send_str('ping')
                self.assertEqual((await socket.receive()).data, 'ping')
            response = await client.get('/umbrel-setup')
            self.assertIn('Network configured.', await response.text())
        finally:
            await client.close()
            await server.close()

    async def test_backend_unavailable_keeps_setup_accessible(self):
        client = TestClient(TestServer(setup.create_app({**INFO, 'configured': True, 'network': NETWORK}, '127.0.0.1', self.data, 'http://127.0.0.1:1')))
        await client.start_server()
        try:
            response = await client.get('/')
            self.assertEqual(response.status, 200)
            self.assertIn('Keystone is starting or needs attention', await response.text())
        finally:
            await client.close()


if __name__ == '__main__':
    unittest.main()
