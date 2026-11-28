from abc import ABC, abstractmethod

from app.services.parser.types import ParseResult


class LanguageParser(ABC):
    """Abstract base class for all language AST parsers."""

    @abstractmethod
    def parse(self, code_bytes: bytes) -> ParseResult:
        """Parse source code bytes and return extracted symbols, imports, and comments."""
        pass
