# CasperLab Cloud Ansible Collection

[Release 1.0.0](CHANGELOG.md) · [Security](SECURITY.md) · [MIT](LICENSE)

Manage VPS power and DNS records and discover servers using the [CasperLab API](https://lk.casperlab.ru/docs/api). Includes nine modules and one inventory plugin. Requires ansible-core 2.19+ on a Linux controller, including Ubuntu under WSL. No external Python SDK is required.

[Русское руководство](README.ru.md) · [Examples](examples/)

## Install

Install the local archive from the directory containing it. The collection has not been published to Galaxy.

```bash
ansible-galaxy collection install --offline ./casperlab-cloud-1.0.0.tar.gz
ansible-doc casperlab.cloud.vps_info
read -rsp 'CasperLab token: ' CASPERLAB_API_TOKEN
export CASPERLAB_API_TOKEN
```

Create a personal token with only the required scopes. Run API modules on localhost with a local connection. The token must be available on the execution host. Keep it out of playbooks, inventory and logs. A token passed via the optional `token` parameter overrides the environment. The default request timeout is 30 seconds.

## Read resources

Save this playbook as `servers.yml` and run `ansible-playbook -i localhost, servers.yml` with a `vps:read` token.

```yaml
- hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: List virtual servers
      casperlab.cloud.vps_info:
      register: servers
    - name: Count servers
      ansible.builtin.debug:
        msg: "{{ servers['items'] | length }} VPS"
```

| Module | Result or operation | Token scope |
| --- | --- | --- |
| `account_info` | Account ID, name and balance in `account` | `billing:read` |
| `service_info` | All service pages in `items` | `services:read` |
| `domain_info` | Up to 500 latest domains in `items` | `domains:read` |
| `vps_info` | All VPS pages in `items` | `vps:read` |
| `vps_live_info` | Current availability, status and uptime in `live` | `vps:read` |
| `vps_power` | Start, stop or restart a VM | `vps:write` |
| `dns_record` | Create, update or remove a DNS record | `domains:write` |

## Inventory

Use [inventory.casperlab.yml](examples/inventory.casperlab.yml) or create a file ending in `casperlab.yml` containing `plugin: casperlab.cloud.vps`. Run `ansible-inventory -i inventory.casperlab.yml --graph`. Group `casperlab_vps` uses stable names like `casperlab_42` and sets `ansible_host` to the VM IP. By default only VMs with saved status running and a usable IP are included. Set `running_only: false` to include other states. Review the inventory before running SSH tasks. Guest credentials are separate.

## Changes

Preview with `--check` first. The examples below run from the source directory. Use actual numeric VM and domain IDs.

```bash
ansible-playbook -i localhost, examples/power.yml --check -e target_vm_id=42
ansible-playbook -i localhost, examples/dns.yml --check -e target_domain_id=42 -e target_ipv4=192.0.2.10
unset CASPERLAB_API_TOKEN
```

Power changes require `confirm: true` outside check mode. The example uses `-e allow_power=true`. Started and stopped compare the requested and live states. Restarted sends a command on every run against a running VM. The module reports command submission and does not wait for the guest to boot.

DNS matches the exact owner, type and content. Use `previous_content` to replace an existing value. Otherwise a new value can coexist with other records when DNS permits. Supported types are A, AAAA, CNAME and TXT. Use `@` for the zone apex. Custom TTL (60–604800 seconds) requires a zone supporting it and may affect other records of the same name and type. Protect private TXT values using Ansible Vault and task-level `no_log: true`.

## Development

Run `bash tests/check.sh` from the source root. The test suite uses a dummy token and a simulated API. The optional `ansible-playbook -i localhost, tests/live.yml --check` requires all four read scopes and does not contact the guests.

## Service management

Use `casperlab.cloud.service_manage` with `action: auto_renew`, `service_id` and boolean `enabled`, or `action: cancel` and `service_id` (services:write). For `action: delete_vm` supply `vm_id` (vps:write). Run with `--check` first. Actual writes require `confirm_id` equal to the selected ID. [Preview playbook](examples/cancel-preview.yml).

Cancellation of a VPS service destroys the linked VM. Deleting a VM can also cancel its service. Use one operation only. Check the cancellation preview first. Never automatically retry a write after a timeout.

## Operations in 1.0.0

See the [operation and token scope reference](OPERATIONS.md) for VPS orders and plans, backups, snapshots, firewall, hosting databases and email, domains, SSL, tickets and webhooks. Confirm writes with the exact operation name. Check IDs and prices before ordering. Restores overwrite data. Check state after timeouts before retrying. Keep responses out of logs as they can contain secrets.

Writes run once per invocation. Guard repeated runs. Check mode validates locally for writes. GET and executed check_promo return result.

 ```yaml
- name: Preview snapshot
  casperlab.cloud.cloud_operation:
    operation: create_snapshot
    params: {vm_id: 42, name: before}
    # confirmation: create_snapshot
  check_mode: true
  run_once: true
  delegate_to: localhost
  no_log: true
```

## Infrastructure in 0.4.0

The [catalog](OPERATIONS.md) adds 30 operations for monitoring, disks, IPs, PTR, offsite backups, billing and offers. Use additional GB for disk_quote and the final size for grow_disk or grow_system_disk. Growth is irreversible. set_alerts replaces all five settings. Disk deletion and offsite restore require confirm=true and operation confirmation. Verify prices and check remote state before retrying.

```yaml
- name: Quote an additional disk
  casperlab.cloud.cloud_operation:
    operation: disk_quote
    params: {vm_id: 7, size_gb: 20}
  delegate_to: localhost
  run_once: true
```

## VPS management in 0.5.0

See the [catalog](OPERATIONS.md) for 18 new operations. Choose one node image for reinstall or rescue. Provide a public SSH key or password for clones and reinstalls. Reinstallation erases data. Both reinstall and network reset require confirm=true and operation confirmation. Check clone and image storage fees. Pass mbps, monthly and charge from one vps_traffic offer to set_speed. Keep passwords, user_data, app output and console sessions out of logs.

vps_console returns console_url for interactive login. Use Ansible Vault and no_log for secrets.

```yaml
- name: Inspect images
  casperlab.cloud.cloud_operation:
    operation: node_images
    params: {vm_id: 42}
  delegate_to: localhost
  run_once: true
```

## Hosting in 0.6.0

See the [catalog](OPERATIONS.md) for all 84 additions. Use the hosting service_id and confirm writes by name. Select web, db, mail, cron and dns explicitly for restores. Review plan and add-on charges. Deployment and uploads can overwrite files. Use paths under web/. File transfers are buffered in memory with base64 content. Keep passwords and signed links out of logs.

Set return_result: true for hosting write responses and use no_log: true on every task handling credentials or downloads. Signed downloads are skipped in check mode.

 ```yaml
- name: Preview Git deployment
  casperlab.cloud.cloud_operation:
    operation: deploy_git
    params: {service_id: 7, domain: example.org}
  check_mode: true
  no_log: true
  delegate_to: localhost
  run_once: true
```

## Domains, monitoring, billing and support in 0.7.0

The [catalog](OPERATIONS.md) adds 52 operations. Confirm writes with the exact operation name. Review the invoice and billing profile before paying. After a timeout check invoice_status before retrying. Domain transfer and WHOIS privacy can incur charges.

Use the message attachment's stored_name for download_attachment. SDK downloads return base64. The download_ssl archive may include a private key. Reading webhook_secret requires webhooks:write. Keep files and passwords out of logs.

Set return_result: true to capture write responses. Use no_log: true. Payments require confirmation: pay_invoice. Guard against repeated playbook runs.

```yaml
- name: Read the site monitor
  casperlab.cloud.cloud_operation:
    operation: get_monitor
    params:
      service_id: 7
  register: site_status
  no_log: true
  run_once: true
  delegate_to: localhost
```
