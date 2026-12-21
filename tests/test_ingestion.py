from app.services.ingestion import indexer
from types import SimpleNamespace


class FakePage:
    def __init__(
        self,
        native_text="",
        ocr_text="",
        ocr_error=None,
    ):
        self.native_text = native_text
        self.ocr_text = ocr_text
        self.ocr_error = ocr_error
        self.ocr_called = False

    def get_text(self, text_type, textpage=None):
        if textpage is None:
            return self.native_text

        return self.ocr_text

    def get_textpage_ocr(
        self,
        language,
        dpi,
        full,
    ):
        self.ocr_called = True

        if self.ocr_error:
            raise self.ocr_error

        return "fake_ocr_textpage"


class FakeDocument:
    def __init__(self, pages):
        self.pages = pages
        self.closed = False

    def __iter__(self):
        return iter(self.pages)

    def close(self):
        self.closed = True


def run_extraction(monkeypatch, pages):
    fake_document = FakeDocument(pages)

    monkeypatch.setattr(
        indexer.pymupdf,
        "open",
        lambda path: fake_document,
    )

    document_indexer = indexer.DocumentIndexer.__new__(
        indexer.DocumentIndexer
    )

    result = document_indexer.extract_text_from_pdf(
        "fake.pdf"
    )

    return result, fake_document


def test_native_text_is_kept_without_ocr(monkeypatch):
    native_text = "A" * 100
    page = FakePage(native_text=native_text)

    result, document = run_extraction(
        monkeypatch,
        [page],
    )

    assert result == [
        {
            "page": 1,
            "text": native_text,
            "extraction_method": "native",
            "native_char_count": 100,
            "ocr_char_count": 0,
            "quality_status": "good",
        }
    ]

    assert page.ocr_called is False
    assert document.closed is True


def test_ocr_is_used_when_native_text_is_insufficient(monkeypatch):
    native_text = "Short text"
    ocr_text = "Recovered text " * 15

    page = FakePage(
        native_text=native_text,
        ocr_text=ocr_text,
    )

    result, document = run_extraction(
        monkeypatch,
        [page],
    )

    assert result[0]["text"] == ocr_text.strip()
    assert result[0]["extraction_method"] == "ocr"
    assert result[0]["native_char_count"] == sum(
        character.isalnum() for character in native_text
    )
    assert result[0]["ocr_char_count"] == sum(
        character.isalnum() for character in ocr_text
    )
    assert result[0]["quality_status"] == "good"

    assert page.ocr_called is True
    assert document.closed is True


def test_native_text_is_kept_when_ocr_is_worse(monkeypatch):
    native_text = "A" * 50
    ocr_text = "Short"

    page = FakePage(
        native_text=native_text,
        ocr_text=ocr_text,
    )

    result, _ = run_extraction(
        monkeypatch,
        [page],
    )

    assert result[0]["text"] == native_text
    assert result[0]["extraction_method"] == "native"
    assert result[0]["native_char_count"] == 50
    assert result[0]["ocr_char_count"] == 5
    assert result[0]["quality_status"] == "low"

    assert page.ocr_called is True


def test_empty_native_text_triggers_ocr(monkeypatch):
    ocr_text = "Recovered page content " * 10

    page = FakePage(
        native_text="",
        ocr_text=ocr_text,
    )

    result, _ = run_extraction(
        monkeypatch,
        [page],
    )

    assert page.ocr_called is True
    assert result[0]["page"] == 1
    assert result[0]["text"] == ocr_text.strip()
    assert result[0]["extraction_method"] == "ocr"
    assert result[0]["native_char_count"] == 0
    assert result[0]["ocr_char_count"] == sum(
        character.isalnum() for character in ocr_text
    )
    assert result[0]["quality_status"] == "good"


