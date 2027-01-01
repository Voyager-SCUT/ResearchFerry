"""Small JSON files only. Reject duplicate fields and non-finite constants."""
import json


def unique(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("Duplicate JSON key")
    return obj


def reject_constant(_):
    raise ValueError("Invalid JSON number")


def load_json(raw):
    if len(raw) > 16384:
        raise ValueError("Oversized JSON file")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)
