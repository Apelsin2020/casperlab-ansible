import base64
import re
import secrets
from urllib.parse import quote

from ansible_collections.casperlab.cloud.plugins.module_utils.catalog import CATALOG

SIGNED = {"download_hosting_backup", "download_site_export", "download_database_dump"}


def multipart(data):
    files = data["files"]
    if not 1 <= len(files) <= 20:
        raise ValueError("Expected 1 to 20 files")
    boundary = secrets.token_hex(20)
    prefix = ("--" + boundary + "\r\nContent-Disposition: form-data; ").encode()
    chunks = [prefix, b'name="path"\r\n\r\n', data["path"].encode(), b"\r\n"]
    for item in files:
        if not isinstance(item, dict) or not isinstance(item.get("base64"), str):
            raise ValueError("Expected name and base64")
        name = item.get("name")
        if not isinstance(name, str) or not re.fullmatch(r'[^/\\\x00-\x1f"]+', name) or name in {".", ".."}:
            raise ValueError("Invalid filename")
        chunks.extend([prefix, f'name="files[]"; filename="{name}"\r\n'.encode(),
                       b"Content-Type: application/octet-stream\r\n\r\n",
                       base64.b64decode(item["base64"], validate=True), b"\r\n"])
    chunks.append(("--" + boundary + "--\r\n").encode())
    return b"".join(chunks), "multipart/form-data; boundary=" + boundary


KINDS = {"i": int, "s": str, "a": list, "b": bool, "o": dict}


def prepare(name, params, confirmation=None):
    if name not in CATALOG:
        raise ValueError("Unknown CasperLab operation")
    spec = CATALOG[name]
    if spec["method"] != "GET" and confirmation != name:
        raise ValueError("Confirm the exact operation name: " + name)
    if not isinstance(params, dict) or set(params) - spec["fields"].keys():
        raise ValueError("Unknown operation parameter")
    for key in spec["required"]:
        if key not in params:
            raise ValueError("Missing parameter: " + key)
    data = params.copy()
    path = spec["path"]
    for key, value in params.items():
        kind = spec["fields"][key]
        if kind == "r":
            if not isinstance(value, (bool, list)):
                raise ValueError("Expected boolean or list")
            continue
        if kind in {"I", "B"} and value is None:
            continue
        if type(value) is not KINDS[kind.lower()]:
            raise ValueError("Invalid type: " + key)
        if key.endswith("_id") and value <= 0:
            raise ValueError("Expected positive ID: " + key)
        if key in spec["patterns"] and not re.fullmatch(spec["patterns"][key], str(value)):
            raise ValueError("Invalid value: " + key)
        marker = "{" + key + "}"
        if key == "filename" and name == "download_attachment":
            if value in {"", ".", ".."} or re.search(r"[/\\\x00-\x1f]", value):
                raise ValueError("Invalid attachment name")
            path = path.replace(marker, quote(data.pop(key), safe=""))
        elif marker in path:
            if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9._@+-]*", str(value)):
                raise ValueError("Invalid path parameter: " + key)
            path = path.replace(marker, str(data.pop(key)))
    if name == "set_dnssec" and len(data) != 1:
        raise ValueError("Specify enabled or records")
    if "confirm" in data and data["confirm"] is not True:
        raise ValueError("Operation requires confirm=true")
    if name in {"reinstall_vps", "enter_rescue"} and ("iso_image_id" in data) == ("image_id" in data):
        raise ValueError("Select exactly one image")
    if name in {"reinstall_vps", "clone_vps"} and not any(data.get(k, "").strip() for k in ("password", "ssh_keys")):
        raise ValueError("Provide a password or public SSH key")
    if name == "format_disk" and ".." in data["mount"]:
        raise ValueError("Invalid mount path")
    if name in SIGNED:
        if not data["url"].startswith(f"https://lk.casperlab.ru/api/hosting/{params['service_id']}/"):
            raise ValueError("Different hosting service")
        path = data.pop("url").split("/api/", 1)[1]
    if name == "upload_files":
        data = multipart(data)
    return spec["method"], path, data
