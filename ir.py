# ir.py
from ast_nodes import Node

class IRGenerator:
    def __init__(self, ast):
        self.ast = ast
        self.code = []
        self.temp_count = 0
        self.label_count = 0

    def new_temp(self):
        self.temp_count += 1
        return f"t{self.temp_count}"

    def new_label(self):
        self.label_count += 1
        return f"L{self.label_count}"

    def generate(self):
        self.visit(self.ast)
        return self.code

    # -----------------
    # Generic visitor
    # -----------------
    def visit(self, node):
        method = f"visit_{node.name}"
        visitor = getattr(self, method, self.generic_visit)
        return visitor(node)

    def generic_visit(self, node):
        for child in node.children:
            self.visit(child)

    # -----------------
    # Statements
    # -----------------
    def visit_Program(self, node):
        for stmt in node.children:
            self.visit(stmt)

    def visit_StmtList(self, node):
        for stmt in node.children:
            self.visit(stmt)

    def visit_LetStmt(self, node):
        var = node.children[0].value
        expr_temp = self.visit(node.children[1])
        self.code.append(f"{var} = {expr_temp}")

    def visit_AssignStmt(self, node):
        var_node = node.children[0]
        expr_temp = self.visit(node.children[1])
        if var_node.children:  # struct field
            field = var_node.children[0].value
            self.code.append(f"{var_node.value}.{field} = {expr_temp}")
        else:
            self.code.append(f"{var_node.value} = {expr_temp}")

    def visit_EmitStmt(self, node):
        expr_temp = self.visit(node.children[0])
        self.code.append(f"emit {expr_temp}")

    def visit_Block(self, node):
        for stmt in node.children:
            self.visit(stmt)

    # -----------------
    # If / Else
    # -----------------
    def visit_IfStmt(self, node):
        cond = self.visit(node.children[0])
        then_block = node.children[1]
        else_block = node.children[2] if len(node.children) > 2 else None

        L_else = self.new_label()
        L_end = self.new_label()

        self.code.append(f"if {cond} == 0 goto {L_else}")
        self.visit(then_block)
        self.code.append(f"goto {L_end}")
        self.code.append(f"{L_else}:")
        if else_block:
            self.visit(else_block)
        self.code.append(f"{L_end}:")

    # -----------------
    # Loops
    # -----------------
    def visit_LoopStmt(self, node):
        start_label = self.new_label()
        end_label = self.new_label()

        self.code.append(f"{start_label}:")
        self.visit(node.children[0])  # loop body
        cond_temp = self.visit(node.children[1])
        self.code.append(f"if {cond_temp} == 0 goto {start_label}")
        self.code.append(f"{end_label}:")

    # -----------------
    # Patterns
    # -----------------
    def visit_PatternDecl(self, node):
        # pattern name and params
        pattern_name = node.children[0].value
        params = [param.value for param in node.children[1].children]
        self.code.append(f"# pattern {pattern_name}({', '.join(params)}) start")
        # treat pattern body as a new scope
        self.visit(node.children[2])
        self.code.append(f"# pattern {pattern_name} end")

    # -----------------
    # Structs
    # -----------------
    def visit_StructDecl(self, node):
        struct_name = node.children[0].value
        self.code.append(f"# struct {struct_name} start")
        for field in node.children[1].children:
            field_name = field.children[0].value
            field_type = field.children[1].value
            self.code.append(f"# field {field_name}: {field_type}")
        self.code.append(f"# struct {struct_name} end")

    # -----------------
    # Expressions
    # -----------------
    def visit_Number(self, node):
        t = self.new_temp()
        self.code.append(f"{t} = {node.value}")
        return t

    def visit_Var(self, node):
        t = self.new_temp()
        if node.children:  # struct field
            field = node.children[0].value
            self.code.append(f"{t} = {node.value}.{field}")
        else:
            self.code.append(f"{t} = {node.value}")
        return t

    def visit_BinaryOp(self, node):
        left = self.visit(node.children[0])
        right = self.visit(node.children[1])
        t = self.new_temp()
        self.code.append(f"{t} = {left} {node.value} {right}")
        return t

    # -----------------
    # Comparison / Logical
    # -----------------
    def visit_Comparison(self, node):
        left = self.visit(node.children[0])
        right = self.visit(node.children[1])
        t = self.new_temp()
        self.code.append(f"{t} = {left} {node.value} {right}")
        return t

    def visit_LogicOp(self, node):
        if node.value == "not":
            child_temp = self.visit(node.children[0])
            t = self.new_temp()
            self.code.append(f"{t} = ! {child_temp}")
            return t
        else:
            left = self.visit(node.children[0])
            right = self.visit(node.children[1])
            t = self.new_temp()
            op = "&&" if node.value == "and" else "||"
            self.code.append(f"{t} = {left} {op} {right}")
            return t
    
    def visit_UnaryOp(self, node):
        operand = self.visit(node.children[0])
        t = self.new_temp()

        if node.value == "-":
            self.code.append(f"{t} = - {operand}")
        else:
            raise Exception(f"Unsupported unary operator {node.value}")

        return t
