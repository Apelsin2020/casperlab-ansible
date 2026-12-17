#!/usr/bin/python

DOCUMENTATION = r"""
---
module: dns_record
short_description: Manage one DNS record in a CasperLab zone
description:
  - Manage one DNS record in a CasperLab zone.
version_added: "0.1.0"
author: CasperLab
extends_documentation_fragment:
  - casperlab.cloud.auth
options:
  domain_id:
    description: Numeric domain ID.
    required: true
    type: int
  type:
    description: DNS record type.
    type: str
    required: true
    choices: [A, AAAA, CNAME, TXT]
  subdomain:
    description: Relative owner name or C(@) for the apex.
    type: str
    required: true
  content:
    description: Record value to match.
    type: str
    required: true
  previous_content:
    description: Explicit value to replace when changing content.
    type: str
  ttl:
    description: Seconds from 60 through 604800 on zones with editable TTL.
    type: int
  state:
    description: Ensure the exact record is present or absent.
    choices: [present, absent]
    default: present
    type: str
"""

EXAMPLES = r"""
- name: Manage one DNS record in a CasperLab zone
  casperlab.cloud.dns_record:
    domain_id: 42
    type: A
    subdomain: demo
    content: 192.0.2.10
  delegate_to: localhost
  run_once: true
"""

RETURN = r"""
action:
  description: Operation performed or predicted.
  type: str
  returned: success
"""

import ipaddress
import re

from ansible_collections.casperlab.cloud.plugins.module_utils.api import APIError, object_row, positive, rows, run


def key(kind, value):
    if not isinstance(value, str) or not value:
        raise APIError("Missing DNS content")
    if kind in ("A", "AAAA"):
        try:
            addr = ipaddress.ip_address(value)
        except ValueError as exc:
            raise APIError("Invalid address") from exc
        if addr.version != (4 if kind == "A" else 6) or "%" in value:
            raise APIError("Address does not match the record type")
        return str(addr)
    if kind == "CNAME":
        if len(value) > 254 or not re.fullmatch(r"([a-z0-9_](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9-]{2,63}\.?", value.lower()):
            raise APIError("Invalid CNAME target")
        return value.lower().rstrip(".")
    if len(value) > 4096 or " ".join(value.split()) != value:
        raise APIError("Use 1-4096 characters and single spaces in TXT values")
    return value


def execute(client, params, check):
    path = f"domains/{positive(params['domain_id'])}/dns"
    kind, content = params["type"], params["content"]
    name = params["subdomain"].strip().lower().rstrip(".")
    if len(name) > 255 or not re.fullmatch(r"@|\*|(?:\*\.)?[a-z0-9_](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9_](?:[a-z0-9-]{0,61}[a-z0-9])?)*", name):
        raise APIError("Invalid relative subdomain")
    wanted = key(kind, content)
    previous = params["previous_content"]
    ttl = params["ttl"]
    absent = params["state"] == "absent"
    if absent and (previous is not None or ttl is not None):
        raise APIError("Omit previous_content and ttl for state=absent")
    zone = object_row(client.request(path))
    if ttl is not None and (not 60 <= ttl <= 604800 or zone.get("ttl_editable") is not True):
        raise APIError("TTL must be supported by this zone and in the range 60-604800")
    matching = {}
    conflict = False
    for row in rows(zone.get("records")):
        if not all(isinstance(row.get(k), str) for k in ("type", "subdomain", "content")):
            raise APIError("Incomplete DNS response")
        if row["subdomain"] != name:
            continue
        if row["type"] == kind:
            matching[key(kind, row["content"])] = row
        if "CNAME" in (kind, row["type"]):
            conflict = True
    current = matching.get(wanted)
    payload = dict(type=kind, subdomain=name, content=content)
    if absent:
        if current is None:
            return dict(changed=False, action="none")
        payload["content"] = current["content"]
        method = "DELETE"
    else:
        if previous is not None:
            old = matching.get(key(kind, previous))
            if old and current and old is not current:
                raise APIError("Both values exist. Resolve the duplicate before replacing.")
            if not old and not current:
                raise APIError("Neither the previous nor the desired record exists")
        else:
            old = None
        if current and (ttl is None or current.get("ttl") == ttl):
            return dict(changed=False, action="none")
        original = current or old
        if original:
            method = "PUT"
            payload["old"] = dict(type=kind, subdomain=name, content=original["content"])
            if ttl is None and zone.get("ttl_editable"):
                ttl = original.get("ttl")
        elif conflict:
            raise APIError("CNAME conflict. Use previous_content to replace an existing CNAME.")
        else:
            method = "POST"
        if ttl is not None:
            payload["ttl"] = ttl
    if not check:
        client.request(path, method, payload)
    return dict(changed=True, action={"POST": "create", "PUT": "update", "DELETE": "delete"}[method])


def main():
    run(dict(
        domain_id=dict(type="int", required=True),
        type=dict(type="str", required=True, choices=["A", "AAAA", "CNAME", "TXT"]),
        subdomain=dict(type="str", required=True),
        content=dict(type="str", required=True),
        previous_content=dict(type="str"),
        ttl=dict(type="int"),
        state=dict(type="str", choices=["present", "absent"], default="present"),
    ), execute)


if __name__ == "__main__":
    main()
