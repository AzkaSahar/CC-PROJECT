# app.py
import streamlit as st
from lexer import Lexer
from parser import Parser
from semantic import SemanticAnalyzer
from ir import IRGenerator
from errors import LexicalError, SyntaxError, SemanticError
import pandas as pd
from optimizer import Optimizer
from target import AssemblySimulator  

st.set_page_config(page_title="Educational Compiler", layout="wide")
st.title("🧠 Educational Compiler")

code = st.text_area(
    "Enter Source Code",
    height=300,
    placeholder="Paste your source code here..."
)

if st.button("Run Compiler"):
    tabs = st.tabs([
        "Lexical Analysis",
        "Syntax Analysis",
        "Parse Tree",
        "Semantic Analysis",
        "Intermediate Code",
        "Optimized Code",
        "Assembly / Output"   
    ])

    # ----------------------------
    # LEXICAL ANALYSIS
    # ----------------------------
    try:
        lexer = Lexer(code)
        tokens = lexer.tokenize()
        lexer_symbol_table = lexer.get_symbol_table()

        with tabs[0]:
            st.subheader("Tokens")
            for t in tokens:
                st.text(t)

            st.subheader("Lexer Symbol Table")
            st.dataframe(pd.DataFrame(lexer_symbol_table), use_container_width=True)

    except LexicalError as e:
        with tabs[0]:
            st.error(f"Lexical Error ❌\n{e}")
        st.stop()

    # ----------------------------
    # SYNTAX ANALYSIS
    # ----------------------------
    try:
        parser = Parser(tokens)
        parse_tree = parser.program()

        with tabs[1]:
            st.success("Syntax analysis successful")

        # ----------------------------
        # PARSE TREE TAB
        # ----------------------------
        with tabs[2]:
            st.subheader("Parse Tree")
            dot = parse_tree.to_graphviz()
            st.graphviz_chart(dot)

    except SyntaxError as e:
        with tabs[1]:
            st.error(f"Syntax Error ❌\n{e}")
        st.stop()

    # ----------------------------
    # SEMANTIC ANALYSIS
    # ----------------------------
    try:
        analyzer = SemanticAnalyzer(parse_tree, lexer_symbol_table)
        semantic_symbol_table = analyzer.analyze()

        with tabs[3]:
            st.subheader("Semantic Symbol Table")
            st.dataframe(pd.DataFrame(semantic_symbol_table), use_container_width=True)

    except SemanticError as e:
        with tabs[3]:
            st.error(f"Semantic Error ❌\n{e}")
        st.stop()

    # ----------------------------
    # INTERMEDIATE CODE (TAC)
    # ----------------------------
    try:
        ir_gen = IRGenerator(parse_tree)
        tac = ir_gen.generate()

        with tabs[4]:
            st.subheader("Three-Address Code")
            for instr in tac:
                st.text(instr)

    except Exception as e:
        with tabs[4]:
            st.error(f"Error generating IR ❌\n{e}")

    # ----------------------------
    # OPTIMIZED TAC
    # ----------------------------
    try:
        optimizer = Optimizer(tac)
        optimized_tac = optimizer.optimize()

        with tabs[5]:
            st.subheader("Optimized Three-Address Code")
            for instr in optimized_tac:
                st.text(instr)

    except Exception as e:
        with tabs[5]:
            st.error(f"Error in Optimizer ❌\n{e}")

    # ASSEMBLY / SIMULATION OUTPUT
    try:
        sim = AssemblySimulator(optimized_tac)
        output, asm = sim.run()

        with tabs[6]:
            st.subheader("Assembly-like Instructions")
            for line in asm:
                st.text(line)

            st.subheader("Program Output (emit):")
            if output:
                for val in output:
                    st.success(f"Output: {val}")
            else:
                st.info("No output (no emit statements executed)")
    except Exception as e:
        with tabs[6]:
            st.error(f"Error in Assembly/Simulation ❌\n{e}")

