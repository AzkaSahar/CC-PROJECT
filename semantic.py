from errors import SemanticError

# ------------------------------
class Symbol:
    def __init__(self, name, token_type="ID", decl_line=None, scope=None):
        self.name = name
        self.token_type = token_type
        self.decl_line = decl_line
        self.scope = scope
        self.usage_lines = []
        self.data_type = None
        self.kind = None

    def to_row(self):
        return {
            "Lexeme": self.name,
            "Token Type": self.token_type,
            "Kind": self.kind,
            "Scope": self.scope,
            "Declaration Line": self.decl_line,
            "Usage Lines": ", ".join(map(str, self.usage_lines)),
        }

# ------------------------------
class Scope:
    def __init__(self, name, parent=None):
        self.name = name
        self.parent = parent
        self.symbols = {}

    def define(self, symbol):
        if symbol.name in self.symbols:
            raise SemanticError(
                f"Redeclaration of '{symbol.name}' in scope '{self.name}'",
                symbol.decl_line,
            )
        symbol.scope = self.name
        self.symbols[symbol.name] = symbol

    def resolve(self, name):
        if name in self.symbols:
            return self.symbols[name]
        if self.parent:
            return self.parent.resolve(name)
        return None

# ------------------------------
class SemanticAnalyzer:
    def __init__(self, ast, lexer_symbol_table):
        self.ast = ast
        self.errors = []

        self.global_scope = Scope("global")
        self.current_scope = self.global_scope

        self.all_symbols = []
        self.scope_counter = 0

        # 🔹 lexer usage map
        self.lexer_usage = {
            entry["lexeme"]: entry.get("usage_lines", [])
            for entry in lexer_symbol_table
        }

    # ------------------------------
    def analyze(self):
        self.visit(self.ast)
        if self.errors:
            raise SemanticError("\n".join(self.errors))
        return self.get_symbol_table()

    # ------------------------------
    def visit(self, node):
        method = f"visit_{node.name}"
        visitor = getattr(self, method, self.generic_visit)
        return visitor(node)

    def generic_visit(self, node):
        for child in getattr(node, "children", []):
            self.visit(child)

    # ------------------------------
    def visit_Program(self, node):
        for stmt in node.children:
            self.visit(stmt)

    def visit_StmtList(self, node):
        for stmt in node.children:
            self.visit(stmt)

    def visit_Block(self, node):
        self.scope_counter += 1
        self.current_scope = Scope(f"block#{self.scope_counter}", self.current_scope)
        for stmt in node.children:
            self.visit(stmt)
        self.current_scope = self.current_scope.parent

    # ------------------------------
    def visit_LetStmt(self, node):
        var = node.children[0]
        expr = node.children[1]

        dtype = self.visit(expr)

        symbol = Symbol(name=var.value, decl_line=var.line)
        symbol.kind = "variable"
        symbol.data_type = dtype
        symbol.usage_lines = self.lexer_usage.get(var.value, [])

        try:
            self.current_scope.define(symbol)
            self.all_symbols.append(symbol)
        except SemanticError as e:
            self.errors.append(str(e))

    def visit_AssignStmt(self, node):
        var_node = node.children[0]  # Can be Var or Var+Field
        expr_node = node.children[1]

        dtype = self.visit(expr_node)

        # Check if it's a struct field assignment
        if any(c.name == "Field" for c in getattr(var_node, "children", [])):
            field_name = var_node.children[0].value  # e.g., 'p'
            field_child = next(c for c in var_node.children if c.name == "Field")
            field_id = field_child.value  # e.g., 'a'

            # Resolve the struct variable
            struct_symbol = self.current_scope.resolve(field_name)
            if not struct_symbol:
                self.errors.append(f"Undeclared variable '{field_name}' at line {var_node.line}")
                return

            # For now, assume all struct fields are number
            field_type = "number"

            if dtype != field_type:
                self.errors.append(
                    f"Type mismatch for field '{field_name}.{field_id}' at line {var_node.line}"
                )
        else:
            # Normal variable
            symbol = self.current_scope.resolve(var_node.value)
            if not symbol:
                self.errors.append(f"Undeclared identifier '{var_node.value}' at line {var_node.line}")
                return

            if symbol.data_type != dtype:
                self.errors.append(f"Type mismatch for '{var_node.value}'")


    def visit_Var(self, node):
        # If node has a Field, resolve struct field
        if any(c.name == "Field" for c in getattr(node, "children", [])):
            struct_name = node.value
            field_node = next(c for c in node.children if c.name == "Field")
            field_name = field_node.value

            struct_symbol = self.current_scope.resolve(struct_name)
            if not struct_symbol:
                self.errors.append(f"Undeclared variable '{struct_name}' at line {node.line}")
                return None

            # For simplicity, assume all struct fields are number
            return "number"
        else:
            # Normal variable
            symbol = self.current_scope.resolve(node.value)
            if not symbol:
                self.errors.append(f"Undeclared variable '{node.value}' at line {node.line}")
                return None
            return symbol.data_type

    def visit_Number(self, node):
        return "number"

    def visit_BinaryOp(self, node):
        self.visit(node.children[0])
        self.visit(node.children[1])
        return "number"

    def visit_UnaryOp(self, node):
        # Unary minus preserves operand type
        dtype = self.visit(node.children[0])
        return dtype

    # IF / ELSE
    def visit_IfStmt(self, node):
        cond_node = node.children[0]
        then_node = node.children[1]
        self.visit(cond_node)

        self.scope_counter += 1
        self.current_scope = Scope(f"if#{self.scope_counter}", self.current_scope)
        self.visit(then_node)
        self.current_scope = self.current_scope.parent

        # else clause is optional
        if len(node.children) > 2:
            else_node = node.children[2]
            self.scope_counter += 1
            self.current_scope = Scope(f"else#{self.scope_counter}", self.current_scope)
            self.visit(else_node)
            self.current_scope = self.current_scope.parent

    # ------------------------------
    # LOOP
    def visit_LoopStmt(self, node):
        body_node = node.children[0]
        cond_node = node.children[1]

        self.scope_counter += 1
        self.current_scope = Scope(f"loop#{self.scope_counter}", self.current_scope)
        self.visit(body_node)
        self.current_scope = self.current_scope.parent

        self.visit(cond_node)

    # ------------------------------
    # EMIT
    def visit_EmitStmt(self, node):
        self.visit(node.children[0])

    # ------------------------------
    # STRUCT
    def visit_StructDecl(self, node):
        struct_name = node.children[0].value
        struct_symbol = Symbol(name=struct_name, decl_line=node.children[0].line)
        struct_symbol.kind = "struct"
        struct_symbol.data_type = None
        struct_symbol.usage_lines = self.lexer_usage.get(struct_name, [])

        try:
            self.current_scope.define(struct_symbol)
            self.all_symbols.append(struct_symbol)
        except SemanticError as e:
            self.errors.append(str(e))

        # Fields
        fields_node = node.children[1]
        for field in fields_node.children:
            field_name = field.children[0].value
            field_symbol = Symbol(name=field_name, decl_line=field.children[0].line)
            field_symbol.kind = "field"
            field_symbol.data_type = "number"
            field_symbol.usage_lines = self.lexer_usage.get(field_name, [])
            try:
                self.current_scope.define(field_symbol)
                self.all_symbols.append(field_symbol)
            except SemanticError as e:
                self.errors.append(str(e))

    # PATTERN
    def visit_PatternDecl(self, node):
        self.scope_counter += 1
        pattern_scope = Scope(f"pattern#{self.scope_counter}", self.current_scope)
        self.current_scope = pattern_scope

        # Name / Params / Body
        name_node = node.children[0]
        params_node = node.children[1]
        body_node = node.children[2]

        # Define parameters
        for param in getattr(params_node, "children", []):
            sym = Symbol(name=param.value, decl_line=param.line)
            sym.kind = "parameter"
            type_node = next((c for c in getattr(param, "children", []) if c.name == "Type"), None)
            sym.data_type = type_node.value if type_node else None
            try:
                self.current_scope.define(sym)
                self.all_symbols.append(sym)
            except SemanticError as e:
                self.errors.append(str(e))

        # Visit body
        self.visit(body_node)
        self.current_scope = self.current_scope.parent


    # ------------------------------
    # CONDITIONS
    def visit_Comparison(self, node):
        self.visit(node.children[0])
        self.visit(node.children[1])
        return "number"

    def visit_LogicOp(self, node):
        for child in node.children:
            self.visit(child)
        return "number"

    # ------------------------------
    def get_symbol_table(self):
        return [sym.to_row() for sym in self.all_symbols]
