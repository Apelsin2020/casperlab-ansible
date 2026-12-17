#!/usr/bin/python

DOCUMENTATION = r"""
---
module: cloud_operation
short_description: Execute a named CasperLab API operation once
description:
  - See OPERATIONS.md for parameters and token scopes.
  - Writes are imperative. Guard repeated playbook runs and use run_once.
  - Check mode validates write parameters locally.
version_added: "0.3.0"
author: CasperLab
extends_documentation_fragment:
  - casperlab.cloud.auth
options:
  operation:
    description: Exact operation name.
    type: str
    required: true
  params:
    description: Flat dictionary of operation parameters including target IDs.
    type: dict
    default: {}
  return_result:
    description: Include the API response for writes. Protect the task with no_log.
    type: bool
    default: false
  confirmation:
    description: Repeat the operation name to execute a write.
    type: str
"""

EXAMPLES = r"""
- name: Preview a snapshot
  casperlab.cloud.cloud_operation:
    operation: create_snapshot
    params: {vm_id: 42, name: before}
  check_mode: true
  run_once: true
  delegate_to: localhost
"""

RETURN = r"""
result:
  description: Parsed API response on reads, promo checks and requested writes.
  type: raw
  returned: on reads, executed promo checks and requested writes
"""

from ansible_collections.casperlab.cloud.plugins.module_utils.api import APIError, run
from ansible_collections.casperlab.cloud.plugins.module_utils.operations import SIGNED, prepare


def execute(client, options, check):
    name = options["operation"]
    try:
        method, path, data = prepare(name, options["params"], name if check else options.get("confirmation"))
    except ValueError as exc:
        raise APIError(str(exc)) from exc
    if name == "vps_console":
        return dict(changed=False, console_url="https://lk.casperlab.ru/console/" + str(options["params"]["vm_id"]))
    if check and name in SIGNED:
        return dict(changed=False, skipped=True)
    if method == "GET":
        if name.startswith("download_"):
            result = client.request(path, signed=name in SIGNED, binary=True, **data)
        else:
            result = client.request(path, **data)
        if name == "vps_app" and isinstance(result, dict):
            result.pop("text", None)
        return dict(changed=False, result=result)
    if name == "check_promo":
        if check:
            return dict(changed=False, skipped=True)
        return dict(changed=False, result=client.request(path, method=method, body=data))
    if not check:
        if name == "delete_file":
            result = client.request(path, method=method, **data)
        else:
            result = client.request(path, method=method, body=data or None)
        if options.get("return_result"):
            return dict(changed=True, operation=name, result=result)
    return dict(changed=True, operation=name)


if __name__ == "__main__":
    run(dict(operation=dict(type="str", required=True),
             params=dict(type="dict", default={}, no_log=True),
             return_result=dict(type="bool", default=False), confirmation=dict(type="str")), execute)
