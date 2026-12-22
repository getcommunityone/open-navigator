"""#3110: a quote Haiku tidied still passes the quote check; an invented one does not."""

from llm.claude import meeting_pass2 as p2

TURN = "So um my question is, I heard a lot of numbers about how much is being invested and uh it still seems to not be enough."


def test_a_quote_without_the_speakers_fillers_matches():
    assert p2.quote_in_turn("my question is, I heard a lot of numbers about how much is being invested", TURN)


def test_a_stuttered_word_said_once_matches():
    assert p2.quote_in_turn("the red light has not helped", "and the the red light has not helped, no")


def test_an_ellipsis_joins_two_stretches_of_one_turn_in_order():
    assert p2.quote_in_turn("I heard a lot of numbers ... it still seems to not be enough", TURN)


def test_an_ellipsis_in_the_wrong_order_does_not_match():
    assert not p2.quote_in_turn("it still seems to not be enough ... I heard a lot of numbers", TURN)


def test_an_invented_piece_after_an_ellipsis_does_not_match():
    assert not p2.quote_in_turn("I heard a lot of numbers ... and we should cancel the contract", TURN)


def test_a_whole_word_is_still_required():
    assert not p2.quote_in_turn("seems to not be enou", TURN)


def test_the_label_is_compared_without_regard_to_case():
    assert p2.same_speaker("s5 (official)", "s1:S5")
    assert not p2.same_speaker("s6", "s1:S5")
