import unittest
import json
from pathlib import Path

from unittest.mock import Mock

from ansible_collections.casperlab.cloud.plugins.modules.cloud_operation import execute, APIError
from ansible_collections.casperlab.cloud.plugins.module_utils.catalog import CATALOG

PORTAL = json.loads(Path(__file__).with_name("portal.json").read_text())
HOSTING = json.loads(Path(__file__).with_name("hosting.json").read_text())


class OperationsTest(unittest.TestCase):
    def test_catalog(self):
        for name, spec in CATALOG.items():
            with self.subTest(operation=name):
                client = Mock()
                client.request.return_value = {"secret": "hidden"}
                values = {"s": "demo", "i": 7, "a": [], "o": {}, "b": True}
                params = PORTAL.get(name) or HOSTING.get(name) or {k: values[spec["fields"][k]] for k in spec["required"]}
                for key, value in dict(cpu=80, mem=85, disk=90, mode="hourly", billing_period=3).items():
                    if name not in HOSTING and key in params:
                        params[key] = value
                if name in {"reinstall_vps", "enter_rescue"}:
                    params["iso_image_id"] = 2
                if name in {"reinstall_vps", "clone_vps"}:
                    params["ssh_keys"] = "public-test-key"
                if name == "format_disk":
                    params["mount"] = "/mnt/data"
                if name == "set_speed":
                    params["mbps"] = 500
                if name == "import_iso":
                    params["url"] = "https://example.org/demo.iso"
                options = dict(operation=name, params=params)
                write = spec["method"] != "GET"
                if write:
                    self.assertEqual(name not in {"check_promo", "vps_console"}, execute(client, options, True)["changed"])
                    with self.assertRaises(APIError):
                        execute(client, options, False)
                    client.request.assert_not_called()
                    options["confirmation"] = name
                result = execute(client, options, False)
                if name == "vps_console":
                    self.assertEqual(result, dict(changed=False, console_url="https://lk.casperlab.ru/console/7"))
                    client.request.assert_not_called()
                    continue
                self.assertEqual(write and name != "check_promo", result["changed"])
                if name == "check_promo":
                    self.assertIn("result", result)
                elif write:
                    self.assertNotIn("hidden", str(result))
                client.request.assert_called_once()
