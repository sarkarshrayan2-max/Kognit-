from types import SimpleNamespace
from unittest.mock import MagicMock

from app.services.ingestion.vision_ocr import (
    extract_page_with_vision,
    looks_garbled_ocr,
)


def test_looks_garbled_ocr_detects_empty_and_noisy_text():
    assert looks_garbled_ocr("") is True
    assert looks_garbled_ocr("Too short") is True

    noisy = "a b | ~ ` ^ # @ $ % & * c d e f g h i j k l m n o p q r s t u v w x y z " * 4
    assert looks_garbled_ocr(noisy) is True


def test_looks_garbled_ocr_accepts_clean_printed_text():
    clean = (
        "Functional dependency in a relational database describes a relationship "
        "between attributes where knowing the value of attribute X uniquely "
        "determines the value of attribute Y in every valid relation instance."
    )
    assert looks_garbled_ocr(clean) is False


def test_extract_page_with_vision_skips_when_disabled():
    page = MagicMock()
    assert extract_page_with_vision(page, enabled=False) == ""
    page.get_pixmap.assert_not_called()


def test_extract_page_with_vision_returns_transcription():
    pixmap = MagicMock()
    pixmap.tobytes.return_value = b"fake_png_bytes"
    page = MagicMock()
    page.get_pixmap.return_value = pixmap

    client = MagicMock()
    client.chat.completions.create.return_value = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content="# Functional Dependency\n\n$X \\to Y$")
            )
        ]
    )

    result = extract_page_with_vision(page, client=client, enabled=True)
    assert "# Functional Dependency" in result
    assert "$X \\to Y$" in result


def test_extract_page_with_vision_handles_api_failure():
    pixmap = MagicMock()
    pixmap.tobytes.return_value = b"fake_png_bytes"
    page = MagicMock()
    page.get_pixmap.return_value = pixmap

    client = MagicMock()
    client.chat.completions.create.side_effect = RuntimeError("API error")

    assert extract_page_with_vision(page, client=client, enabled=True) == ""
