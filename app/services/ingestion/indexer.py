import hashlib
import logging
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid

import pymupdf
from qdrant_client import QdrantClient
from app.core.config import settings
from app.services.ingestion.chunker import chunk_text_structured
from app.services.ingestion.vision_ocr import (
    extract_page_with_vision,
    looks_garbled_ocr,
)
from app.services.models import get_dense_model, get_sparse_model
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    FilterSelector,
    MatchValue,
    PointStruct,
    SparseIndexParams,
    SparseVector,
    SparseVectorParams,
    VectorParams,
)

logger = logging.getLogger(__name__)

QDRANT_URL = f"http://{settings.qdrant_host}:{settings.qdrant_port}"
COLLECTION_NAME = settings.qdrant_collection

DENSE_MODEL_NAME = settings.dense_model
SPARSE_MODEL_NAME = settings.sparse_model

EMBEDDING_VERSION = "v1"
CHUNKING_VERSION = "v2"

CHUNK_SIZE = 700
CHUNK_OVERLAP = 70

OCR_MIN_ALNUM_CHARS = 80
OCR_LANGUAGE = "eng"
OCR_DPI = 200


def calculate_file_hash(file_path: str) -> str:
    sha256 = hashlib.sha256()

    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)

            if not chunk:
                break

            sha256.update(chunk)

    return sha256.hexdigest()


def generate_document_id(
    content_hash: str,
    course_code: str,
) -> str:
    raw = f"{course_code.upper()}::{content_hash}"

    return hashlib.sha256(
        raw.encode("utf-8")
    ).hexdigest()[:32]


def generate_point_id(
    document_id: str,
    chunk_index: int,
) -> str:
    raw = f"kognit:{document_id}:{chunk_index}"
    return str(uuid.uuid5(uuid.NAMESPACE_URL, raw))


