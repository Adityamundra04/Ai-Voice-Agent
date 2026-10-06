from backend.pipeline.text import SentenceSplitter, clean_for_tts, is_probably_noise


def test_splits_streamed_sentences_including_hindi_danda():
    s = SentenceSplitter()
    out = []
    for piece in ["Namaste Ravi ji. ", "Main abhi unhe ", "bata deti hoon। Aur ", "kuch?"]:
        out += s.push(piece)
    out += s.flush()
    assert out == ["Namaste Ravi ji.", "Main abhi unhe bata deti hoon।", "Aur kuch?"]


def test_does_not_split_decimals_or_tiny_fragments():
    s = SentenceSplitter()
    assert s.push("Fees are 3.5 thousand. ") == ["Fees are 3.5 thousand."]
    assert s.push("Ok. Theek hai ji. ") == ["Ok. Theek hai ji."]


def test_clean_and_noise():
    assert clean_for_tts("**Hello** _there_ #1") == "Hello there 1"
    assert is_probably_noise("Thank you.", 0.5)
    assert not is_probably_noise("Thank you.", 2.0)
    assert not is_probably_noise("मैं रवि हूँ", 0.8)
