import re

CLOSING_KEYWORDS = [
    "close", "closes", "closed",
    "fix", "fixes", "fixed",
    "resolve", "resolves", "resolved"
]


def extract_issue_references(text: str | None) -> set[int]:
    """
    Extract issue numbers from commit messages or PR descriptions.
    Matches:
      - #123
      - Fixes #123
      - Resolves #456
      - Closes #789
      - GH-123
    """
    if not text:
        return set()

    references: set[int] = set()

    # Match #123 or GH-123
    num_pattern = r"(?:#|gh-)(\d+)\b"
    for match in re.finditer(num_pattern, text, re.IGNORECASE):
        try:
            references.add(int(match.group(1)))
        except ValueError:
            pass

    return references


def extract_closing_issue_references(text: str | None) -> set[int]:
    """
    Extract explicitly closed issues from commit/PR text.
    E.g. 'Fixes #241', 'Closes #10', 'Resolved GH-99'.
    """
    if not text:
        return set()

    closed_refs: set[int] = set()
    kw_group = "|".join(CLOSING_KEYWORDS)
    pattern = rf"\b(?:{kw_group})\s+(?:#|gh-)(\d+)\b"

    for match in re.finditer(pattern, text, re.IGNORECASE):
        try:
            closed_refs.add(int(match.group(1)))
        except ValueError:
            pass

    return closed_refs