def test_ocr_failure_keeps_native_text(monkeypatch):
    native_text = "A" * 50

    page = FakePage(
        native_text=native_text,
        ocr_error=RuntimeError("OCR failed"),
    )

    result, _ = run_extraction(
        monkeypatch,
        [page],
    )

    assert result == [
        {
            "page": 1,
            "text": native_text,
            "extraction_method": "native",
            "native_char_count": 50,
            "ocr_char_count": 0,
            "quality_status": "low",
        }
    ]


def test_ocr_failure_does_not_stop_remaining_pages(monkeypatch):
    first_page = FakePage(
        native_text="",
        ocr_error=RuntimeError("OCR failed"),
    )

    second_page_text = "B" * 100

    second_page = FakePage(
        native_text=second_page_text,
    )

    result, _ = run_extraction(
        monkeypatch,
        [first_page, second_page],
    )

    assert result == [
        {
            "page": 2,
            "text": second_page_text,
            "extraction_method": "native",
            "native_char_count": 100,
            "ocr_char_count": 0,
            "quality_status": "good",
        }
    ]


def test_page_numbers_are_preserved(monkeypatch):
    first_page_text = "A" * 100
    third_page_text = "C" * 100

    pages = [
        FakePage(native_text=first_page_text),
        FakePage(native_text=""),
        FakePage(native_text=third_page_text),
    ]

    result, _ = run_extraction(
        monkeypatch,
        pages,
    )

    assert [page["page"] for page in result] == [1, 3]


def test_empty_page_is_skipped(monkeypatch):
    page = FakePage(
        native_text="",
        ocr_text="",
    )

    result, _ = run_extraction(
        monkeypatch,
        [page],
    )

    assert result == []
    assert page.ocr_called is True


def test_extraction_metadata_reaches_qdrant_payload(monkeypatch):
    class FakeArray:
        def tolist(self):
            return [1.0]

    class FakeDenseModel:
        def encode(self, chunk, normalize_embeddings):
            return FakeArray()

    class FakeSparseModel:
        def embed(self, chunks):
            yield SimpleNamespace(
                indices=FakeArray(),
                values=FakeArray(),
            )

    class FakeClient:
        def __init__(self):
            self.points = []

        def upsert(self, collection_name, points):
            self.points = points

    monkeypatch.setattr(
        indexer,
        "calculate_file_hash",
        lambda path: "test_hash",
    )

    monkeypatch.setattr(
        indexer,
        "generate_document_id",
        lambda content_hash, course_code: "test_document",
    )

    monkeypatch.setattr(
        indexer,
        "generate_point_id",
        lambda document_id, chunk_index: "test_point",
    )

    monkeypatch.setattr(
        indexer,
        "PointStruct",
        lambda **kwargs: SimpleNamespace(**kwargs),
    )

    monkeypatch.setattr(
        indexer,
        "SparseVector",
        lambda **kwargs: SimpleNamespace(**kwargs),
    )

    document_indexer = indexer.DocumentIndexer.__new__(
        indexer.DocumentIndexer
    )

    document_indexer.collection_name = "test_collection"
    document_indexer.dense_model = FakeDenseModel()
    document_indexer.sparse_model = FakeSparseModel()
    document_indexer.client = FakeClient()

    monkeypatch.setattr(
        document_indexer,
        "document_exists",
        lambda **kwargs: False,
    )

    monkeypatch.setattr(
        document_indexer,
        "extract_text_from_pdf",
        lambda path: [
            {
                "page": 1,
                "text": "Test page content",
                "extraction_method": "ocr",
                "native_char_count": 20,
                "ocr_char_count": 150,
                "quality_status": "good",
            }
        ],
    )

    monkeypatch.setattr(
        document_indexer,
        "chunk_text",
        lambda text: ["Test page content"],
    )

    document_indexer.index_pdf(
        pdf_path="test.pdf",
        course_code="DBMS",
        unit=1,
    )

    assert len(document_indexer.client.points) == 1

    payload = document_indexer.client.points[0].payload

    assert payload["extraction_method"] == "ocr"
    assert payload["native_char_count"] == 20
    assert payload["ocr_char_count"] == 150
    assert payload["quality_status"] == "good"


