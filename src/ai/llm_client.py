"""OpenAI-compatible LLM gateway client with retries and offline mock support."""

from __future__ import annotations

import json
import re
import time
from typing import Any

import httpx

from src.config import AppConfig
from src.processing.requirement_parser import TrainingRequirements

RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504, 520, 521, 522, 523, 524}


def _summarize_error_body(response: httpx.Response) -> str:
    """Return a concise error body, extracting HTML <title> when a proxy returns an HTML error page."""
    body = response.text.strip()
    content_type = response.headers.get("content-type", "").lower()
    if "text/html" in content_type or body.lower().startswith("<!doctype html") or body.lower().startswith("<html"):
        title_match = re.search(r"<title>(.*?)</title>", body, re.IGNORECASE | re.DOTALL)
        if title_match:
            return re.sub(r"\s+", " ", title_match.group(1)).strip()
        return "HTML error page returned by upstream proxy"
    return body[:400]


class LLMClientError(RuntimeError):
    """Raised when the AI gateway request fails permanently."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        try_v1_fallback: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.try_v1_fallback = try_v1_fallback


def _candidate_endpoints(base_url: str) -> list[str]:
    """Build candidate `/chat/completions` endpoints, adding `/v1` fallback if omitted."""
    normalized = base_url.strip().rstrip("/")
    if normalized.endswith("/chat/completions"):
        return [normalized]
    endpoints = [f"{normalized}/chat/completions"]
    if not normalized.endswith("/v1"):
        endpoints.append(f"{normalized}/v1/chat/completions")
    return endpoints


class LLMClient:
    """Client for OpenAI-compatible free LLM API gateways."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def generate_toc(self, system_prompt: str, user_prompt: str) -> str:
        """Send prompts to the configured gateway and return the raw text response."""
        if not self.config.llm_api_key:
            raise LLMClientError(
                "Missing LLM_API_KEY. Set LLM_API_KEY (or OPENROUTER_API_KEY / GROQ_API_KEY / "
                "OPENAI_API_KEY) in environment variables or GitHub Secrets, or pass --mock for dry-run."
            )

        headers = self._build_headers()
        payload: dict[str, Any] = {
            "model": self.config.llm_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.config.llm_temperature,
            "max_tokens": self.config.llm_max_tokens,
            "response_format": {"type": "json_object"},
        }

        endpoints = _candidate_endpoints(self.config.llm_base_url)
        last_error: LLMClientError | None = None
        for idx, endpoint in enumerate(endpoints):
            try:
                return self._send_with_format_fallback(endpoint, headers, payload)
            except LLMClientError as exc:
                last_error = exc
                if exc.try_v1_fallback and idx + 1 < len(endpoints):
                    continue
                raise

        assert last_error is not None
        raise last_error

    def _send_with_format_fallback(
        self,
        endpoint: str,
        headers: dict[str, str],
        payload: dict[str, Any],
    ) -> str:
        try:
            return self._post_with_retries(endpoint, headers, payload)
        except LLMClientError as exc:
            # Some free gateways/models reject response_format={"type": "json_object"}
            if exc.status_code == 400 or "response_format" in str(exc).lower():
                fallback_payload = dict(payload)
                fallback_payload.pop("response_format", None)
                return self._post_with_retries(endpoint, headers, fallback_payload)
            raise

    def _build_headers(self) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.config.llm_api_key}",
            "Content-Type": "application/json",
        }
        if self.config.openrouter_site_url:
            headers["HTTP-Referer"] = self.config.openrouter_site_url
        if self.config.openrouter_app_name:
            headers["X-Title"] = self.config.openrouter_app_name
        return headers

    def _post_with_retries(
        self,
        endpoint: str,
        headers: dict[str, str],
        payload: dict[str, Any],
    ) -> str:
        last_error: Exception | None = None
        attempts = max(1, self.config.llm_max_retries)

        with httpx.Client(timeout=self.config.llm_timeout_seconds) as client:
            for attempt in range(1, attempts + 1):
                try:
                    response = client.post(endpoint, headers=headers, json=payload)
                    if response.status_code in RETRYABLE_STATUS_CODES and attempt < attempts:
                        retry_after = response.headers.get("Retry-After")
                        delay = float(retry_after) if retry_after and retry_after.isdigit() else (2**attempt)
                        time.sleep(min(delay, 20.0))
                        continue

                    if response.status_code == 401:
                        raise LLMClientError(
                            f"Gateway HTTP 401 from {endpoint} (model: {self.config.llm_model}): "
                            f"{response.text[:400]}. "
                            "Check that your LLM_API_KEY secret/env var is a valid raw API key "
                            "(no quotes or 'Bearer ' prefix) matching LLM_BASE_URL, or use --mock / dry_run_mock=true.",
                            status_code=401,
                        )

                    if response.status_code == 404:
                        raise LLMClientError(
                            f"Gateway HTTP 404 from {endpoint}: {response.text[:400]}",
                            status_code=404,
                            try_v1_fallback=True,
                        )

                    if response.status_code >= 400:
                        summary = _summarize_error_body(response)
                        extra = ""
                        if response.status_code in {502, 503, 504, 520, 521, 522, 523, 524}:
                            extra = (
                                f" (upstream gateway outage/timeout after {attempts} attempt(s); "
                                "retry later, check the gateway server status, or use --mock / dry_run_mock=true)"
                            )
                        raise LLMClientError(
                            f"Gateway HTTP {response.status_code} from {endpoint}: {summary}{extra}",
                            status_code=response.status_code,
                        )

                    try:
                        data = response.json()
                    except ValueError as exc:
                        raise LLMClientError(
                            f"Gateway at {endpoint} returned non-JSON response ({response.headers.get('content-type', 'unknown')}): "
                            f"{response.text[:200]}",
                            try_v1_fallback=True,
                        ) from exc

                    content = _extract_message_content(data)
                    if not content:
                        raise LLMClientError("Gateway returned empty message content.")
                    return content

                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    last_error = exc
                    if attempt < attempts:
                        time.sleep(2**attempt)
                        continue
                    raise LLMClientError(f"Network error calling LLM gateway: {exc}") from exc

        raise LLMClientError(f"LLM request failed after {attempts} attempts: {last_error}")


