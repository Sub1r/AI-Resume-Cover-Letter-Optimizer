# Markdown markers that may wrap a section heading.
# "#" covers "# Heading" / "## Heading"; "*" and "_" cover the bold
# form ("**Heading**") that Groq emits.  A leading marker is still
# required, so bare prose matching a section name is not a heading.
HEADING_MARKERS = "#*_"


def parse_ai_response(ai_response):
    sections = {
        "ATS Score Explanation": "",
        "Strong Matches": "",
        "Missing Skills or Keywords": "",
        "Resume Improvement Suggestions": "",
        "Tailored Cover Letter": "",
        "Interview Preparation Questions": "",
    }

    # Defensive check to prevent errors if the AI response is invalid
    if not isinstance(ai_response, str):
        return sections

    current_section = None

    for line in ai_response.splitlines():
        stripped = line.strip()

        # Only treat lines that start with a heading marker as potential
        # section headings. This prevents bare prose that happens to match
        # a section name from accidentally starting a new section inside
        # existing content.
        if stripped[:1] in HEADING_MARKERS:
            cleaned_line = stripped.strip(HEADING_MARKERS).strip()

            # Legacy alias: some model versions emit "Match Score" instead of
            # the canonical heading.
            if cleaned_line == "Match Score":
                cleaned_line = "ATS Score Explanation"

            if cleaned_line in sections:
                current_section = cleaned_line
                continue

        if current_section:
            sections[current_section] += line + "\n"

    return sections
