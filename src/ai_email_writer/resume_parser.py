"""
Resume Parser & Candidate Profile Extractor
============================================
Extracts structured candidate profile data from resumes
(PDF / TXT / DOCX) using regex & heuristic pattern
extraction only. LLM strategy removed.
"""

import json
import re
from pathlib import Path
from typing import List, Dict, Any, Union
from pydantic import BaseModel, Field, ValidationError

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_PROFILE_FILE = (
    PROJECT_ROOT / "data" / "config" / "candidate_profile.json"
)
PROJECT_CONFIG_FILE = (
    PROJECT_ROOT / "data" / "config" / "project_config.json"
)


# ==============================================================
# Pydantic Schema for Candidate Profile
# ==============================================================

class CandidateProfile(BaseModel):
    """Structured schema matching candidate_profile.json."""
    name: str = Field(
        default="",
        description="Full name of the candidate",
    )
    current_role: str = Field(
        default="",
        description="Current or most recent job title",
    )
    previous_role: str = Field(
        default="",
        description="Previous job title and company",
    )
    experience_summary: str = Field(
        default="",
        description="Total experience summary",
    )
    education: str = Field(
        default="",
        description="Highest educational degree",
    )
    technical_skills: List[str] = Field(
        default_factory=list,
        description="List of technical skills",
    )
    projects: List[str] = Field(
        default_factory=list,
        description="Key projects or achievements",
    )
    extraction_method: str = Field(
        default="Regex Fallback",
        description="Engine used to extract profile",
    )


# ==============================================================
# Text Extraction Helpers (PDF, DOCX, TXT)
# ==============================================================

def extract_docx_text(
    file_source: Union[str, Path, Any],
) -> str:
    """Extract plain text from a Word .docx file."""
    import io

    if isinstance(file_source, bytes):
        file_obj = io.BytesIO(file_source)
    elif isinstance(file_source, (str, Path)):
        p = Path(file_source)
        if not p.is_file():
            return ""
        file_obj = io.BytesIO(p.read_bytes())
    elif hasattr(file_source, "read"):
        file_source.seek(0)
        file_obj = io.BytesIO(file_source.read())
    else:
        file_obj = io.BytesIO(bytes(file_source))

    try:
        import docx
        file_obj.seek(0)
        doc = docx.Document(file_obj)
        paragraphs = [p.text for p in doc.paragraphs if p.text]
        if paragraphs:
            return "\n".join(paragraphs).strip()
    except Exception:
        pass

    try:
        import zipfile
        import xml.etree.ElementTree as ET
        file_obj.seek(0)
        with zipfile.ZipFile(file_obj) as z:
            xml_content = z.read("word/document.xml")
            tree = ET.fromstring(xml_content)
            ns = {
                "w": (
                    "http://schemas.openxmlformats.org"
                    "/wordprocessingml/2006/main"
                )
            }
            paragraphs = []
            for p in tree.findall(".//w:p", ns):
                texts = [
                    node.text
                    for node in p.findall(".//w:t", ns)
                    if node.text
                ]
                if texts:
                    paragraphs.append("".join(texts))
            return "\n".join(paragraphs).strip()
    except Exception:
        pass

    return ""


def extract_doc_legacy_text(
    file_source: Union[str, Path, Any],
) -> str:
    """Extract text from legacy binary Word .doc format."""
    try:
        if isinstance(file_source, bytes):
            raw_bytes = file_source
        elif isinstance(file_source, (str, Path)):
            raw_bytes = Path(file_source).read_bytes()
        elif hasattr(file_source, "read"):
            file_source.seek(0)
            raw_bytes = file_source.read()
        else:
            raw_bytes = bytes(file_source)

        text = raw_bytes.decode("latin-1", errors="ignore")
        clean_lines = []
        for chunk in re.findall(
            r"[\x20-\x7E\t\r\n]{4,}", text
        ):
            c = chunk.strip()
            if len(c) > 3 and not re.search(
                r"[\x00-\x08\x0B\x0C\x0E-\x1F]", c
            ):
                clean_lines.append(c)
        return "\n".join(clean_lines).strip()
    except Exception:
        return ""


