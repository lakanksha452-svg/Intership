
"""CLI entrypoint for structured, unstructured and mixed TOC generation."""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

from src.ai.llm_client import (
    LLMClient,
    generate_mock_toc_json,
)

from src.ai.prompt_builder import build_prompts

from src.ai.response_parser import (
    CourseTOC,
    parse_toc_response,
)

from src.config import AppConfig

from src.generators.html_generator import (
    generate_html_file,
    render_toc_html,
)

from src.generators.pdf_generator import generate_pdf_file

from src.processing.requirement_parser import (
    TrainingRequirements,
    parse_requirements_file,
)

from src.processing.input_detector import (
    detect_input_format,
)

from src.processing.requirement_extractor import (
    extract_requirements,
)

from src.processing.schedule_generator import (
    CourseSchedule,
    build_course_schedule,
)

from src.processing.toc_validator import (
    validate_and_normalize_toc,
)


# ==========================================
# FILENAME GENERATION
# ==========================================

def _slugify(value: str) -> str:

    slug = re.sub(
        r"[^a-zA-Z0-9]+",
        "-",
        value.strip().lower(),
    ).strip("-")

    return slug or "training-toc"


# ==========================================
# REQUIREMENT FORMAT DETECTION AND EXTRACTION
# ==========================================

def load_training_requirements(
    input_path: Path,
    config: AppConfig,
    input_format: str = "auto",
    mock_mode: bool = False,
) -> TrainingRequirements:

    """Load structured, unstructured or mixed requirements."""

    if not input_path.is_file():

        raise FileNotFoundError(
            f"Requirement file not found: {input_path}"
        )

    raw_text = input_path.read_text(
        encoding="utf-8-sig"
    )

    if not raw_text.strip():

        raise ValueError(
            "Requirement file is empty."
        )

    # Automatically identify input format.

    if input_format == "auto":

        input_format = detect_input_format(raw_text)

    print(f"Input Format : {input_format}")

    # Existing structured parser.

    if input_format == "structured":

        print("Using structured requirement parser...")

        return parse_requirements_file(input_path)

    # Unstructured and mixed inputs require live extraction.

    if input_format in ("unstructured", "mixed"):

        if mock_mode:

            raise ValueError(
                "Unstructured and mixed inputs require "
                "live LLM extraction. Remove --mock "
                "and configure your API key."
            )

        print("Using LLM requirement extraction...")

        client = LLMClient(config)

        requirements = extract_requirements(
            raw_text=raw_text,
            client=client,
            prompts_dir=config.prompts_dir,
            source_path=input_path,
        )

        print("Requirement extraction completed.")

        return requirements

    raise ValueError(
        f"Unsupported input format: {input_format}"
    )


# ==========================================
# DISPLAY EXTRACTED REQUIREMENTS
# ==========================================

def display_requirements(
    requirements: TrainingRequirements,
) -> None:

    print("\nEXTRACTED TRAINING REQUIREMENTS")
    print("=" * 50)

    print("Title:", requirements.title)
    print("Duration:", requirements.duration)
    print("Date:", requirements.date)
    print("Audience:", requirements.for_whom)
    print("Standard:", requirements.standard)
    print("Level:", requirements.level)
    print("Delivery Mode:", requirements.delivery_mode)
    print("Prerequisites:", requirements.prerequisites)

    print("\nAdditional Details:")

    for detail in requirements.additional_details:

        print("-", detail)

    print("=" * 50)


# ==========================================
# GITHUB ACTIONS SUMMARY
# ==========================================

def _write_github_step_summary(
    toc: CourseTOC,
    schedule: CourseSchedule,
    html_path: Path,
    pdf_path: Path,
    pdf_engine: str,
    mock_mode: bool,
) -> None:

    summary_file = os.getenv(
        "GITHUB_STEP_SUMMARY",
        "",
    ).strip()

    if not summary_file:
        return

    lines = [

        f"## Generated Training TOC: {toc.course_title}",

        "",

        f"- **Duration:** {toc.metadata.duration}",

        f"- **Date(s):** {toc.metadata.date}",

        f"- **For Whom:** {toc.metadata.target_audience}",

        f"- **Standard:** {toc.metadata.standard}",

        (
            f"- **Total Days / Modules:** "
            f"{schedule.total_days} day(s), "
            f"{schedule.total_modules} module(s) "
            f"({schedule.total_instruction_formatted})"
        ),

        f"- **HTML Output:** `{html_path.name}`",

        (
            f"- **PDF Output:** `{pdf_path.name}` "
            f"(engine: `{pdf_engine}`)"
        ),

        (
            f"- **Mode:** "
            f"{'Mock dry-run' if mock_mode else 'Live AI gateway'}"
        ),

        "",

        "### Day Breakdown",

    ]

    for day_sched in schedule.days:

        day = day_sched.day

        date_part = (
            f" ({day_sched.resolved_date})"
            if day_sched.resolved_date
            else ""
        )

        lines.append(
            f"- **Day {day.day_number}{date_part}:** "
            f"{day.day_title} — "
            f"{len(day.modules)} modules "
            f"({day_sched.instruction_formatted})"
        )

    with Path(summary_file).open(
        "a",
        encoding="utf-8",
    ) as fh:

        fh.write("\n".join(lines) + "\n")


