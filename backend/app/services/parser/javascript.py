import tree_sitter_javascript
import tree_sitter_typescript
from tree_sitter import Language, Parser

from app.services.parser.base import LanguageParser
from app.services.parser.types import ParsedSymbol, ParseResult


class JavaScriptParser(LanguageParser):
    def __init__(self, is_typescript: bool = False):
        self.is_typescript = is_typescript
        lang_fn = (
            tree_sitter_typescript.language_typescript()
            if is_typescript
            else tree_sitter_javascript.language()
        )
        self.language = Language(lang_fn)
        self.parser = Parser(self.language)

    def parse(self, code_bytes: bytes) -> ParseResult:
        tree = self.parser.parse(code_bytes)
        result = ParseResult(language="TypeScript" if self.is_typescript else "JavaScript")
        self._traverse(tree.root_node, code_bytes, result)
        return result

    def _extract_calls(self, node) -> list[str]:
        calls: list[str] = []
        def walk(curr):
            if curr.type == "call_expression":
                fn = curr.child_by_field_name("function")
                if fn:
                    if fn.type == "identifier":
                        name = fn.text.decode("utf-8")
                        if name not in calls:
                            calls.append(name)
                    elif fn.type == "member_expression":
                        prop = fn.child_by_field_name("property")
                        if prop:
                            name = prop.text.decode("utf-8")
                            if name not in calls:
                                calls.append(name)
            for c in curr.children:
                walk(c)
        walk(node)
        return calls

    def _traverse(self, node, code_bytes: bytes, result: ParseResult, parent_class: str | None = None):
        # 1. Function Declarations
        if node.type in ("function_declaration", "generator_function_declaration"):
            name_node = node.child_by_field_name("name")
            params_node = node.child_by_field_name("parameters")
            name = name_node.text.decode("utf-8") if name_node else "anonymous"
            params = params_node.text.decode("utf-8") if params_node else "()"
            code_text = node.text.decode("utf-8")

            result.symbols.append(
                ParsedSymbol(
                    name=f"{parent_class}.{name}" if parent_class else name,
                    symbol_type="method" if parent_class else "function",
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    signature=f"function {name}{params}",
                    code_content=code_text,
                    calls=self._extract_calls(node),
                )
            )

        # 1b. Variable Declarators (const myFunc = () => ..., const myTool = tool(...))
        elif node.type == "variable_declarator":
            name_node = node.child_by_field_name("name")
            value_node = node.child_by_field_name("value")
            name = name_node.text.decode("utf-8") if name_node else None
            if name and value_node:
                is_callable = value_node.type in ("arrow_function", "function_expression")
                is_tool_or_creator = False
                if value_node.type == "call_expression":
                    fn_name_node = value_node.child_by_field_name("function")
                    fn_name = fn_name_node.text.decode("utf-8") if fn_name_node else ""
                    if any(k in fn_name.lower() for k in ("tool", "create", "router", "model", "service")):
                        is_tool_or_creator = True

                if is_callable or is_tool_or_creator:
                    code_text = node.text.decode("utf-8")
                    sig = f"const {name} = () => ..."
                    if is_tool_or_creator:
                        sig = f"const {name} = {value_node.text.decode('utf-8')[:60]}"
                    result.symbols.append(
                        ParsedSymbol(
                            name=f"{parent_class}.{name}" if parent_class else name,
                            symbol_type="function",
                            start_line=node.start_point[0] + 1,
                            end_line=node.end_point[0] + 1,
                            signature=sig,
                            code_content=code_text,
                            calls=self._extract_calls(value_node),
                        )
                    )

        # 2. Method Definitions in Classes
        elif node.type == "method_definition":
            name_node = node.child_by_field_name("name")
            params_node = node.child_by_field_name("parameters")
            name = name_node.text.decode("utf-8") if name_node else "method"
            params = params_node.text.decode("utf-8") if params_node else "()"
            code_text = node.text.decode("utf-8")

            result.symbols.append(
                ParsedSymbol(
                    name=f"{parent_class}.{name}" if parent_class else name,
                    symbol_type="method",
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    signature=f"{name}{params}",
                    code_content=code_text,
                    calls=self._extract_calls(node),
                )
            )

        # 3. Class Declarations
        elif node.type in ("class_declaration", "class"):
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

            body_node = node.child_by_field_name("body")
            if body_node:
                for child in body_node.children:
                    self._traverse(child, code_bytes, result, parent_class=class_name)
            return

        # 4. TypeScript Interface Declarations
        elif node.type == "interface_declaration":
            name_node = node.child_by_field_name("name")
            if_name = name_node.text.decode("utf-8") if name_node else "interface"
            result.symbols.append(
                ParsedSymbol(
                    name=if_name,
                    symbol_type="interface",
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    signature=f"interface {if_name}",
                    code_content=node.text.decode("utf-8"),
                )
            )

        # 5. Imports & Comments
        elif node.type in ("import_statement", "import_declaration"):
            result.imports.append(node.text.decode("utf-8"))

        elif node.type == "comment":
            result.comments.append(node.text.decode("utf-8"))

        for child in node.children:
            self._traverse(child, code_bytes, result, parent_class=parent_class)
