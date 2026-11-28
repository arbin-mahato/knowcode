import re


def patch_touches_line_range(patch: str | None, start_line: int, end_line: int) -> bool:
    """
    Analyzes unified git diff patch headers (@@ -start,count +start,count @@)
    to check if this patch modified any line in [start_line, end_line].
    """
    if not patch:
        return True  # conservative match if no detailed patch available

    # Extract hunk headers: @@ -10,5 +12,8 @@
    hunk_regex = r"@@\s+-\d+(?:,\d+)?\s+\+(\d+)(?:,(\d+))?\s+@@"
    for match in re.finditer(hunk_regex, patch):
        hunk_start = int(match.group(1))
        hunk_count = int(match.group(2)) if match.group(2) else 1
        hunk_end = hunk_start + hunk_count - 1

        # Check overlap between [hunk_start, hunk_end] and [start_line, end_line]
        if not (hunk_end < start_line or hunk_start > end_line):
            return True

    return False
