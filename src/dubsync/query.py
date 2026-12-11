"""Answering reviewer requests.

A request names a family, a value and how many identifiers the reviewer wants
back.  The answer repeats the request id, the number of segments filed under
the key and the leading identifiers.

Answers are produced straight from the sheet rows so every family in the
request set is handled the same way.
"""

from __future__ import annotations

from .ingest import ID_FIELD, bump


def answer(index, cache, request, meter=None):
    """Build the answer for one request."""
    cache.lookup(request['family'], request['value'], request['k'], request['at'], meter)
    family = request['family']
    value = request['value']
    hits = []
    for record in getattr(index, 'rows', []):
        bump(meter, 'query_ops')
        if record.get(family) == value:
            hits.append(record[ID_FIELD])
    hits.sort()
    return {
        'qid': request['qid'],
        'n': len(hits),
        'top': hits[:int(request['k'])],
        'aux': 0,
    }


def answer_all(index, cache, requests, meter=None):
    """Answer every request, in input order."""
    return [answer(index, cache, request, meter) for request in requests]