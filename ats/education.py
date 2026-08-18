from ats.models import Education


def extract_education(
    resume_text: str,
) -> list[Education]:
    """
    Extract education entries from a resume.
    """

    education = []

    lines = [
        line.strip()
        for line in resume_text.splitlines()
        if line.strip()
    ]

    in_education = False

    current_degree = ""
    current_field = ""
    current_institution = ""

    def save_current_education():

        nonlocal current_degree, current_field, current_institution

        if (
            current_degree
            and current_institution
        ):

            education.append(
                Education(
                    degree=current_degree,
                    institution=current_institution,
                    field=current_field,
                )
            )

            current_degree = ""
            current_field = ""
            current_institution = ""

    for line in lines:

        if line.lower() == "education":
            in_education = True
            continue

        if not in_education:
            continue


        lower_line = line.lower()


        if any(
            keyword in lower_line
            for keyword in [
                "university",
                "college",
                "institute",
            ]
        ):

            current_institution = line
            save_current_education()
            
        if any(
            keyword in lower_line
            for keyword in [
                "computer science",
                "engineering",
                "business",
                "arts",
                "science",
                "management",
            ]
        ):

            current_field = line
            

        if any(
            keyword in lower_line
            for keyword in [
                "bachelor",
                "master",
                "b.tech",
                "m.tech",
                "mba",
                "phd",
            ]
        ):

            current_degree = line
            save_current_education()

    return education