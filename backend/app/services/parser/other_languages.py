import tree_sitter_go
import tree_sitter_java
from tree_sitter import Language, Parser

from app.services.parser.base import LanguageParser
from app.services.parser.types import ParsedSymbol, ParseResult


class JavaParser(LanguageParser):
    def __init__(self):
        self.language = Language(tree_sitter_java.language())
        self.parser = Parser(self.language)

    def parse(self, code_bytes: bytes) -> ParseResult:
        tree = self.parser.parse(code_bytes)
        result = ParseResult(language="Java")
        self._traverse(tree.root_node, code_bytes, result)
        return result

    def _traverse(self, node, code_bytes: bytes, result: ParseResult, parent_class: str | None = None):
        if node.type == "class_declaration":
            name_node = node.child_by_field_name("name")
            class_name = name_node.text.decode("utf-8") if name_node else "Class"
            result.symbols.append(
                ParsedSymbol(
                    name=class_name,
                    symbol_type="class",
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    signature=f"class {class_name}",
                    code_content=node.text.decode("utf-8"),
                )
            )
            body_node = node.child_by_field_name("body")
            if body_node:
                for child in body_node.children:
                    self._traverse(child, code_bytes, result, parent_class=class_name)
            return

        elif node.type == "method_declaration":
            name_node = node.child_by_field_name("name")
            params_node = node.child_by_field_name("parameters")
            name = name_node.text.decode("utf-8") if name_node else "method"
            params = params_node.text.decode("utf-8") if params_node else "()"
            result.symbols.append(
                ParsedSymbol(
                    name=f"{parent_class}.{name}" if parent_class else name,
                    symbol_type="method",
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    signature=f"{name}{params}",
                    code_content=node.text.decode("utf-8"),
                )
            )

        elif node.type == "import_declaration":
            result.imports.append(node.text.decode("utf-8"))

        elif node.type in ("line_comment", "block_comment"):
            result.comments.append(node.text.decode("utf-8"))

        for child in node.children:
            self._traverse(child, code_bytes, result, parent_class=parent_class)


class GoParser(LanguageParser):
    def __init__(self):
        self.language = Language(tree_sitter_go.language())
        self.parser = Parser(self.language)

    def parse(self, code_bytes: bytes) -> ParseResult:
        tree = self.parser.parse(code_bytes)
        result = ParseResult(language="Go")
        self._traverse(tree.root_node, code_bytes, result)
        return result

    def _traverse(self, node, code_bytes: bytes, result: ParseResult):
        if node.type == "function_declaration":
            name_node = node.child_by_field_name("name")
            params_node = node.child_by_field_name("parameters")
            name = name_node.text.decode("utf-8") if name_node else "fn"
            params = params_node.text.decode("utf-8") if params_node else "()"
            result.symbols.append(
                ParsedSymbol(
                    name=name,
                    symbol_type="function",
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    signature=f"func {name}{params}",
                    code_content=node.text.decode("utf-8"),
                )
            )

        elif node.type == "method_declaration":
            name_node = node.child_by_field_name("name")
            receiver_node = node.child_by_field_name("receiver")
            params_node = node.child_by_field_name("parameters")
            name = name_node.text.decode("utf-8") if name_node else "method"
            rcv = receiver_node.text.decode("utf-8") if receiver_node else ""
            params = params_node.text.decode("utf-8") if params_node else "()"
            result.symbols.append(
                ParsedSymbol(
                    name=name,
                    symbol_type="method",
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    signature=f"func {rcv} {name}{params}",
                    code_content=node.text.decode("utf-8"),
                )
            )

        elif node.type == "import_declaration":
            result.imports.append(node.text.decode("utf-8"))

        elif node.type == "comment":
            result.comments.append(node.text.decode("utf-8"))

        for child in node.children:
            self._traverse(child, code_bytes, result)
