# compiler_streamlit.py
# Single-file compiler demo (Streamlit UI) that shows all 6 phases.
# Usage: streamlit run compiler_streamlit.py

import re
from collections import namedtuple
from dataclasses import dataclass, field
from typing import List, Tuple, Dict, Any, Optional
import streamlit as st

# -------------------
# Token / Lexer
# -------------------
Token = namedtuple("Token", ["type", "lexeme", "line", "col"])

TOKEN_SPEC = [
    ("COMMENT",    r"//.*"),
    ("NUMBER",     r"[0-9]+"),
    ("KEYWORD",    r"\b(pattern|struct|let|loop|until|if|else|emit|and|or|not|number)\b"),
    ("ID",         r"[A-Za-z_][A-Za-z0-9_]*"),
    ("OP",         r"==|!=|<=|>=|\+|-|\*|/|<|>|="),
    ("SEMI",       r";"),
    ("COMMA",      r","),
    ("LPAREN",     r"\("),
    ("RPAREN",     r"\)"),
    ("LBRACE",     r"\{"),
    ("RBRACE",     r"\}"),
    ("COLON",      r":"),
    ("DOT",        r"\."),
    ("WS",         r"[ \t\r\n]+"),
    ("MISMATCH",   r"."),
]
master_re = re.compile("|".join("(?P<%s>%s)" % pair for pair in TOKEN_SPEC))

class LexicalError(Exception):
    def __init__(self, msg, line, col):
        super().__init__(msg)
        self.line = line
        self.col = col

def lex(source: str) -> List[Token]:
    tokens = []
    line = 1
    col = 1
    for mo in master_re.finditer(source):
        kind = mo.lastgroup
        value = mo.group()
        if kind == "WS":
            # update line and col
            lines = value.count("\n")
            if lines:
                line += lines
                col = 1 + len(value.rsplit("\n", 1)[-1])
            else:
                col += len(value)
            continue
        if kind == "COMMENT":
            line += value.count("\n")
            col = 1
            continue
        if kind == "MISMATCH":
            raise LexicalError(f"Invalid token: {value!r}", line, col)
        if kind == "KEYWORD":
            ttype = value
        else:
            ttype = kind
        tokens.append(Token(ttype, value, line, col))
        col += len(value)
    tokens.append(Token("EOF", "EOF", line, col))
    return tokens

# -------------------
# AST nodes
# -------------------
@dataclass
class AST:
    node_type: str
    children: List[Any] = field(default_factory=list)
    value: Any = None
    pos: Tuple[int,int] = (0,0)

    def pretty(self, indent=0) -> str:
        s = "  " * indent + f"{self.node_type}"
        if self.value is not None:
            s += f": {self.value}"
        s += f"  @{self.pos}\n"
        for c in self.children:
            if isinstance(c, AST):
                s += c.pretty(indent+1)
            else:
                s += "  " * (indent+1) + repr(c) + "\n"
        return s

# -------------------
# Parser (recursive descent LL(1) left-factored)
# -------------------
class SyntaxErrorEx(Exception):
    def __init__(self, msg, token):
        super().__init__(msg)
        self.token = token

