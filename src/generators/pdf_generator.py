
"""Generate professional module-wise PDF documents."""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from src.ai.response_parser import CourseTOC
from src.processing.schedule_generator import CourseSchedule


# ==========================================================
# 1. PDF ENGINE SELECTION
# ==========================================================

def generate_pdf_file(
    html_content: str,
    toc: CourseTOC,
    schedule: CourseSchedule,
    templates_dir: Path,
    output_path: Path,
    engine: str = "auto",
) -> tuple[Path, str]:

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    chosen = engine.lower().strip()

    if chosen not in {
        "auto", "weasyprint", "reportlab"
    }:
        raise ValueError(
            f"Unsupported PDF engine '{engine}'."
        )

    if chosen in {"auto", "weasyprint"}:

        try:
            _render_with_weasyprint(
                html_content,
                templates_dir,
                output_path
            )

            return output_path, "weasyprint"

        except (ImportError, OSError):

            if chosen == "weasyprint":
                raise

    _render_with_reportlab(
        toc,
        schedule,
        output_path
    )

    return output_path, "reportlab"


# ==========================================================
# 2. WEASYPRINT GENERATOR
# ==========================================================

def _render_with_weasyprint(
    html_content: str,
    templates_dir: Path,
    output_path: Path
) -> None:

    from weasyprint import HTML

    HTML(
        string=html_content,
        base_url=str(templates_dir)
    ).write_pdf(str(output_path))


# ==========================================================
# 3. REPORTLAB GENERATOR
# ==========================================================

