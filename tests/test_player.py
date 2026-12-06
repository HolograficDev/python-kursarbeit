from markov_lab.core.markov import parse_rules, run
from markov_lab.core.player import Player


def make():
    return Player(run(parse_rules("a -> b"), "aa"))


def test_initial_state():
    p = make()
    assert p.at_start and p.current_word == "aa" and p.current_step is None
    assert p.total == 2


def test_forward_and_backward():
    p = make()
    assert p.forward().after == "ba"
    assert p.forward().after == "bb"
    assert p.at_end and p.forward() is None
    assert p.backward().after == "ba"
    assert p.current_word == "ba"


def test_backward_at_start_is_noop():
    assert make().backward() is None


def test_seek_clamps_and_progress():
    p = make()
    p.seek(99)
    assert p.index == 2 and p.progress == 1.0
    p.seek(-5)
    assert p.index == 0 and p.progress == 0.0


def test_reset_and_to_end():
    p = make()
    p.to_end()
    assert p.current_word == "bb"
    p.reset()
    assert p.current_word == "aa"


def test_empty_run_progress_is_complete():
    p = Player(run(parse_rules("z -> y"), "aa"))
    assert p.total == 0 and p.progress == 1.0 and p.at_end and p.at_start
