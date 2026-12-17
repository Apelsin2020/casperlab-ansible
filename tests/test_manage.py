import unittest
from unittest.mock import Mock

from ansible_collections.casperlab.cloud.plugins.modules.service_manage import APIError, execute


class Manage(unittest.TestCase):
    def test_auto_renew(self):
        client = Mock()
        params = dict(action="auto_renew", enabled=False, service_id=7, confirm_id=7)
        current = dict(id=7, status="active", auto_renew=True)
        changed = dict(current, auto_renew=False)
        client.request.side_effect = [current, changed, changed]
        self.assertTrue(execute(client, params, False)["changed"])
        client.request.assert_called_with("services/7", "PUT", {"auto_renew": False})
        self.assertFalse(execute(client, params, False)["changed"])

    def test_delete(self):
        for action, key, path in [("cancel", "service_id", "services/1"), ("delete_vm", "vm_id", "vms/1")]:
            client = Mock()
            client.request.return_value = dict(id=1, status="running", cancellable=True, refund=12)
            params = {key: 1, "action": action}
            self.assertTrue(execute(client, params, True)["changed"])
            with self.assertRaises(APIError):
                execute(client, dict(params, confirm_id=2), False)
            self.assertTrue(all(len(c.args) == 1 for c in client.request.call_args_list))
            self.assertTrue(execute(client, dict(params, confirm_id=1), False)["changed"])
            client.request.assert_called_with(path, "DELETE")
            client.request.side_effect = APIError("gone", 404)
            self.assertFalse(execute(client, params, False)["changed"])
            client.request.side_effect = APIError("forbidden", 403)
            with self.assertRaises(APIError):
                execute(client, params, False)
