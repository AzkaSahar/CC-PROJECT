# errors.py

class CompilerError(Exception):
    def __init__(self, message, line=None):
        if line is not None:
            super().__init__(f"[Line {line}] {message}")
        else:
            super().__init__(message)
        self.line = line


class LexicalError(CompilerError):
    pass


class SyntaxError(CompilerError):
    pass


class SemanticError(CompilerError):
    pass
