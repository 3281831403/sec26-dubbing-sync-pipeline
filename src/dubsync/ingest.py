"""Intake for dubbing cue sheets.

A cue sheet arrives as a list of segment rows.  Each row carries the segment
identifier, the language it was recorded in, the reel it belongs to, the in and
out cues in milliseconds, the signed drift measured against the picture and the
state of the take.  The collector upstream is trusted, so this stage mostly
copies rows across; it does not police the numbers yet.

Cost model: one ``ingest_ops`` unit per schema field plus one per character of
every string field a row carries.
"""

from __future__ import annotations

SCHEMA = ('seg', 'lang', 'reel', 'cue_in', 'cue_out', 'drift', 'state')

LANGS = ('en', 'es', 'fr', 'de', 'ja', 'pt')
REELS = tuple('r%02d' % n for n in range(1, 25))
STATES = ('locked', 'draft', 'review')
BANDS = (('tight', 80), ('ok', 250), ('loose', 600), ('bad', 10 ** 9))
FAMILIES = ('lang', 'reel', 'band', 'state')
MAX_K = 5
ID_FIELD = SCHEMA[0]

CUE_MIN = 0
CUE_MAX = 3600000
DRIFT_MIN = -4000
DRIFT_MAX = 4000


class Rejected(ValueError):
    """A raw row or request that cannot be read."""


def bump(meter, key, n=1):
    """Add ``n`` to ``meter[key]`` when a meter is supplied."""
    if meter is not None:
        meter[key] = meter.get(key, 0) + n


def band_of(drift):
    """Tolerance band of one drift measurement."""
    size = abs(int(drift))
    for label, edge in BANDS:
        if size < edge:
            return label
    return BANDS[-1][0]


def normalize_record(raw, meter=None):
    """Copy one raw row into the working shape."""
    if not isinstance(raw, dict):
        bump(meter, 'ingest_ops', len(SCHEMA))
        raise Rejected('not-a-mapping')
    out = {}
    for name in SCHEMA:
        bump(meter, 'ingest_ops')
        if name not in raw:
            raise Rejected('missing:' + name)
        out[name] = raw[name]
        if isinstance(out[name], str):
            bump(meter, 'ingest_ops', len(out[name]))
    return out


def normalize_request(raw, meter=None):
    """Copy one raw request into the working shape."""
    if not isinstance(raw, dict):
        raise Rejected('not-a-mapping')
    for name in ('qid', 'family', 'value', 'k'):
        if name not in raw:
            raise Rejected('missing:' + name)
    return {
        'qid': raw['qid'],
        'family': raw['family'],
        'value': raw['value'],
        'k': raw['k'],
        'at': raw.get('at', 0),
    }


def ingest_batch(rows, meter=None):
    """Split a batch into the rows that parse and the ones that do not."""
    accepted = []
    rejected = []
    for position, raw in enumerate(rows):
        try:
            accepted.append(normalize_record(raw, meter))
        except Rejected as error:
            rejected.append({'index': position, 'reason': str(error)})
    return {'accepted': accepted, 'rejected': rejected}


def request_batch(requests, meter=None):
    """Split a request batch the same way."""
    accepted = []
    rejected = []
    for position, raw in enumerate(requests):
        try:
            accepted.append(normalize_request(raw, meter))
        except Rejected as error:
            rejected.append({'index': position, 'reason': str(error)})
    return {'accepted': accepted, 'rejected': rejected}