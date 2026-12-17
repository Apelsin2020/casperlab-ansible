#!/usr/bin/python

DOCUMENTATION = r"""
---
module: service_info
short_description: List services
description:
  - List services.
version_added: "0.1.0"
author: CasperLab
extends_documentation_fragment:
  - casperlab.cloud.auth
"""

EXAMPLES = r"""
- name: List services
  casperlab.cloud.service_info: {}
  delegate_to: localhost
  run_once: true
"""

RETURN = r"""
items:
  description: List services with selected public fields.
  returned: success
  type: list
  elements: dict
"""

from ansible_collections.casperlab.cloud.plugins.module_utils.api import fields, run


def execute(client, params, check):
    data = client.pages("services")
    items = [fields(row, "id", "name", "status", "type", "expires_at") for row in data]
    return dict(changed=False, items=items)


def main():
    run({}, execute)


if __name__ == "__main__":
    main()
