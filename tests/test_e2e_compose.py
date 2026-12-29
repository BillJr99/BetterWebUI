"""Check the end-to-end stack without starting containers or reading a key."""

from pathlib import Path
from unittest import TestCase

import yaml


class TestServiceKeyMount(TestCase):
    def test_gui_services_share_one_read_only_key_file(self):
        compose = Path(__file__).resolve().parents[1] / "deploy" / "docker-compose.e2e.yml"
        services = yaml.safe_load(compose.read_text(encoding="utf-8"))["services"]
        for name in ("betterwebui", "autogui", "osso"):
            with self.subTest(service=name):
                service = services[name]
                self.assertEqual(service.get("environment", {}).get("GUI_SERVICE_KEY_FILE"), "/run/bwui-service.key")
                self.assertIn(
                    "${GUI_SERVICE_KEY_FILE:-./local-keys/service.key}:/run/bwui-service.key:ro",
                    service.get("volumes", []),
                )

    def test_gui_requests_use_loopback_and_keep_the_host_test_ports(self):
        compose = Path(__file__).resolve().parents[1] / "deploy" / "docker-compose.e2e.yml"
        services = yaml.safe_load(compose.read_text(encoding="utf-8"))["services"]
        web = services["betterwebui"]
        for name, port in (("autogui", 8002), ("osso", 5001)):
            with self.subTest(service=name):
                self.assertEqual(services[name].get("network_mode"), "service:betterwebui")
                self.assertNotIn("ports", services[name])
                self.assertIn(f"127.0.0.1:{port}:{port}", web["ports"])
                self.assertIn(f"http://127.0.0.1:{port}", web["environment"][f"{name.upper()}_BASE_URL"])
