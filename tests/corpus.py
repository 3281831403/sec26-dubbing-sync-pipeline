"""Deterministic cue sheets and the independent answers for one of them.

The package under test never decides what is correct here: ``expected`` reads
the generated rows with its own small reader, so a fast but wrong package is
caught by the comparison in ``quality``.
"""

from __future__ import annotations

import random

SCHEMA = ('seg', 'lang', 'reel', 'cue_in', 'cue_out', 'drift', 'state')
LANGS = ('en', 'es', 'fr', 'de', 'ja', 'pt')
REELS = tuple('r%02d' % n for n in range(1, 25))
STATES = ('locked', 'draft', 'review')
FAMILIES = ('lang', 'reel', 'band', 'state')
MAX_K = 5
DRIFT_OUT = 250


def band_of(drift):
    size = abs(int(drift))
    if size < 80:
        return 'tight'
    if size < 250:
        return 'ok'
    if size < 600:
        return 'loose'
    return 'bad'


def key_of(family, record):
    if family == 'band':
        return band_of(record['drift'])
    return record[family]


def canonical(row):
    """The shape the package is expected to keep."""
    out = {
        'seg': str(row['seg']).strip(),
        'lang': str(row['lang']).strip().lower(),
        'reel': str(row['reel']).strip().lower(),
        'cue_in': int(row['cue_in']),
        'cue_out': int(row['cue_out']),
        'drift': int(row['drift']),
        'state': str(row['state']).strip().lower(),
    }
    return out


def make_corpus(seed, rows, queries, focus=None, prefix='sg'):
    """Build ``rows`` cue rows and ``queries`` requests from one seed."""
    rng = random.Random(seed)
    made = []
    for index in range(rows):
        cue_in = rng.randrange(0, 3400000, 100)
        length = rng.randrange(400, 92000, 100)
        drift = int(rng.gauss(0, 240))
        drift = max(-4000, min(4000, drift))
        made.append({
            'seg': '%s%05d' % (prefix, index),
            'lang': focus if (focus and index % 3) else rng.choice(LANGS),
            'reel': rng.choice(REELS),
            'cue_in': cue_in,
            'cue_out': cue_in + length,
            'drift': drift,
            'state': rng.choice(STATES),
        })
    requests = []
    for index in range(queries):
        family = FAMILIES[index % len(FAMILIES)]
        if made and rng.random() < 0.85:
            value = key_of(family, rng.choice(made))
        else:
            value = {'lang': rng.choice(LANGS), 'reel': rng.choice(REELS),
                     'band': rng.choice(('tight', 'ok', 'loose', 'bad')),
                     'state': rng.choice(STATES)}[family]
        requests.append({
            'qid': 'q%05d' % index,
            'family': family,
            'value': value,
            'k': rng.randint(1, MAX_K),
            'at': 0,
        })
    return made, requests


def expected(rows, requests):
    """The answer every request should receive, read independently."""
    seen = set()
    records = []
    for row in rows:
        record = canonical(row)
        if record['seg'] in seen:
            continue
        seen.add(record['seg'])
        records.append(record)
    truth = {}
    for request in requests:
        family = request['family']
        value = request['value']
        picked = [record for record in records if key_of(family, record) == value]
        picked.sort(key=lambda record: (abs(record['drift']), record['seg']))
        truth[request['qid']] = {
            'n': len(picked),
            'top': [record['seg'] for record in picked[:int(request['k'])]],
            'aux': sum(1 for record in picked if abs(record['drift']) >= DRIFT_OUT),
        }
    return truth


def quality(answers, truth):
    """How many answers match the expected ones exactly."""
    if not answers:
        return 0, 0.0
    correct = 0
    for answer in answers:
        want = truth.get(answer['qid'])
        if want is None:
            continue
        if (answer['n'], list(answer['top']), answer['aux']) == (want['n'], want['top'], want['aux']):
            correct += 1
    return correct, correct / float(len(answers))


def malformed_rows(count=60):
    """Rows with one clear defect each."""
    base = {
        'seg': 'bad0001', 'lang': 'en', 'reel': 'r01',
        'cue_in': 100, 'cue_out': 2000, 'drift': 0, 'state': 'locked',
    }
    kinds = (
        ('not-a-mapping', 'oops'),
        ('missing-lang', {key: value for key, value in base.items() if key != 'lang'}),
        ('bad-lang', dict(base, lang='zz')),
        ('bad-reel', dict(base, reel='r99')),
        ('negative-in', dict(base, cue_in=-1)),
        ('out-before-in', dict(base, cue_in=2000, cue_out=2000)),
        ('drift-high', dict(base, drift=99999)),
        ('bad-state', dict(base, state='archived')),
        ('empty-seg', dict(base, seg='')),
        ('string-in', dict(base, cue_in='100')),
        ('float-out', dict(base, cue_out=2000.5)),
        ('missing-all', {}),
    )
    rows = []
    for index in range(count):
        label, row = kinds[index % len(kinds)]
        if isinstance(row, dict):
            row = dict(row)
            if label != 'empty-seg':
                row['seg'] = 'bad%05d' % index
        rows.append(row)
    return rows


def malformed_requests(count=30):
    """Requests with one clear defect each."""
    kinds = (
        ('no-qid', {'family': 'lang', 'value': 'en', 'k': 2}),
        ('no-family', {'qid': 'z1', 'value': 'en', 'k': 2}),
        ('no-value', {'qid': 'z2', 'family': 'lang', 'k': 2}),
        ('no-k', {'qid': 'z3', 'family': 'lang', 'value': 'en'}),
        ('bad-family', {'qid': 'z4', 'family': 'cue', 'value': 'en', 'k': 2}),
        ('k-zero', {'qid': 'z5', 'family': 'lang', 'value': 'en', 'k': 0}),
        ('k-high', {'qid': 'z6', 'family': 'lang', 'value': 'en', 'k': 6}),
        ('k-text', {'qid': 'z7', 'family': 'lang', 'value': 'en', 'k': 'two'}),
        ('value-int', {'qid': 'z8', 'family': 'reel', 'value': 4, 'k': 2}),
        ('bad-lang-value', {'qid': 'z9', 'family': 'lang', 'value': 'zz', 'k': 2}),
        ('empty-value', {'qid': 'z10', 'family': 'lang', 'value': '', 'k': 2}),
        ('not-a-mapping', 'oops'),
    )
    requests = []
    for index in range(count):
        label, request = kinds[index % len(kinds)]
        if isinstance(request, dict):
            request = dict(request)
        requests.append(request)
    return requests


def second_batch(seed, rows, prefix='tx'):
    """A second sheet with identifiers that cannot collide with the first."""
    made, _ = make_corpus(seed, rows, 0, prefix=prefix)
    return made