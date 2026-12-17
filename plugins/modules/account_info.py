#!/usr/bin/python

DOCUMENTATION = r"""
---
module: account_info
short_description: Read the account and balance
description:
  - Read the account and balance.
version_added: "0.1.0"
author: CasperLab
extends_documentation_fragment:
  - casperlab.cloud.auth
"""

EXAMPLES = r"""
- name: Read the account and balance
  casperlab.cloud.account_info: {}
  delegate_to: localhost
  run_once: true
"""

RETURN = r"""
account:
  description: Account ID, name and decimal balance.
  type: dict
  returned: success
"""

from ansible_collections.casperlab.cloud.plugins.module_utils.api import fields, object_row, run


def execute(client, params, check):
    data = object_row(client.request("auth/user"))
    return dict(changed=False, account=fields(data.get("userData"), "id", "name", "balance"))


def main():
    run({}, execute)


if __name__ == "__main__":
    main()
