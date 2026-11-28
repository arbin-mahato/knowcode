import tree_sitter_python
from tree_sitter import Language, Parser

from app.services.parser.base import LanguageParser
from app.services.parser.types import ParsedSymbol, ParseResult


class PythonParser(LanguageParser):
    def __init__(self):
        self.language = Language(tree_sitter_python.language())
        self.parser = Parser(self.language)

    def parse(self, code_bytes: bytes) -> ParseResult:
        tree = self.parser.parse(code_bytes)
        result = ParseResult(language="Python")
        self._traverse(tree.root_node, code_bytes, result)
        return result

    def _extract_calls(self, node) -> list[str]:
        calls: list[str] = []
        def walk(curr):
            if curr.type == "call":
                fn = curr.child_by_field_name("function")
                if fn:
                    if fn.type == "identifier":
                        name = fn.text.decode("utf-8")
                        if name not in calls:
                            calls.append(name)
                    elif fn.type == "attribute":
                        attr = fn.child_by_field_name("attribute")
                        if attr:
                            name = attr.text.decode("utf-8")
                            if name not in calls:
                                calls.append(name)
            for c in curr.children:
                walk(c)
        walk(node)
        return calls

    def _traverse(self, node, code_bytes: bytes, result: ParseResult, parent_class: str | None = None):
        if node.type == "function_definition":
            name_node = node.child_by_field_name("name")
            params_node = node.child_by_field_name("parameters")
            name = name_node.text.decode("utf-8") if name_node else "anonymous"
            params = params_node.text.decode("utf-8") if params_node else "()"
            sym_type = "method" if parent_class else "function"

            # Extract docstring if present
            docstring = None
            body_node = node.child_by_field_name("body")
            if body_node and body_node.children:
                first_child = body_node.children[0]
                if first_child.type == "expression_statement" and first_child.children:
                    expr = first_child.children[0]
                    if expr.type == "string":
                        docstring = expr.text.decode("utf-8").strip("\"'")

            code_text = node.text.decode("utf-8")
            sig = f"def {name}{params}"
            result.symbols.append(
                ParsedSymbol(
                    name=f"{parent_class}.{name}" if parent_class else name,
                    symbol_type=sym_type,
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    signature=sig,
                    docstring=docstring,
                    code_content=code_text,
                    calls=self._extract_calls(node),
                )
            )

        elif node.type == "class_definition":
            name_node = node.child_by_field_name("name")
            class_name = name_node.text.decode("utf-8") if name_node else "anonymous"
            code_text = node.text.decode("utf-8")

            result.symbols.append(
                ParsedSymbol(
                    name=class_name,
                    symbol_type="class",
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    signature=f"class {class_name}",
                    code_content=code_text,
                )
            )

            # Traverse body with parent_class context
            body_node = node.child_by_field_name("body")
            if body_node:
                for child in body_node.children:
                    self._traverse(child, code_bytes, result, parent_class=class_name)
            return

        elif node.type in ("import_statement", "import_from_statement"):
            result.imports.append(node.text.decode("utf-8"))

        elif node.type == "comment":
            result.comments.append(node.text.decode("utf-8"))

        for child in node.children:
            self._traverse(child, code_bytes, result, parent_class=parent_class)