class Parser:
    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0
        self.cur = tokens[0]

    def advance(self):
        self.pos += 1
        if self.pos < len(self.tokens):
            self.cur = self.tokens[self.pos]
        return self.cur

    def match(self, *types):
        # allow matching by token.type or token.lexeme (for keywords/operators)
        for t in types:
            if self.cur.type == t or self.cur.lexeme == t:
                tok = self.cur
                self.advance()
                return tok
        expected = " or ".join(types)
        raise SyntaxErrorEx(f"Expected {expected} but found {self.cur.type}/{self.cur.lexeme}", self.cur)

    def parse(self) -> AST:
        prog = self.parse_stmt_list()
        self.match("EOF")
        return AST("Program",[prog], pos=(1,1))

    def parse_stmt_list(self) -> AST:
        children = []
        while self.cur.type != "EOF" and self.cur.type != "RBRACE":
            children.append(self.parse_stmt())
        return AST("StmtList", children)

    def parse_stmt(self) -> AST:
        if self.cur.lexeme == "pattern":
            return self.parse_pattern_stmt()
        if self.cur.lexeme == "struct":
            return self.parse_struct_stmt()
        if self.cur.lexeme == "let":
            return self.parse_let_stmt()
        if self.cur.lexeme == "loop":
            return self.parse_loop_stmt()
        if self.cur.lexeme == "if":
            return self.parse_if_stmt()
        if self.cur.lexeme == "emit":
            return self.parse_emit_stmt()
        if self.cur.type == "ID":
            return self.parse_assign_stmt()
        raise SyntaxErrorEx("Unknown statement start", self.cur)

    def parse_pattern_stmt(self) -> AST:
        p = self.match("pattern")
        idtok = self.match("ID")
        self.match("LPAREN")
        params = []
        if self.cur.type == "ID":
            while True:
                idt = self.match("ID")
                params.append(idt.lexeme)
                if self.cur.type == "COMMA":
                    self.match("COMMA"); continue
                break
        self.match("RPAREN")
        self.match("LBRACE")
        body = self.parse_stmt_list()
        self.match("RBRACE")
        return AST("Pattern", [AST("Params", value=params)], value=idtok.lexeme, pos=(p.line,p.col))

    def parse_struct_stmt(self) -> AST:
        p = self.match("struct")
        idtok = self.match("ID")
        self.match("LBRACE")
        fields = []
        while self.cur.type != "RBRACE":
            fid = self.match("ID")
            self.match("COLON")
            t = self.match("ID")
            if t.lexeme != "number":
                raise SyntaxErrorEx("Unknown type (only 'number' allowed)", t)
            self.match("SEMI")
            fields.append((fid.lexeme, t.lexeme))
        self.match("RBRACE")
        return AST("StructDecl", [], value=(idtok.lexeme, fields), pos=(p.line,p.col))

    def parse_let_stmt(self) -> AST:
        p = self.match("let")
        idtok = self.match("ID")
        self.match("=")
        expr = self.parse_expr()
        self.match("SEMI")
        return AST("Let", [expr], value=idtok.lexeme, pos=(p.line,p.col))

    def parse_assign_stmt(self) -> AST:
        idtok = self.match("ID")
        if self.cur.type == "DOT":
            self.match("DOT")
            fid = self.match("ID")
            self.match("=")
            expr = self.parse_expr()
            self.match("SEMI")
            return AST("FieldAssign", [expr], value=(idtok.lexeme, fid.lexeme), pos=(idtok.line,idtok.col))
        else:
            self.match("=")
            expr = self.parse_expr()
            self.match("SEMI")
            return AST("Assign", [expr], value=idtok.lexeme, pos=(idtok.line,idtok.col))

    def parse_loop_stmt(self) -> AST:
        p = self.match("loop")
        self.match("LBRACE")
        body = self.parse_stmt_list()
        self.match("RBRACE")
        self.match("until")
        cond = self.parse_cond_expr()
        self.match("SEMI")
        return AST("Loop", [body, cond], pos=(p.line,p.col))

    def parse_if_stmt(self) -> AST:
        p = self.match("if")
        self.match("LPAREN")
        cond = self.parse_cond_expr()
        self.match("RPAREN")
        self.match("LBRACE")
        then = self.parse_stmt_list()
        self.match("RBRACE")
        if self.cur.lexeme == "else":
            self.match("else")
            self.match("LBRACE")
            els = self.parse_stmt_list()
            self.match("RBRACE")
        else:
            els = AST("Empty")
        return AST("If", [cond, then, els], pos=(p.line,p.col))

    def parse_emit_stmt(self) -> AST:
        p = self.match("emit")
        expr = self.parse_expr()
        self.match("SEMI")
        return AST("Emit", [expr], pos=(p.line,p.col))

    def parse_expr(self) -> AST:
        t = self.parse_term()
        while self.cur.lexeme in ("+","-"):
            op = self.match("+","-")
            right = self.parse_term()
            t = AST("BinOp",[t,right], value=op.lexeme, pos=(op.line,op.col))
        return t

    def parse_term(self) -> AST:
        f = self.parse_factor()
        while self.cur.lexeme in ("*","/"):
            op = self.match("*","/")
            right = self.parse_factor()
            f = AST("BinOp",[f,right], value=op.lexeme, pos=(op.line,op.col))
        return f

    def parse_factor(self) -> AST:
        if self.cur.type == "NUMBER":
            tok = self.match("NUMBER")
            return AST("Number", [], value=int(tok.lexeme), pos=(tok.line,tok.col))
        if self.cur.type == "ID":
            idtok = self.match("ID")
            if self.cur.type == "DOT":
                self.match("DOT")
                fid = self.match("ID")
                return AST("FieldAccess", [], value=(idtok.lexeme, fid.lexeme), pos=(idtok.line,idtok.col))
            return AST("Var", [], value=idtok.lexeme, pos=(idtok.line,idtok.col))
        if self.cur.type == "LPAREN":
            self.match("LPAREN")
            e = self.parse_expr()
            self.match("RPAREN")
            return e
        raise SyntaxErrorEx("Unexpected factor", self.cur)

    # logical/comparison
    def parse_cond_expr(self) -> AST:
        node = self.parse_cond_and()
        while self.cur.lexeme == "or":
            self.match("or")
            right = self.parse_cond_and()
            node = AST("LogicOr",[node,right])
        return node

    def parse_cond_and(self) -> AST:
        node = self.parse_cond_not()
        while self.cur.lexeme == "and":
            self.match("and")
            right = self.parse_cond_not()
            node = AST("LogicAnd",[node,right])
        return node

    def parse_cond_not(self) -> AST:
        if self.cur.lexeme == "not":
            self.match("not")
            n = self.parse_cond_not()
            return AST("LogicNot",[n])
        return self.parse_cond_base()

    def parse_cond_base(self) -> AST:
        if self.cur.type == "LPAREN":
            self.match("LPAREN")
            e = self.parse_cond_expr()
            self.match("RPAREN")
            return e
        left = self.parse_expr()
        if self.cur.lexeme in ("==","!=","<",">","<=",">="):
            op = self.match("==","!=","<",">","<=",">=")
            right = self.parse_expr()
            return AST("Compare", [left, right], value=op.lexeme)
        raise SyntaxErrorEx("Expected comparison expression", self.cur)

