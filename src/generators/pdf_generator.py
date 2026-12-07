
"""Generate professional PDF output using WeasyPrint or ReportLab."""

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
        "auto",
        "weasyprint",
        "reportlab"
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
# 3. PROFESSIONAL REPORTLAB GENERATOR
# ==========================================================

def _render_with_reportlab(
    toc: CourseTOC,
    schedule: CourseSchedule,
    output_path: Path
) -> None:

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import (
        ParagraphStyle,
        getSampleStyleSheet
    )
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

    styles = getSampleStyleSheet()

    # ======================================================
    # 6. TYPOGRAPHY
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
        parent=styles["Heading2"],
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
        parent=styles["Normal"],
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

    day_style = ParagraphStyle(
        "DayHeading",
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=21,
        textColor=WHITE
    )

    day_detail = ParagraphStyle(
        "DayDetail",
        fontSize=10,
        leading=15,
        textColor=LIGHT_BLUE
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
        fontSize=8.5,
        leading=12,
        textColor=WHITE
    )

    table_body_style = ParagraphStyle(
        "TableBody",
        fontSize=8.5,
        leading=12,
        textColor=TEXT
    )

    story = []

    # ======================================================
    # 7. HELPER FUNCTIONS
    # ======================================================

    def safe(value):
        if value is None:
            return ""

        return escape(str(value))

    def paragraph(value, style=body_style):
        return Paragraph(safe(value), style)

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
    # 8. PROFESSIONAL COVER PAGE
    # ======================================================

    story.append(Spacer(1, 24 * mm))

    story.append(
        Paragraph(
            "PROFESSIONAL LEARNING SERIES",
            cover_label
        )
    )

    story.append(
        Paragraph(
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

    # Dynamic training statistics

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
                schedule.total_modules,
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
        colWidths=[
            width / 3,
            width / 3,
            width / 3
        ]
    )

    stats_table.setStyle(
        TableStyle([
            (
                "BACKGROUND",
                (0, 0), (-1, -1),
                colors.HexColor("#203C5C")
            ),
            (
                "VALIGN",
                (0, 0), (-1, -1),
                "TOP"
            ),
            (
                "LEFTPADDING",
                (0, 0), (-1, -1),
                12
            ),
            (
                "TOPPADDING",
                (0, 0), (-1, -1),
                15
            ),
            (
                "BOTTOMPADDING",
                (0, 0), (-1, -1),
                15
            ),
            (
                "LINEABOVE",
                (0, 0), (-1, 0),
                3, TEAL
            )
        ])
    )

    story.append(stats_table)

    story.append(PageBreak())

    # ======================================================
    # 9. COURSE PROFILE
    # ======================================================

    section_heading("01 / Course Profile")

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
        colWidths=[
            width / 2,
            width / 2
        ]
    )

    meta_table.setStyle(
        TableStyle([
            (
                "BACKGROUND",
                (0, 0), (-1, -1),
                LIGHT_GREY
            ),
            (
                "GRID",
                (0, 0), (-1, -1),
                0.5, BORDER
            ),
            (
                "VALIGN",
                (0, 0), (-1, -1),
                "TOP"
            ),
            (
                "LEFTPADDING",
                (0, 0), (-1, -1),
                12
            ),
            (
                "RIGHTPADDING",
                (0, 0), (-1, -1),
                12
            ),
            (
                "TOPPADDING",
                (0, 0), (-1, -1),
                12
            ),
            (
                "BOTTOMPADDING",
                (0, 0), (-1, -1),
                12
            )
        ])
    )

    story.append(meta_table)

    story.append(Spacer(1, 12))

    # ======================================================
    # 10. EXECUTIVE SUMMARY
    # ======================================================

    section_heading("02 / Executive Summary")

    story.append(
        paragraph(toc.executive_summary)
    )

    # ======================================================
    # 11. LEARNING OBJECTIVES
    # ======================================================

    if toc.learning_objectives:

        section_heading("03 / Learning Objectives")

        for obj in toc.learning_objectives:

            story.append(
                Paragraph(
                    f"&bull; {safe(obj)}",
                    bullet_style
                )
            )

    story.append(PageBreak())

    # ======================================================
    # 12. LEARNING ROADMAP
    # ======================================================

    section_heading("04 / Learning Roadmap")

    for item in schedule.days:

        day = item.day

        roadmap_header = Table(
            [[
                paragraph(
                    f"DAY {day.day_number} | "
                    f"{day.day_title}",
                    day_style
                )
            ]],
            colWidths=[width]
        )

        roadmap_header.setStyle(
            TableStyle([
                (
                    "BACKGROUND",
                    (0, 0), (-1, -1),
                    NAVY
                ),
                (
                    "LEFTPADDING",
                    (0, 0), (-1, -1),
                    12
                ),
                (
                    "TOPPADDING",
                    (0, 0), (-1, -1),
                    10
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0), (-1, -1),
                    10
                )
            ])
        )

        roadmap_rows = []

        for module in day.modules:

            roadmap_rows.append([

                paragraph(
                    module.module_code,
                    meta_label
                ),

                [
                    paragraph(
                        module.title,
                        module_style
                    ),

                    paragraph(
                        f"{module.duration_minutes} min | "
                        f"{module.delivery_format}",
                        small_style
                    )
                ]

            ])

        story.append(
            KeepTogether([
                roadmap_header,
                paragraph(
                    item.instruction_formatted,
                    small_style
                )
            ])
        )

        if roadmap_rows:

            roadmap_table = Table(
                roadmap_rows,
                colWidths=[
                    width * 0.20,
                    width * 0.80
                ]
            )

            roadmap_table.setStyle(
                TableStyle([
                    (
                        "ROWBACKGROUNDS",
                        (0, 0), (-1, -1),
                        [LIGHT_GREY, WHITE]
                    ),
                    (
                        "VALIGN",
                        (0, 0), (-1, -1),
                        "TOP"
                    ),
                    (
                        "LINEBELOW",
                        (0, 0), (-1, -1),
                        0.5, BORDER
                    ),
                    (
                        "TOPPADDING",
                        (0, 0), (-1, -1),
                        8
                    ),
                    (
                        "BOTTOMPADDING",
                        (0, 0), (-1, -1),
                        8
                    )
                ])
            )

            story.append(roadmap_table)

        story.append(Spacer(1, 15))

    # ======================================================
    # 13. DAY-WISE TRAINING SCHEDULE
    # ======================================================

    for day_sched in schedule.days:

        story.append(PageBreak())

        day = day_sched.day

        section_heading(
            f"05 / Detailed Schedule - Day {day.day_number}"
        )

        day_header = Table(
            [[
                [
                    paragraph(
                        day.day_title,
                        day_style
                    ),
                    paragraph(
                        f"{day_sched.resolved_date or ''} | "
                        f"{day_sched.instruction_formatted} | "
                        f"{len(day.modules)} modules",
                        day_detail
                    )
                ]
            ]],
            colWidths=[width]
        )

        day_header.setStyle(
            TableStyle([
                (
                    "BACKGROUND",
                    (0, 0), (-1, -1),
                    NAVY
                ),
                (
                    "LINEBEFORE",
                    (0, 0), (0, -1),
                    5, TEAL
                ),
                (
                    "LEFTPADDING",
                    (0, 0), (-1, -1),
                    14
                ),
                (
                    "TOPPADDING",
                    (0, 0), (-1, -1),
                    12
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0), (-1, -1),
                    12
                )
            ])
        )

        story.append(day_header)

        story.append(Spacer(1, 12))

        # Schedule table headers

        headers = [
            "Time",
            "Code",
            "Session",
            "Duration",
            "Format"
        ]

        table_data = [[
            paragraph(h, table_header_style)
            for h in headers
        ]]

        break_rows = []

        # Dynamic schedule rows

        for index, slot in enumerate(
            day_sched.slots,
            start=1
        ):

            table_data.append([

                paragraph(
                    f"{slot.start_time} - "
                    f"{slot.end_time}",
                    table_body_style
                ),

                paragraph(
                    slot.code or "-",
                    table_body_style
                ),

                paragraph(
                    slot.title,
                    table_body_style
                ),

                paragraph(
                    slot.duration_formatted,
                    table_body_style
                ),

                paragraph(
                    slot.delivery_format,
                    table_body_style
                )

            ])

            if getattr(slot, "is_break", False):
                break_rows.append(index)

        sched_table = Table(
            table_data,
            colWidths=[
                width * 0.20,
                width * 0.10,
                width * 0.40,
                width * 0.13,
                width * 0.17
            ],
            repeatRows=1
        )

        schedule_commands = [

            (
                "BACKGROUND",
                (0, 0), (-1, 0),
                NAVY
            ),

            (
                "ROWBACKGROUNDS",
                (0, 1), (-1, -1),
                [WHITE, LIGHT_GREY]
            ),

            (
                "GRID",
                (0, 0), (-1, -1),
                0.4, BORDER
            ),

            (
                "VALIGN",
                (0, 0), (-1, -1),
                "TOP"
            ),

            (
                "TOPPADDING",
                (0, 0), (-1, -1),
                7
            ),

            (
                "BOTTOMPADDING",
                (0, 0), (-1, -1),
                7
            )

        ]

        # Highlight lunch and break sessions

        for row_index in break_rows:

            schedule_commands.append(
                (
                    "BACKGROUND",
                    (0, row_index),
                    (-1, row_index),
                    colors.HexColor("#CCFBF1")
                )
            )

        sched_table.setStyle(
            TableStyle(schedule_commands)
        )

        story.append(sched_table)

        story.append(Spacer(1, 14))

        # ==================================================
        # 14. DETAILED MODULE CARDS
        # ==================================================

        section_heading("Module Breakdown")

        for module in day.modules:

            module_header = Table(
                [[
                    [
                        paragraph(
                            f"{module.module_code} | "
                            f"{module.title}",
                            module_style
                        ),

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
                    (
                        "BACKGROUND",
                        (0, 0), (-1, -1),
                        LIGHT_GREY
                    ),
                    (
                        "LINEBEFORE",
                        (0, 0), (0, -1),
                        4, TEAL
                    ),
                    (
                        "LEFTPADDING",
                        (0, 0), (-1, -1),
                        12
                    ),
                    (
                        "TOPPADDING",
                        (0, 0), (-1, -1),
                        10
                    ),
                    (
                        "BOTTOMPADDING",
                        (0, 0), (-1, -1),
                        10
                    )
                ])
            )

            introduction = [
                module_header,
                Spacer(1, 8)
            ]

            # Module description

            if module.summary:

                introduction.append(
                    paragraph(module.summary)
                )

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

            story.append(Spacer(1, 14))

    # ======================================================
    # 15. EXISTING ASSESSMENT DESCRIPTION
    # ======================================================

    if toc.assessment_and_certification:

        section_heading(
            "06 / Assessment & Certification"
        )

        story.append(
            paragraph(
                toc.assessment_and_certification
            )
        )

    # ======================================================
    # 16. TRAINER FACILITATION NOTES
    # ======================================================

    if toc.trainer_notes:

        section_heading(
            "07 / Trainer Facilitation Notes"
        )

        for note in toc.trainer_notes:

            story.append(
                Paragraph(
                    f"&bull; {safe(note)}",
                    bullet_style
                )
            )

    # ======================================================
    # 17. COVER PAGE BACKGROUND
    # ======================================================

    def cover_background(canvas, doc):

        canvas.saveState()

        page_width, page_height = A4

        # Full navy background

        canvas.setFillColor(NAVY)

        canvas.rect(
            0,
            0,
            page_width,
            page_height,
            fill=1,
            stroke=0
        )

        # Teal top accent

        canvas.setFillColor(TEAL)

        canvas.rect(
            0,
            page_height - 9 * mm,
            page_width,
            9 * mm,
            fill=1,
            stroke=0
        )

        # Bottom decorative accent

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

        canvas.setFont(
            "Helvetica",
            9
        )

        canvas.drawString(
            18 * mm,
            10 * mm,
            "Professional Training | Course Curriculum"
        )

        canvas.restoreState()

    # ======================================================
    # 18. HEADERS AND FOOTERS
    # ======================================================

    def page_header_footer(canvas, doc):

        canvas.saveState()

        page_width, page_height = A4

        # Top header

        canvas.setFillColor(NAVY)

        canvas.rect(
            0,
            page_height - 5 * mm,
            page_width,
            5 * mm,
            fill=1,
            stroke=0
        )

        canvas.setFont(
            "Helvetica-Bold",
            8
        )

        canvas.setFillColor(MUTED)

        canvas.drawString(
            18 * mm,
            page_height - 12 * mm,
            "PROFESSIONAL TRAINING COURSE GUIDE"
        )

        # Footer separator

        canvas.setStrokeColor(TEAL)

        canvas.setLineWidth(1)

        canvas.line(
            18 * mm,
            14 * mm,
            page_width - 18 * mm,
            14 * mm
        )

        # Footer text

        canvas.setFont(
            "Helvetica",
            8
        )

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
    # 19. BUILD FINAL PDF
    # ======================================================

    doc.build(
        story,
        onFirstPage=cover_background,
        onLaterPages=page_header_footer
    )
