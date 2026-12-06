import pytest

from markov_lab.core import markov
from markov_lab.core.markov import (
    AlphabetError, Rule, RuleSyntaxError, Status, apply_once, format_rule,
    format_rules, iter_steps, parse_rule, parse_rules, run,
)
from markov_lab.core.presets import PRESETS


def test_parse_simple_rule():
    assert parse_rule("ab -> c") == Rule("ab", "c", False)


def test_parse_terminal_rule():
    assert parse_rule("a ->. b") == Rule("a", "b", True)


def test_parse_empty_sides():
    assert parse_rule("+ -> ε") == Rule("+", "", False)
    assert parse_rule("ε -> #") == Rule("", "#", False)


def test_parse_quoted_space():
    assert parse_rule('" " -> ε') == Rule(" ", "", False)


def test_parse_replacement_starting_with_dot_is_not_terminal():
    assert parse_rule("a -> .b") == Rule("a", ".b", False)


def test_parse_without_arrow_raises_with_line_number():
    with pytest.raises(RuleSyntaxError) as info:
        parse_rules("a -> b\nbroken")
    assert "Строка 2" in str(info.value)


def test_parse_rules_skips_blank_and_comment_lines():
    rules = parse_rules("// комментарий\n\na -> b\n")
    assert rules == [Rule("a", "b")]


@pytest.mark.parametrize("rule", [
    Rule("a", "b"), Rule("a", "b", True), Rule("", "x"), Rule("x", ""), Rule(" ", "_"),
])
def test_format_parse_roundtrip(rule):
    assert parse_rule(format_rule(rule)) == rule


def test_leftmost_occurrence_is_replaced():
    result = run([Rule("a", "b", True)], "aaa")
    assert result.output == "baa"


def test_first_applicable_rule_wins():
    rules = [Rule("a", "1", True), Rule("a", "2", True)]
    assert run(rules, "a").output == "1"


def test_empty_pattern_inserts_at_start():
    assert run([Rule("", "x", True)], "ab").output == "xab"


def test_no_rules_applicable_finishes_with_same_word():
    result = run([Rule("z", "y")], "abc")
    assert result.status is Status.FINISHED
    assert result.output == "abc"
    assert result.steps_count == 0


def test_terminal_rule_stops_algorithm():
    result = run(parse_rules("a ->. b\nb -> c"), "ab")
    assert result.status is Status.TERMINATED
    assert result.output == "bb"
    assert result.steps_count == 1


def test_step_limit_for_looping_algorithm():
    result = run([Rule("a", "aa")], "a", max_steps=50)
    assert result.status is Status.LIMIT
    assert result.steps_count == 50


def test_step_records_position_and_words():
    step = run([Rule("b", "XY", True)], "abc").steps[0]
    assert (step.number, step.rule_index, step.position) == (1, 0, 1)
    assert (step.before, step.after) == ("abc", "aXYc")


def test_iter_steps_is_lazy_generator():
    gen = iter_steps([Rule("a", "aa")], "a", max_steps=1_000_000)
    first = next(gen)
    second = next(gen)
    assert first.after == "aa" and second.after == "aaa"


def test_generator_returns_status_via_stop_iteration():
    gen = iter_steps([Rule("a", "b")], "aa")
    list_steps = []
    try:
        while True:
            list_steps.append(next(gen))
    except StopIteration as stop:
        assert stop.value is Status.FINISHED
    assert [s.after for s in list_steps] == ["ba", "bb"]


def test_apply_once_returns_none_when_nothing_applies():
    assert apply_once([Rule("x", "y")], "abc") is None


def test_alphabet_check_rejects_foreign_symbol():
    with pytest.raises(AlphabetError):
        run([Rule("a", "b")], "abz", alphabet="ab")


def test_alphabet_check_disabled_when_empty():
    assert run([Rule("a", "b", True)], "az").output == "bz"


@pytest.mark.parametrize("preset", PRESETS, ids=lambda p: p.key)
def test_presets_produce_expected_output(preset):
    result = run(preset.rules, preset.sample_input, alphabet=preset.alphabet)
    assert result.output == preset.expected_output
    assert result.status is not Status.LIMIT


@pytest.mark.parametrize("word", ["", "a", "ab", "ba", "aabb", "abababab"])
def test_reverse_preset_matches_python_slicing(word):
    from markov_lab.core.presets import get_preset
    preset = get_preset("reverse")
    assert run(preset.rules, word).output == word[::-1]


@pytest.mark.parametrize("value", [0, 1, 2, 7, 8, 255, 1023])
def test_binary_increment_matches_integer_arithmetic(value):
    from markov_lab.core.presets import get_preset
    preset = get_preset("binary_inc")
    word = bin(value)[2:]
    assert run(preset.rules, word).output == bin(value + 1)[2:]


def test_unary_sum_various():
    rules = parse_rules("+ -> ε")
    for a in range(0, 5):
        for b in range(0, 5):
            assert run(rules, "1" * a + "+" + "1" * b).output == "1" * (a + b)


def test_format_rules_multiline():
    text = "a -> b\nc ->. d"
    assert format_rules(parse_rules(text)) == text


def test_status_titles_cover_all_statuses():
    assert set(markov.STATUS_TITLES) == set(Status)


def test_side_conversion_helpers():
    from markov_lab.core.markov import side_to_text, text_to_side
    assert side_to_text("") == "ε" and text_to_side("ε") == ""
    assert text_to_side(side_to_text(" ")) == " "
    assert text_to_side("ab") == "ab"