# -------------------
# Semantic analysis and symbol table
# -------------------
class SemanticError(Exception):
    def __init__(self, msg, node=None):
        super().__init__(msg)
        self.node = node

class SymbolTable:
    def __init__(self):
        self.vars: Dict[str, str] = {}       # var -> type (only 'number' or struct name)
        self.structs: Dict[str, Dict[str,str]] = {}  # struct -> {field: type}
        self.decls: Dict[str, Tuple[int,int]] = {}  # var -> (line,col)

    def declare_var(self, name: str, typ: str, pos=None):
        if name in self.vars:
            raise SemanticError(f"Redeclaration of variable '{name}'", pos)
        self.vars[name] = typ
        if pos:
            self.decls[name] = pos

    def set_var(self, name: str, typ: str, pos=None):
        if name not in self.vars:
            raise SemanticError(f"Undeclared variable '{name}'", pos)
        self.vars[name] = typ

    def declare_struct(self, name: str, fields: List[Tuple[str,str]], pos=None):
        if name in self.structs:
            raise SemanticError(f"Redeclaration of struct '{name}'", pos)
        self.structs[name] = {f:t for f,t in fields}

    def lookup_var(self, name: str) -> Optional[str]:
        return self.vars.get(name)

    def lookup_field(self, structname: str, field: str) -> Optional[str]:
        s = self.structs.get(structname)
        if s is None:
            return None
        return s.get(field)

def type_of_expr(ast: AST, sym: SymbolTable) -> str:
    if ast.node_type == "Number":
        return "number"
    if ast.node_type == "Var":
        t = sym.lookup_var(ast.value)
        if t is None:
            raise SemanticError(f"Undeclared variable '{ast.value}'", ast)
        return t
    if ast.node_type == "FieldAccess":
        var, fld = ast.value
        t = sym.lookup_var(var)
        if t is None:
            raise SemanticError(f"Undeclared variable '{var}'", ast)
        ftype = sym.lookup_field(t, fld)
        if ftype is None:
            raise SemanticError(f"Struct '{t}' has no field '{fld}'", ast)
        return ftype
    if ast.node_type == "BinOp":
        lt = type_of_expr(ast.children[0], sym)
        rt = type_of_expr(ast.children[1], sym)
        if lt != "number" or rt != "number":
            raise SemanticError("Binary ops only valid on numbers", ast)
        return "number"
    if ast.node_type == "Compare":
        # comparisons expect numbers, produce boolean but we represent as number (1/0)
        lt = type_of_expr(ast.children[0], sym)
        rt = type_of_expr(ast.children[1], sym)
        if lt != "number" or rt != "number":
            raise SemanticError("Comparison operands must be numbers", ast)
        return "number"
    if ast.node_type in ("LogicAnd","LogicOr","LogicNot"):
        # recursively ensure operands are boolean-like; we treat booleans as numbers (0/1)
        if ast.node_type == "LogicNot":
            t = type_of_expr(ast.children[0], sym)
            if t != "number":
                raise SemanticError("not operand must be boolean/number", ast)
            return "number"
        t1 = type_of_expr(ast.children[0], sym)
        t2 = type_of_expr(ast.children[1], sym)
        if t1 != "number" or t2 != "number":
            raise SemanticError("logical operands must be boolean/number", ast)
        return "number"
    raise SemanticError("Unknown expr type", ast)

