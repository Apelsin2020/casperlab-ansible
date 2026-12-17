class ModuleDocFragment:
    DOCUMENTATION = r"""
options:
  token:
    description:
      - Personal API token. Defaults to E(CASPERLAB_API_TOKEN) on the execution host.
    type: str
  timeout:
    description: Timeout in seconds per request, from 1 to 300.
    type: int
    default: 30
attributes:
  check_mode:
    support: full
    description: Predict changes without submitting writes.
"""
