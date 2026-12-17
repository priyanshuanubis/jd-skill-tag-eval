"""Generate formatted Excel workbook and 1-page PDF report from evaluation outputs."""

from __future__ import annotations

import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "outputs"


def _write_csv_sheet(ws, csv_path: Path) -> None:
    with csv_path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=10)
    body_font = Font(size=10)

    for r_idx, row in enumerate(rows, start=1):
        for c_idx, val in enumerate(row, start=1):
            cell = ws.cell(row=r_idx, column=c_idx)
            # Store numeric counts/rates cleanly when appropriate
            if r_idx > 1 and val != "":
                try:
                    if "." in val:
                        cell.value = float(val)
                    else:
                        cell.value = int(val)
                except ValueError:
                    cell.value = val
            else:
                cell.value = val

            if r_idx == 1:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            else:
                cell.font = body_font
                cell.alignment = Alignment(vertical="top", wrap_text=True)

    ws.freeze_panes = "A2"
    for col_idx in range(1, len(rows[0]) + 1):
        max_len = max(len(str(r[col_idx - 1])) for r in rows)
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 3, 12), 42)


def build_excel(out_path: Path = OUT_DIR / "labeled-job-descriptions.xlsx") -> Path:
    wb = Workbook()
    ws_summary = wb.active
    ws_summary.title = "Summary"
    _write_csv_sheet(ws_summary, OUT_DIR / "summary-metrics.csv")

    ws_labels = wb.create_sheet("Labeled JDs")
    _write_csv_sheet(ws_labels, OUT_DIR / "labeled-job-descriptions.csv")

    ws_errors = wb.create_sheet("Error Breakdown")
    _write_csv_sheet(ws_errors, OUT_DIR / "error-breakdown.csv")

    wb.save(out_path)
    return out_path


