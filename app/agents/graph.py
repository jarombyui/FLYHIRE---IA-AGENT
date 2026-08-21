"""Compile the LangGraph workflow with a human approval interrupt."""

from __future__ import annotations

from functools import lru_cache

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from loguru import logger

from app.agents.nodes import (
    analyzer_node,
    classifier_node,
    diagnostician_node,
    executor_node,
    human_approval_node,
    rag_retriever_node,
    recommender_node,
    route_after_approval,
)
from app.agents.state import AgentState


def build_graph():
    workflow = StateGraph(AgentState)
    workflow.add_node("classifier", classifier_node)
    workflow.add_node("analyzer", analyzer_node)
    workflow.add_node("rag_retriever", rag_retriever_node)
    workflow.add_node("diagnostician", diagnostician_node)
    workflow.add_node("recommender", recommender_node)
    workflow.add_node("human_approval", human_approval_node)
    workflow.add_node("executor", executor_node)

    workflow.add_edge(START, "classifier")
    workflow.add_edge("classifier", "analyzer")
    workflow.add_edge("analyzer", "rag_retriever")
    workflow.add_edge("rag_retriever", "diagnostician")
    workflow.add_edge("diagnostician", "recommender")
    workflow.add_edge("recommender", "human_approval")
    workflow.add_conditional_edges(
        "human_approval",
        route_after_approval,
        {"executor": "executor", "end": END},
    )
    workflow.add_edge("executor", END)

    checkpointer = MemorySaver()
    compiled = workflow.compile(
        checkpointer=checkpointer,
        interrupt_before=["human_approval"],
    )
    logger.info("LangGraph compiled with interrupt_before=human_approval")
    return compiled


@lru_cache
def get_agent_graph():
    return build_graph()


def create_agent_graph():
    return get_agent_graph()
