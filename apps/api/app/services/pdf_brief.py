"""Minimal PDF builder (no third-party deps) for Investor daily brief export."""

from __future__ import annotations

from app.services.morning_digest import DigestContent


def _escape_pdf_text(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
        .replace("\r", " ")
    )


def _wrap_line(text: str, width: int = 90) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if len(candidate) <= width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def build_simple_pdf(*, title: str, lines: list[str]) -> bytes:
    """Build a single-page-ish multi-page text PDF."""
    content_lines: list[str] = ["BT", "/F1 11 Tf", "50 780 Td", "14 TL"]
    y_budget = 70  # ~lines per page before we just keep flowing (single content stream)

    content_lines.append(f"({_escape_pdf_text(title)}) Tj")
    content_lines.append("T*")
    content_lines.append("T*")
    used = 2

    for raw in lines:
        for piece in _wrap_line(raw, 92):
            content_lines.append(f"({_escape_pdf_text(piece)}) Tj")
            content_lines.append("T*")
            used += 1
            if used >= y_budget:
                # Soft page break within same stream (acceptable for short briefs)
                content_lines.append("0 -40 Td")
                used = 0

    content_lines.append("ET")
    stream = "\n".join(content_lines).encode("latin-1", errors="replace")

    objects: list[bytes] = []
    objects.append(b"1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n")
    objects.append(b"2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n")
    objects.append(
        b"3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>endobj\n"
    )
    objects.append(
        f"4 0 obj<< /Length {len(stream)} >>stream\n".encode()
        + stream
        + b"\nendstream\nendobj\n"
    )
    objects.append(
        b"5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n"
    )

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n".encode())
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode())
    out.extend(
        f"trailer<< /Size {len(offsets)} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n".encode()
    )
    return bytes(out)


def digest_content_to_pdf(content: DigestContent) -> bytes:
    body_lines = [
        line.rstrip()
        for line in content.text_body.splitlines()
        if line.strip() or True
    ]
    # Keep blank lines but cap total length for the simple layout.
    trimmed: list[str] = []
    for line in body_lines:
        trimmed.append(line)
        if len(trimmed) >= 120:
            trimmed.append("…")
            break
    return build_simple_pdf(title=content.subject, lines=trimmed)
