#!/usr/bin/python

DOCUMENTATION = r"""
---
module: vps_live_info
short_description: Read current VPS status and uptime
description:
  - Read current VPS status and uptime.
version_added: "0.1.0"
author: CasperLab
extends_documentation_fragment:
  - casperlab.cloud.auth
options:
  vm_id:
    description: Numeric VM ID.
    required: true
    type: int
"""

EXAMPLES = r"""
- name: Read current VPS status and uptime
  casperlab.cloud.vps_live_info:
    vm_id: 42
  delegate_to: localhost
  run_once: true
"""

RETURN = r"""
live:
  description: Availability, power status and uptime in seconds.
  type: dict
  returned: success
"""

from ansible_collections.casperlab.cloud.plugins.module_utils.api import fields, positive, run


def execute(client, params, check):
    data = client.request(f"vms/{positive(params['vm_id'])}/live")
    return dict(changed=False, live=fields(data, "available", "status", "uptime"))


def main():
    run(dict(vm_id=dict(type="int", required=True)), execute)


if __name__ == "__main__":
    main()