def _render_with_reportlab(
    toc: CourseTOC,
    schedule: CourseSchedule,
    output_path: Path
) -> None:

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm

    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
        PageBreak,
        HRFlowable,
        KeepTogether
    )

    # ======================================================
    # 4. COLOUR PALETTE
    # ======================================================

    NAVY = colors.HexColor("#142B49")
    TEAL = colors.HexColor("#0D9488")
    MINT = colors.HexColor("#A7F3D0")
    LIGHT_BLUE = colors.HexColor("#DBEAFE")
    LIGHT_GREY = colors.HexColor("#F1F5F9")
    BORDER = colors.HexColor("#CBD5E1")
    TEXT = colors.HexColor("#1E293B")
    MUTED = colors.HexColor("#475569")
    WHITE = colors.white

    # ======================================================
    # 5. DOCUMENT CONFIGURATION
    # ======================================================

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title=toc.course_title,
        subject="Professional Training Course Guide"
    )

    width = doc.width - 12

    story = []

    # ======================================================
    # 6. EXTRACT ALL MODULES
    # ======================================================

    # Flatten day-wise data into a single module list.
    # Day headings and timetable slots are not displayed.

    modules = [
        module
        for item in schedule.days
        for module in item.day.modules
    ]

    # ======================================================
    # 7. TYPOGRAPHY
    # ======================================================

    cover_label = ParagraphStyle(
        "CoverLabel",
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=15,
        textColor=MINT,
        spaceAfter=15
    )

    cover_title = ParagraphStyle(
        "CoverTitle",
        fontName="Helvetica-Bold",
        fontSize=30,
        leading=36,
        textColor=WHITE,
        spaceAfter=18
    )

    cover_subtitle = ParagraphStyle(
        "CoverSubtitle",
        fontName="Helvetica",
        fontSize=13,
        leading=19,
        textColor=LIGHT_BLUE,
        spaceAfter=16
    )

    cover_detail = ParagraphStyle(
        "CoverDetail",
        fontSize=11,
        leading=17,
        textColor=WHITE,
        spaceAfter=8
    )

    stat_value = ParagraphStyle(
        "StatValue",
        fontName="Helvetica-Bold",
        fontSize=23,
        leading=28,
        textColor=WHITE,
        spaceAfter=4
    )

    stat_label = ParagraphStyle(
        "StatLabel",
        fontSize=9,
        leading=13,
        textColor=LIGHT_BLUE
    )

    heading_style = ParagraphStyle(
        "ProfessionalHeading",
        fontName="Helvetica-Bold",
        fontSize=17,
        leading=22,
        textColor=NAVY,
        spaceBefore=14,
        spaceAfter=8,
        keepWithNext=True
    )

    body_style = ParagraphStyle(
        "ProfessionalBody",
        fontName="Helvetica",
        fontSize=10,
        leading=15,
        textColor=TEXT,
        spaceAfter=6
    )

    small_style = ParagraphStyle(
        "ProfessionalSmall",
        parent=body_style,
        fontSize=8.5,
        leading=12,
        textColor=MUTED
    )

    meta_label = ParagraphStyle(
        "MetaLabel",
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=11,
        textColor=TEAL,
        spaceAfter=5
    )

    meta_value = ParagraphStyle(
        "MetaValue",
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=15,
        textColor=NAVY
    )

    module_style = ParagraphStyle(
        "ModuleHeading",
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=17,
        textColor=NAVY
    )

    bullet_style = ParagraphStyle(
        "ProfessionalBullet",
        parent=body_style,
        leftIndent=14,
        firstLineIndent=-8,
        spaceAfter=4
    )

    sub_bullet_style = ParagraphStyle(
        "ProfessionalSubBullet",
        parent=body_style,
        leftIndent=28,
        firstLineIndent=-8,
        fontSize=9,
        leading=13,
        textColor=MUTED,
        spaceAfter=3
    )

    table_header_style = ParagraphStyle(
        "TableHeader",
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=13,
        textColor=WHITE
    )

    # ======================================================
    # 8. HELPER FUNCTIONS
    # ======================================================

    def safe(value):

        if value is None:
            return ""

        return escape(str(value))

    def paragraph(value, style=body_style):

        return Paragraph(
            safe(value),
            style
        )

    def section_heading(title):

        story.append(
            paragraph(title, heading_style)
        )

        story.append(
            HRFlowable(
                width="100%",
                thickness=1.5,
                color=TEAL,
                spaceAfter=10
            )
        )

    def metadata_card(label, value):

        return [
            paragraph(label.upper(), meta_label),
            paragraph(value, meta_value)
        ]

    # ======================================================
    # 9. PROFESSIONAL COVER PAGE
    # ======================================================

    story.append(Spacer(1, 24 * mm))

    story.append(
        paragraph(
            "PROFESSIONAL LEARNING SERIES",
            cover_label
        )
    )

    story.append(
        paragraph(
            "TRAINING SYLLABUS / COURSE GUIDE",
            cover_label
        )
    )

    story.append(Spacer(1, 12 * mm))

    story.append(
        paragraph(
            toc.course_title,
            cover_title
        )
    )

    if toc.subtitle:

        story.append(
            paragraph(
                toc.subtitle,
                cover_subtitle
            )
        )

    story.append(
        HRFlowable(
            width="25%",
            thickness=4,
            color=TEAL,
            hAlign="LEFT",
            spaceBefore=10,
            spaceAfter=20
        )
    )

    story.append(
        paragraph(
            f"{toc.metadata.level} | "
            f"{toc.metadata.delivery_mode}",
            cover_detail
        )
    )

    story.append(
        paragraph(
            f"Training dates: {toc.metadata.date}",
            cover_detail
        )
    )

    story.append(
        paragraph(
            f"Audience: {toc.metadata.target_audience}",
            cover_detail
        )
    )

    story.append(Spacer(1, 18 * mm))

    # Course statistics

    stats_data = [[

        [
            paragraph(
                schedule.total_days,
                stat_value
            ),
            paragraph(
                "TRAINING DAYS",
                stat_label
            )
        ],

        [
            paragraph(
                len(modules),
                stat_value
            ),
            paragraph(
                "TOTAL MODULES",
                stat_label
            )
        ],

        [
            paragraph(
                schedule.total_instruction_formatted,
                stat_value
            ),
            paragraph(
                "INSTRUCTIONAL TIME",
                stat_label
            )
        ]

    ]]

    stats_table = Table(
        stats_data,
        colWidths=[width / 3] * 3
    )

    stats_table.setStyle(
        TableStyle([

            ("BACKGROUND", (0, 0), (-1, -1),
             colors.HexColor("#203C5C")),

            ("VALIGN", (0, 0), (-1, -1), "TOP"),

            ("LEFTPADDING", (0, 0), (-1, -1), 12),

            ("TOPPADDING", (0, 0), (-1, -1), 15),

            ("BOTTOMPADDING", (0, 0), (-1, -1), 15),

            ("LINEABOVE", (0, 0), (-1, 0), 3, TEAL)

        ])
    )

    story.append(stats_table)

    story.append(PageBreak())

    # ======================================================
    # 10. COURSE OVERVIEW
    # ======================================================

    section_heading("01 / Course Overview")

    metadata = [

        [
            metadata_card(
                "Duration",
                toc.metadata.duration
            ),
            metadata_card(
                "Training dates",
                toc.metadata.date
            )
        ],

        [
            metadata_card(
                "Target audience",
                toc.metadata.target_audience
            ),
            metadata_card(
                "Standard / Framework",
                toc.metadata.standard
            )
        ],

        [
            metadata_card(
                "Skill level",
                toc.metadata.level
            ),
            metadata_card(
                "Delivery mode",
                toc.metadata.delivery_mode
            )
        ],

        [
            metadata_card(
                "Prerequisites",
                toc.metadata.prerequisites
            ),
            metadata_card(
                "Total instructional time",
                schedule.total_instruction_formatted
            )
        ]

    ]

    meta_table = Table(
        metadata,
        colWidths=[width / 2] * 2
    )

    meta_table.setStyle(
        TableStyle([

            ("BACKGROUND", (0, 0), (-1, -1),
             LIGHT_GREY),

            ("GRID", (0, 0), (-1, -1),
             0.5, BORDER),

            ("VALIGN", (0, 0), (-1, -1), "TOP"),

            ("LEFTPADDING", (0, 0), (-1, -1), 12),

            ("RIGHTPADDING", (0, 0), (-1, -1), 12),

            ("TOPPADDING", (0, 0), (-1, -1), 12),

            ("BOTTOMPADDING", (0, 0), (-1, -1), 12)

        ])
    )

    story.append(meta_table)

    story.append(Spacer(1, 12))

    # ======================================================
    # 11. EXECUTIVE SUMMARY
    # ======================================================

    section_heading("02 / Executive Summary")

    story.append(
        paragraph(toc.executive_summary)
    )

    # ======================================================
    # 12. LEARNING OBJECTIVES
    # ======================================================

    section_heading("03 / Learning Objectives")

    if toc.learning_objectives:

        for obj in toc.learning_objectives:

            story.append(
                Paragraph(
                    f"&bull; {safe(obj)}",
                    bullet_style
                )
            )

    else:

        story.append(
            paragraph(
                "Learning objectives are not specified."
            )
        )

    # ======================================================
    # 13. MODULE-WISE TABLE OF CONTENTS
    # ======================================================

    section_heading("04 / Table of Contents")

    toc_rows = [[

        paragraph(
            "Module",
            table_header_style
        ),

        paragraph(
            "Module Title",
            table_header_style
        ),

        paragraph(
            "Duration",
            table_header_style
        )

    ]]

    for index, module in enumerate(
        modules,
        start=1
    ):

        toc_rows.append([

            paragraph(
                module.module_code,
                meta_label
            ),

            Paragraph(
                f'<link href="#module-{index}" '
                f'color="#142B49">'
                f'{safe(module.title)}</link>',
                body_style
            ),

            paragraph(
                f"{module.duration_minutes} min",
                small_style
            )

        ])

    toc_table = Table(
        toc_rows,
        colWidths=[
            width * 0.18,
            width * 0.65,
            width * 0.17
        ],
        repeatRows=1
    )

    toc_table.setStyle(
        TableStyle([

            ("BACKGROUND", (0, 0), (-1, 0),
             NAVY),

            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [WHITE, LIGHT_GREY]),

            ("GRID", (0, 0), (-1, -1),
             0.4, BORDER),

            ("VALIGN", (0, 0), (-1, -1), "TOP"),

            ("TOPPADDING", (0, 0), (-1, -1), 10),

            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),

            ("LEFTPADDING", (0, 0), (-1, -1), 10),

            ("RIGHTPADDING", (0, 0), (-1, -1), 10)

        ])
    )

    story.append(toc_table)

    # ======================================================
    # 14. DETAILED MODULE CONTENT
    # ======================================================

    story.append(PageBreak())

    section_heading("05 / Detailed Course Content")

    story.append(
        paragraph(
            "The following modules present the structured "
            "learning content of the training program, "
            "including module descriptions, key topics "
            "and subtopics."
        )
    )

    story.append(Spacer(1, 10))

    for index, module in enumerate(
        modules,
        start=1
    ):

        # Module heading and clickable PDF destination

        module_heading = Paragraph(
            f'<a name="module-{index}"/>'
            f'{safe(module.module_code)} | '
            f'{safe(module.title)}',
            module_style
        )

        module_header = Table(
            [[
                [
                    module_heading,

                    paragraph(
                        f"{module.delivery_format} | "
                        f"{module.duration_minutes} minutes",
                        small_style
                    )
                ]
            ]],
            colWidths=[width]
        )

        module_header.setStyle(
            TableStyle([

                ("BACKGROUND", (0, 0), (-1, -1),
                 LIGHT_GREY),

                ("LINEBEFORE", (0, 0), (0, -1),
                 4, TEAL),

                ("LEFTPADDING", (0, 0), (-1, -1),
                 12),

                ("RIGHTPADDING", (0, 0), (-1, -1),
                 12),

                ("TOPPADDING", (0, 0), (-1, -1),
                 10),

                ("BOTTOMPADDING", (0, 0), (-1, -1),
                 10)

            ])
        )

        introduction = [
            module_header,
            Spacer(1, 8)
        ]

        # Module overview

        if module.summary:

            introduction.append(
                Paragraph(
                    "<b>Module Overview</b>",
                    body_style
                )
            )

            introduction.append(
                paragraph(module.summary)
            )

        # Topics heading

        if module.topics:

            introduction.append(
                Paragraph(
                    "<b>Topics Covered</b>",
                    body_style
                )
            )

        story.append(
            KeepTogether(introduction)
        )

        # Topics and subtopics

        for topic in module.topics:

            story.append(
                Paragraph(
                    f"&bull; <b>{safe(topic.title)}</b>",
                    bullet_style
                )
            )

            for sub in topic.subtopics:

                story.append(
                    Paragraph(
                        f"- {safe(sub)}",
                        sub_bullet_style
                    )
                )

        story.append(Spacer(1, 16))

    # No day-wise timetable.
    # No separate assessment section.
    # No certification section.
    # No trainer facilitation notes.

    # ======================================================
    # 15. COVER PAGE BACKGROUND
    # ======================================================

    def cover_background(canvas, doc):

        canvas.saveState()

        page_width, page_height = A4

        canvas.setFillColor(NAVY)

        canvas.rect(
            0,
            0,
            page_width,
            page_height,
            fill=1,
            stroke=0
        )

        canvas.setFillColor(TEAL)

        canvas.rect(
            0,
            page_height - 9 * mm,
            page_width,
            9 * mm,
            fill=1,
            stroke=0
        )

        canvas.setFillColor(
            colors.HexColor("#203C5C")
        )

        canvas.rect(
            0,
            0,
            page_width,
            22 * mm,
            fill=1,
            stroke=0
        )

        canvas.setFillColor(WHITE)

        canvas.setFont("Helvetica", 9)

        canvas.drawString(
            18 * mm,
            10 * mm,
            "Professional Training | Course Curriculum"
        )

        canvas.restoreState()

    # ======================================================
    # 16. HEADERS AND FOOTERS
    # ======================================================

    def page_header_footer(canvas, doc):

        canvas.saveState()

        page_width, page_height = A4

        canvas.setFillColor(NAVY)

        canvas.rect(
            0,
            page_height - 5 * mm,
            page_width,
            5 * mm,
            fill=1,
            stroke=0
        )

        canvas.setFont("Helvetica-Bold", 8)

        canvas.setFillColor(MUTED)

        canvas.drawString(
            18 * mm,
            page_height - 12 * mm,
            "PROFESSIONAL TRAINING COURSE GUIDE"
        )

        canvas.setStrokeColor(TEAL)

        canvas.setLineWidth(1)

        canvas.line(
            18 * mm,
            14 * mm,
            page_width - 18 * mm,
            14 * mm
        )

        canvas.setFont("Helvetica", 8)

        canvas.setFillColor(MUTED)

        canvas.drawString(
            18 * mm,
            9 * mm,
            "Training Syllabus | Table of Contents"
        )

        canvas.drawRightString(
            page_width - 18 * mm,
            9 * mm,
            f"Page {doc.page}"
        )

        canvas.restoreState()

    # ======================================================
    # 17. BUILD FINAL PDF
    # ======================================================

    doc.build(
        story,
        onFirstPage=cover_background,
        onLaterPages=page_header_footer
    )
