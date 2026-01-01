import re
from errors import LexicalError

TOKEN_SPEC = [
    ("COMMENT",      r"//.*"),
    ("KEYWORD",      r"\b(pattern|struct|let|loop|until|if|else|emit|number)\b"),
    ("LOGIC_OP",     r"\b(and|or|not)\b"),
    ("NUMBER",       r"\b[0-9]+\b"),
    ("ID",           r"\b[a-zA-Z_][a-zA-Z0-9_]*\b"),

    ("COMP_OP",      r"==|!=|<=|>=|<|>"),
    ("ASSIGN",       r"="),
    ("ARITH_OP",     r"[+\-*/]"),

    ("SEPARATOR",    r"[;,\(\)\{\}:\.]"),

    ("NEWLINE",      r"\n"),
    ("WHITESPACE",   r"[ \t]+"),
    ("MISMATCH",     r"."),
]

KIND_MAP = {
    "KEYWORD": "keyword",
    "ID": "identifier",
    "NUMBER": "literal",
    "ARITH_OP": "operator",
    "LOGIC_OP": "operator",
    "COMP_OP": "operator",
    "ASSIGN": "operator",
    "SEPARATOR": "separator",
}


class Token:
    def __init__(self, type_, value, line):
        self.type = type_
        self.value = value
        self.line = line

    def __repr__(self):
        return f"({self.type}, '{self.value}', line {self.line})"


class Lexer:
    def __init__(self, code):
        self.code = code
        self.tokens = []
        self.line = 1
        self.symbol_table = {}

    def _add_symbol(self, lexeme, token_type, line):
        if lexeme not in self.symbol_table:
            self.symbol_table[lexeme] = {
                "lexeme": lexeme,
                "token_type": token_type,
                "usage_lines": [line]
            }
        else:
            self.symbol_table[lexeme]["usage_lines"].append(line)


    def tokenize(self):
        regex = "|".join(f"(?P<{name}>{pattern})" for name, pattern in TOKEN_SPEC)
        for match in re.finditer(regex, self.code):
            kind = match.lastgroup
            value = match.group()

            if kind == "NEWLINE":
                self.line += 1
            elif kind in ("WHITESPACE", "COMMENT"):
                continue
            elif kind == "MISMATCH":
                raise LexicalError(f"Invalid character '{value}'", self.line)
            else:
                token = Token(kind, value, self.line)
                self.tokens.append(token)
                self._add_symbol(value, kind, self.line)

        self.tokens.append(Token("EOF", "EOF", self.line))
        return self.tokens

    def get_symbol_table(self):
        return list(self.symbol_table.values())