class DocumentIndexer:

    def __init__(
        self,
        qdrant_url: str = QDRANT_URL,
        collection_name: str = COLLECTION_NAME,
    ):
        self.client = QdrantClient(
            url=qdrant_url
        )

        self.collection_name = collection_name

        self.dense_model = get_dense_model()
        self.sparse_model = get_sparse_model()

        self._ensure_collection()

    def _ensure_collection(self) -> None:
        collections = self.client.get_collections()

        exists = any(
            collection.name == self.collection_name
            for collection in collections.collections
        )

        if exists:
            logger.info(
                "Qdrant collection already exists: %s",
                self.collection_name,
            )
            return

        dense_dimension = (
            self.dense_model
            .get_embedding_dimension()
        )

        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config={
                "dense": VectorParams(
                    size=dense_dimension,
                    distance=Distance.COSINE,
                )
            },
            sparse_vectors_config={
                "sparse": SparseVectorParams(
                    index=SparseIndexParams(
                        on_disk=False
                    )
                )
            },
        )

        logger.info(
            "Created Qdrant collection: %s",
            self.collection_name,
        )

    @staticmethod
    def _extract_markdown_tables(page: Any) -> List[str]:
        """Extract tables via PyMuPDF and format them as Markdown tables."""
        if not hasattr(page, "find_tables"):
            return []

        markdown_tables: List[str] = []
        try:
            found = page.find_tables()
            tables = getattr(found, "tables", None) or []
            for table in tables:
                rows = table.extract() or []
                cleaned_rows = []
                for row in rows:
                    cells = [
                        " ".join(str(cell).split()).replace("|", "\\|")
                        if cell is not None
                        else ""
                        for cell in row
                    ]
                    if any(cells):
                        cleaned_rows.append(cells)

                if len(cleaned_rows) < 2 or max(len(r) for r in cleaned_rows) < 2:
                    continue

                width = max(len(r) for r in cleaned_rows)
                padded = [r + [""] * (width - len(r)) for r in cleaned_rows]
                header = "| " + " | ".join(padded[0]) + " |"
                sep = "| " + " | ".join(["---"] * width) + " |"
                body = ["| " + " | ".join(row) + " |" for row in padded[1:]]
                markdown_tables.append("\n".join([header, sep, *body]))
        except Exception:
            logger.debug("Table extraction failed on PDF page", exc_info=True)

        return markdown_tables

    def extract_text_from_pdf(
        self,
        pdf_path: str,
    ) -> List[Dict[str, Any]]:
        document = None

        try:
            document = pymupdf.open(pdf_path)

            pages = []

            for page_number, page in enumerate(
                document,
                start=1,
            ):
                native_text = page.get_text("text")

                if native_text:
                    native_text = native_text.strip()
                else:
                    native_text = ""

                tables = self._extract_markdown_tables(page)
                if tables:
                    table_block = "\n\n".join(
                        f"[Extracted Table]\n{tbl}" for tbl in tables
                    )
                    native_text = (
                        f"{native_text}\n\n{table_block}".strip()
                        if native_text
                        else table_block
                    )

                native_quality = sum(
                    character.isalnum()
                    for character in native_text
                )

                ocr_text = ""
                ocr_quality = 0

                selected_text = native_text
                extraction_method = "native"

                if native_quality < OCR_MIN_ALNUM_CHARS:
                    try:
                        text_page = page.get_textpage_ocr(
                            language=OCR_LANGUAGE,
                            dpi=OCR_DPI,
                            full=True,
                        )

                        ocr_text = page.get_text(
                            "text",
                            textpage=text_page,
                        )

                        if ocr_text:
                            ocr_text = ocr_text.strip()
                        else:
                            ocr_text = ""

                        ocr_quality = sum(
                            character.isalnum()
                            for character in ocr_text
                        )

                        if ocr_quality > native_quality:
                            selected_text = ocr_text
                            extraction_method = "ocr"

                        logger.info(
                            "OCR processed page %s: native=%s, OCR=%s",
                            page_number,
                            native_quality,
                            ocr_quality,
                        )

                    except Exception:
                        logger.warning(
                            "OCR failed for page %s in %s",
                            page_number,
                            pdf_path,
                            exc_info=True,
                        )

                if native_quality < OCR_MIN_ALNUM_CHARS:
                    vision_text = extract_page_with_vision(page)
                    vision_quality = sum(
                        character.isalnum()
                        for character in vision_text
                    )
                    if vision_quality >= OCR_MIN_ALNUM_CHARS or vision_quality > max(native_quality, ocr_quality):
                        selected_text = vision_text
                        extraction_method = "vision_ocr"
                        logger.info(
                            "Vision OCR processed page %s: native=%s, OCR=%s, vision=%s",
                            page_number,
                            native_quality,
                            ocr_quality,
                            vision_quality,
                        )

                selected_quality = sum(
                    character.isalnum()
                    for character in selected_text
                )

                if selected_quality == 0:
                    continue

                quality_status = (
                    "good"
                    if selected_quality >= OCR_MIN_ALNUM_CHARS
                    else "low"
                )

                pages.append(
                    {
                        "page": page_number,
                        "text": selected_text,
                        "extraction_method": extraction_method,
                        "native_char_count": native_quality,
                        "ocr_char_count": ocr_quality,
                        "quality_status": quality_status,
                    }
                )

            return pages

        finally:
            if document is not None:
                document.close()

    def chunk_text(
        self,
        text: str,
        chunk_size: int = CHUNK_SIZE,
        overlap: int = CHUNK_OVERLAP,
    ) -> List[str]:
        return chunk_text_structured(
            text=text,
            chunk_size=chunk_size,
            overlap=overlap,
        )

    def document_exists(
        self,
        content_hash: str,
        course_code: Optional[str] = None,
    ) -> bool:
        must_conditions = [
            FieldCondition(
                key="content_hash",
                match=MatchValue(
                    value=content_hash
                ),
            )
        ]

        if course_code:
            must_conditions.append(
                FieldCondition(
                    key="course_code",
                    match=MatchValue(
                        value=course_code.upper()
                    ),
                )
            )

        result = self.client.count(
            collection_name=self.collection_name,
            count_filter=Filter(
                must=must_conditions
            ),
            exact=True,
        )

        return result.count > 0

    def index_pdf(
        self,
        pdf_path: str,
        course_code: str,
        unit: int,
        visibility: str = "global",
        original_filename: Optional[str] = None,
    ) -> Dict[str, Any]:
        pdf_path = str(pdf_path)

        stored_filename = Path(
            pdf_path
        ).name

        source_filename = (
            original_filename
            or stored_filename
        )

        normalized_course = course_code.strip().upper()

        content_hash = calculate_file_hash(
            pdf_path
        )

        document_id = generate_document_id(
            content_hash,
            normalized_course,
        )

        if self.document_exists(
            content_hash=content_hash,
            course_code=normalized_course,
        ):
            return {
                "status": "duplicate",
                "document_id": document_id,
                "content_hash": content_hash,
                "chunks_indexed": 0,
                "source": source_filename,
            }

        pages = self.extract_text_from_pdf(
            pdf_path
        )

        points = []

        chunk_index = 0

        for page_data in pages:
            page_number = page_data["page"]
            page_text = page_data["text"]

            chunks = self.chunk_text(
                page_text
            )

            for chunk in chunks:
                dense_vector = self.dense_model.encode(
                    chunk,
                    normalize_embeddings=True,
                ).tolist()

                sparse_embedding = next(
                    self.sparse_model.embed(
                        [chunk]
                    )
                )

                sparse_vector = SparseVector(
                    indices=sparse_embedding.indices.tolist(),
                    values=sparse_embedding.values.tolist(),
                )

                payload = {
                    "text": chunk,
                    "document_id": document_id,
                    "content_hash": content_hash,
                    "source": source_filename,
                    "original_filename": source_filename,
                    "stored_filename": stored_filename,
                    "course_code": normalized_course,
                    "unit": unit,
                    "visibility": visibility,
                    "page": page_number,
                    "chunk_index": chunk_index,
                    "source_type": "course",
                    "embedding_model": DENSE_MODEL_NAME,
                    "embedding_version": EMBEDDING_VERSION,
                    "chunking_version": CHUNKING_VERSION,
                    "extraction_method": page_data["extraction_method"],
                    "native_char_count": page_data["native_char_count"],
                    "ocr_char_count": page_data["ocr_char_count"],
                    "quality_status": page_data["quality_status"],
                }

                point_id = generate_point_id(
                    document_id,
                    chunk_index,
                )

                point = PointStruct(
                    id=point_id,
                    vector={
                        "dense": dense_vector,
                        "sparse": sparse_vector,
                    },
                    payload=payload,
                )

                points.append(point)

                chunk_index += 1

        if points:
            self.client.upsert(
                collection_name=self.collection_name,
                points=points,
            )

        logger.info(
            "Indexed %s: %s chunks",
            source_filename,
            len(points),
        )

        return {
            "status": "success",
            "document_id": document_id,
            "content_hash": content_hash,
            "source": source_filename,
            "stored_filename": stored_filename,
            "course_code": normalized_course,
            "unit": unit,
            "chunks_indexed": len(points),
        }

    def get_indexed_documents(
        self,
    ) -> List[Dict[str, Any]]:
        records = {}

        offset = None

        while True:
            points, offset = self.client.scroll(
                collection_name=self.collection_name,
                limit=100,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )

            for point in points:
                payload = point.payload or {}

                document_id = payload.get(
                    "document_id"
                )

                source = payload.get(
                    "source",
                    "Unknown",
                )

                course_code = payload.get(
                    "course_code",
                    "UNKNOWN",
                )

                key = (
                    f"{course_code}::"
                    f"{source}::"
                    f"{document_id}"
                )

                if key not in records:
                    records[key] = {
                        "document_id": document_id,
                        "content_hash": payload.get(
                            "content_hash"
                        ),
                        "source": source,
                        "original_filename": payload.get(
                            "original_filename",
                            source,
                        ),
                        "stored_filename": payload.get(
                            "stored_filename"
                        ),
                        "course_code": course_code,
                        "unit": payload.get(
                            "unit"
                        ),
                        "embedding_model": payload.get(
                            "embedding_model"
                        ),
                        "embedding_version": payload.get(
                            "embedding_version"
                        ),
                        "chunking_version": payload.get(
                            "chunking_version"
                        ),
                        "chunk_count": 0,
                    }

                records[key]["chunk_count"] += 1

            if offset is None:
                break

        return list(
            records.values()
        )

    def update_course_code(
        self,
        document_id: str,
        old_course_code: str,
        new_course_code: str,
    ) -> Dict[str, Any]:
        old_course_code = old_course_code.strip().upper()
        new_course_code = new_course_code.strip().upper()

        target_filter = Filter(
            must=[
                FieldCondition(
                    key="document_id",
                    match=MatchValue(
                        value=document_id,
                    ),
                ),
                FieldCondition(
                    key="course_code",
                    match=MatchValue(
                        value=old_course_code,
                    ),
                ),
            ]
        )

        points_count = self.client.count(
            collection_name=self.collection_name,
            count_filter=target_filter,
            exact=True,
        ).count

        if points_count == 0:
            return {
                "updated": 0,
                "status": "not_found",
                "message": "No matching document found.",
            }

        self.client.set_payload(
            collection_name=self.collection_name,
            payload={
                "course_code": new_course_code,
            },
            points=FilterSelector(
                filter=target_filter,
            ),
        )

        return {
            "updated": points_count,
            "status": "success",
            "document_id": document_id,
            "old_course_code": old_course_code,
            "new_course_code": new_course_code,
        }

    def delete_by_source(
        self,
        source_filename: str,
        course_code: Optional[str] = None,
    ) -> Dict[str, Any]:
        must_conditions = [
            FieldCondition(
                key="source",
                match=MatchValue(
                    value=source_filename
                ),
            )
        ]

        if course_code:
            must_conditions.append(
                FieldCondition(
                    key="course_code",
                    match=MatchValue(
                        value=course_code.upper()
                    ),
                )
            )

        target_filter = Filter(
            must=must_conditions
        )

        points_count = self.client.count(
            collection_name=self.collection_name,
            count_filter=target_filter,
            exact=True,
        ).count

        if points_count == 0:
            return {
                "deleted": 0,
                "status": "not_found",
                "message": "No matching document found.",
            }

        self.client.delete(
            collection_name=self.collection_name,
            points_selector=FilterSelector(
                filter=target_filter
            ),
        )

        return {
            "deleted": points_count,
            "status": "success",
            "message": "Document deleted successfully.",
        }


class _LazyIndexer:
    _instance: Optional[DocumentIndexer] = None
    _lock = threading.Lock()

    def _get(self) -> DocumentIndexer:
        if self._instance is None:
            with self._lock:
                if self._instance is None:
                    self._instance = DocumentIndexer()
        return self._instance

    def __getattr__(self, name: str):
        return getattr(self._get(), name)


indexer = _LazyIndexer()
