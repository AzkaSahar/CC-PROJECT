# target.py
import re
from collections import defaultdict

class AssemblySimulator:
    def __init__(self, optimized_tac):
        self.tac = optimized_tac
        self.output = []
        self.register_map = {}  # map temp/var → register
        self.vars = defaultdict(int)
        self.labels = {}
        self.reg_count = 0
        self.assembly = []

        self._preprocess_labels()
        self._initialize_vars()

    # -----------------------------
    # Map labels to indices
    # -----------------------------
    def _preprocess_labels(self):
        for i, instr in enumerate(self.tac):
            instr = instr.strip()
            if instr.endswith(":"):
                self.labels[instr[:-1]] = i

    # -----------------------------
    # Initialize variables
    # -----------------------------
    def _initialize_vars(self):
        var_pattern = re.compile(r"^[a-zA-Z_]\w*$")
        for instr in self.tac:
            if "=" in instr and not instr.endswith(":"):
                left, right = map(str.strip, instr.split("=", 1))
                if var_pattern.match(left):
                    self.vars[left] = 0
                tokens = re.findall(r"[a-zA-Z_]\w*", right)
                for t in tokens:
                    if not t.isdigit() and t not in self.vars:
                        self.vars[t] = 0
            elif instr.startswith("emit"):
                arg = instr.split()[1]
                if var_pattern.match(arg):
                    self.vars[arg] = 0

    # -----------------------------
    # Allocate register for temp/var
    # -----------------------------
    def _reg(self, name):
        if name not in self.register_map:
            self.reg_count += 1
            self.register_map[name] = f"r{self.reg_count}"
        return self.register_map[name]

    # -----------------------------
    # Evaluate expression for simulation
    # -----------------------------
    def _eval_expr(self, expr):
        expr_copy = expr
        for var in self.vars:
            expr_copy = re.sub(rf"\b{var}\b", str(self.vars[var]), expr_copy)
        expr_copy = expr_copy.replace("&&", " and ").replace("||", " or ").replace("!", " not ")
        try:
            return int(eval(expr_copy))
        except Exception:
            return 0

    # -----------------------------
    # Generate assembly instruction for expression
    # -----------------------------
    def _expr_to_asm(self, left, right, op):
        r_left = self._reg(right[0])
        r_right = self._reg(right[1])
        r_dest = self._reg(left)
        asm_op = {
            "+": "add",
            "-": "sub",
            "*": "mul",
            "/": "div",
            "==": "cmp_eq",
            "!=": "cmp_ne",
            "<": "cmp_lt",
            "<=": "cmp_le",
            ">": "cmp_gt",
            ">=": "cmp_ge",
            "&&": "and",
            "||": "or"
        }.get(op, op)
        self.assembly.append(f"{asm_op} {r_dest}, {r_left}, {r_right}")

    # -----------------------------
    # Run the TAC and generate assembly
    # -----------------------------
    def run(self):
        i = 0
        while i < len(self.tac):
            instr = self.tac[i].strip()

            if not instr or instr.startswith("#"):
                self.assembly.append(instr)
                i += 1
                continue

            # label
            if instr.endswith(":"):
                self.assembly.append(instr)
                i += 1
                continue

            # goto
            if instr.startswith("goto"):
                target = instr.split()[1]
                self.assembly.append(f"jmp {target}")
                i = self.labels.get(target, i + 1)
                continue

            # conditional jump
            if instr.startswith("if"):
                m = re.match(r"if (.+) == 0 goto (\w+)", instr)
                if m:
                    cond_expr = m.group(1)
                    target = m.group(2)
                    cond_val = self._eval_expr(cond_expr)
                    r_cond = self._reg(cond_expr)
                    self.vars[cond_expr] = cond_val
                    self.assembly.append(f"cmp {r_cond}, 0")
                    self.assembly.append(f"jz {target}" if cond_val == 0 else f"jnz {target}")
                    if cond_val != 0:
                        i += 1
                        continue
                    i = self.labels.get(target, i + 1)
                    continue

            # emit
            if instr.startswith("emit"):
                arg = instr.split()[1]
                val = self._eval_expr(arg)
                r_arg = self._reg(arg)
                self.vars[arg] = val
                self.assembly.append(f"emit {r_arg}")
                self.output.append(val)
                i += 1
                continue

            # assignment / binary op
            if "=" in instr:
                left, right = map(str.strip, instr.split("=", 1))
                # binary operation?
                bin_match = re.match(r"(.+)\s*([\+\-\*/<>=!&|]+)\s*(.+)", right)
                if bin_match:
                    arg1, op, arg2 = bin_match.groups()
                    arg1, arg2 = arg1.strip(), arg2.strip()
                    val = self._eval_expr(f"{arg1} {op} {arg2}")
                    self.vars[left] = val
                    self._expr_to_asm(left, (arg1, arg2), op)
                else:
                    val = self._eval_expr(right)
                    self.vars[left] = val
                    r_left = self._reg(left)
                    if right.isdigit():
                        self.assembly.append(f"mov {r_left}, {right}")
                    else:
                        r_right = self._reg(right)
                        self.assembly.append(f"mov {r_left}, {r_right}")
                i += 1
                continue

            i += 1

        return self.output, self.assembly
