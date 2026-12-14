from app.files import extension_of, safe_filename, valid_session_id


def test_session_id_must_be_a_uuid():
    assert valid_session_id("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
    assert valid_session_id(" AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAAAA ")
    assert not valid_session_id("not-a-session")
    assert not valid_session_id("")
    assert not valid_session_id("../../etc/passwd")


def test_filename_strips_paths_and_odd_characters():
    assert safe_filename("../../etc/passwd.pdf") == "passwd.pdf"
    assert safe_filename("my report.txt") == "my report.txt"
    assert safe_filename("..") == "document"
    assert safe_filename(None) == "document"
    assert extension_of(safe_filename("Notes.MD")) == ".md"
