"""Every metric returns four values, and none of them raises on a legal input.

benchmark/evaluator.py:78 unpacks four values from a metric:

    score, token_usage, token_usage_input, token_usage_output = metric(...)

and wraps the call in a bare `except Exception` that prints and scores 0.0. So a
metric that returns the wrong number of values, or raises on an input the
workloads can legitimately contain, is not a crash -- it is a silent zero with a
message on stdout. Three such cases existed:

* ``Precision`` and ``Recall`` returned a two-tuple when ``predicted`` was empty.
* ``Precision`` and ``Recall`` raised ``ZeroDivisionError`` when a target value
  was 0, which ``F1`` guards against twelve lines further down the same file.
* ``StringBootstrap`` unpacked two values from ``BleuScore`` and ``RougeScore``,
  which return four, so every pair the LLM did not call a paraphrase raised.

The arity test is the general one: it holds for metrics added later too.
"""

import pytest

from benchmark.metrics import (
    F1,
    BleuScore,
    MeanAbsoluteError,
    MeanSquaredError,
    Precision,
    RAEScore,
    Recall,
    RougeScore,
    Success,
)

# The arity the evaluator unpacks.
EXPECTED_VALUES = 4


def test_the_evaluator_unpacks_four_values():
    """Pin the contract these tests are written against, so a change to the
    caller does not leave them silently asserting the wrong number."""
    import inspect

    from benchmark.evaluator import Evaluator

    src = inspect.getsource(Evaluator.evaluate_response_with_metric)
    assert "score, token_usage, token_usage_input, token_usage_output = metric(" in src


@pytest.mark.parametrize(
    "name, metric, predicted, target",
    [
        ("precision, empty prediction", Precision(), [], ["a"]),
        ("recall, empty prediction", Recall(), [], ["a"]),
        ("f1, empty prediction", F1(), [], ["a"]),
        ("precision, non-empty", Precision(), ["a"], ["a"]),
        ("recall, non-empty", Recall(), ["a"], ["a"]),
        ("f1, non-empty", F1(), ["a"], ["a"]),
        ("precision, numeric", Precision(), [1.0], [1.0]),
        ("recall, numeric", Recall(), [1.0], [1.0]),
        ("success", Success(), "1", "1"),
        ("mae", MeanAbsoluteError(), "1", "1"),
        ("mse", MeanSquaredError(), "1", "1"),
        ("rae_score", RAEScore(), "1", "1"),
        ("bleu", BleuScore(), "a b c", "a b c"),
        ("rouge", RougeScore(), "a b c", "a b c"),
    ],
)
def test_every_metric_returns_four_values(name, metric, predicted, target):
    result = metric(predicted=predicted, target=target)
    assert isinstance(result, tuple), f"{name} did not return a tuple"
    assert len(result) == EXPECTED_VALUES, (
        f"{name} returned {len(result)} value(s); evaluator.py unpacks "
        f"{EXPECTED_VALUES}, so this is a ValueError the caller swallows into a "
        f"score of 0.0"
    )


@pytest.mark.parametrize("metric", [Precision(), Recall(), F1()])
@pytest.mark.parametrize(
    "predicted, target",
    [
        ([0], [0]),
        ([0.0], [0]),
        ([0.0], [0.0]),
        ([0, 1], [0, 1]),
        ([-0.0], [0]),
    ],
)
def test_a_target_value_of_zero_does_not_raise(metric, predicted, target):
    """A gold answer of 0 is legal -- wildfire-easy-9's is -0.0059, and a count
    or a difference can be 0. Dividing by abs(t) made it an exception."""
    score = metric(predicted=predicted, target=target)[0]
    assert score == pytest.approx(1.0), (
        "a prediction equal to a gold value of 0 should score 1.0, not be "
        "turned into 0.0 by a swallowed ZeroDivisionError"
    )


@pytest.mark.parametrize("metric", [Precision(), Recall(), F1()])
def test_zero_is_still_discriminating(metric):
    """The guard must not make everything match a gold value of 0."""
    assert metric(predicted=[5.0], target=[0])[0] == pytest.approx(0.0)


def test_empty_prediction_scores_zero_not_an_error():
    for metric in (Precision(), Recall()):
        assert metric(predicted=[], target=["a"])[0] == pytest.approx(0.0)


class _NotAParaphrase:
    """Stands in for GPTInterface so the branch under test needs no network."""

    def __init__(self, *args, **kwargs):
        pass

    def evaluate_paraphrase(self, predicted, target):
        return (False, 7, 3, 4)


def test_string_bootstrap_falls_back_without_raising(monkeypatch):
    """The fallback branch -- everything the LLM does not call a paraphrase --
    unpacked two values from metrics that return four, so it raised ValueError
    on every pair that reached it."""
    import benchmark.metrics as metrics

    monkeypatch.setattr(metrics, "GPTInterface", _NotAParaphrase)
    result = metrics.StringBootstrap()("a red car", "a blue bicycle")
    assert len(result) == EXPECTED_VALUES
    assert isinstance(result[0], float)
