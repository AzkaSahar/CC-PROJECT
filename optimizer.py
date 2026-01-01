# optimizer.py
from copy import deepcopy

class Optimizer:
    def __init__(self, tac):
        """
        Expects tac as a list of strings (from IRGenerator)
        """
        self.tac_raw = tac
        self.tac = self.parse_tac(tac)
        self.optimized_tac = []

    # -----------------------------
    # Parse TAC into structured form
    # -----------------------------
    def parse_tac(self, tac):
        structured = []
        for instr in tac:
            instr = instr.strip()
            if instr.startswith("#"):
                structured.append({"type": "comment", "text": instr})
            elif instr.endswith(":"):
                structured.append({"type": "label", "text": instr})
            elif instr.startswith("if"):
                # if tX == 0 goto L
                parts = instr.split()
                structured.append({"type": "if", "cond": parts[1], "goto": parts[5]})
            elif instr.startswith("goto"):
                structured.append({"type": "goto", "target": instr.split()[1]})
            elif instr.startswith("emit"):
                structured.append({"type": "emit", "arg": instr.split()[1]})
            elif "=" in instr:
                left, right = map(str.strip, instr.split("=", 1))
                # binary operation detection
                for op in ["+", "-", "*", "/", "==", "!=", "<", ">", "<=", ">=", "&&", "||", "<<", ">>"]:
                    if op in right:
                        arg1, arg2 = map(str.strip, right.split(op, 1))
                        structured.append({"type": "binop", "result": left, "arg1": arg1, "arg2": arg2, "op": op})
                        break
                else:
                    structured.append({"type": "assign", "result": left, "value": right})
            else:
                structured.append({"type": "other", "text": instr})
        return structured

    # -----------------------------
    # Main optimizer
    # -----------------------------
    def optimize(self):
        self.copy_propagation()
        self.constant_folding()
        self.algebraic_simplification()
        self.dead_code_elimination()
        self.generate_final_tac()
        return self.optimized_tac

    # -----------------------------
    # 1. Copy propagation
    # -----------------------------
    def copy_propagation(self):
        # map temp -> original
        mapping = {}
        for instr in self.tac:
            if instr["type"] == "assign":
                val = instr["value"]
                # propagate if val is another temp
                while val in mapping:
                    val = mapping[val]
                mapping[instr["result"]] = val
            elif instr["type"] == "binop":
                if instr["arg1"] in mapping:
                    instr["arg1"] = mapping[instr["arg1"]]
                if instr["arg2"] in mapping:
                    instr["arg2"] = mapping[instr["arg2"]]
            elif instr["type"] == "emit":
                if instr["arg"] in mapping:
                    instr["arg"] = mapping[instr["arg"]]
            elif instr["type"] == "if":
                if instr["cond"] in mapping:
                    instr["cond"] = mapping[instr["cond"]]

        # remove assignments that are pure copies
        self.tac = [instr for instr in self.tac if not (instr["type"] == "assign" and instr["result"] in mapping and mapping[instr["result"]] != instr["result"])]

    # 2. Constant folding
    def constant_folding(self):
        for instr in self.tac:
            if instr["type"] == "binop":
                if instr["arg1"].isdigit() and instr["arg2"].isdigit():
                    val = eval(f"{instr['arg1']}{instr['op']}{instr['arg2']}")
                    instr["type"] = "assign"
                    instr["value"] = str(val)
                    instr.pop("arg1", None)
                    instr.pop("arg2", None)
                    instr.pop("op", None)

    # 3. Algebraic simplification
    def algebraic_simplification(self):
        for instr in self.tac:
            if instr["type"] == "binop":
                op = instr["op"]
                a1 = instr["arg1"]
                a2 = instr["arg2"]

                # addition
                if op == "+":
                    if a1 == "0":
                        instr["type"] = "assign"
                        instr["value"] = a2
                        instr.pop("arg1", None)
                        instr.pop("arg2", None)
                        instr.pop("op", None)
                    elif a2 == "0":
                        instr["type"] = "assign"
                        instr["value"] = a1
                        instr.pop("arg1", None)
                        instr.pop("arg2", None)
                        instr.pop("op", None)
                # multiplication
                if op == "*":
                    if a1 == "1":
                        instr["type"] = "assign"
                        instr["value"] = a2
                        instr.pop("arg1", None)
                        instr.pop("arg2", None)
                        instr.pop("op", None)
                    elif a2 == "1":
                        instr["type"] = "assign"
                        instr["value"] = a1
                        instr.pop("arg1", None)
                        instr.pop("arg2", None)
                        instr.pop("op", None)

    # -----------------------------
    # 4. Dead code elimination
    # -----------------------------
    def dead_code_elimination(self):
        # remove temps never used
        used = set()
        for instr in self.tac:
            if instr["type"] == "binop":
                used.add(instr["arg1"])
                used.add(instr["arg2"])
            elif instr["type"] == "emit":
                used.add(instr["arg"])
            elif instr["type"] == "if":
                used.add(instr["cond"])
        # assignments whose result is not used
        new_tac = []
        for instr in self.tac:
            if instr["type"] == "assign" and instr["result"] not in used:
                continue
            new_tac.append(instr)
        self.tac = new_tac

    # -----------------------------
    # Convert back to string TAC
    # -----------------------------
    def generate_final_tac(self):
        final = []
        for instr in self.tac:
            if instr["type"] == "assign":
                final.append(f"{instr['result']} = {instr['value']}")
            elif instr["type"] == "binop":
                final.append(f"{instr['result']} = {instr['arg1']} {instr['op']} {instr['arg2']}")
            elif instr["type"] == "emit":
                final.append(f"emit {instr['arg']}")
            elif instr["type"] == "if":
                final.append(f"if {instr['cond']} == 0 goto {instr['goto']}")
            elif instr["type"] == "goto":
                final.append(f"goto {instr['target']}")
            elif instr["type"] == "label":
                final.append(instr["text"])
            elif instr["type"] == "comment":
                final.append(instr["text"])
            else:
                final.append(instr.get("text", ""))
        self.optimized_tac = final