def _extract_message_content(data: dict[str, Any]) -> str:
    choices = data.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    content = message.get("content", "")
    if isinstance(content, list):
        # Handle gateways that return multipart text blocks
        return "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        ).strip()
    return str(content).strip()


def _infer_day_count(duration_text: str) -> int:
    match = re.search(r"(\d+)\s*days?", duration_text, re.IGNORECASE)
    if match:
        return max(1, min(int(match.group(1)), 10))
    return 1


#

def generate_mock_toc_json(requirements: TrainingRequirements) -> str:

    num_days = _infer_day_count(requirements.duration)
    days_payload = []

    day_themes = [
        "Foundations and Core Principles",
        "Implementation and Operational Workflows",
        "Practical Applications and Best Practices",
    ]

    for day_idx in range(1, num_days + 1):

        theme = day_themes[
            (day_idx - 1) % len(day_themes)
        ]

        days_payload.append({
            "day_number": day_idx,
            "day_title": theme,
            "date": "",

            "modules": [

                {
                    "module_code": f"M{day_idx}.1",
                    "title": f"{theme} - {requirements.standard}",
                    "duration_minutes": 150,
                    "delivery_format": "Lecture",

                    "summary": (
                        f"Introduces {theme.lower()} "
                        f"aligned with {requirements.standard}."
                    ),

                    "topics": [
                        {
                            "title": "Core Concepts",
                            "subtopics": [
                                "Fundamental principles",
                                "Terminology and definitions",
                                "Organizational requirements",
                                "Industry best practices",
                            ],
                        },
                        {
                            "title": "Implementation Principles",
                            "subtopics": [
                                "Implementation methodology",
                                "Governance and responsibilities",
                                "Documentation requirements",
                                "Operational challenges",
                            ],
                        },
                    ],
                },

                {
                    "module_code": f"M{day_idx}.2",
                    "title": f"Practical Implementation Workshop - Part {day_idx}",
                    "duration_minutes": 150,
                    "delivery_format": "Workshop",

                    "summary": (
                        "Practical implementation of concepts "
                        "using real-world workplace scenarios."
                    ),

                    "topics": [
                        {
                            "title": "Practical Applications",
                            "subtopics": [
                                "Real-world implementation scenarios",
                                "Step-by-step implementation",
                                "Control mapping and documentation",
                                "Operational workflows",
                            ],
                        },
                        {
                            "title": "Implementation Best Practices",
                            "subtopics": [
                                "Process improvement",
                                "Common implementation challenges",
                                "Practical problem-solving",
                                "Workplace implementation guidelines",
                            ],
                        },
                    ],
                },

            ],
        })

    payload = {

        "course_title": requirements.title,

        "subtitle": (
            f"Professional Training Curriculum "
            f"Aligned to {requirements.standard}"
        ),

        "metadata": {
            "duration": requirements.duration,
            "date": requirements.date,
            "target_audience": requirements.for_whom,
            "standard": requirements.standard,
            "level": requirements.level,
            "delivery_mode": requirements.delivery_mode,
            "prerequisites": requirements.prerequisites,
        },

        "executive_summary": (
            f"This {requirements.duration} program provides "
            f"{requirements.for_whom} with professional "
            f"knowledge aligned with {requirements.standard}. "
            "The course focuses on theoretical concepts, "
            "practical implementation and industry best practices."
        ),

        "learning_objectives": [
            f"Understand the principles of {requirements.standard}.",
            "Apply practical implementation techniques.",
            "Develop professional documentation and workflows.",
            "Understand operational best practices.",
            "Develop practical problem-solving skills.",
        ],

        "days": days_payload,

        "assessment_and_certification": "",
        "trainer_notes": [],
    }

    return json.dumps(payload, indent=2)


