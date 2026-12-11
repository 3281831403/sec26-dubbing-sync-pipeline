"""Public acceptance checks for the dubbing alignment pipeline.

Five checks: the answer and summary shape, answer quality against the
independent reader together with the request budget, the answer store's size
and agreement with the index, refusal of malformed rows and requests, and
determinism under row reordering together with the snapshot budget.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from corpus import expected, malformed_requests, malformed_rows, make_corpus, quality  # noqa: E402

import dubsync  # noqa: E402

SEED = 7300
ACC_MIN = 0.99
QUERY_OPS_MAX = 391
BYTES_MAX = 3715
CACHE_CAPACITY = 64


def test_answer_and_summary_shape():
    rows, requests = make_corpus(SEED + 1, 240, 120)
    out = dubsync.run(rows, requests, expected(rows, requests))
    assert len(out['answers']) == len(requests)
    for answer in out['answers']:
        assert set(answer) == {'qid', 'n', 'top', 'aux'}
        assert isinstance(answer['n'], int)
        assert isinstance(answer['aux'], int)
        assert isinstance(answer['top'], list) and len(answer['top']) <= 5
    summary = out['report']
    for field in dubsync.report.FIELDS:
        assert field in summary, 'summary is missing %s' % field
    assert summary['queries_answered'] == len(requests)
    assert summary['bytes'] == len(out['snapshot'])
    assert 0.0 <= summary['accuracy'] <= 1.0


def test_quality_and_request_cost():
    rows, requests = make_corpus(SEED + 2, 480, 240)
    truth = expected(rows, requests)
    out = dubsync.run(rows, requests, truth)
    _correct, ratio = quality(out['answers'], truth)
    assert ratio >= ACC_MIN, 'quality %.4f below %.2f' % (ratio, ACC_MIN)
    assert out['report']['query_ops'] <= QUERY_OPS_MAX, (
        'request work %s above %d' % (out['report']['query_ops'], QUERY_OPS_MAX))


def test_answer_store_bounded_and_consistent():
    pipe = dubsync.Pipeline()
    rows, requests = make_corpus(SEED + 3, 480, 240)
    pipe.ingest(rows)
    pipe.query(requests)
    cached = pipe.cache.entries()
    assert cached, 'the request pass stored nothing'
    assert len(cached) <= CACHE_CAPACITY
    for family, value, k, at, n, aux, top in cached:
        stat = pipe.index.examine(family, value)
        assert (n, aux, list(top)) == (stat['n'], stat['aux'], list(stat['top'])), (
            'stored answer for %s=%s disagrees with the index' % (family, value))


def test_malformed_input_leaves_no_trace():
    pipe = dubsync.Pipeline()
    bad = malformed_rows(60)
    result = pipe.ingest(bad)
    assert result['rejected'] == len(bad), 'every malformed row must be refused'
    assert result['accepted'] == 0
    assert pipe.index.entries() == 0
    good, _ = make_corpus(SEED + 4, 120, 0)
    assert pipe.ingest(good)['accepted'] == len(good)
    before = pipe.query([{'qid': 'q1', 'family': 'lang', 'value': 'en', 'k': 3}])
    mixed = [{'qid': 'q2', 'family': 'lang', 'value': 'en', 'k': 3}] + malformed_requests(30)
    after = pipe.query(mixed)
    assert len(after) == 1, 'refused requests must not be answered'
    assert after == before[:1] or after[0]['n'] == before[0]['n']


def test_order_stability_and_snapshot_budget():
    rows, requests = make_corpus(SEED + 5, 480, 120)
    truth = expected(rows, requests)
    first = dubsync.run(rows, requests, truth)
    second = dubsync.run(list(reversed(rows)), requests, truth)
    assert first['snapshot'] == second['snapshot'], 'the stored model depends on row order'
    assert first['report']['bytes'] <= BYTES_MAX
    assert first['report']['bytes'] == second['report']['bytes']