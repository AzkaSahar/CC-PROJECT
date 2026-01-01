from errors import SyntaxError
from ast_nodes import Node


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.current_token = tokens[0]

    # -------------------------
    # Utility
    # -------------------------
    def advance(self):
        self.pos += 1
        if self.pos < len(self.tokens):
            self.current_token = self.tokens[self.pos]

    def eat(self, token_type, value=None):
        if self.current_token.type == token_type:
            if value is None or self.current_token.value == value:
                tok = self.current_token
                self.advance()
                return tok
        expected = value if value else token_type
        raise SyntaxError(
            f"Expected {expected}, found {self.current_token.value}",
            self.current_token.line
        )

    # -------------------------
    # program → stmt_list EOF
    # -------------------------
    def program(self):
        root = Node("Program", line=self.current_token.line)
        root.add(self.stmt_list())
        self.eat("EOF")
        return root

    # -------------------------
    # stmt_list → stmt stmt_list | ε
    # -------------------------
    def stmt_list(self):
        node = Node("StmtList", line=self.current_token.line)
        while self.current_token.type in ("KEYWORD", "ID"):
            node.add(self.stmt())
        return node

    # -------------------------
    # stmt dispatcher
    # -------------------------
    def stmt(self):
        if self.current_token.value == "struct":
            return self.struct_stmt()
        elif self.current_token.value == "pattern":
            return self.pattern_stmt()
        elif self.current_token.value == "let":
            return self.let_stmt()
        elif self.current_token.value == "loop":
            return self.loop_stmt()
        elif self.current_token.value == "if":
            return self.if_stmt()
        elif self.current_token.value == "emit":
            return self.emit_stmt()
        elif self.current_token.type == "ID":
            return self.assign_stmt()
        else:
            raise SyntaxError(
                f"Invalid statement {self.current_token.value}",
                self.current_token.line
            )

    # -------------------------
    # struct
    # -------------------------
    def struct_stmt(self):
        node = Node("StructDecl", line=self.current_token.line)
        self.eat("KEYWORD", "struct")
        id_tok = self.eat("ID")
        node.add(Node("Name", value=id_tok.value, line=id_tok.line))
        self.eat("SEPARATOR", "{")
        node.add(self.struct_field_list())
        self.eat("SEPARATOR", "}")
        return node

    def struct_field_list(self):
        node = Node("FieldList", line=self.current_token.line)
        while self.current_token.type == "ID":
            node.add(self.struct_field())
        return node

    def struct_field(self):
        node = Node("Field", line=self.current_token.line)
        id_tok = self.eat("ID")
        node.add(Node("Name", value=id_tok.value, line=id_tok.line))
        self.eat("SEPARATOR", ":")
        self.eat("KEYWORD", "number")
        node.add(Node("Type", value="number", line=self.current_token.line))
        self.eat("SEPARATOR", ";")
        return node

    # -------------------------
    # pattern
    # -------------------------
    def pattern_stmt(self):
        node = Node("PatternDecl", line=self.current_token.line)
        self.eat("KEYWORD", "pattern")
        id_tok = self.eat("ID")
        node.add(Node("Name", value=id_tok.value, line=id_tok.line))
        self.eat("SEPARATOR", "(")
        node.add(self.param_list())
        self.eat("SEPARATOR", ")")
        self.eat("SEPARATOR", "{")
        node.add(self.stmt_list())
        self.eat("SEPARATOR", "}")
        return node

    def param_list(self):
        node = Node("Params", line=self.current_token.line)

        while self.current_token.type == "ID":
            first_id = self.eat("ID")

            # Lookahead: ID ID → typed param (e.g., Pair p)
            if self.current_token.type == "ID":
                second_id = self.eat("ID")

                param_node = Node("Param", value=second_id.value, line=second_id.line)
                param_node.add(Node("Type", value=first_id.value, line=first_id.line))

            else:
                # Default type = number
                param_node = Node("Param", value=first_id.value, line=first_id.line)
                param_node.add(Node("Type", value="number", line=first_id.line))

            node.add(param_node)

            if self.current_token.value == ",":
                self.eat("SEPARATOR", ",")
            else:
                break

        return node

    # let
    def let_stmt(self):
        node = Node("LetStmt", line=self.current_token.line)
        self.eat("KEYWORD", "let")
        id_tok = self.eat("ID")
        node.add(Node("Var", value=id_tok.value, line=id_tok.line))
        self.eat("ASSIGN", "=")
        node.add(self.expr())
        self.eat("SEPARATOR", ";")
        return node

    # -------------------------
    # assignment
    # -------------------------
    def assign_stmt(self):
        node = Node("AssignStmt", line=self.current_token.line)

        # Parse the variable or struct field
        var_tok = self.eat("ID")
        var = Node("Var", value=var_tok.value, line=var_tok.line)

        # Check for struct field
        if self.current_token.value == ".":
            self.eat("SEPARATOR", ".")
            field_tok = self.eat("ID")
            var.add(Node("Field", value=field_tok.value, line=field_tok.line))

        node.add(var)

        # Eat the '=' before parsing RHS
        self.eat("ASSIGN", "=")
        node.add(self.expr())  # parse the RHS expression
        self.eat("SEPARATOR", ";")
        return node

    # -------------------------
    # emit
    # -------------------------
    def emit_stmt(self):
        node = Node("EmitStmt", line=self.current_token.line)
        self.eat("KEYWORD", "emit")
        node.add(self.expr())
        self.eat("SEPARATOR", ";")
        return node

    # -------------------------
    # loop
    # -------------------------
    def loop_stmt(self):
        node = Node("LoopStmt", line=self.current_token.line)
        self.eat("KEYWORD", "loop")
        self.eat("SEPARATOR", "{")
        node.add(self.stmt_list())
        self.eat("SEPARATOR", "}")
        self.eat("KEYWORD", "until")
        node.add(self.cond_expr())
        self.eat("SEPARATOR", ";")
        return node

    # -------------------------
    # if
    # -------------------------
    def if_stmt(self):
        node = Node("IfStmt", line=self.current_token.line)
        self.eat("KEYWORD", "if")
        self.eat("SEPARATOR", "(")
        node.add(self.cond_expr())
        self.eat("SEPARATOR", ")")
        self.eat("SEPARATOR", "{")
        node.add(self.stmt_list())
        self.eat("SEPARATOR", "}")
        if self.current_token.value == "else":
            self.eat("KEYWORD", "else")
            self.eat("SEPARATOR", "{")
            node.add(self.stmt_list())
            self.eat("SEPARATOR", "}")
        return node

    # -------------------------
    # expressions
    # -------------------------
    def expr(self):
        node = self.term()
        while self.current_token.type == "ARITH_OP" and self.current_token.value in ("+", "-"):
            op_tok = self.current_token
            self.advance()
            right = self.term()
            parent = Node("BinaryOp", value=op_tok.value, line=op_tok.line)
            parent.add(node)
            parent.add(right)
            node = parent
        return node

    def term(self):
        node = self.factor()
        while self.current_token.type == "ARITH_OP" and self.current_token.value in ("*", "/"):
            op_tok = self.current_token
            self.advance()
            right = self.factor()
            parent = Node("BinaryOp", value=op_tok.value, line=op_tok.line)
            parent.add(node)
            parent.add(right)
            node = parent
        return node

    def factor(self):
        # Unary minus support
        if self.current_token.type == "ARITH_OP" and self.current_token.value == "-":
            op_tok = self.current_token
            self.advance()
            child = self.factor()
            node = Node("UnaryOp", value="-", line=op_tok.line)
            node.add(child)
            return node

        if self.current_token.type == "NUMBER":
            tok = self.eat("NUMBER")
            return Node("Number", value=tok.value, line=tok.line)

        elif self.current_token.type == "ID":
            tok = self.eat("ID")
            node = Node("Var", value=tok.value, line=tok.line)
            if self.current_token.value == ".":  # struct field access
                self.eat("SEPARATOR", ".")
                field_tok = self.eat("ID")
                node.add(Node("Field", value=field_tok.value, line=field_tok.line))
            return node

        elif self.current_token.value == "(":
            self.eat("SEPARATOR", "(")
            node = self.expr()
            self.eat("SEPARATOR", ")")
            return node

        else:
            raise SyntaxError(
                f"Invalid factor {self.current_token.value}",
                self.current_token.line
            )


    # conditions
    def cond_expr(self):
        return self.cond_or()

    def cond_or(self):
        node = self.cond_and()
        while self.current_token.value == "or":
            op_tok = self.eat("LOGIC_OP", "or")
            right = self.cond_and()
            parent = Node("LogicOp", value="or", line=op_tok.line)
            parent.add(node)
            parent.add(right)
            node = parent
        return node

    def cond_and(self):
        node = self.cond_not()
        while self.current_token.value == "and":
            op_tok = self.eat("LOGIC_OP", "and")
            right = self.cond_not()
            parent = Node("LogicOp", value="and", line=op_tok.line)
            parent.add(node)
            parent.add(right)
            node = parent
        return node

    def cond_not(self):
        if self.current_token.value == "not":
            op_tok = self.eat("LOGIC_OP", "not")
            child = self.cond_not()
            node = Node("LogicOp", value="not", line=op_tok.line)
            node.add(child)
            return node
        else:
            return self.cond_base()

    def cond_base(self):
        if self.current_token.value == "(":
            self.eat("SEPARATOR", "(")
            node = self.cond_expr()
            self.eat("SEPARATOR", ")")
            return node
        else:
            return self.comparison_expr()

    def comparison_expr(self):
        left = self.expr()
        if self.current_token.type == "COMP_OP":
            op_tok = self.current_token
            self.advance()
            right = self.expr()
            node = Node("Comparison", value=op_tok.value, line=op_tok.line)
            node.add(left)
            node.add(right)
            return node
        else:
            return left