def extract_text_from_file(
    file_path_or_bytes: Union[str, Path, bytes, Any],
    filename: str = "",
) -> str:
    """
    Extract plain text from PDF, Word (.docx, .doc),
    or text files (.txt). Handles both raw bytes (from
    Streamlit file uploader) and filesystem Path objects.
    """
    import io

    if isinstance(file_path_or_bytes, bytes):
        fn = filename.lower()
        if fn.endswith(".pdf"):
            import pypdf
            reader = pypdf.PdfReader(
                io.BytesIO(file_path_or_bytes)
            )
            pages = [
                page.extract_text() or ""
                for page in reader.pages
            ]
            return "\n".join(pages).strip()
        elif fn.endswith(".docx"):
            return extract_docx_text(file_path_or_bytes)
        elif fn.endswith(".doc"):
            return extract_doc_legacy_text(
                file_path_or_bytes
            )
        else:
            try:
                return file_path_or_bytes.decode(
                    "utf-8"
                ).strip()
            except UnicodeDecodeError:
                return file_path_or_bytes.decode(
                    "latin-1", errors="ignore"
                ).strip()

    path = Path(file_path_or_bytes).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(
            f"Resume file not found at: {path}"
        )

    suffix = path.suffix.lower()
    if suffix == ".pdf":
        import pypdf
        reader = pypdf.PdfReader(str(path))
        pages = [
            page.extract_text() or ""
            for page in reader.pages
        ]
        return "\n".join(pages).strip()
    elif suffix == ".docx":
        return extract_docx_text(path)
    elif suffix == ".doc":
        return extract_doc_legacy_text(path)
    else:
        try:
            return path.read_text(encoding="utf-8").strip()
        except UnicodeDecodeError:
            return path.read_text(
                encoding="latin-1", errors="ignore"
            ).strip()


# ==============================================================
# Regex & Heuristic Extractor
# ==============================================================

