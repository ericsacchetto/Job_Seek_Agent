from src.cv_parser import CVParser


def test_extract_email():
    # Standard email
    assert CVParser._extract_email("Contact me at user@example.com please.") == "user@example.com"
    # Email with plus tags and subdomains
    assert CVParser._extract_email("Email: first.last+tag@sub.example.co.uk") == "first.last+tag@sub.example.co.uk"
    # No email
    assert CVParser._extract_email("Just a regular string with no email.") is None


def test_extract_phone():
    # NZ Mobile format
    assert CVParser._extract_phone("Phone: +64 21 123 4567") == "+64211234567"
    # Standard local format
    assert CVParser._extract_phone("Call 021 123 4567 today") == "0211234567"
    # Bracketed format
    assert CVParser._extract_phone("(09) 123 4567") == "091234567"
    # No phone
    assert CVParser._extract_phone("Call me maybe") is None


def test_extract_name():
    text_standard = "Jane Doe\nSoftware Engineer\nAuckland"
    assert CVParser._extract_name(text_standard) == "Jane Doe"
    
    text_with_empty_lines = "\n\nJohn Smith\nData Analyst"
    assert CVParser._extract_name(text_with_empty_lines) == "John Smith"
    
    text_unknown = "12345\nNo actual name here just weird formatting"
    # Since it tries to find a string of 1-4 words without digits, 
    # it will skip "12345" and likely grab the next line.
    assert CVParser._extract_name(text_unknown) == "No actual name here just weird formatting"

    text_completely_empty = ""
    assert CVParser._extract_name(text_completely_empty) == "Unknown"