import csv
import io
import zipfile
from datetime import datetime
from typing import Any, List, Sequence
from xml.sax.saxutils import escape


def _col_letter(idx: int) -> str:
    """Convert 1-based column index to Excel column letters (1 -> A, 27 -> AA)."""
    letters = []
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        letters.append(chr(65 + rem))
    return "".join(reversed(letters))


def export_csv_bytes(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> bytes:
    """Generate UTF-8 BOM CSV bytes for spreadsheet compatibility."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(["" if v is None else v for v in row])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def export_xlsx_bytes(title: str, headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> bytes:
    """Generate a genuine OpenXML (.xlsx) workbook with styled header row."""
    sheet_rows: List[str] = []

    # Row 1: Title banner
    sheet_rows.append(
        f'<row r="1" ht="24" customHeight="1">'
        f'<c r="A1" t="inlineStr" s="2"><is><t>{escape(f"Brilliant Public School - {title}")}</t></is></c>'
        f"</row>"
    )
    # Row 2: Subtitle timestamp
    sheet_rows.append(
        f'<row r="2">'
        f'<c r="A2" t="inlineStr" s="0"><is><t>{escape("Generated: " + datetime.now().strftime("%Y-%m-%d %H:%M"))}</t></is></c>'
        f"</row>"
    )

    # Row 4: Column headers
    header_cells = []
    for c_idx, h in enumerate(headers, start=1):
        ref = f"{_col_letter(c_idx)}4"
        header_cells.append(f'<c r="{ref}" t="inlineStr" s="1"><is><t>{escape(str(h))}</t></is></c>')
    sheet_rows.append(f'<row r="4" ht="20" customHeight="1">{"".join(header_cells)}</row>')

    # Data rows starting at row 5
    for r_idx, row in enumerate(rows, start=5):
        cells = []
        for c_idx, val in enumerate(row, start=1):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                cells.append(f'<c r="{ref}" s="0"><v>{val}</v></c>')
            else:
                text = "" if val is None else str(val)
                cells.append(f'<c r="{ref}" t="inlineStr" s="0"><is><t>{escape(text)}</t></is></c>')
        sheet_rows.append(f'<row r="{r_idx}">{"".join(cells)}</row>')

    col_widths = []
    for c_idx, h in enumerate(headers, start=1):
        max_len = len(str(h))
        for r in rows[:200]:
            if c_idx - 1 < len(r) and r[c_idx - 1] is not None:
                max_len = max(max_len, len(str(r[c_idx - 1])))
        width = min(42, max(12, max_len + 4))
        col_widths.append(f'<col min="{c_idx}" max="{c_idx}" width="{width}" customWidth="1"/>')

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<cols>{"".join(col_widths)}</cols>'
        f'<sheetData>{"".join(sheet_rows)}</sheetData>'
        "</worksheet>"
    )

    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="3">'
        '<font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
        '<font><b/><sz val="13"/><color rgb="FF1E3A8A"/><name val="Calibri"/></font>'
        '</fonts>'
        '<fills count="3">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF1D4ED8"/></patternFill></fill>'
        '</fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="3">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
        '<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
        '</cellXfs>'
        '</styleSheet>'
    )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        '</Types>'
    )

    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )

    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Report" sheetId="1" r:id="rId1"/></sheets>'
        '</workbook>'
    )

    wb_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '</Relationships>'
    )

    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", rels_xml)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels_xml)
        zf.writestr("xl/styles.xml", styles_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return out.getvalue()


def _pdf_escape(text: str) -> str:
    """Escape special characters in PDF literal strings and normalize non-ASCII."""
    safe = str(text).encode("latin-1", "replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def export_pdf_bytes(title: str, headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> bytes:
    """Generate a clean multi-page landscape A4 PDF 1.4 report with Brilliant Public School branding."""
    page_w, page_h = 842, 595  # A4 Landscape
    margin_x = 36
    usable_w = page_w - 2 * margin_x
    num_cols = max(1, len(headers))
    col_w = usable_w / num_cols
    max_chars = max(8, int(col_w / 5.2))

    rows_per_page = 24
    pages_data: List[Sequence[Sequence[Any]]] = []
    if not rows:
        pages_data = [[]]
    else:
        for i in range(0, len(rows), rows_per_page):
            pages_data.append(rows[i : i + rows_per_page])

    total_pages = len(pages_data)
    generated_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Build content streams for each page
    content_streams: List[bytes] = []
    for page_idx, page_rows in enumerate(pages_data, start=1):
        cmds: List[str] = []
        # Blue header banner
        cmds.append("0.118 0.227 0.541 rg")  # #1E3A8A
        cmds.append(f"0 {page_h - 68} {page_w} 68 re f")
        # School Title
        cmds.append("1 1 1 rg")
        cmds.append("BT /F2 16 Tf 36 558 Td (Brilliant Public School) Tj ET")
        cmds.append(f"BT /F1 11 Tf 36 540 Td ({_pdf_escape(title)}) Tj ET")
        cmds.append(
            f"BT /F1 9 Tf {page_w - 210} 558 Td ({_pdf_escape('Generated: ' + generated_str)}) Tj ET"
        )
        cmds.append(
            f"BT /F1 9 Tf {page_w - 210} 542 Td ({_pdf_escape(f'Page {page_idx} of {total_pages}')}) Tj ET"
        )

        # Table header bar
        header_y = page_h - 100
        cmds.append("0.145 0.388 0.922 rg")  # #2563EB
        cmds.append(f"{margin_x} {header_y - 6} {usable_w} 22 re f")
        cmds.append("1 1 1 rg")
        for c_idx, h in enumerate(headers):
            x = margin_x + c_idx * col_w + 4
            txt = str(h)[:max_chars]
            cmds.append(f"BT /F2 8.5 Tf {x:.1f} {header_y + 2} Td ({_pdf_escape(txt)}) Tj ET")

        # Table rows
        y = header_y - 26
        for r_idx, row in enumerate(page_rows):
            if r_idx % 2 == 1:
                cmds.append("0.937 0.965 1.0 rg")  # #EFF6FF zebra stripe
                cmds.append(f"{margin_x} {y - 5} {usable_w} 18 re f")
            cmds.append("0.12 0.16 0.23 rg")
            for c_idx in range(num_cols):
                val = "" if c_idx >= len(row) or row[c_idx] is None else str(row[c_idx])
                if len(val) > max_chars:
                    val = val[: max_chars - 2] + ".."
                x = margin_x + c_idx * col_w + 4
                cmds.append(f"BT /F1 8 Tf {x:.1f} {y} Td ({_pdf_escape(val)}) Tj ET")
            y -= 18

        # Footer line
        cmds.append("0.85 0.89 0.95 RG 0.5 w")
        cmds.append(f"{margin_x} 30 m {page_w - margin_x} 30 l S")
        cmds.append("0.4 0.45 0.52 rg")
        cmds.append(
            f"BT /F1 8 Tf {margin_x} 18 Td (Brilliant Public School - Official Management Report) Tj ET"
        )
        content_streams.append("\n".join(cmds).encode("latin-1", "replace"))

    # Assemble PDF object graph
    # Objects: 1=Catalog, 2=Pages, 3=FontRegular(/F1), 4=FontBold(/F2), then per page: PageObj, ContentObj
    objects: List[bytes] = []
    page_obj_ids = []
    next_id = 5
    for _ in content_streams:
        page_obj_ids.append(next_id)
        next_id += 2

    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids_str}] /Count {len(page_obj_ids)} >>\nendobj\n".encode("ascii"))
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")
    objects.append(b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n")

    for idx, stream_bytes in enumerate(content_streams):
        p_id = page_obj_ids[idx]
        c_id = p_id + 1
        page_obj = (
            f"{p_id} 0 obj\n"
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_w} {page_h}] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {c_id} 0 R >>\n"
            f"endobj\n"
        ).encode("ascii")
        content_obj = (
            f"{c_id} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        )
        objects.append(page_obj)
        objects.append(content_obj)

    pdf_buf = io.BytesIO()
    pdf_buf.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for obj in objects:
        offsets.append(pdf_buf.tell())
        pdf_buf.write(obj)

    xref_pos = pdf_buf.tell()
    pdf_buf.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf_buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf_buf.write(f"{off:010d} 00000 n \n".encode("ascii"))

    pdf_buf.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return pdf_buf.getvalue()