def semantic_check(ast: AST, sym: SymbolTable, errors: List[str]):
    if ast.node_type == "Program":
        semantic_check(ast.children[0], sym, errors)
    elif ast.node_type == "StmtList":
        for c in ast.children:
            semantic_check(c, sym, errors)
    elif ast.node_type == "Let":
        name = ast.value
        try:
            t = type_of_expr(ast.children[0], sym)
            sym.declare_var(name, t, ast.pos)
        except SemanticError as e:
            errors.append(str(e))
    elif ast.node_type == "Assign":
        name = ast.value
        try:
            if sym.lookup_var(name) is None:
                raise SemanticError(f"Assign to undeclared variable '{name}'", ast)
            rt = type_of_expr(ast.children[0], sym)
            if sym.lookup_var(name) != rt:
                errors.append(f"Type mismatch on assign to '{name}': {sym.lookup_var(name)} vs {rt}")
        except SemanticError as e:
            errors.append(str(e))
    elif ast.node_type == "FieldAssign":
        varname, field = ast.value
        try:
            vart = sym.lookup_var(varname)
            if vart is None:
                raise SemanticError(f"Assign to undeclared var '{varname}'", ast)
            ftype = sym.lookup_field(vart, field)
            if ftype is None:
                raise SemanticError(f"Struct '{vart}' has no field '{field}'", ast)
            rt = type_of_expr(ast.children[0], sym)
            if ftype != rt:
                errors.append(f"Type mismatch assigning to {varname}.{field}: {ftype} vs {rt}")
        except SemanticError as e:
            errors.append(str(e))
    elif ast.node_type == "StructDecl":
        name, fields = ast.value
        try:
            sym.declare_struct(name, fields, ast.pos)
        except SemanticError as e:
            errors.append(str(e))
    elif ast.node_type == "Emit":
        try:
            type_of_expr(ast.children[0], sym)
        except SemanticError as e:
            errors.append(str(e))
    elif ast.node_type == "Loop":
        try:
            type_of_expr(ast.children[1], sym)
        except SemanticError as e:
            errors.append(str(e))
        semantic_check(ast.children[0], sym, errors)
    elif ast.node_type == "If":
        try:
            type_of_expr(ast.children[0], sym)
        except SemanticError as e:
            errors.append(str(e))
        semantic_check(ast.children[1], sym, errors)
        semantic_check(ast.children[2], sym, errors)
    else:
        for c in ast.children:
            if isinstance(c, AST):
                semantic_check(c, sym, errors)

# -------------------
# IR (TAC) generation
# -------------------
class TACInstr:
    def __init__(self, op, a=None, b=None, c=None):
        self.op = op
        self.a = a
        self.b = b
        self.c = c
    def __repr__(self):
        if self.op == "label": return f"{self.a}:"
        if self.op == "goto": return f"goto {self.a}"
        if self.op == "if_goto": return f"if {self.a} goto {self.b}"
        if self.op == "emit": return f"emit {self.a}"
        if self.op == "assign": return f"{self.a} = {self.b}"
        if self.op == "binop": return f"{self.a} = {self.c[0]}"
        return f"{self.op} {self.a} {self.b} {self.c}"

