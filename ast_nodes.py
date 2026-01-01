#ast_nodes.py
from graphviz import Digraph

class Node:
    _id_counter = 0

    def __init__(self, name, value=None,line=None):
        self.name = name
        self.value = value
        self.line = line
        self.children = []
        self.id = Node._id_counter
        Node._id_counter += 1

    def add(self, child):
        self.children.append(child)

    # Convert AST to Graphviz for visual tree
    def to_graphviz(self, dot=None):
        if dot is None:
            dot = Digraph()
            dot.attr('node', shape='box', fontname='Courier')

        label = f"{self.name}"
        if self.value:
            label += f": {self.value}"

        dot.node(str(self.id), label)

        for child in self.children:
            dot.edge(str(self.id), str(child.id))
            child.to_graphviz(dot)

        return dot
