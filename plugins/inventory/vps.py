"""Discover CasperLab virtual servers without contacting the guests."""

DOCUMENTATION = r"""
name: vps
short_description: Discover virtual servers in CasperLab
description:
  - Reads E(CASPERLAB_API_TOKEN) on the controller. Requires C(vps:read).
  - Use a file ending in C(casperlab.yml) or C(casperlab.yaml).
  - Skips VMs without a usable IP address.
author: CasperLab
options:
  plugin:
    description: Inventory plugin name.
    required: true
    choices: [casperlab.cloud.vps]
  running_only:
    description: Include only VMs with saved status running.
    type: bool
    default: true
"""

EXAMPLES = r"""
plugin: casperlab.cloud.vps
running_only: true
"""

import ipaddress
import os

from ansible.errors import AnsibleParserError
from ansible.plugins.inventory import BaseInventoryPlugin
from ansible_collections.casperlab.cloud.plugins.module_utils.api import APIError, Client, positive


class InventoryModule(BaseInventoryPlugin):
    NAME = "casperlab.cloud.vps"

    def verify_file(self, path):
        return super().verify_file(path) and path.endswith(("casperlab.yml", "casperlab.yaml"))

    def parse(self, inventory, loader, path, cache=True):
        super().parse(inventory, loader, path, cache)
        self._read_config_data(path)
        try:
            client = Client(os.getenv("CASPERLAB_API_TOKEN"))
            hosts = {}
            for row in client.pages("vms"):
                if self.get_option("running_only") and row.get("status") != "running":
                    continue
                try:
                    address = ipaddress.ip_address(str(row.get("ip_address")))
                except ValueError:
                    continue
                if address.is_unspecified or address.is_loopback or address.is_multicast or "%" in str(address):
                    continue
                vm_id = positive(row.get("id"))
                hosts[vm_id] = (str(address), row)
        except APIError as exc:
            raise AnsibleParserError(str(exc)) from exc

        group = self.inventory.add_group("casperlab_vps")
        for vm_id, (address, row) in hosts.items():
            host = f"casperlab_{vm_id}"
            self.inventory.add_host(host, group=group)
            self.inventory.set_variable(host, "ansible_host", address)
            self.inventory.set_variable(host, "casperlab_id", vm_id)
            self.inventory.set_variable(host, "casperlab_name", row.get("name"))
            self.inventory.set_variable(host, "casperlab_status", row.get("status"))
