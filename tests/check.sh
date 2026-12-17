#!/usr/bin/env bash
set -euo pipefail

work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
export ANSIBLE_COLLECTIONS_PATH="$work/collections"
export PYTHONDONTWRITEBYTECODE=1
export CASPERLAB_API_TOKEN=dummy
ansible-galaxy collection build --output-path "$work"
ansible-galaxy collection install --offline --force -p "$ANSIBLE_COLLECTIONS_PATH" "$work/casperlab-cloud-1.0.0.tar.gz"
export PYTHONPATH="$ANSIBLE_COLLECTIONS_PATH:${PYTHONPATH:-}"
python3 -m unittest discover -s tests
for play in examples/{overview,dns,power,cancel-preview}.yml tests/live.yml; do
    ansible-playbook -i localhost, --syntax-check "$play"
done
export CASPERLAB_TEST_STATE="$work/state.json"
export PYTHONPATH="$PWD/tests/fixture:$PYTHONPATH"
ansible-playbook -i localhost, -e "ansible_python_interpreter=$(command -v python3)" tests/offline.yml
ansible-inventory -i examples/inventory.casperlab.yml --list | python3 -c "import json,sys; assert json.load(sys.stdin)['casperlab_vps']['hosts']==['casperlab_1']"
ansible-playbook -i localhost, examples/operation.yml
