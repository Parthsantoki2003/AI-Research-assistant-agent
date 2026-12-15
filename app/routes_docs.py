"""Document upload, antivirus/PDF validation, listing, and deletion routes."""
from __future__ import annotations

import asyncio
import io
import os
import sqlite3
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pypdf import PdfReader

from app.auth import get_current_user
from app.config import (
    ANTIVIRUS_ENABLED,
    ANTIVIRUS_FAIL_CLOSED,
    CLAMD_HOST,
    CLAMD_PORT,
    MAX_UPLOAD_BYTES,
    get_db_path,
    get_upload_dir,
)
from app.tools import safe_filename

docs_router = APIRouter(prefix="/api", tags=["documents"])


def _scan_bytes_for_viruses(content: bytes) -> tuple[str, str | None]:
    """Scan uploaded bytes with ClamAV (clamd). Gracefully skips if unavailable."""
    if not ANTIVIRUS_ENABLED:
        return ("skipped", None)
    try:
        import pyclamd
        cd = pyclamd.ClamdNetworkSocket(CLAMD_HOST, CLAMD_PORT, timeout=5)
        if not cd.ping():
            return ("skipped", None)
        res = cd.scan_stream(content)
        if res is None:
            return ("clean", None)
        for _, val in res.items():
            if isinstance(val, tuple) and len(val) >= 2 and val[0] == "FOUND":
                return ("infected", str(val[1]))
        return ("clean", None)
    except Exception as exc:
        if ANTIVIRUS_FAIL_CLOSED:
            return ("error", str(exc))
        print(f"[warn] ClamAV scan skipped ({exc})")
        return ("skipped", None)


def _validate_pdf_bytes(content: bytes) -> str | None:
    """Inspect PDF structure to reject embedded JS, encryption, and excessive page counts."""
    lowered = content.lower()
    if b"/javascript" in lowered or b"/js " in lowered or b"/js(" in lowered:
        return "PDFs containing JavaScript are not allowed."
    if len(content) > 64 or b"obj" in lowered:
        try:
            reader = PdfReader(io.BytesIO(content), strict=False)
            if reader.is_encrypted:
                return "Encrypted PDFs are not supported."
            if len(reader.pages) > 200:
                return "PDF exceeds the maximum 200-page limit."
        except Exception:
            return "Invalid or corrupted PDF structure."
    return None


@docs_router.post("/upload")
async def upload_pdf(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    """Upload a PDF document for analysis by the researcher agent and register it in app.db."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files (.pdf) are currently supported.")

    user_upload_dir = os.path.join(get_upload_dir(), f"user_{user['id']}")
    os.makedirs(user_upload_dir, exist_ok=True)
    safe_stem = safe_filename(os.path.splitext(file.filename)[0])
    safe_name = f"{safe_stem}_{uuid.uuid4().hex[:8]}.pdf"
    file_path = os.path.join(user_upload_dir, safe_name)

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="PDF file exceeds the 15 MB size limit.",
        )
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Invalid PDF file content.")

    pdf_err = await asyncio.to_thread(_validate_pdf_bytes, content)
    if pdf_err:
        raise HTTPException(status_code=400, detail=pdf_err)

    scan_status, threat_name = await asyncio.to_thread(_scan_bytes_for_viruses, content)
    if scan_status == "infected":
        raise HTTPException(
            status_code=400,
            detail=f"Security check failed: virus detected ({threat_name}).",
        )
    if scan_status == "error":
        raise HTTPException(
            status_code=500,
            detail=f"Antivirus scan unavailable: {threat_name}.",
        )

    def _write_and_record():
        with open(file_path, "wb") as f:
            f.write(content)

        uploaded_at = datetime.now(timezone.utc).isoformat()
        abs_path = os.path.abspath(file_path).replace("\\", "/")

        conn = sqlite3.connect(get_db_path())
        try:
            conn.execute(
                """
                INSERT INTO documents (user_id, filename, original_name, file_path, size_bytes, uploaded_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, filename) DO UPDATE SET
                    original_name = excluded.original_name,
                    file_path = excluded.file_path,
                    size_bytes = excluded.size_bytes,
                    uploaded_at = excluded.uploaded_at
                """,
                (user["id"], safe_name, file.filename, abs_path, len(content), uploaded_at),
            )
            conn.commit()
        finally:
            conn.close()
        return abs_path, uploaded_at

    abs_path, uploaded_at = await asyncio.to_thread(_write_and_record)
    return {
        "status": "success",
        "filename": safe_name,
        "original_name": file.filename,
        "file_path": abs_path,
        "size_bytes": len(content),
        "uploaded_at": uploaded_at,
    }


@docs_router.get("/documents")
async def list_documents(user: dict = Depends(get_current_user)):
    """List documents owned by the authenticated user."""
    def _fetch_docs():
        docs = []
        conn = sqlite3.connect(get_db_path())
        try:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT id, filename, original_name, file_path, size_bytes, uploaded_at
                FROM documents
                WHERE user_id = ?
                ORDER BY id DESC
                """,
                (user["id"],),
            ).fetchall()
            for r in rows:
                docs.append({
                    "id": r["id"],
                    "filename": r["filename"],
                    "original_name": r["original_name"],
                    "file_path": r["file_path"],
                    "size_bytes": r["size_bytes"],
                    "uploaded_at": r["uploaded_at"],
                    "exists_on_disk": os.path.exists(r["file_path"]),
                })
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Database error: {exc}")
        finally:
            conn.close()
        return docs

    return await asyncio.to_thread(_fetch_docs)


@docs_router.delete("/documents/{filename}")
async def delete_document(filename: str, user: dict = Depends(get_current_user)):
    """Completely delete a user-owned document from both the database and filesystem."""
    safe_target = os.path.basename(filename)

    def _delete_doc():
        deleted_from_disk = False
        conn = sqlite3.connect(get_db_path())
        try:
            row = conn.execute(
                "SELECT file_path FROM documents WHERE filename = ? AND user_id = ?",
                (safe_target, user["id"]),
            ).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Document not found.")

            target_path = row[0]
            if os.path.exists(target_path):
                try:
                    os.remove(target_path)
                    deleted_from_disk = True
                except Exception as e:
                    raise HTTPException(status_code=500, detail=f"Could not remove file on disk: {e}")

            conn.execute(
                "DELETE FROM documents WHERE filename = ? AND user_id = ?",
                (safe_target, user["id"]),
            )
            conn.commit()
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Failed to delete document: {exc}")
        finally:
            conn.close()
        return deleted_from_disk

    deleted_from_disk = await asyncio.to_thread(_delete_doc)
    return {
        "status": "success",
        "message": f"Document '{safe_target}' deleted completely.",
        "filename": safe_target,
        "deleted_from_db": True,
        "deleted_from_disk": deleted_from_disk,
    }
