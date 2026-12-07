from app.services.text_cleaner import TextCleaner


def test_clean_empty_and_whitespace_only_returns_empty():
    cleaner = TextCleaner()
    assert cleaner.clean("") == ""
    assert cleaner.clean("   \t \r\n ") == ""


def test_clean_normalizes_line_endings_spaces_and_page_numbers():
    cleaner = TextCleaner()
    raw = "Page 1\r\n  Inclusion   Criteria\t\tSection  \r\n\r\n\r\npage 12\r\n  Age >= 18 years  "
    cleaned = cleaner.clean(raw)
    assert cleaned == "Inclusion Criteria Section\n\nAge >= 18 years"
