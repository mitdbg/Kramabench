"""Tests for the Success metric's approximate numeric comparison.

Success accepts a prediction when it is relatively close to the target. The
conditions it uses are relative, so they have to mean the same thing at every
magnitude: being 1% wrong is being 1% wrong whether the answer is 1e-13 or 1e6.

An absolute condition, ``abs_diff < 1e-6``, used to sit alongside them. Once both
values fall below 1e-6 that condition is unconditionally true, so on targets of
that scale the metric stopped measuring agreement and accepted anything. The
astronomy workload has eleven gold answers below 1e-6, the smallest of them
9.8e-27, so this was not a hypothetical band.
"""

import pytest

from benchmark.metrics import Success


def accepted(predicted, target):
    return Success()(predicted, target)[0] == 1


# Targets and observed predictions from the three astronomy tasks reported in
# mitdbg/kramabench#33. Each prediction is wrong by a margin no one would accept
# at ordinary magnitudes.
@pytest.mark.parametrize(
    "task, target, predicted, relative_error",
    [
        ("astronomy-easy-3", 7.95e-13, 8.02e-13, "0.9%"),
        ("astronomy-hard-11", 4.638e-13, 5.05e-13, "8.9%"),
        ("astronomy-hard-7", 1.211e-13, 3.161e-13, "161%"),
    ],
)
def test_small_magnitude_targets_reject_wrong_predictions(task, target, predicted, relative_error):
    assert not accepted(predicted, target), (
        f"{task}: {predicted} is {relative_error} from the gold {target} and was scored correct"
    )


def test_the_smallest_gold_does_not_accept_an_arbitrary_answer():
    """astronomy-hard-7-6's gold is 9.80094e-27.

    Under an absolute 1e-6 tolerance every prediction below 1e-6 passes, which is
    every prediction a system would plausibly emit for this task.
    """
    assert not accepted(1e-7, 9.80094e-27)


@pytest.mark.parametrize("magnitude", [1e-27, 1e-13, 1e-6, 1e-3, 1.0, 1e6])
def test_a_one_percent_error_is_rejected_at_every_magnitude(magnitude):
    """The property the metric is supposed to have: its verdict is scale-invariant."""
    assert not accepted(magnitude * 1.01, magnitude)


@pytest.mark.parametrize("magnitude", [1e-27, 1e-13, 1e-6, 1e-3, 1.0, 1e6])
def test_a_rounding_level_difference_is_accepted_at_every_magnitude(magnitude):
    """The other half: tightening the tolerance must not reject near-exact answers."""
    assert accepted(magnitude * (1 + 1e-5), magnitude)
    assert accepted(magnitude, magnitude)


def test_ordinary_magnitudes_are_unaffected():
    """Targets at or above 1e-2 are scored exactly as before.

    The removed condition was never the deciding one there: it is more permissive
    than the relative condition only below 1e-2.
    """
    assert accepted(1.00005, 1.0)
    assert not accepted(1.1, 1.0)
    assert accepted(64171000, 64171000)
    assert not accepted(64171001, 64171000)


def test_zero_targets_keep_their_absolute_tolerance():
    """A zero target has no relative scale, so its own branch is left as it was."""
    assert accepted(1e-7, 0)
    assert not accepted(0.1, 0)