class IRGen:
    def __init__(self):
        self.temp_count = 0
        self.label_count = 0
        self.code: List[TACInstr] = []

    def new_temp(self):
        self.temp_count += 1
        return f"t{self.temp_count}"

    def new_label(self):
        self.label_count += 1
        return f"L{self.label_count}"

    def gen(self, ast: AST):
        if ast.node_type == "Program":
            self.gen(ast.children[0]); return
        if ast.node_type == "StmtList":
            for c in ast.children: self.gen(c); return
        if ast.node_type == "Let":
            name = ast.value
            t = self.gen(ast.children[0])
            self.code.append(TACInstr("assign", a=name, b=t)); return
        if ast.node_type == "Assign":
            name = ast.value
            t = self.gen(ast.children[0])
            self.code.append(TACInstr("assign", a=name, b=t)); return
        if ast.node_type == "FieldAssign":
            var, fld = ast.value
            t = self.gen(ast.children[0])
            self.code.append(TACInstr("assign", a=f"{var}.{fld}", b=t)); return
        if ast.node_type == "Emit":
            t = self.gen(ast.children[0])
            self.code.append(TACInstr("emit", a=t)); return
        if ast.node_type == "Loop":
            body = ast.children[0]; cond = ast.children[1]
            Ls = self.new_label(); Le = self.new_label()
            self.code.append(TACInstr("label", a=Ls))
            self.gen(body)
            ct = self.gen(cond)
            # grammar "loop { } until cond" -> repeat until cond true -> exit when cond true
            self.code.append(TACInstr("if_goto", a=ct, b=Le))
            self.code.append(TACInstr("goto", a=Ls))
            self.code.append(TACInstr("label", a=Le)); return
        if ast.node_type == "If":
            cond = ast.children[0]; then = ast.children[1]; els = ast.children[2]
            Lelse = self.new_label(); Lend = self.new_label()
            ct = self.gen(cond)
            # If cond true -> then, else -> else block. Use if_goto to jump to else if cond==0
            # We'll do: if ct goto Lthen; goto Lelse etc. Simpler: if ct == 0 goto Lelse
            self.code.append(TACInstr("if_goto", a=ct, b=Lelse))
            self.gen(then)
            self.code.append(TACInstr("goto", a=Lend))
            self.code.append(TACInstr("label", a=Lelse))
            self.gen(els)
            self.code.append(TACInstr("label", a=Lend)); return
        # Expressions
        if ast.node_type == "Number":
            return str(ast.value)
        if ast.node_type == "Var":
            return ast.value
        if ast.node_type == "FieldAccess":
            var,fld = ast.value
            return f"{var}.{fld}"
        if ast.node_type == "BinOp":
            a = self.gen(ast.children[0]); b = self.gen(ast.children[1])
            t = self.new_temp()
            self.code.append(TACInstr("binop", a=t, c=(f"{a} {ast.value} {b}", ast.value)))
            return t
        if ast.node_type == "Compare":
            a = self.gen(ast.children[0]); b = self.gen(ast.children[1])
            t = self.new_temp()
            self.code.append(TACInstr("binop", a=t, c=(f"{a} {ast.value} {b}", ast.value)))
            return t
        if ast.node_type == "LogicAnd" or ast.node_type == "LogicOr" or ast.node_type == "LogicNot":
            if ast.node_type == "LogicNot":
                a = self.gen(ast.children[0])
                t = self.new_temp()
                self.code.append(TACInstr("binop", a=t, c=(f"not {a}", "not")))
                return t
            a = self.gen(ast.children[0]); b = self.gen(ast.children[1])
            t = self.new_temp()
            op = "and" if ast.node_type=="LogicAnd" else "or"
            self.code.append(TACInstr("binop", a=t, c=(f"{a} {op} {b}", op)))
            return t
        return None

