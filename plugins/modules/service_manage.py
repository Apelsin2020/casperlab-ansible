#!/usr/bin/python

DOCUMENTATION = r"""
---
module: service_manage
short_description: Manage renewal, cancel a service or delete a VM
description:
  - Uses one service ID or VM ID. Cancellation of a VPS service destroys the linked server.
  - Use check mode to preview changes. An actual change requires a matching confirmation ID.
version_added: "0.2.0"
author: CasperLab
extends_documentation_fragment:
  - casperlab.cloud.auth
options:
  service_id:
    description: Numeric service ID for renewal or cancellation.
    type: int
  vm_id:
    description: Numeric VM ID for deletion.
    type: int
  action:
    description: Operation to perform.
    type: str
    choices: [auto_renew, cancel, delete_vm]
    required: true
  enabled:
    description: Requested automatic renewal setting.
    type: bool
  confirm_id:
    description: Repeat the target ID outside check mode.
    type: int
"""

EXAMPLES = r"""
- name: Preview the refund without cancelling
  casperlab.cloud.service_manage:
    service_id: 42
    action: cancel
  check_mode: true
  delegate_to: localhost
  run_once: true
"""

RETURN = r"""
refund:
  description: Estimated refund in check mode or actual refund when available.
  type: int
  returned: when applicable
"""

from ansible_collections.casperlab.cloud.plugins.module_utils.api import APIError, object_row, positive, run


def execute(client, params, check):
    action = params["action"]
    vm = action == "delete_vm"
    target = positive(params["vm_id" if vm else "service_id"])
    path = ("vms/" if vm else "services/") + str(target)
    if action != "auto_renew" and params.get("enabled") is not None:
        raise APIError("enabled only applies to auto_renew")
    try:
        current = object_row(client.request(path))
    except APIError as exc:
        if exc.status == 404 and action != "auto_renew":
            return dict(changed=False)
        raise
    if current.get("id") != target or not current.get("status"):
        raise APIError("Unexpected resource identity or state")

    if action == "auto_renew":
        enabled = params.get("enabled")
        if type(enabled) is not bool or type(current.get("auto_renew")) is not bool:
            raise APIError("Expected boolean auto_renew setting")
        if current["auto_renew"] == enabled:
            return dict(changed=False)
        if not check:
            if params.get("confirm_id") != target:
                raise APIError("Set confirm_id to the service ID")
            result = object_row(client.request(path, "PUT", {"auto_renew": enabled}))
            if result.get("auto_renew") is not enabled:
                raise APIError("Could not verify the renewal change")
        return dict(changed=True)

    if current["status"] in ("cancelled", "deleted", "deleting"):
        return dict(changed=False)
    if vm:
        if current["status"] in ("creating", "restoring", "maintenance"):
            raise APIError("VM cannot be deleted in this state")
        preview = {}
    else:
        preview = object_row(client.request(path + "/cancel"))
        if preview.get("cancellable") is not True:
            raise APIError("Service is not cancellable")
    if check:
        return dict(changed=True, refund=preview.get("refund"))
    if params.get("confirm_id") != target:
        raise APIError("Destructive operation requires confirm_id matching the target")
    result = object_row(client.request(path, "DELETE"))
    return dict(changed=True, refund=result.get("refund"))


def main():
    run(dict(
        service_id=dict(type="int"),
        vm_id=dict(type="int"),
        action=dict(type="str", required=True, choices=["auto_renew", "cancel", "delete_vm"]),
        enabled=dict(type="bool"),
        confirm_id=dict(type="int"),
    ), execute, mutually_exclusive=[["service_id", "vm_id"]],
        required_if=[["action", "auto_renew", ["service_id", "enabled"]],
                     ["action", "cancel", ["service_id"]], ["action", "delete_vm", ["vm_id"]]])


if __name__ == "__main__":
    main()
