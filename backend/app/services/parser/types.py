from dataclasses import dataclass, field


@dataclass
class ParsedSymbol:
    name: str
    symbol_type: str  # function, class, method, interface
    start_line: int
    end_line: int
    signature: str | None = None
    docstring: str | None = None
    code_content: str | None = None
    calls: list[str] = field(default_factory=list)


@dataclass
class ParseResult:
    language: str
    symbols: list[ParsedSymbol] = field(default_factory=list)
    imports: list[str] = field(default_factory=list)
    comments: list[str] = field(default_factory=list)
