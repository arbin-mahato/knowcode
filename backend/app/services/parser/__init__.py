from app.services.parser.base import LanguageParser
from app.services.parser.javascript import JavaScriptParser
from app.services.parser.other_languages import GoParser, JavaParser
from app.services.parser.python import PythonParser
from app.services.parser.types import ParsedSymbol, ParseResult

_parsers: dict[str, LanguageParser] = {}


def get_parser_for_language(language: str | None) -> LanguageParser | None:
    """Factory retrieving AST parser for a given language."""
    if not language:
        return None
    lang_lower = language.lower()

    if lang_lower in _parsers:
        return _parsers[lang_lower]

    parser: LanguageParser | None = None
    if lang_lower == "python":
        parser = PythonParser()
    elif lang_lower in ("javascript", "jsx"):
        parser = JavaScriptParser(is_typescript=False)
    elif lang_lower in ("typescript", "tsx"):
        parser = JavaScriptParser(is_typescript=True)
    elif lang_lower == "java":
        parser = JavaParser()
    elif lang_lower == "go":
        parser = GoParser()

    if parser:
        _parsers[lang_lower] = parser
    return parser


def parse_code_content(code: str, language: str | None) -> ParseResult:
    """Parses code string and returns symbols, imports, and comments."""
    parser = get_parser_for_language(language)
    if not parser:
        return ParseResult(language=language or "Unknown")
    return parser.parse(code.encode("utf-8"))


__all__ = [
    "LanguageParser",
    "PythonParser",
    "JavaScriptParser",
    "JavaParser",
    "GoParser",
    "get_parser_for_language",
    "parse_code_content",
    "ParseResult",
    "ParsedSymbol",
]