# ==========================================
# COMMAND LINE ARGUMENTS
# ==========================================

def parse_args(
    argv: list[str] | None = None,
) -> argparse.Namespace:

    parser = argparse.ArgumentParser(
        description=(
            "Generate HTML and PDF Training TOC "
            "from structured, unstructured or mixed input."
        )
    )

    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Path to the training requirement file.",
    )

    # NEW FEATURE

    parser.add_argument(
        "--input-format",
        choices=[
            "auto",
            "structured",
            "unstructured",
            "mixed",
        ],
        default="auto",
        help="Requirement input format. Default: auto.",
    )

    parser.add_argument(
        "--output-name",
        type=str,
        default="",
        help="Base filename for generated documents.",
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory for generated documents.",
    )

    parser.add_argument(
        "--instructions",
        type=str,
        default="",
        help="Additional AI generation instructions.",
    )

    parser.add_argument(
        "--mock",
        action="store_true",
        help="Run offline mock generation for structured input.",
    )

    parser.add_argument(
        "--pdf-engine",
        choices=[
            "auto",
            "weasyprint",
            "reportlab",
        ],
        default="auto",
        help="PDF rendering engine.",
    )

    return parser.parse_args(argv)


# ==========================================
# MAIN TOC GENERATION PIPELINE
# ==========================================

def run_pipeline(
    argv: list[str] | None = None,
) -> tuple[Path, Path]:

    args = parse_args(argv)

    config = AppConfig.from_env()

    input_path = (
        args.input
        or config.default_requirements_file
    ).resolve()

    output_dir = (
        args.output_dir
        or config.default_output_dir
    ).resolve()

    print("\nAI TRAINING TOC GENERATOR")
    print("=" * 50)

    print(f"Input File   : {input_path}")

    # STEP 1: Detect and extract requirements.

    requirements = load_training_requirements(
        input_path=input_path,
        config=config,
        input_format=args.input_format,
        mock_mode=args.mock,
    )

    display_requirements(requirements)

    # STEP 2: Build curriculum generation prompts.

    system_prompt, user_prompt = build_prompts(
        requirements=requirements,
        prompts_dir=config.prompts_dir,
        custom_instructions=args.instructions,
    )

    # STEP 3: Generate curriculum.

    print("\nGenerating training curriculum...")

    if args.mock:

        raw_response = generate_mock_toc_json(
            requirements
        )

    else:

        client = LLMClient(config)

        raw_response = client.generate_toc(
            system_prompt,
            user_prompt,
        )

    # STEP 4: Parse LLM response.

    print("Parsing AI response...")

    parsed_toc = parse_toc_response(raw_response)

    # STEP 5: Validate generated curriculum.

    print("Validating training curriculum...")

    validated_toc = validate_and_normalize_toc(
        parsed_toc,
        requirements,
    )

    # STEP 6: Build schedule.

    schedule = build_course_schedule(
        validated_toc
    )

    # STEP 7: Prepare output filenames.

    base_name = (
        _slugify(args.output_name)
        if args.output_name.strip()
        else _slugify(validated_toc.course_title)
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    html_path = output_dir / f"{base_name}.html"

    pdf_path = output_dir / f"{base_name}.pdf"

    # STEP 8: Generate interactive HTML.

    print("Generating interactive HTML...")

    generate_html_file(
        toc=validated_toc,
        schedule=schedule,
        templates_dir=config.templates_dir,
        output_path=html_path,
        web_mode=True,
    )

    # STEP 9: Render original PDF-compatible HTML.

    pdf_html_content = render_toc_html(
        toc=validated_toc,
        schedule=schedule,
        templates_dir=config.templates_dir,
        web_mode=False,
    )

    # STEP 10: Generate professional PDF.

    print("Generating professional PDF...")

    _, engine_used = generate_pdf_file(
        html_content=pdf_html_content,
        toc=validated_toc,
        schedule=schedule,
        templates_dir=config.templates_dir,
        output_path=pdf_path,
        engine=args.pdf_engine,
    )

    # STEP 11: GitHub Actions summary.

    _write_github_step_summary(
        toc=validated_toc,
        schedule=schedule,
        html_path=html_path,
        pdf_path=pdf_path,
        pdf_engine=engine_used,
        mock_mode=args.mock,
    )

    # STEP 12: Display final results.

    print("\nTOC GENERATION COMPLETED")
    print("=" * 50)

    print(
        f"Course Title : {validated_toc.course_title}"
    )

    print(
        f"Days/Modules : {schedule.total_days} day(s), "
        f"{schedule.total_modules} module(s)"
    )

    print(
        f"Instruction  : "
        f"{schedule.total_instruction_formatted}"
    )

    print(f"HTML Output  : {html_path}")

    print(
        f"PDF Output   : {pdf_path} "
        f"(engine: {engine_used})"
    )

    print("=" * 50)

    return html_path, pdf_path


# ==========================================
# ENTRY POINT
# ==========================================

def main() -> int:

    try:

        run_pipeline()

        return 0

    except Exception as exc:

        print(
            f"ERROR: {exc}",
            file=sys.stderr,
        )

        return 1


if __name__ == "__main__":

    raise SystemExit(main())
