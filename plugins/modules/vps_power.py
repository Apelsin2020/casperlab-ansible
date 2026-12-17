#!/usr/bin/python

DOCUMENTATION = r"""
---
module: vps_power
short_description: Manage virtual server power
description:
  - Manage virtual server power.
version_added: "0.1.0"
author: CasperLab
extends_documentation_fragment:
  - casperlab.cloud.auth
options:
  vm_id:
    description: Numeric VM ID, not a service ID.
    type: int
    required: true
  state:
    description: Desired state. Restarted always requests a restart on a running VM.
    type: str
    choices: [started, stopped, restarted]
    required: true
  confirm:
    description: Explicitly allow a power operation outside check mode.
    type: bool
    default: false
"""

EXAMPLES = r"""
- name: Manage virtual server power
  casperlab.cloud.vps_power:
    vm_id: 42
    state: started
    confirm: true
  delegate_to: localhost
  run_once: true
"""

RETURN = r"""
previous_status:
  description: Live status before the operation.
  type: str
  returned: success
action:
  description: Requested command or none.
  type: str
  returned: success
"""

from ansible_collections.casperlab.cloud.plugins.module_utils.api import APIError, object_row, positive, run


def execute(client, params, check):
    path = f"vms/{positive(params['vm_id'])}"
    live = object_row(client.request(path + "/live"))
    status = live.get("status")
    if live.get("available") is not True or status not in ("running", "stopped"):
        raise APIError("No stable live state. No power command sent.")
    state = params["state"]
    if state == "restarted" and status != "running":
        raise APIError("Only a running VM can be restarted")
    action = {"started": "start", "stopped": "stop", "restarted": "restart"}[state]
    if (status, action) in (("running", "start"), ("stopped", "stop")):
        return dict(changed=False, previous_status=status, action="none")
    if not check:
        if not params["confirm"]:
            raise APIError("Set confirm=true to authorize this power operation")
        client.request(path + "/" + action, "POST")
    return dict(changed=True, previous_status=status, action=action)


def main():
    run(dict(
        vm_id=dict(type="int", required=True),
        state=dict(type="str", required=True, choices=["started", "stopped", "restarted"]),
        confirm=dict(type="bool", default=False),
    ), execute)


if __name__ == "__main__":
    main()
