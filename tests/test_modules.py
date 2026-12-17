import unittest
from unittest.mock import Mock, patch

from ansible_collections.casperlab.cloud.plugins.module_utils.api import APIError, Client
from ansible_collections.casperlab.cloud.plugins.modules import dns_record, vps_power, vps_info


class Modules(unittest.TestCase):
    def setUp(self):
        self.api = Mock()
        self.params = dict(domain_id=42, type="A", subdomain="www", content="192.0.2.1",
                           previous_content=None, ttl=None, state="present")
        self.record = dict(type="A", subdomain="www", content="192.0.2.1", ttl=600)
        self.zone = dict(records=[self.record], ttl_editable=True)
        self.api.request.return_value = self.zone

    def dns(self, check=False, **args):
        return dns_record.execute(self.api, {**self.params, **args}, check)

    def test_existing(self):
        self.assertFalse(self.dns()["changed"])
        self.api.request.assert_called_once_with("domains/42/dns")

    def test_keep_neighbours(self):
        self.assertEqual(self.dns(content="192.0.2.2")["action"], "create")
        self.assertEqual(self.api.request.call_args.args[1], "POST")
        self.assertFalse(self.dns(content="192.0.2.2", state="absent")["changed"])

    def test_replacement(self):
        args = dict(previous_content="192.0.2.1", content="192.0.2.2")
        self.assertTrue(self.dns(**args)["changed"])
        _, method, payload = self.api.request.call_args.args
        self.assertEqual(method, "PUT")
        self.assertEqual(payload["old"]["content"], "192.0.2.1")
        self.assertEqual(payload["ttl"], 600)
        self.record["content"] = args["content"]
        self.assertFalse(self.dns(**args)["changed"])

    def test_ambiguous_update(self):
        self.zone["records"].append({**self.record, "content": "192.0.2.2"})
        with self.assertRaises(APIError):
            self.dns(previous_content="192.0.2.2")
        self.api.request.assert_called_once()

    def test_dns_check(self):
        for args in [dict(ttl=700), dict(state="absent"), dict(content="192.0.2.5")]:
            self.assertTrue(self.dns(check=True, **args)["changed"])
        for call in self.api.request.call_args_list:
            self.assertEqual(call.args, ("domains/42/dns",))

    def test_exact_value_for_delete(self):
        self.record.update(type="CNAME", content="Example.ORG.")
        self.dns(type="CNAME", content="example.org", state="absent")
        _, method, payload = self.api.request.call_args.args
        self.assertEqual(method, "DELETE")
        self.assertEqual(payload["content"], "Example.ORG.")

    def test_invalid_or_uneditable(self):
        self.zone["ttl_editable"] = False
        for args in [dict(ttl=90), dict(content="bad"), dict(domain_id=-1), dict(subdomain="a/b"),
                     dict(type="TXT", content="a  b"), dict(type="AAAA", content="127.0.0.1")]:
            with self.assertRaises(APIError):
                self.dns(**args)

    def test_power(self):
        for status, state, action in [("running", "stopped", "stop"), ("running", "restarted", "restart"),
                                      ("stopped", "started", "start")]:
            self.api.request.return_value = dict(available=True, status=status)
            params = dict(vm_id=1, state=state, confirm=True)
            self.assertTrue(vps_power.execute(self.api, params, False)["changed"])
            self.api.request.assert_called_with("vms/1/" + action, "POST")

    def test_no_unconfirmed_or_unavailable(self):
        params = dict(vm_id=42, state="started", confirm=False)
        self.api.request.return_value = dict(available=True, status="stopped")
        self.assertTrue(vps_power.execute(self.api, params, True)["changed"])
        with self.assertRaises(APIError):
            vps_power.execute(self.api, params, False)
        self.api.request.return_value = dict(available=False)
        with self.assertRaises(APIError):
            vps_power.execute(self.api, {**params, "confirm": True}, False)
        for call in self.api.request.call_args_list:
            self.assertEqual(call.args, ("vms/42/live",))

    def test_http_and_pagination(self):
        with patch("ansible_collections.casperlab.cloud.plugins.module_utils.api.HTTPSConnection") as factory:
            response = factory.return_value.getresponse.return_value
            response.status = 200
            response.read.side_effect = [
                b'{"current_page":1,"last_page":2,"data":[{"id":1,"user_data":"private"}]}',
                b'{"current_page":2,"last_page":2,"data":[{"id":2}]}',
            ]
            result = vps_info.execute(Client("dummy"), {}, False)
            self.assertEqual([item["id"] for item in result["items"]], [1, 2])
            self.assertNotIn("private", str(result))
            self.assertEqual(factory.return_value.request.call_args.args[1], "/api/vms?page=2")

    def test_no_redirects_or_retries(self):
        with patch("ansible_collections.casperlab.cloud.plugins.module_utils.api.HTTPSConnection") as factory:
            for status in (302, 401, 403, 429, 503):
                factory.return_value.getresponse.return_value.status = status
                with self.assertRaisesRegex(APIError, str(status)):
                    Client("dummy").request("vms/1/start", "POST")
            self.assertEqual(factory.return_value.request.call_count, 5)
