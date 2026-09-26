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

        # Only treat lines that start with '#' as potential section headings.
        # This prevents bare prose that happens to match a section name from
        # accidentally starting a new section inside existing content.
        if stripped.startswith("#"):
            cleaned_line = stripped.replace("#", "").strip()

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
