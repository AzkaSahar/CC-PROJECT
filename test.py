import streamlit as st

# TEMP dummy compile function (we'll connect real compiler after)
def compile_pipeline(source):
    return {
        "phase": "success",
        "tokens": [
            {"type": "LET", "lexeme": "let"},
            {"type": "ID", "lexeme": "a"},
            {"type": "=", "lexeme": "="},
            {"type": "NUMBER", "lexeme": "5"},
        ],
        "ast": "Program → Let(a = 5)",
        "sym": {"a": "number"},
        "tac": ["t1 = 5", "a = t1"],
        "opt_tac": ["a = 5"],
        "opt_notes": ["Constant folded"],
        "output": [5],
        "env": {"a": 5},
    }


# ==========================
# STREAMLIT UI (SAFE PATTERN)
# ==========================

st.set_page_config(page_title="Mini Compiler", layout="wide")
st.title("Mini Language Compiler")

source = st.text_area(
    "Enter source code",
    height=300,
    value="let a = 5;\nemit a;"
)

compile_clicked = st.button("Compile")

if not compile_clicked:
    st.info("Enter code and click Compile to see compiler phases.")
    st.stop()

# --------------------------
# RUN COMPILER
# --------------------------

result = compile_pipeline(source)

tabs = st.tabs([
    "Lexical",
    "Syntax / AST",
    "Semantic",
    "IR",
    "Optimization",
    "Final Output"
])

with tabs[0]:
    st.subheader("Tokens")
    st.write(result["tokens"])

with tabs[1]:
    st.subheader("AST")
    st.code(result["ast"])

with tabs[2]:
    st.subheader("Symbol Table")
    st.write(result["sym"])

with tabs[3]:
    st.subheader("Three Address Code")
    st.write(result["tac"])

with tabs[4]:
    st.subheader("Optimized TAC")
    st.write(result["opt_tac"])
    st.write(result["opt_notes"])

with tabs[5]:
    st.subheader("Output")
    st.write(result["output"])
    st.write("Final Env:", result["env"])