# -------------------
# Optimization: constant folding & dead-label removal (simple)
# -------------------
def optimize_tac(code: List[TACInstr]) -> Tuple[List[TACInstr], List[str]]:
    notes = []
    newcode = []
    for instr in code:
        if instr.op == "binop":
            expr = instr.c[0]
            # match simple number op number
            m = re.match(r"^\s*(\d+)\s*([+\-*/<>!=]+)\s*(\d+)\s*$", expr)
            if m:
                a,op,b = int(m.group(1)), m.group(2), int(m.group(3))
                val = None
                try:
                    if op == "+": val = a + b
                    elif op == "-": val = a - b
                    elif op == "*": val = a * b
                    elif op == "/": val = a // b if b != 0 else None
                    elif op == "==": val = 1 if a==b else 0
                    elif op == "!=": val = 1 if a!=b else 0
                    elif op == "<": val = 1 if a<b else 0
                    elif op == ">": val = 1 if a>b else 0
                    elif op == "<=": val = 1 if a<=b else 0
                    elif op == ">=": val = 1 if a>=b else 0
                except Exception:
                    val = None
                if val is not None:
                    notes.append(f"Constant folded {instr.a} = {expr} -> {val}")
                    newcode.append(TACInstr("assign", a=instr.a, b=str(val)))
                    continue
        newcode.append(instr)
    # dead label removal (labels that are never targeted)
    labels = {instr.a for instr in newcode if instr.op=="label"}
    targets = set()
    for instr in newcode:
        if instr.op == "goto":
            targets.add(instr.a)
        if instr.op == "if_goto":
            targets.add(instr.b)
    unreachable = labels - targets
    if unreachable:
        notes.append(f"Removed unreachable labels: {', '.join(sorted(unreachable))}")
        filtered = []
        for instr in newcode:
            if instr.op=="label" and instr.a in unreachable:
                continue
            filtered.append(instr)
        newcode = filtered
    return newcode, notes

# -------------------
# Simple TAC interpreter
# -------------------
def run_tac(code: List[TACInstr]):
    env: Dict[str,int] = {}
    out = []
    # find labels positions
    labels_pos = {}
    for i, instr in enumerate(code):
        if instr.op == "label":
            labels_pos[instr.a] = i
    ip = 0
    steps = 0
    MAX = 10000
    while ip < len(code) and steps < MAX:
        steps += 1
        instr = code[ip]
        if instr.op == "label":
            ip += 1; continue
        if instr.op == "assign":
            b = instr.b
            val = None
            if isinstance(b, str) and b.isdigit():
                val = int(b)
            else:
                val = env.get(b, 0)
            env[instr.a] = val
            ip += 1; continue
        if instr.op == "binop":
            expr_txt = instr.c[0]
            # replace var names with env values
            def repl(m):
                tok = m.group(0)
                if tok.isdigit():
                    return tok
                return str(env.get(tok, 0))
            evalstr = re.sub(r"[A-Za-z_][A-Za-z0-9_]*|\d+", repl, expr_txt)
            evalstr = evalstr.replace("and", " and ").replace("or"," or ").replace("not"," not ")
            try:
                val = eval(evalstr)
                if isinstance(val, bool):
                    val = 1 if val else 0
            except Exception:
                val = 0
            env[instr.a] = int(val)
            ip += 1; continue
        if instr.op == "if_goto":
            cond = instr.a
            # cond may be digit or temp var
            condv = int(cond) if (isinstance(cond,str) and cond.isdigit()) else env.get(cond, 0)
            if condv:
                ip = labels_pos.get(instr.b, ip+1)
            else:
                ip += 1
            continue
        if instr.op == "goto":
            ip = labels_pos.get(instr.a, ip+1); continue
        if instr.op == "emit":
            a = instr.a
            val = int(a) if (isinstance(a,str) and a.isdigit()) else env.get(a, 0)
            out.append(val)
            ip += 1; continue
        ip += 1
    return out, env

# -------------------
# Top-level compile pipeline
# -------------------
def compile_pipeline(source: str):
    # Phase 1: Lexical
    try:
        tokens = lex(source)
    except LexicalError as e:
        return {"phase":"lex_error", "error":f"LEXICAL ERROR: {e} @ {e.line}:{e.col}"}

    # Phase 2: Syntax (parse)
    try:
        parser = Parser(tokens)
        ast = parser.parse()
    except SyntaxErrorEx as e:
        tok = e.token
        return {"phase":"syntax_error", "error":f"SYNTAX ERROR: {e} @ token {tok.lexeme} ({tok.line}:{tok.col})", "tokens":tokens}

    # Phase 3: Semantic
    sym = SymbolTable()
    sem_errors: List[str] = []
    semantic_check(ast, sym, sem_errors)
    if sem_errors:
        return {"phase":"semantic_error", "errors":sem_errors, "ast":ast, "tokens":tokens, "sym":sym}

    # Phase 4: IR Gen
    irgen = IRGen()
    irgen.gen(ast)
    tac = irgen.code

    # Phase 5: Optimize
    opt_tac, notes = optimize_tac(tac)

    # Phase 6: Code generation / run
    output, env = run_tac(opt_tac)

    return {
        "phase":"success",
        "tokens": tokens,
        "ast": ast,
        "sym": sym,
        "tac": tac,
        "opt_tac": opt_tac,
        "opt_notes": notes,
        "output": output,
        "env": env
    }

