import re


SKILLS = [
    "python", "javascript", "typescript", "react", "node.js", "fastapi", "django",
    "flask", "sql", "postgresql", "mongodb", "mysql", "docker", "kubernetes",
    "aws", "azure", "gcp", "git", "html", "css", "tailwind", "rest api",
    "machine learning", "data analysis", "tensorflow", "pytorch", "pandas",
    "numpy", "scikit-learn", "excel", "power bi", "tableau", "java", "c++",
]

SECTION_HEADINGS = {
    "education": ("education", "academic", "qualification"),
    "experience": ("experience", "employment", "work history", "work experience"),
    "projects": ("projects", "project experience"),
    "certifications": ("certification", "certificate", "licenses"),
    "skills": ("technical skills", "skills", "core competencies"),
}


def extract_contact(text: str) -> tuple[str | None, str | None, str | None]:
    email = re.search(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", text, re.I)
    phone = re.search(r"(?:\+?\d{1,3}[ -]?)?(?:\(?\d{3}\)?[ -]?)\d{3}[ -]?\d{4}", text)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    name = None
    for line in lines[:8]:
        if (
            "@" not in line
            and not re.search(r"\d", line)
            and len(line.split()) in (2, 3)
            and not any(word in line.lower() for word in ("resume", "curriculum", "vitae"))
        ):
            name = line
            break
    return name, email.group(0) if email else None, phone.group(0) if phone else None


def extract_section(text: str, section_names: tuple[str, ...]) -> list[str]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    all_headings = {heading for names in SECTION_HEADINGS.values() for heading in names}
    capturing = False
    items = []
    for line in lines:
        normalized = re.sub(r"[^a-z ]", "", line.lower()).strip()
        if any(normalized.startswith(name) for name in section_names):
            capturing = True
            continue
        if capturing and normalized and any(normalized.startswith(name) for name in all_headings):
            break
        if capturing and len(line) >= 3:
            items.append(line)
    return list(dict.fromkeys(items))[:12]


def analyze_resume_text(text: str) -> dict:
    name, email, phone = extract_contact(text)
    normalized = text.lower()
    found_skills = [
        skill for skill in SKILLS
        if re.search(r"(?<![a-z])" + re.escape(skill) + r"(?![a-z])", normalized)
    ]

    if "python" in found_skills or "machine learning" in found_skills or "pandas" in found_skills:
        missing_skills = ["MLOps", "Docker", "Cloud deployment"]
        suggested_roles = ["Machine Learning Engineer", "Data Scientist", "Python Developer"]
    elif "react" in found_skills or "javascript" in found_skills or "typescript" in found_skills:
        missing_skills = ["Testing", "Cloud deployment", "System design"]
        suggested_roles = ["Frontend Developer", "Full-Stack Developer", "UI Engineer"]
    elif "sql" in found_skills or "data analysis" in found_skills or "power bi" in found_skills:
        missing_skills = ["Advanced SQL", "Python", "Data visualization"]
        suggested_roles = ["Data Analyst", "BI Analyst", "Reporting Analyst"]
    else:
        missing_skills = ["Git", "Cloud fundamentals", "SQL"]
        suggested_roles = ["Junior Software Developer", "Technical Analyst", "Graduate Trainee"]

    strengths = []
    if found_skills:
        strengths.append(f"Technical skills detected: {', '.join(found_skills[:8])}.")
    if len(text.split()) >= 300:
        strengths.append("Resume contains detailed professional information.")
    if extract_section(text, SECTION_HEADINGS["projects"]):
        strengths.append("Projects section is present.")
    if extract_section(text, SECTION_HEADINGS["experience"]):
        strengths.append("Work experience details are present.")
    if not strengths:
        strengths.append("Resume is ready for a more detailed keyword and impact review.")

    return {
        "name": name,
        "email": email,
        "phone": phone,
        "education": extract_section(text, SECTION_HEADINGS["education"]),
        "skills": found_skills,
        "projects": extract_section(text, SECTION_HEADINGS["projects"]),
        "work_experience": extract_section(text, SECTION_HEADINGS["experience"]),
        "certifications": extract_section(text, SECTION_HEADINGS["certifications"]),
        "strengths": strengths,
        "missing_skills": missing_skills,
        "career_suggestions": [
            "Prioritize measurable achievements with numbers and business impact.",
            "Tailor the top skill section to the roles you are targeting.",
            "Add links to relevant project repositories or portfolio work.",
        ],
        "suitable_job_roles": suggested_roles,
    }


def redact_personal_contacts(text: str, analysis: dict) -> str:
    redacted = text
    for value in (analysis.get("name"), analysis.get("email"), analysis.get("phone")):
        if value:
            redacted = re.sub(re.escape(value), "[REDACTED]", redacted, flags=re.IGNORECASE)
    redacted = re.sub(
        r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}",
        "[REDACTED EMAIL]",
        redacted,
        flags=re.IGNORECASE,
    )
    redacted = re.sub(
        r"(?:\+?\d{1,3}[ -]?)?(?:\(?\d{3}\)?[ -]?)\d{3}[ -]?\d{4}",
        "[REDACTED PHONE]",
        redacted,
    )
    return redacted
