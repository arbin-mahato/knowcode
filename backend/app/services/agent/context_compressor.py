import logging
import re

logger = logging.getLogger(__name__)


class ContextCompressor:
    """
    Compresses source code and git diffs to their most informative representations
    before injecting into LLM prompts. Truncates boilerplate while preserving
    target functions, signatures, docstrings, and patch hunks.
    """

    @staticmethod
    def compress_source_code(
        code: str,
        target_symbol_name: str | None = None,
        max_lines: int = 150,
    ) -> str:
        """
        Extract the target symbol definition or the top N high-signal lines.
        """
        if not code:
            return ""

        lines = code.splitlines()
        if len(lines) <= max_lines:
            return code

        # If a target symbol is specified, isolate its definition and surrounding lines
        if target_symbol_name:
            pattern = re.compile(rf"(def|class|function|const|let|var)\s+{re.escape(target_symbol_name)}\b")
            for idx, line in enumerate(lines):
                if pattern.search(line):
                    start = max(0, idx - 10)
                    end = min(len(lines), idx + max_lines)
                    focal_chunk = "\n".join(lines[start:end])
                    return f"// ... [context truncated: showing lines {start+1}-{end} around {target_symbol_name}] ...\n{focal_chunk}\n// ... [remaining lines truncated] ..."

        # Default: First 100 lines + tail 30 lines
        head = "\n".join(lines[:100])
        tail = "\n".join(lines[-30:])
        return f"{head}\n\n// ... [{len(lines) - 130} lines truncated for prompt efficiency] ...\n\n{tail}"

    @staticmethod
    def compress_diff(diff_text: str, max_lines: int = 100) -> str:
        """
        Compresses git unified diff by retaining hunk headers (@@ ... @@) and
        changed lines (+/-), discarding excessive unchanged context.
        """
        if not diff_text:
            return ""

        lines = diff_text.splitlines()
        if len(lines) <= max_lines:
            return diff_text

        compressed_lines = []
        for line in lines:
            if line.startswith(("diff --git", "@@", "+", "-")):
                compressed_lines.append(line)
            elif len(compressed_lines) < max_lines:
                compressed_lines.append(line)

            if len(compressed_lines) >= max_lines:
                compressed_lines.append(f"... [Diff truncated: {len(lines) - len(compressed_lines)} lines omitted]")
                break

        return "\n".join(compressed_lines)