def test_chunk_text_preserves_paragraph_and_word_boundaries():
    document_indexer = indexer.DocumentIndexer.__new__(
        indexer.DocumentIndexer
    )

    text = (
        "1. Introduction\n"
        "A signal is a function that conveys information about a phenomenon. "
        "It may vary over time, space, or another independent variable.\n\n"
        "2. Sampling Theorem\n"
        "A continuous-time bandlimited signal can be reconstructed completely "
        "from its samples when the sampling rate is strictly greater than twice "
        "the highest frequency component in the signal.\n\n"
        "3. Aliasing\n"
        "When the sampling rate falls below the Nyquist rate, distinct frequency "
        "components become indistinguishable after sampling."
    )

    chunks = document_indexer.chunk_text(
        text,
        chunk_size=260,
        overlap=40,
    )

    assert len(chunks) >= 2
    assert all(len(c) <= 260 for c in chunks)
    # No chunk should begin or end in the middle of an ordinary word.
    for chunk in chunks:
        assert not chunk.startswith("g ")
        assert not chunk.endswith(" th")
    # Every key concept phrase stays intact inside at least one chunk.
    assert any("Nyquist rate" in c for c in chunks)
    assert any("bandlimited signal can be reconstructed" in c for c in chunks)


def test_chunk_text_handles_empty_and_oversized_single_token():
    document_indexer = indexer.DocumentIndexer.__new__(
        indexer.DocumentIndexer
    )

    assert document_indexer.chunk_text("   \n\n  ") == []

    long_token = "X" * 1500
    chunks_no_overlap = document_indexer.chunk_text(
        long_token,
        chunk_size=700,
        overlap=0,
    )

    assert len(chunks_no_overlap) == 3
    assert all(len(c) <= 700 for c in chunks_no_overlap)
    assert "".join(chunks_no_overlap) == long_token

    chunks_with_overlap = document_indexer.chunk_text(
        long_token,
        chunk_size=700,
        overlap=70,
    )
    assert len(chunks_with_overlap) == 3
    assert all(len(c) <= 700 for c in chunks_with_overlap)


def test_chunk_text_preserves_short_text_as_single_chunk():
    document_indexer = indexer.DocumentIndexer.__new__(
        indexer.DocumentIndexer
    )

    text = "SELECT name FROM students WHERE age > 20;"
    assert document_indexer.chunk_text(text) == [text]


def test_chunk_text_carries_heading_context_into_split_chunks():
    document_indexer = indexer.DocumentIndexer.__new__(
        indexer.DocumentIndexer
    )

    text = (
        "2.1 Virtual Memory\n\n"
        + ("Paging divides logical memory into fixed-size blocks called pages. " * 6)
        + "\n\n"
        + ("Frames are fixed-size blocks of physical memory used to hold pages. " * 6)
    )

    chunks = document_indexer.chunk_text(
        text,
        chunk_size=450,
        overlap=0,
    )

    assert len(chunks) >= 2
    assert all("2.1 Virtual Memory" in c for c in chunks)


def test_extract_text_includes_markdown_tables(monkeypatch):
    class FakeTable:
        def extract(self):
            return [
                ["Column", "Type"],
                ["id", "INT"],
                ["name", "VARCHAR"],
            ]

    class FakeTablePage(FakePage):
        def find_tables(self):
            return SimpleNamespace(tables=[FakeTable()])

    page = FakeTablePage(native_text="Table summary of student schema fields.")
    result, _ = run_extraction(monkeypatch, [page])

    assert len(result) == 1
    text = result[0]["text"]
    assert "[Extracted Table]" in text
    assert "| Column | Type |" in text
    assert "| --- | --- |" in text
    assert "| id | INT |" in text
    assert result[0]["extraction_method"] == "native"