# -------------------
# Streamlit UI
# -------------------
st.set_page_config(page_title="Mini Compiler Demo", layout="wide")
st.title("Mini Language — Compiler Demo (Streamlit UI)")
st.markdown("Enter program source in the left pane and press **Compile**. Each tab shows one compilation phase and artifacts. Errors are labeled clearly by phase.")

col1, col2 = st.columns([1,2])
with col1:
    st.subheader("Source code")
    sample = """// sample program
struct Point {
  x : number;
  y : number;
}
let a = 5;
let b = 3;
let c = 0;
a = a + b ;
emit a ;
loop {
  c = c + 1 ;
} until a == 8 ;
emit c ;
"""
    src = st.text_area("Source", value=sample, height=420)
    if st.button("Compile"):
        st.session_state["source"] = src

if "source" not in st.session_state:
    st.session_state["source"] = src

source = st.session_state["source"]

# compile
result = compile_pipeline(source)

# Display
with col2:
    if result["phase"] == "lex_error":
        st.error(result["error"])
        st.stop()
    if result["phase"] == "syntax_error":
        st.error(result["error"])
        # show tokens if available
        if "tokens" in result:
            st.subheader("Tokens (partial)")
            st.table([{"type":t.type,"lexeme":t.lexeme,"line":t.line,"col":t.col} for t in result["tokens"][:200]])
        st.stop()
    if result["phase"] == "semantic_error":
        st.error("SEMANTIC ERRORS (see list below)")
        st.subheader("Semantic Errors")
        for e in result["errors"]:
            st.write("- " + e)
        st.subheader("AST (parsed)")
        st.code(result["ast"].pretty())
        st.subheader("Tokens (first 200)")
        st.table([{"type":t.type,"lexeme":t.lexeme,"line":t.line,"col":t.col} for t in result["tokens"][:200]])
        st.stop()

    if result["phase"] == "success":
        tabs = st.tabs(["Lexical","Syntax/AST","Semantic/STM","IR (TAC)","Optimization","Final Output"])
        # Lexical
        with tabs[0]:
            st.subheader("Tokens")
            tokrows = [{"type":t.type,"lexeme":t.lexeme,"line":t.line,"col":t.col} for t in result["tokens"]]
            st.table(tokrows)
            st.markdown("**Token regex table used**")
            st.code("""
KEYWORD: pattern|struct|let|loop|until|if|else|emit|and|or|not|number
ID: [A-Za-z_][A-Za-z0-9_]*
NUMBER: [0-9]+
Operators: == != <= >= + - * / < > =
Separators: ; , ( ) { } : .
Comment: //...
""")

        # Syntax / AST
        with tabs[1]:
            st.subheader("Parse Tree / AST")
            st.code(result["ast"].pretty())
            st.markdown("**Derivation / parse steps** (shown by AST node nesting)")

        # Semantic / STM
        with tabs[2]:
            st.subheader("Symbol Table")
            st.write("Variables and types:")
            st.write(result["sym"].vars)
            st.write("Struct definitions:")
            st.write(result["sym"].structs)
            st.markdown("**No semantic errors** — semantic checks passed.")

        # IR (TAC)
        with tabs[3]:
            st.subheader("Three-Address Code (TAC)")
            for i, instr in enumerate(result["tac"]):
                st.text(f"{i+1:03d}: {instr}")

        # Optimization
        with tabs[4]:
            st.subheader("Optimized TAC")
            for i, instr in enumerate(result["opt_tac"]):
                st.text(f"{i+1:03d}: {instr}")
            if result["opt_notes"]:
                st.markdown("**Optimization notes**")
                for n in result["opt_notes"]:
                    st.write("- " + n)
            else:
                st.write("No optimizations applied.")

        # Final output
        with tabs[5]:
            st.subheader("Interpreter Output (emit values)")
            st.write(result["output"])
            st.subheader("Final environment (variables)")
            st.write(result["env"])

# Footer help
st.markdown("---")
st.caption("This app shows a teaching implementation of compiler phases for your CFG. It is intentionally simple to be readable and easy to extend. If you want, I can split the code into modules, add richer AST visualizations, or add better error highlighting in the source editor.")
