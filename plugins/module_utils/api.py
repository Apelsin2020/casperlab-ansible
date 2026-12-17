"""Shared CasperLab HTTP transport and module entry point."""

import json
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlencode

from ansible.module_utils.basic import AnsibleModule, env_fallback


class APIError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def object_row(value):
    if not isinstance(value, dict):
        raise APIError("Expected a JSON object from CasperLab")
    return value


def rows(value):
    if not isinstance(value, list):
        raise APIError("Expected an array from CasperLab")
    return [object_row(row) for row in value]


def fields(row, *names):
    return {key: object_row(row).get(key) for key in names}


def positive(value):
    if type(value) is not int or value < 1:
        raise APIError("Expected a positive integer ID")
    return value


class Client:
    def __init__(self, token, timeout=30):
        if not token or not token.isascii() or not token.isprintable() or " " in token:
            raise APIError("Set CASPERLAB_API_TOKEN to a valid personal token")
        if not 1 <= timeout <= 300:
            raise APIError("Timeout must be between 1 and 300 seconds")
        self.token = token
        self.timeout = timeout

    def request(self, route, method="GET", body=None, signed=False, binary=False, **params):
        query = urlencode({key: value for key, value in params.items() if value is not None})
        url = "/api/" + route + ("?" + query if query else "")
        headers = {"Authorization": "Bearer " + self.token, "Accept": "application/json",
                   "User-Agent": "casperlab-ansible/1.0.0"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        conn = HTTPSConnection("lk.casperlab.ru", timeout=self.timeout)
        try:
            if signed:
                del headers["Authorization"]
            if isinstance(body, tuple):
                payload, headers["Content-Type"] = body
            else:
                payload = json.dumps(body) if body is not None else None
            conn.request(method, url, payload, headers)
            response = conn.getresponse()
            if not 200 <= response.status < 300:
                raise APIError(f"CasperLab API returned HTTP {response.status}", response.status)
            if binary:
                import base64
                return {"base64": base64.b64encode(response.read()).decode()}
            return json.loads(response.read())
        except (OSError, HTTPException) as exc:
            raise APIError("Connection failed. Check the current state before retrying.") from exc
        except ValueError as exc:
            raise APIError("Invalid JSON response from CasperLab") from exc
        finally:
            conn.close()

    def pages(self, path, **params):
        page = 1
        while True:
            result = object_row(self.request(path, page=page, **params))
            last = positive(result.get("last_page"))
            items = rows(result.get("data"))
            if result.get("current_page") != page or (not items and page < last):
                raise APIError("Invalid pagination metadata")
            yield from items
            if page >= last:
                return
            page += 1


def run(options, execute, **kwargs):
    module = AnsibleModule(
        argument_spec=dict(
            token=dict(type="str", required=True, no_log=True,
                       fallback=(env_fallback, ["CASPERLAB_API_TOKEN"])),
            timeout=dict(type="int", default=30),
            **options,
        ),
        supports_check_mode=True,
        **kwargs,
    )
    try:
        client = Client(module.params.pop("token"), module.params.pop("timeout"))
        result = execute(client, module.params, module.check_mode)
    except APIError as exc:
        module.fail_json(msg=str(exc))
    else:
        module.exit_json(**result)
