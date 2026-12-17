"""Customer details are removed before lessons are shared (CHK-16, FR-CLO-004)."""

from miles_service.redaction import redact


def test_terms_names_emails_and_phones():
    text = ("Fabrikam's IT team (contact jo.lee@fabrikam.example, +63 2 8123 4567) delayed IdP access; "
            "FABRIKAM Retail agreed with Dana Cruz on 2026-12-01 to add a pilot.")
    out, n = redact(text, customer_terms=["Fabrikam", "Fabrikam Retail"], member_names=["Dana Cruz"])
    assert "fabrikam" not in out.lower()
    assert "Dana Cruz" not in out
    assert "[EMAIL]" in out and "[PHONE]" in out and "[PERSON]" in out
    assert "2026-12-01" in out                    # dates are not phone numbers
    assert n == 5


def test_hyphen_and_space_variants():
    out, _ = redact("Tailspin-Toys and Tailspin Toys", customer_terms=["Tailspin Toys"])
    assert out == "[CUSTOMER] and [CUSTOMER]"


def test_nothing_to_redact():
    out, n = redact("Confirm IdP admin access two weeks before design.", customer_terms=[])
    assert n == 0 and out.startswith("Confirm")
