"""Which word of a recorded name is the first name (#5610). Every person here is made up."""
from core_lib.privacy.name_order import NOT_NAMES, first_and_last, leanings, render


def test_a_name_in_the_usual_order_stays_as_it_is():
    assert first_and_last(["karen", "whitfield"]) == ("karen", "whitfield")
    assert first_and_last(["Karen", "Ann", "Whitfield"]) == ("karen", "whitfield")
    assert first_and_last(["karen", "q", "whitfield"]) == ("karen", "whitfield")


def test_a_name_written_last_name_first_is_turned_round():
    assert first_and_last(["whitfield", "karen"]) == ("karen", "whitfield")
    assert first_and_last(["smith", "david"]) == ("david", "smith")
    assert first_and_last(["smith", "david", "allen"]) == ("david", "smith")


def test_no_answer_when_the_words_do_not_say():
    assert first_and_last(["qwzx", "vbnmq"]) is None  # neither word is on the list
    assert first_and_last(["karen"]) is None
    assert first_and_last([]) is None


def test_a_name_is_turned_round_only_for_a_word_known_as_a_first_name():
    assert leanings()["whitfield"] < 0 and "vbnmq" not in leanings()
    assert first_and_last(["whitfield", "vbnmq"]) is None  # "Vbnmq W." could be a last name
    assert first_and_last(["whitfield", "vbnmq", "karen"]) is None


def test_words_that_are_not_names_are_never_read_as_one():
    assert first_and_last(["karen", "reverend"]) is None
    assert first_and_last(["karen", "whitfield", "sr"]) == ("karen", "whitfield")
    assert first_and_last(["mrs", "whitfield"]) is None
    assert not NOT_NAMES & leanings().keys()


def test_two_words_that_are_both_first_names_keep_the_order_they_were_written_in():
    # Most records are written first name first, so nothing turns "Thomas James" round.
    assert first_and_last(["david", "james"]) == ("david", "james")


def test_the_word_list_holds_single_words_only_and_leaves_out_the_ones_that_say_nothing():
    words = leanings()
    assert len(words) > 5_000
    assert all(w.isalpha() and w == w.lower() and n for w, n in words.items())
    text = render([("karen", 90, 0), ("lee", 40, 40), ("whitfield", 0, 30), ("jr", 9, 0)])
    assert "karen:5" in text and "whitfield:-4" in text
    assert "lee:" not in text and "jr:" not in text
