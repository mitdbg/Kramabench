"""A percent sign is a unit, and both numeric converters must read it that way.

benchmark/metrics.py has two string-to-number converters. ``str_to_float`` is
used by f1, mean_absolute_error, mean_squared_error and rae_score;
``try_convert_to_number`` is used by success. They disagreed by 100x on the
same string: ``str_to_float("32.76%")`` returned 0.3276 while
``try_convert_to_number("32.76%")`` returned 32.76.

The workloads settle which reading is right. Percentage answers are stated in
percent units -- environment-easy-1 asks for a percentage and its gold answer is
4.796, wildfire-hard-19's is 32.76 -- so a model that answers "32.76%" to a
question that asks for a percentage has answered correctly, and the division
made that look like a 99% error to the three metrics wildfire-hard-19 is
actually graded by.

The agreement test is the one to keep: whichever convention a future change
picks, two converters in one module must not pick different ones.
"""

import pytest

from benchmark.metrics import (
    MeanAbsoluteError,
    MeanSquaredError,
    RAEScore,
    Success,
    str_to_float,
    try_convert_to_number,
)

# Strings a model plausibly emits for a numeric answer.
NUMERIC_STRINGS = [
    "32.76",
    "32.76%",
    " 32.76 % ",
    "-0.0059",
    "-0.0059%",
    "0",
    "0%",
    "4.796%",
    "100%",
    "3.96680%",
    "1e-3",
]


@pytest.mark.parametrize("text", NUMERIC_STRINGS)
def test_the_two_converters_agree(text):
    """The invariant that was violated: one module, one reading of "%"."""
    assert str_to_float(text) == try_convert_to_number(text), (
        f"str_to_float and try_convert_to_number disagree on {text!r}; "
        f"metrics that parse through different converters then disagree about "
        f"the same prediction"
    )


@pytest.mark.parametrize(
    "text, expected",
    [
        ("32.76%", 32.76),
        ("32.76", 32.76),
        (" 32.76 % ", 32.76),
        ("-0.0059%", -0.0059),
        ("0%", 0.0),
    ],
)
def test_percent_is_a_unit_not_a_scale_factor(text, expected):
    assert str_to_float(text) == pytest.approx(expected)


# wildfire-hard-19: "In 2016, what percentage (to 2 decimal places) of fires
# were brought under control with it raining moderately or heavily ...",
# gold answer 32.76, answer_type numeric_approximate -> mean_absolute_error,
# mean_squared_error, rae_score. wildfire-easy-9 is the other one, gold -0.0059.
WILDFIRE_GOLD = [32.76, -0.0059]


@pytest.mark.parametrize("gold", WILDFIRE_GOLD)
def test_answering_in_the_unit_the_question_asks_for_scores_perfectly(gold):
    """Before the fix: rae_score 0.5025, mae 32.43, mse 1051.86 on gold 32.76."""
    predicted = f"{gold}%"
    assert RAEScore()(predicted, gold)[0] == pytest.approx(1.0)
    assert MeanAbsoluteError()(predicted, gold)[0] == pytest.approx(0.0)
    assert MeanSquaredError()(predicted, gold)[0] == pytest.approx(0.0)
    # success already read it this way; it must not change.
    assert Success()(predicted, gold)[0] == 1


@pytest.mark.parametrize("gold", WILDFIRE_GOLD)
def test_a_plain_number_is_unaffected(gold):
    assert RAEScore()(str(gold), gold)[0] == pytest.approx(1.0)
    assert MeanAbsoluteError()(str(gold), gold)[0] == pytest.approx(0.0)


@pytest.mark.parametrize(
    "predicted, gold",
    [
        # The fix must not make wrong answers right. A prediction off by the
        # factor of 100 the old code applied is still wrong -- and note the
        # division ran the other way too: before the fix "3276%" parsed to
        # 32.76 and scored a PERFECT rae_score against a gold answer of 32.76,
        # so the old behaviour both penalised a correct answer and rewarded one
        # that was wrong by exactly the factor it divided by.
        ("3276%", 32.76),
        ("0.3276%", 32.76),
        ("32.76%", 0.3276),
        ("41.2%", 32.76),
    ],
)
def test_a_wrong_answer_is_still_wrong(predicted, gold):
    assert RAEScore()(predicted, gold)[0] < 0.95
    assert Success()(predicted, gold)[0] == 0


def test_both_sides_carrying_the_sign_is_consistent():
    """quick-start-questions.json has a gold answer of "3.96680%"."""
    assert str_to_float("3.96680%") == str_to_float("3.9668%")
    assert RAEScore()("3.9668%", "3.96680%")[0] == pytest.approx(1.0)
    # And the mixed case now works too, which it did not before: the gold
    # answer carried the sign and a bare number was read 100x smaller.
    assert RAEScore()("3.9668", "3.96680%")[0] == pytest.approx(1.0)