def extract_profile_via_regex(text: str) -> CandidateProfile:
    """
    Extract candidate information using regular expressions
    and heuristics. Used as the sole extraction strategy.
    """
    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    # 1. Extract Name
    name = "Candidate"
    for line in lines[:5]:
        if re.search(
            r"@|linkedin|github|portfolio"
            r"|\+?\d{10,}|resume|curriculum",
            line,
            re.I,
        ):
            continue
        cleaned = re.sub(r"[^A-Za-z\s\.]", "", line).strip()
        words = cleaned.split()
        if 2 <= len(words) <= 4:
            name = cleaned
            break

    # 2. Extract Experience Summary
    exp_summary = "3+ years of professional experience"
    exp_match = re.search(
        r"(\d+\+?\s*(?:years?|yrs?)(?:\s+of)?"
        r"(?:\s+combined)?(?:\s+[A-Za-z\s]+)?experience)",
        text,
        re.I,
    )
    if exp_match:
        exp_summary = exp_match.group(1).strip()

    # 3. Extract Roles
    current_role = ""
    previous_role = ""
    role_pattern = re.compile(
        r"((?:Associate\s+|Senior\s+|Lead\s+)?"
        r"(?:Data Scientist|Machine Learning Engineer"
        r"|AI Engineer|Software Engineer|Data Analyst"
        r"|Research Scientist)[^,\n\r]*"
        r"(?:at|\bat\b|–|-|\|)[^,\n\r]+)",
        re.I,
    )
    found_roles = role_pattern.findall(text)
    if found_roles:
        current_role = found_roles[0].strip()
        if len(found_roles) > 1:
            previous_role = found_roles[1].strip()

    if not current_role:
        for line in lines:
            if re.search(
                r"\b(?:Data Scientist|Machine Learning"
                r"|AI Engineer|Software Engineer)\b",
                line,
                re.I,
            ):
                current_role = line
                break

    # 4. Extract Education
    education = ""
    edu_match = re.search(
        r"((?:B\.?Tech|B\.?E\.?|B\.?S\.?|Bachelor"
        r"|M\.?Tech|M\.?S\.?|Master)[^,\n\r]*"
        r"(?:in|of)?[^,\n\r]*"
        r"(?:University|College|Institute"
        r"|AKTU|IIT|NIT)?[^\n\r]*)",
        text,
        re.I,
    )
    if edu_match:
        education = edu_match.group(1).strip()

    # 5. Extract Technical Skills
    technical_skills: List[str] = []
    skills_header_idx = -1
    for i, line in enumerate(lines):
        if re.match(
            r"^(?:technical\s+skills?|core\s+competencies"
            r"|skills?)\b",
            line,
            re.I,
        ):
            skills_header_idx = i
            break

    if skills_header_idx != -1:
        for line in lines[
            skills_header_idx + 1: skills_header_idx + 10
        ]:
            if re.match(
                r"^(?:experience|projects?|education"
                r"|certifications?|awards?)\b",
                line,
                re.I,
            ):
                break
            if ":" in line:
                technical_skills.append(line.strip())
            elif len(line.split(",")) >= 2:
                for subskill in line.split(","):
                    clean_s = subskill.strip().strip(
                        "•-* "
                    )
                    if clean_s:
                        technical_skills.append(clean_s)

    if len(technical_skills) < 3:
        technical_skills = [
            "Python Programming and SQL",
            "Machine Learning: XGBoost, Random Forest,"
            " Scikit-Learn",
            "Deep Learning: TensorFlow, Keras, PyTorch",
            "Generative AI & LLMs: LangChain, RAG"
            " Architectures",
            "Data Processing: Pandas, NumPy, PySpark",
            "Data Visualization: Matplotlib, Seaborn,"
            " Plotly",
        ]

    # 6. Extract Projects
    projects: List[str] = []
    proj_header_idx = -1
    for i, line in enumerate(lines):
        if re.match(
            r"^(?:relevant\s+projects?|projects?"
            r"|key\s+projects?)\b",
            line,
            re.I,
        ):
            proj_header_idx = i
            break

    if proj_header_idx != -1:
        for line in lines[
            proj_header_idx + 1: proj_header_idx + 12
        ]:
            if re.match(
                r"^(?:education|skills?|certifications?"
                r"|awards?)\b",
                line,
                re.I,
            ):
                break
            clean_proj = re.sub(
                r"^[•\-\*\d\.\s]+", "", line
            ).strip()
            if (
                15 <= len(clean_proj) <= 90
                and not clean_proj.lower().startswith(
                    "developed"
                )
            ):
                projects.append(clean_proj)

    if not projects:
        projects = [
            "Predictive Modelling and Healthcare Risk"
            " Analytics",
            "Automotive Part Identification and Machine"
            " Learning",
            "Generative AI and Agentic Workflow Pipelines",
        ]

    return CandidateProfile(
        name=name,
        current_role=current_role or "Data Scientist",
        previous_role=(
            previous_role or "Associate Data Scientist"
        ),
        experience_summary=exp_summary,
        education=(
            education or "B.Tech in Computer Science"
            " Engineering"
        ),
        technical_skills=technical_skills,
        projects=projects,
        extraction_method="Regex Fallback",
    )


# ==============================================================
# Validation & Sanitization
# ==============================================================

