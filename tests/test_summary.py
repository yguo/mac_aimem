from aimem.summary import summarize_text


def test_summarize_short() -> None:
    assert summarize_text("hello", 100) == "hello"


def test_summarize_long_truncates() -> None:
    s = "a" * 200
    out = summarize_text(s, 100)
    assert len(out) <= 100
