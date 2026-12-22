from flask import request


def json_body():
    """The request's JSON object, or {} for a missing, malformed or non-object (e.g. list) body."""
    data=request.get_json(silent=True)
    return data if isinstance(data,dict) else {}
