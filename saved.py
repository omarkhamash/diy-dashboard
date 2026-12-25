"""Packs a visitor's projects into short text, so they can live in the web address."""
import base64
import binascii
import json
import zlib

from pydantic import ValidationError

from ai import Project

MAX_ADDRESS = 6000  # Longer addresses can be refused by the server.
MAX_UNPACKED = 50_000


def pack(project_id, project):
    data = zlib.compress(project.model_dump_json().encode(), 9)
    return f"{project_id}.{base64.urlsafe_b64encode(data).decode().rstrip('=')}"


def unpack(text):
    """Returns (id, project), or None if the text is damaged."""
    project_id, _, data = text.partition(".")
    if not project_id.startswith(("ai", "own")) or not project_id.isalnum():
        return None
    try:
        packed = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))
        data = json.loads(zlib.decompressobj().decompress(packed, MAX_UNPACKED))
        # Projects saved before the guide had pictures.
        project = Project.model_validate({"parts": [], "pictures": [], **data})
    except (binascii.Error, zlib.error, ValidationError, ValueError, TypeError):
        return None
    return project_id, project
