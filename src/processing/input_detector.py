
"""Detect structured, unstructured and mixed training requirements."""

from __future__ import annotations

from src.processing.requirement_parser import (
    KEY_ALIASES,
    KEY_VALUE_PATTERN,
    MULTI_LINE_DETAIL_KEYS,
)


def detect_input_format(raw_text: str) -> str:
    """Identify the format of the training requirement text."""

    if not raw_text.strip():
        raise ValueError("Requirement text is empty.")

    recognized_fields = set()
    freeform_lines = []
    in_details_section = False

    for line in raw_text.splitlines():

        stripped = line.strip()

        if not stripped or stripped.startswith("#"):
            continue

        match = KEY_VALUE_PATTERN.match(stripped)

        if match:

            key = match.group(1).strip().lower()
            value = match.group(2).strip()

            if key in KEY_ALIASES:

                in_details_section = False

                if value:
                    recognized_fields.add(KEY_ALIASES[key])

                continue

            if key in MULTI_LINE_DETAIL_KEYS:

                in_details_section = True
                continue

        if not in_details_section:
            freeform_lines.append(stripped)

    if not recognized_fields:
        return "unstructured"

    required_fields = {
        "title",
        "duration",
        "for_whom",
    }

    if (
        required_fields.issubset(recognized_fields)
        and not freeform_lines
    ):
        return "structured"

    return "mixed"
