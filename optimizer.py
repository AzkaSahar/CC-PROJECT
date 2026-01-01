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
        # Helper to check if a name is a temp variable (starts with 't' followed by digits)
        def is_temp(name):
            return name.startswith('t') and name[1:].isdigit()
        
        # Helper to check if a value is a constant
        def is_constant(val):
            return val.lstrip('-').isdigit()
        
        # First pass: find all variables that are reassigned (written more than once)
        # These cannot be safely propagated in loops
        write_count = {}
        for instr in self.tac:
            if instr["type"] == "assign":
                var = instr["result"]
                write_count[var] = write_count.get(var, 0) + 1
            elif instr["type"] == "binop":
                var = instr["result"]
                write_count[var] = write_count.get(var, 0) + 1
        
        # Variables written more than once are loop-variant or reassigned
        multi_write_vars = {v for v, count in write_count.items() if count > 1}
        
        # map temp -> value (only safe propagations)
        mapping = {}
        
        for instr in self.tac:
            # When we hit a label (potential loop target), invalidate non-constant mappings
            # that depend on variables that might change
            if instr["type"] == "label":
                # Invalidate mappings to non-constant values
                # Keep only mappings to constants
                mapping = {k: v for k, v in mapping.items() if is_constant(v)}
                continue
            
            if instr["type"] == "assign":
                result = instr["result"]
                val = instr["value"]
                
                # If the value is in mapping, propagate it
                if val in mapping:
                    val = mapping[val]
                    instr["value"] = val
                
                # Only create mapping if:
                # 1. result is a temp AND
                # 2. value is a constant OR (value is a temp that won't change)
                if is_temp(result):
                    if is_constant(val):
                        mapping[result] = val
                    elif is_temp(val) and val not in multi_write_vars:
                        mapping[result] = val
                    elif val not in multi_write_vars:
                        # Only map to user vars if they're not reassigned
                        mapping[result] = val
                
                # If a non-temp variable is being assigned, invalidate any temps mapped to it
                if not is_temp(result):
                    # Remove all mappings that reference this variable
                    mapping = {k: v for k, v in mapping.items() if v != result}
                    
            elif instr["type"] == "binop":
                # Propagate args
                if instr["arg1"] in mapping:
                    instr["arg1"] = mapping[instr["arg1"]]
                if instr["arg2"] in mapping:
                    instr["arg2"] = mapping[instr["arg2"]]
                
                # If result is a non-temp variable, invalidate mappings to it
                result = instr["result"]
                if not is_temp(result):
                    mapping = {k: v for k, v in mapping.items() if v != result}
                    
            elif instr["type"] == "emit":
                if instr["arg"] in mapping:
                    instr["arg"] = mapping[instr["arg"]]
            elif instr["type"] == "if":
                if instr["cond"] in mapping:
                    instr["cond"] = mapping[instr["cond"]]

        # remove assignments that are pure copies to constants only (safe optimization)
        self.tac = [instr for instr in self.tac 
                    if not (instr["type"] == "assign" 
                            and instr["result"] in mapping 
                            and is_constant(mapping[instr["result"]])
                            and is_temp(instr["result"]))]

    # 2. Constant folding
    def constant_folding(self):
        for instr in self.tac:
            if instr["type"] == "binop":
                arg1_is_num = instr["arg1"].lstrip('-').isdigit()
                arg2_is_num = instr["arg2"].lstrip('-').isdigit()
                if arg1_is_num and arg2_is_num:
                    try:
                        val = eval(f"{instr['arg1']}{instr['op']}{instr['arg2']}")
                        # Convert boolean to int
                        if isinstance(val, bool):
                            val = 1 if val else 0
                        instr["type"] = "assign"
                        instr["value"] = str(int(val))
                        instr.pop("arg1", None)
                        instr.pop("arg2", None)
                        instr.pop("op", None)
                    except:
                        pass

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
        # Helper to check if a name is a temp variable
        def is_temp(name):
            return name.startswith('t') and name[1:].isdigit()
        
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
            elif instr["type"] == "assign":
                # The value on the right side is also "used"
                used.add(instr["value"])
        
        # assignments whose result is not used - but only remove temps, not user variables
        # User variables might be used in subsequent iterations of a loop
        new_tac = []
        for instr in self.tac:
            if instr["type"] == "assign":
                result = instr["result"]
                # Only eliminate unused temps, not user variables
                if is_temp(result) and result not in used:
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
