"""
Email Generator — Template-Only Pipeline
=========================================
Generates outreach emails using static templates only.
No LLM involved. All personalization is done via
placeholder substitution from the candidate profile.
"""

import random
from pathlib import Path
from typing import Optional

from .schemas import EmailResponse
from .recipient import infer_recipient_name
from .formatter import format_email_body

_TEMPLATE_DIR = (
    Path(__file__).resolve().parent.parent.parent
    / "data"
    / "template"
)


def build_fallback_email(
    recipient_email: str,
    general_subject: str,
    general_body: str,
) -> EmailResponse:
    """
    Build formatted email using static body.
    Pure string formatting — no LLM involved.
    """
    recipient_name = infer_recipient_name(recipient_email)
    formatted = format_email_body(
        general_body, recipient_name
    )
    normalized = formatted.replace("\r\n", "\n")
    return EmailResponse(
        subject=general_subject,
        body=normalized,
    )


def get_available_templates() -> list[int]:
    """
    Dynamically read template folder.
    Returns sorted list of available template indices.
    Never hardcoded — reads from data/template/ folder.
    """
    if not _TEMPLATE_DIR.is_dir():
        return []
    indices = []
    for f in _TEMPLATE_DIR.glob("template*.txt"):
        stem = f.stem.replace("template", "")
        if stem.isdigit():
            indices.append(int(stem))
    return sorted(indices)


def get_template_sequence(
    count: int,
    template_cfg: dict,
) -> list[int]:
    """
    Generate template index sequence for N recipients.
    mode='fixed'  → all use fixed_template_index
    mode='random' → no two consecutive same template
    """
    mode = template_cfg.get("mode", "random")
    fixed_index = template_cfg.get("fixed_template_index")
    no_repeat = template_cfg.get(
        "no_consecutive_repeat", True
    )
    templates = get_available_templates()

    if not templates:
        return [1] * count

    if mode == "fixed" and fixed_index is not None:
        return [int(fixed_index)] * count

    sequence: list[int] = []
    last: int | None = None

    for _ in range(count):
        if no_repeat and last is not None:
            available = (
                [t for t in templates if t != last]
                or templates
            )
        else:
            available = templates

        chosen = random.choice(available)
        sequence.append(chosen)
        last = chosen

    return sequence


def fill_template(
    template_index: int,
    profile: dict,
    recipient_name: str,
) -> str:
    """
    Load template{n}.txt and fill all placeholders
    from candidate profile. No LLM — pure substitution.
    """
    template_file = (
        _TEMPLATE_DIR / f"template{template_index}.txt"
    )

    if not template_file.is_file():
        return ""

    content = template_file.read_text(encoding="utf-8")

    skills = profile.get("technical_skills", [])
    skills_str = (
        ", ".join(skills)
        if isinstance(skills, list)
        else str(skills)
    )

    projects = profile.get("projects", [])
    projects_str = (
        "\n• ".join(projects)
        if isinstance(projects, list)
        else str(projects)
    )

    replacements = {
        "{name}": recipient_name or "there",
        "{candidate_name}": profile.get("name", ""),
        "{current_role}": profile.get(
            "current_role", ""
        ),
        "{experience}": profile.get(
            "experience_summary", ""
        ),
        "{experience_summary}": profile.get(
            "experience_summary", ""
        ),
        "{technical_skills}": skills_str,
        "{key_skills}": skills_str,
        "{projects}": projects_str,
        "{education}": profile.get("education", ""),
        "{email}": profile.get("email", ""),
        "{phone}": profile.get("phone", ""),
        "{linkedin}": profile.get("linkedin_url", ""),
    }

    for placeholder, value in replacements.items():
        content = content.replace(
            placeholder, str(value)
        )

    return content
