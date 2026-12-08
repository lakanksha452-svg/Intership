
"""Render standalone web HTML and PDF-compatible HTML."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from jinja2 import (
    Environment,
    FileSystemLoader,
    select_autoescape,
)

from src.ai.response_parser import CourseTOC
from src.processing.schedule_generator import CourseSchedule


def render_toc_html(
    toc: CourseTOC,
    schedule: CourseSchedule,
    templates_dir: Path,
    generated_at: str | None = None,
    *,
    web_mode: bool = False,
) -> str:

    """Render HTML using the selected template."""

    timestamp = generated_at or datetime.now(
        timezone.utc
    ).strftime("%Y-%m-%d %H:%M UTC")

    # Select the correct design.

    if web_mode:

        template_name = "web_toc_template.html"
        css_name = "web_styles.css"

    else:

        template_name = "toc_template.html"
        css_name = "styles.css"

    css_path = templates_dir / css_name

    if web_mode and not css_path.exists():

        raise FileNotFoundError(
            f"Web stylesheet not found: {css_path}"
        )

    raw_css = (
        css_path.read_text(encoding="utf-8")
        if css_path.exists()
        else ""
    )

    rendered_css = raw_css.replace(
        "{{ generated_at }}",
        timestamp,
    )

    env = Environment(
        loader=FileSystemLoader(str(templates_dir)),
        autoescape=select_autoescape(
            ["html", "xml"]
        ),
    )

    template = env.get_template(template_name)

    return template.render(
        toc=toc,
        schedule=schedule,
        inline_css=rendered_css,
        generated_at=timestamp,
    )


def generate_html_file(
    toc: CourseTOC,
    schedule: CourseSchedule,
    templates_dir: Path,
    output_path: Path,
    generated_at: str | None = None,
    *,
    web_mode: bool = False,
) -> tuple[Path, str]:

    """Generate and save standalone HTML output."""

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    html_content = render_toc_html(
        toc=toc,
        schedule=schedule,
        templates_dir=templates_dir,
        generated_at=generated_at,
        web_mode=web_mode,
    )

    output_path.write_text(
        html_content,
        encoding="utf-8",
    )

    return output_path, html_content
