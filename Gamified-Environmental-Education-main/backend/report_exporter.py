import csv
import io
import zipfile
from xml.sax.saxutils import escape as xml_escape


TOPIC_COLUMNS = [
    ("category", "Category Slug"),
    ("categoryName", "Category Name"),
    ("attempts", "Attempts"),
    ("totalCorrect", "Correct Answers"),
    ("totalQuestions", "Total Questions"),
    ("accuracy", "Accuracy (%)"),
    ("avgScore", "Average Score (%)"),
    ("bestScore", "Best Score (%)"),
    ("passedCount", "Passed Attempts"),
]


def build_csv_bytes(topics):
    """Render topic analytics rows as UTF-8 CSV bytes."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([label for _, label in TOPIC_COLUMNS])
    for row in topics:
        writer.writerow([row.get(key, "") for key, _ in TOPIC_COLUMNS])
    return buf.getvalue().encode("utf-8")


def _col_letter(idx):
    """Convert 1-based column index to Excel column letters (1 -> A)."""
    letters = []
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        letters.append(chr(65 + rem))
    return "".join(reversed(letters))


def _xlsx_cell(ref, value, style_idx=0):
    if isinstance(value, bool):
        value = "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        return f'<c r="{ref}" s="{style_idx}"><v>{value}</v></c>'
    text = xml_escape(str(value if value is not None else ""))
    return f'<c r="{ref}" t="inlineStr" s="{style_idx}"><is><t>{text}</t></is></c>'


def _xlsx_row(row_num, values, style_idx=0):
    cells = "".join(
        _xlsx_cell(f"{_col_letter(col_idx)}{row_num}", val, style_idx)
        for col_idx, val in enumerate(values, start=1)
    )
    return f'<row r="{row_num}">{cells}</row>'


def build_excel_bytes(topics, recommendations=None, metadata=None):
    """Build a valid OOXML .xlsx workbook without external dependencies."""
    metadata = metadata or {}
    recommendations = recommendations or []
    rows_xml = []
    row_num = 1

    rows_xml.append(_xlsx_row(row_num, ["EcoQuest Analytics Report"], style_idx=1))
    row_num += 1
    rows_xml.append(_xlsx_row(row_num, ["Scope", metadata.get("scope", "student"), "User", metadata.get("user", "")]))
    row_num += 1
    rows_xml.append(_xlsx_row(row_num, ["Generated At", metadata.get("generatedAt", "")]))
    row_num += 2

    rows_xml.append(_xlsx_row(row_num, [label for _, label in TOPIC_COLUMNS], style_idx=1))
    row_num += 1
    if topics:
        for topic in topics:
            rows_xml.append(_xlsx_row(row_num, [topic.get(key, "") for key, _ in TOPIC_COLUMNS]))
            row_num += 1
    else:
        rows_xml.append(_xlsx_row(row_num, ["No quiz attempts recorded yet."]))
        row_num += 1

    if recommendations:
        row_num += 1
        rows_xml.append(_xlsx_row(row_num, ["Revision Recommendations (Weak Topics < 70%)"], style_idx=1))
        row_num += 1
        rows_xml.append(_xlsx_row(row_num, ["Topic", "Accuracy (%)", "Priority", "Recommended Action", "Flashcard Deck", "Next Quiz Level"], style_idx=1))
        row_num += 1
        for rec in recommendations:
            next_lvl = f"Level {rec['nextLevelNumber']}" if rec.get("nextLevelNumber") else "Review passed levels"
            rows_xml.append(_xlsx_row(row_num, [
                rec.get("categoryName", ""),
                rec.get("accuracy", 0),
                rec.get("priority", ""),
                rec.get("recommendedAction", ""),
                rec.get("flashcardTopic", ""),
                next_lvl,
            ]))
            row_num += 1

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData>{"".join(rows_xml)}</sheetData>'
        '</worksheet>'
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
    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Analytics" sheetId="1" r:id="rId1"/></sheets>'
        '</workbook>'
    )
    workbook_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '</Relationships>'
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2">'
        '<font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><name val="Calibri"/></font>'
        '</fonts>'
        '<fills count="1"><fill><patternFill patternType="none"/></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
        '</cellXfs>'
        '</styleSheet>'
    )

    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", root_rels_xml)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels_xml)
        zf.writestr("xl/styles.xml", styles_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return out.getvalue()


def _pdf_escape(text):
    ascii_text = str(text).encode("ascii", "replace").decode("ascii")
    return ascii_text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap_text(text, max_len=88):
    words = str(text).split()
    if not words:
        return [""]
    lines = []
    current = words[0]
    for word in words[1:]:
        if len(current) + 1 + len(word) <= max_len:
            current += " " + word
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def build_pdf_bytes(topics, recommendations=None, metadata=None):
    """Generate a clean multi-page PDF 1.4 analytics report without external libraries."""
    metadata = metadata or {}
    recommendations = recommendations or []

    lines = [
        ("F2", 15, "EcoQuest - Learning Analytics & Progress Report"),
        ("F1", 10, f"Scope: {metadata.get('scope', 'student')} | User: {metadata.get('user', '')} | Generated: {metadata.get('generatedAt', '')}"),
        ("F1", 10, "-" * 86),
        ("F2", 12, "1. Topic-Wise Quiz Performance"),
    ]
    if topics:
        lines.append(("F2", 9, f"{'Topic':24} {'Attempts':8} {'Correct/Tot':12} {'Accuracy':9} {'Best':6} {'Passed':6}"))
        for t in topics:
            name = str(t.get("categoryName", t.get("category", "")))[:23]
            corr_tot = f"{t.get('totalCorrect', 0)}/{t.get('totalQuestions', 0)}"
            lines.append((
                "F1",
                9,
                f"{name:24} {str(t.get('attempts', 0)):<8} {corr_tot:<12} {str(t.get('accuracy', 0)) + '%':<9} {str(t.get('bestScore', 0)) + '%':<6} {str(t.get('passedCount', 0)):<6}",
            ))
    else:
        lines.append(("F1", 10, "No quiz attempts recorded yet."))

    lines.append(("F1", 10, ""))
    lines.append(("F2", 12, "2. Weak-Topic Detection & Revision Recommendations"))
    if recommendations:
        for rec in recommendations:
            header = f"- {rec.get('categoryName', '')} ({rec.get('accuracy', 0)}% accuracy, priority: {rec.get('priority', 'medium')})"
            lines.append(("F2", 10, header))
            for wrapped in _wrap_text(rec.get("recommendedAction", ""), max_len=84):
                lines.append(("F1", 9, f"  {wrapped}"))
            next_lvl = f"Level {rec['nextLevelNumber']}" if rec.get("nextLevelNumber") else "Replay levels"
            lines.append(("F1", 9, f"  Flashcards: {rec.get('flashcardTopic', 'All Topics')} | Next Quiz: {next_lvl}"))
    else:
        lines.append(("F1", 10, "All attempted topics are at or above 70% accuracy. Keep up the great work!"))

    # Paginate (~46 lines per Letter page)
    lines_per_page = 46
    pages = [lines[i:i + lines_per_page] for i in range(0, len(lines), lines_per_page)] or [[]]

    objects = []
    # 1: Catalog, 2: Pages, 3: Helvetica, 4: Helvetica-Bold
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    page_obj_ids = []
    content_obj_ids = []
    next_id = 5
    for _ in pages:
        page_obj_ids.append(next_id)
        content_obj_ids.append(next_id + 1)
        next_id += 2

    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids_str}] /Count {len(pages)} >>\nendobj\n".encode("ascii"))
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")
    objects.append(b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n")

    for idx, page_lines in enumerate(pages):
        pid = page_obj_ids[idx]
        cid = content_obj_ids[idx]
        stream_cmds = ["BT"]
        y = 750
        for font_name, size, text in page_lines:
            stream_cmds.append(f"/{font_name} {size} Tf 1 0 0 1 46 {y} Tm ({_pdf_escape(text)}) Tj")
            y -= 15
        stream_cmds.append("ET")
        stream_bytes = "\n".join(stream_cmds).encode("ascii")

        page_obj = (
            f"{pid} 0 obj\n"
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {cid} 0 R >>\n"
            f"endobj\n"
        ).encode("ascii")
        content_obj = (
            f"{cid} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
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
    pdf_buf.write(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    pdf_buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf_buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    pdf_buf.write(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return pdf_buf.getvalue()
