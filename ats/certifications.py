from ats.models import Certification


def extract_certifications(
    resume_text: str,
) -> list[Certification]:
    """
    Extract certifications from the resume.
    """

    certifications = []

    lines = [
        line.strip()
        for line in resume_text.splitlines()
        if line.strip()
    ]

    in_certifications = False

    for line in lines:

        normalized = line.lower().rstrip(":")

        if normalized == "certifications":
            in_certifications = True
            continue

        if not in_certifications:
            continue

        certifications.append(
            Certification(
                name=line
            )
        )

    return certifications