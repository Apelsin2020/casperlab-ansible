"""Offline test processes only. Replace HTTPS with a persistent fake zone and VM."""
import http.client
import json
import os
from pathlib import Path


class FakeConnection:
    status = 200

    def __init__(self, host, timeout):
        assert host == "lk.casperlab.ru"
        self.path = Path(os.environ["CASPERLAB_TEST_STATE"])
        self.state = json.loads(self.path.read_text()) if self.path.exists() else {"records": [], "status": "stopped"}

    def request(self, method, url, body, headers):
        assert headers["Authorization"] == "Bearer dummy"
        self.data = {"message": "ok"}
        if url == "/api/services/7":
            if method == "PUT":
                self.state["renew"] = json.loads(body)["auto_renew"]
            elif method == "DELETE":
                self.state["cancelled"] = True
            self.data = dict(id=7, status="cancelled" if self.state.get("cancelled") else "active",
                             auto_renew=self.state.get("renew", True))
        elif url == "/api/services/7/cancel" and method == "GET":
            self.data = dict(cancellable=True, refund=10)
        elif url == "/api/vms/3":
            if method == "DELETE":
                self.state["removed"] = True
            self.data = dict(id=3, status="deleting" if self.state.get("removed") else "running")
        elif url == "/api/domains/42/dns":
            if method == "GET":
                self.data = dict(records=self.state["records"], ttl_editable=True)
            elif method == "POST":
                assert not self.state["records"]
                self.state["records"].append(json.loads(body))
            elif method == "DELETE":
                self.state["records"].remove(json.loads(body))
            else:
                raise AssertionError(method)
        elif url == "/api/vms/1/live" and method == "GET":
            self.data = dict(available=True, status=self.state["status"])
        elif url == "/api/vms/1/start" and method == "POST":
            assert self.state["status"] == "stopped"
            self.state["status"] = "running"
        elif url == "/api/vms?page=1" and method == "GET":
            self.data = dict(current_page=1, last_page=1, data=[
                dict(id=1, name="demo", status=self.state["status"], ip_address="192.0.2.1"),
                dict(id=2, name="other", status="stopped", ip_address="192.0.2.2"),
            ])
        else:
            raise AssertionError(url)
        if method != "GET":
            self.path.write_text(json.dumps(self.state))

    def getresponse(self):
        return self

    def read(self):
        return json.dumps(self.data).encode()

    def close(self):
        pass


if os.environ.get("CASPERLAB_TEST_STATE") and os.environ.get("CASPERLAB_API_TOKEN") == "dummy":
    http.client.HTTPSConnection = FakeConnection