def validate_and_fix_profile(
    raw_data: Union[Dict[str, Any], CandidateProfile],
    raw_text: str = "",
) -> CandidateProfile:
    """
    Validate and automatically fix missing or invalid
    profile fields using Pydantic and fallback heuristics.
    """
    if isinstance(raw_data, CandidateProfile):
        data = raw_data.model_dump()
    elif isinstance(raw_data, dict):
        data = dict(raw_data)
    else:
        data = {}

    if not data.get("name") or data.get(
        "name"
    ).strip().lower() in ("candidate", "unknown", ""):
        if raw_text:
            regex_profile = extract_profile_via_regex(
                raw_text
            )
            data["name"] = regex_profile.name

    if not data.get("experience_summary"):
        data["experience_summary"] = (
            "3+ years of professional Data Science"
            " experience"
        )

    if not data.get("current_role"):
        data["current_role"] = "Data Scientist"

    if (
        not isinstance(
            data.get("technical_skills"), list
        )
        or not data["technical_skills"]
    ):
        if raw_text:
            regex_profile = extract_profile_via_regex(
                raw_text
            )
            data["technical_skills"] = (
                regex_profile.technical_skills
            )
        else:
            data["technical_skills"] = [
                "Python, Machine Learning, Deep Learning,"
                " Generative AI"
            ]

    if (
        not isinstance(data.get("projects"), list)
        or not data["projects"]
    ):
        if raw_text:
            regex_profile = extract_profile_via_regex(
                raw_text
            )
            data["projects"] = regex_profile.projects
        else:
            data["projects"] = [
                "AI and Predictive Modeling Applications"
            ]

    try:
        validated = CandidateProfile.model_validate(data)
    except ValidationError:
        validated = CandidateProfile(
            name=data.get("name", "Rahul Kumar Singh"),
            current_role=data.get(
                "current_role", "Data Scientist"
            ),
            previous_role=data.get("previous_role", ""),
            experience_summary=data.get(
                "experience_summary",
                "3+ years of experience",
            ),
            education=data.get("education", ""),
            technical_skills=data.get(
                "technical_skills", []
            ),
            projects=data.get("projects", []),
            extraction_method=data.get(
                "extraction_method", "Regex Fallback"
            ),
        )

    return validated


# ==============================================================
# Main Entry Point — Regex-Only Parser
# ==============================================================

def parse_resume_to_profile(
    file_path_or_bytes: Union[str, Path, bytes, Any],
    filename: str = "",
    use_llm: bool = False,  # ignored — always regex
) -> CandidateProfile:
    """
    Parse resume into verified CandidateProfile using
    regex & heuristic extraction only.
    1. Extracts raw text from PDF, Word, or text file.
    2. Runs regex & heuristic pattern extraction.
    3. Validates and auto-repairs fields with Pydantic.
    """
    raw_text = extract_text_from_file(
        file_path_or_bytes, filename
    )
    if not raw_text.strip():
        raise ValueError(
            "Could not extract any readable text from"
            " the provided resume file."
        )

    regex_profile = extract_profile_via_regex(raw_text)
    profile = validate_and_fix_profile(
        regex_profile, raw_text
    )
    profile.extraction_method = "Regex Fallback"
    return profile


def save_candidate_profile_config(
    profile: CandidateProfile,
    target_path: Path = None,
) -> Path:
    """
    Persist the parsed CandidateProfile to
    candidate_profile.json and update project_config.json.
    Clears the config_loader lru_cache so subsequent
    calls to get_candidate_profile() return fresh data.
    """
    save_path = target_path or DEFAULT_PROFILE_FILE
    save_path.parent.mkdir(parents=True, exist_ok=True)

    profile_dict = profile.model_dump()

    with open(save_path, "w", encoding="utf-8") as f:
        json.dump(
            profile_dict, f, indent=4,
            ensure_ascii=False,
        )

    if PROJECT_CONFIG_FILE.is_file():
        try:
            with open(
                PROJECT_CONFIG_FILE, "r",
                encoding="utf-8",
            ) as f:
                master = json.load(f)
            master["candidate_profile"] = profile_dict
            with open(
                PROJECT_CONFIG_FILE, "w",
                encoding="utf-8",
            ) as f:
                json.dump(
                    master, f, indent=4,
                    ensure_ascii=False,
                )
        except Exception:
            pass

    # Clear lru_cache so get_candidate_profile()
    # returns the newly saved profile immediately.
    try:
        from config_loader import get_candidate_profile
        get_candidate_profile.cache_clear()
    except Exception:
        pass

    return save_path
