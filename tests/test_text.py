from pipeline.text import from_inverted_index, strip_jats


def test_inverted_index_order():
    idx = {"Spiking": [0], "networks": [1], "on": [2], "chips": [3]}
    assert from_inverted_index(idx) == "Spiking networks on chips"


def test_inverted_index_repeated_word():
    assert from_inverted_index({"a": [0, 2], "b": [1]}) == "a b a"


def test_strip_jats():
    s = "<jats:p>Deploy <jats:italic>CNNs</jats:italic> on MCUs.</jats:p>"
    assert strip_jats(s) == "Deploy CNNs on MCUs."


def test_strip_jats_drops_title_and_unescapes():
    s = "<jats:title>Abstract</jats:title><jats:p>Power &lt; 1 mW &amp; fast</jats:p>"
    assert strip_jats(s) == "Power < 1 mW & fast"
