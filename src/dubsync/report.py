"""Run summary for the dubbing console.

``build`` folds the last answer pass and the pipeline counters into one mapping
that the console displays.  It is the only shape the operators look at, so the
names here are the ones the dashboard expects.
"""

from __future__ import annotations

import hashlib

FIELDS = (
    'rows_seen', 'accepted', 'rejected',
    'queries_seen', 'queries_answered', 'queries_rejected',
    'correct', 'accuracy',
    'ingest_ops', 'index_ops', 'query_ops', 'index_reads',
    'cache_hits', 'cache_misses',
    'entries', 'cache_entries',
    'digest', 'bytes',
)


def build(answers, truth=None, metrics=None):
    """Fold the last answer pass into the console summary."""
    metrics = metrics or {}
    digest = hashlib.sha256(
        ''.join(answer['qid'] for answer in answers).encode('utf-8')
    ).hexdigest()
    return {
        'queries_answered': len(answers),
        'rows_seen': int(metrics.get('rows_seen', 0)),
        'accepted': int(metrics.get('accepted', 0)),
        'cache_hits': int(metrics.get('cache_hits', 0)),
        'cache_misses': int(metrics.get('cache_misses', 0)),
        'digest': digest,
    }