def build_pdf(pdf_path: Path = ROOT / "REPORT.pdf") -> Path:
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=LETTER,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.45 * inch,
        bottomMargin=0.40 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontSize=14,
        leading=17,
        spaceAfter=4,
        textColor=colors.HexColor("#102A43"),
    )
    h2_style = ParagraphStyle(
        "H2",
        parent=styles["Heading2"],
        fontSize=10.5,
        leading=13,
        spaceBefore=5,
        spaceAfter=2,
        textColor=colors.HexColor("#1F4E78"),
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontSize=8.7,
        leading=11.3,
        spaceAfter=2.5,
    )
    bullet_style = ParagraphStyle(
        "Bullet",
        parent=body_style,
        leftIndent=10,
        firstLineIndent=-7,
        spaceAfter=2,
    )
    note_style = ParagraphStyle(
        "Note",
        parent=body_style,
        fontSize=7.8,
        leading=10,
        textColor=colors.HexColor("#486581"),
    )

    story = []
    story.append(Paragraph("Skill-Tagging Evaluation Report", title_style))

    story.append(Paragraph("1. Evaluation Check (Rubric)", h2_style))
    story.append(
        Paragraph(
            "Because students match to roles via <i>student_skills ∩ job_tags</i> using <b>skill-list.csv</b> "
            "(54 canonical skills), every tag is evaluated across all <b>50 job descriptions</b> (full census; N = 50):",
            body_style,
        )
    )
    story.append(
        Paragraph(
            "• <b>Right tag:</b> Exact match in <i>skill-list.csv</i> <b>and</b> explicitly listed as a <b>required</b> skill in the JD.",
            bullet_style,
        )
    )
    story.append(
        Paragraph(
            "• <b>Wrong tag:</b> Any emitted tag absent from <i>skill-list.csv</i> (invented traits or unnormalized aliases), "
            "unsupported by the JD text, or promoting a <b>nice-to-have</b> skill into the flat required tag set.",
            bullet_style,
        )
    )
    story.append(
        Paragraph(
            "• <b>Synonyms:</b> Marked <b>Wrong</b> (and the underlying required skill <b>Missed</b>) when emitted off-list "
            "(e.g., <i>Excel</i> vs. <i>Microsoft Excel</i>), because deterministic profile matching fails on unnormalized strings.",
            bullet_style,
        )
    )
    story.append(
        Paragraph(
            "• <b>Nice-to-have skills</b> (<i>Bonus if...</i>, <i>Nice to have:</i>, <i>...is a plus, not a must</i>): "
            "Excluded from required ground truth. Omitting them is <b>not</b> a miss; emitting them as flat required tags is <b>Wrong</b>.",
            bullet_style,
        )
    )
    story.append(
        Paragraph(
            "• <b>Missed skill:</b> Any canonical required skill in the JD absent from Right tags.",
            bullet_style,
        )
    )

    story.append(Paragraph("2. Headline Numbers (50 JDs)", h2_style))
    table_data = [
        ["Metric", "Result", "Underlying Counts"],
        ["Tag accuracy (Precision)", "67.0%", "134 / 200 emitted tags right (66 wrong, 33.0%)"],
        ["Skill coverage (Recall)", "75.7%", "134 / 177 required skills found (43 missed, 24.3%)"],
        ["Perfect JDs (0 wrong, 0 missing)", "14.0%", "7 / 50 JDs (JD006, JD021, JD024, JD032, JD036, JD037, JD042)"],
    ]
    tbl = Table(table_data, colWidths=[2.1 * inch, 0.75 * inch, 4.55 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.4),
                ("ALIGN", (1, 0), (1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#BCCCDC")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(tbl)
    story.append(Spacer(1, 3))
    story.append(
        Paragraph(
            "<b>Error breakdown:</b> 66 wrong tags = 18 off-list synonyms + 16 unlisted soft skills + 12 company-name hallucinations "
            "+ 20 nice-to-have over-tags. 43 missed required skills = 25 silent omissions + 18 canonical misses from synonym drift. "
            "<i>(Lenient sensitivity: normalizing the 18 synonyms gives 76.0% precision [152/200] and 14.1% missed [25/177].)</i>",
            body_style,
        )
    )

    story.append(Paragraph("3. Three Failure Patterns", h2_style))
    story.append(
        Paragraph(
            "• <b>1. Out-of-Taxonomy Outputs (34 wrong tags; causes 18 canonical misses):</b> Unconstrained generation outside "
            "<i>skill-list.csv</i> emits 18 aliases/spellings (<b>JD003</b> <i>Node</i> vs. <i>Node.js</i>, <b>JD020</b> <i>Excel</i>, "
            "<b>JD007</b> <i>Financial Modeling</i>) and 16 unlisted soft skills (<b>JD001</b> <i>Teamwork</i>, <b>JD003</b> <i>Leadership</i>, "
            "<b>JD008</b> <i>Time Management</i>).",
            bullet_style,
        )
    )
    story.append(
        Paragraph(
            "• <b>2. Company-Name Prior Leakage (12 wrong tags):</b> In-vocabulary skills are hallucinated from the company name rather "
            "than JD text: <i>SAP</i> at Orbit Logistics (<b>JD004</b>, <b>JD040</b>, <b>JD044</b>), <i>Kubernetes</i> at Lumen Cloud Systems "
            "(<b>JD007</b>, <b>JD012</b>, <b>JD025</b>), <i>Blockchain</i> at Kosha Fintech (<b>JD018</b>, <b>JD030</b>), and "
            "<i>Machine Learning</i> at Nimbus AI Labs (<b>JD005</b>, <b>JD041</b>).",
            bullet_style,
        )
    )
    story.append(
        Paragraph(
            "• <b>3. Requirement-Boundary &amp; Extraction Errors (20 over-tags + 25 silent misses):</b> The model tags 40% (20/50) of "
            "nice-to-have skills (<b>JD009</b> <i>Zendesk</i>, <b>JD043</b> <i>Git</i>, <b>JD046</b> <i>Wireframing</i>) while silently "
            "dropping 25 explicit required skills (<b>JD010</b> missing <i>HR Operations</i> &amp; <i>Interviewing</i>; <b>JD027</b> "
            "missing <i>Accounting</i> &amp; <i>GST</i>; <b>JD043</b> missing <i>PostgreSQL</i> &amp; <i>REST APIs</i>).",
            bullet_style,
        )
    )

    story.append(Paragraph("4. First Fix &amp; Verification Plan", h2_style))
    story.append(
        Paragraph(
            "• <b>Change to make first:</b> Enforce the 54-skill <i>skill-list.csv</i> schema via constrained decoding (enum/JSON schema) "
            "paired with a deterministic alias-normalization map (<i>Excel</i> → <i>Microsoft Excel</i>, <i>Node</i> → <i>Node.js</i>, "
            "<i>Financial Modeling</i> → <i>Financial Modelling</i>, etc.).",
            bullet_style,
        )
    )
    story.append(
        Paragraph(
            "• <b>Why first:</b> A single deterministic change with zero recall loss that eliminates Pattern 1—cutting wrong tags by "
            "<b>51.5%</b> (34/66) and missed skills by <b>41.9%</b> (18/43). On these 50 JDs, precision rises from <b>67.0% to 82.6%</b> "
            "(152/184) and missed skills drop from <b>24.3% to 14.1%</b> (25/177). <i>(Next: strip company names and split required vs. bonus fields.)</i>",
            bullet_style,
        )
    )
    story.append(
        Paragraph(
            "• <b>How to check it worked:</b> (1) Assert 0 off-list tags, precision ≥ 82%, miss rate ≤ 15%, and 0 regressions on the 50-JD "
            "benchmark; (2) shadow-run on 200 fresh JDs verifying 0% off-list rate and manually auditing 50 JDs for alias accuracy.",
            bullet_style,
        )
    )

    story.append(Spacer(1, 3))
    story.append(
        Paragraph(
            "<i>Tooling note: An AI coding assistant helped draft the Python evaluation script and report formatting; "
            "all rubric rules, per-JD labels, error classifications, and counts were verified directly against the CSVs.</i>",
            note_style,
        )
    )

    doc.build(story)
    return pdf_path


if __name__ == "__main__":
    xlsx = build_excel()
    pdf = build_pdf()
    print(f"Built {xlsx} and {pdf}")