def generate_mock_toc_json(
    requirements: TrainingRequirements
) -> str:

    """Generate professional training content without
    assessments, certification or trainer notes."""

    num_days = _infer_day_count(requirements.duration)

    days_payload = []

    day_themes = [
        "Foundations, Governance & Core Principles",
        "Implementation, Controls & Operational Workflows",
        "Operational Excellence & Practical Implementation",
    ]

    for day_idx in range(1, num_days + 1):

        theme = day_themes[
            (day_idx - 1) % len(day_themes)
        ]

        days_payload.append({

            "day_number": day_idx,

            "day_title": theme,

            "date": "",

            "modules": [

                # =====================================
                # MODULE 1: CORE CONCEPTS
                # =====================================

                {
                    "module_code": f"M{day_idx}.1",

                    "title": (
                        f"Core Concepts & "
                        f"{requirements.standard} Alignment"
                    ),

                    "duration_minutes": 90,

                    "delivery_format": "Lecture",

                    "summary": (
                        f"Introduces essential concepts, "
                        f"principles and implementation "
                        f"requirements tailored for "
                        f"{requirements.for_whom}."
                    ),

                    "topics": [

                        {
                            "title": (
                                f"Scope & Key Requirements "
                                f"({requirements.standard})"
                            ),

                            "subtopics": [

                                "Terminology, roles and governance principles",

                                "Mapping objectives to organizational context",

                                "Understanding core implementation requirements",

                                "Industry standards and best practices",

                            ],
                        },

                        {
                            "title": "Implementation Fundamentals",

                            "subtopics": [

                                "Common implementation challenges",

                                "Organizational requirements",

                                "Practical implementation approaches",

                                "Documentation and operational planning",

                            ],
                        },

                    ],
                },

                # =====================================
                # MODULE 2: PRACTICAL WORKSHOP
                # =====================================

                {
                    "module_code": f"M{day_idx}.2",

                    "title": (
                        f"Applied Architecture & Guided "
                        f"Workshop (Part {day_idx})"
                    ),

                    "duration_minutes": 120,

                    "delivery_format": "Workshop",

                    "summary": (
                        "Hands-on collaborative learning "
                        "focused on applying concepts "
                        "to realistic workplace scenarios."
                    ),

                    "topics": [

                        {
                            "title": (
                                "Scenario Design & Control Mapping"
                            ),

                            "subtopics": [

                                "Step-by-step implementation walkthrough",

                                "Evidence collection and documentation",

                                "Control design and implementation",

                                "Practical workplace applications",

                            ],
                        },

                        {
                            "title": (
                                "Operational Implementation"
                            ),

                            "subtopics": [

                                "Workflow design and management",

                                "Implementation best practices",

                                "Managing operational challenges",

                                "Documentation and process improvement",

                            ],
                        },

                    ],
                },

            ],

        })

    # =============================================
    # COURSE INFORMATION
    # =============================================

    payload = {

        "course_title": requirements.title,

        "subtitle": (
            f"Professional Training Curriculum "
            f"Aligned to {requirements.standard}"
        ),

        "metadata": {

            "duration": requirements.duration,

            "date": requirements.date,

            "target_audience": requirements.for_whom,

            "standard": requirements.standard,

            "level": requirements.level,

            "delivery_mode": requirements.delivery_mode,

            "prerequisites": requirements.prerequisites,

        },

        # =========================================
        # EXECUTIVE SUMMARY
        # =========================================

        "executive_summary": (

            f"This {requirements.duration} training "
            f"program provides {requirements.for_whom} "
            f"with practical knowledge and professional "
            f"skills aligned with {requirements.standard}. "

            "The curriculum combines theoretical "
            "concepts, structured learning modules, "
            "guided workshops and practical "
            "implementation techniques."

        ),

        # =========================================
        # LEARNING OBJECTIVES
        # =========================================

        "learning_objectives": [

            (
                f"Understand the fundamental concepts "
                f"and requirements of "
                f"{requirements.standard}."
            ),

            (
                "Apply structured implementation "
                "practices in professional environments."
            ),

            (
                "Develop practical documentation, "
                "operational controls and workflows."
            ),

            (
                "Understand industry best practices "
                "and implementation strategies."
            ),

            (
                "Develop practical problem-solving "
                "and process improvement skills."
            ),

        ],

        # =========================================
        # MODULE CONTENT
        # =========================================

        "days": days_payload,

        # Empty fields retained temporarily
        # for compatibility with the existing parser.

        "assessment_and_certification": "",

        "trainer_notes": [],

    }

    return json.dumps(
        payload,
        indent=2
    )

    # payload = {
    #     "course_title": requirements.title,
    #     "subtitle": f"Structured {requirements.duration} Curriculum Aligned to {requirements.standard}",
    #     "metadata": {
    #         "duration": requirements.duration,
    #         "date": requirements.date,
    #         "target_audience": requirements.for_whom,
    #         "standard": requirements.standard,
    #         "level": requirements.level,
    #         "delivery_mode": requirements.delivery_mode,
    #         "prerequisites": requirements.prerequisites,
    #     },
    #     "executive_summary": (
    #         f"This {requirements.duration} program equips {requirements.for_whom} with practical, "
    #         f"job-ready capabilities aligned with {requirements.standard}. Through structured lectures, "
    #         f"guided workshops, and scenario-based reviews, participants translate requirements into "
    #         f"actionable workplace execution."
    #     ),
    #     "learning_objectives": [
    #         f"Interpret core requirements and principles of {requirements.standard}.",
    #         f"Apply structured implementation practices tailored to {requirements.for_whom}.",
    #         "Design verifiable artifacts, checklists, and operational controls for team adoption.",
    #         "Evaluate readiness gaps and formulate practical remediation action plans.",
    #     ],
    #     "days": days_payload,
    #     "assessment_and_certification": (
    #         "Participants complete daily knowledge checks and a final applied capstone review "
    #         "to demonstrate practical mastery of course objectives."
    #     ),
    #     "trainer_notes": [
    #         "Confirm participant pre-work and environment access 48 hours before Day 1.",
    #         "Adapt workshop scenarios using examples from the participants' organization.",
    #         "Reserve 15 minutes at the end of each day for open Q&A and action-item capture.",
    #     ],
    # }
    # return json.dumps(payload, indent=2)
