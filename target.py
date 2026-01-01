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
            instr = instr.strip()
            if "=" in instr and not instr.endswith(":"):
                left, right = map(str.strip, instr.split("=", 1))
                if var_pattern.match(left):
                    self.vars[left] = 0
                tokens = re.findall(r"[a-zA-Z_]\w*", right)
                for t in tokens:
                    if var_pattern.match(t) and t not in self.vars:
                        self.vars[t] = 0
            elif instr.startswith("emit"):
                arg = instr.split()[1]
                if var_pattern.match(arg):
                    self.vars[arg] = 0
            elif instr.startswith("if"):
                # Extract condition variable from "if t3 == 0 goto L1"
                m = re.match(r"if\s+(\w+)\s*==", instr)
                if m:
                    cond_var = m.group(1)
                    if var_pattern.match(cond_var) and cond_var not in self.vars:
                        self.vars[cond_var] = 0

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
        # Sort variables by length (longest first) to avoid partial replacements
        sorted_vars = sorted(self.vars.keys(), key=len, reverse=True)
        for var in sorted_vars:
            expr_copy = re.sub(rf"\b{re.escape(var)}\b", str(self.vars[var]), expr_copy)
        expr_copy = expr_copy.replace("&&", " and ").replace("||", " or ")
        # Handle != before !
        expr_copy = re.sub(r'(?<![!<>=])!(?!=)', ' not ', expr_copy)
        try:
            result = eval(expr_copy)
            # Convert boolean to int
            if isinstance(result, bool):
                return 1 if result else 0
            return int(result)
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
    # Generate assembly (no actual jumping - just linear pass)
    # -----------------------------
    def generate_assembly(self):
        for instr in self.tac:
            instr = instr.strip()

            if not instr or instr.startswith("#"):
                self.assembly.append(instr)
                continue

            # label
            if instr.endswith(":"):
                self.assembly.append(instr)
                continue

            # goto
            if instr.startswith("goto"):
                target = instr.split()[1]
                self.assembly.append(f"jmp {target}")
                continue

            # conditional jump
            if instr.startswith("if"):
                m = re.match(r"if (.+) == 0 goto (\w+)", instr)
                if m:
                    cond_expr = m.group(1)
                    target = m.group(2)
                    r_cond = self._reg(cond_expr)
                    self.assembly.append(f"cmp {r_cond}, 0")
                    self.assembly.append(f"jz {target}")
                    continue

            # emit
            if instr.startswith("emit"):
                arg = instr.split()[1]
                r_arg = self._reg(arg)
                self.assembly.append(f"emit {r_arg}")
                continue

            # assignment / binary op
            if "=" in instr:
                left, right = map(str.strip, instr.split("=", 1))
                # binary operation?
                # Use non-greedy match and properly match multi-char operators like ==, !=, <=, >=, &&, ||
                bin_match = re.match(r"(\S+)\s*(==|!=|<=|>=|&&|\|\||<<|>>|[\+\-\*/<>])\s*(\S+)", right)
                if bin_match:
                    arg1, op, arg2 = bin_match.groups()
                    arg1, arg2 = arg1.strip(), arg2.strip()
                    self._expr_to_asm(left, (arg1, arg2), op)
                else:
                    r_left = self._reg(left)
                    if right.isdigit() or (right.startswith('-') and right[1:].isdigit()):
                        self.assembly.append(f"mov {r_left}, {right}")
                    else:
                        r_right = self._reg(right)
                        self.assembly.append(f"mov {r_left}, {r_right}")
                continue

    # -----------------------------
    # Simulate execution (for output values)
    # -----------------------------
    def simulate(self):
        i = 0
        while i < len(self.tac):
            instr = self.tac[i].strip()

            if not instr or instr.startswith("#") or instr.endswith(":"):
                i += 1
                continue

            # goto
            if instr.startswith("goto"):
                target = instr.split()[1]
                i = self.labels.get(target, i + 1)
                continue

            # conditional jump: if t3 == 0 goto L1
            if instr.startswith("if"):
                m = re.match(r"if\s+(.+?)\s*==\s*0\s+goto\s+(\w+)", instr)
                if m:
                    cond_expr = m.group(1).strip()
                    target = m.group(2)
                    # Get the value of the condition variable
                    if cond_expr in self.vars:
                        cond_val = self.vars[cond_expr]
                    else:
                        cond_val = self._eval_expr(cond_expr)
                    if cond_val == 0:
                        i = self.labels.get(target, i + 1)
                    else:
                        i += 1
                    continue

            # emit
            if instr.startswith("emit"):
                arg = instr.split()[1]
                if arg in self.vars:
                    val = self.vars[arg]
                else:
                    val = self._eval_expr(arg)
                self.output.append(val)
                i += 1
                continue

            # assignment / binary op
            if "=" in instr:
                left, right = map(str.strip, instr.split("=", 1))
                val = self._eval_expr(right)
                self.vars[left] = val
                i += 1
                continue

            i += 1

    # -----------------------------
    # Run: generate assembly AND simulate for output
    # -----------------------------
    def run(self):
        self.generate_assembly()
        self.simulate()
        return self.output, self.assembly
