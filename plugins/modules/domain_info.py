#!/usr/bin/python

DOCUMENTATION = r"""
---
module: domain_info
short_description: List registered domains
description:
  - List registered domains.
version_added: "0.1.0"
author: CasperLab
extends_documentation_fragment:
  - casperlab.cloud.auth
"""

EXAMPLES = r"""
- name: List registered domains
  casperlab.cloud.domain_info: {}
  delegate_to: localhost
  run_once: true
"""

RETURN = r"""
items:
  description: List registered domains with selected public fields.
  returned: success
  type: list
  elements: dict
"""

from ansible_collections.casperlab.cloud.plugins.module_utils.api import fields, rows, run


def execute(client, params, check):
    data = rows(client.request("domains"))
    items = [fields(row, "id", "name", "status", "expires_at") for row in data]
    return dict(changed=False, items=items)


def main():
    run({}, execute)


if __name__ == "__main__":
    main()
