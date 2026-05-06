"""LangGraph orchestration:

  request ──▶ breakdown ──▶ compose ──▶ render ──▶ END
"""

from __future__ import annotations

from langgraph.graph import END, StateGraph

from .nodes.breakdown import breakdown_node
from .nodes.compose import compose_node
from .nodes.render import render_node
from .schemas import GraphState


def build_graph():
    workflow = StateGraph(GraphState)
    workflow.add_node("breakdown", breakdown_node)
    workflow.add_node("compose", compose_node)
    workflow.add_node("render", render_node)

    workflow.set_entry_point("breakdown")
    workflow.add_edge("breakdown", "compose")
    workflow.add_edge("compose", "render")
    workflow.add_edge("render", END)

    return workflow.compile()


graph = build_graph()
