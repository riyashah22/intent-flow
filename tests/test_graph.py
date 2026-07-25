import pytest

from agent_observatory.config import Settings
from agent_observatory.graph import build_graph, heuristic_route
from agent_observatory.tools import calculate


def test_safe_calculator():
    assert calculate("(245 * 18) / 7") == "630.0"


def test_calculator_rejects_code():
    with pytest.raises(ValueError):
        calculate("__import__('os')")


def test_router_detects_specialists():
    assert heuristic_route("Calculate 22 * 8").route == "calculate"
    assert heuristic_route("Summarize this long paragraph").route == "summarize"
    assert heuristic_route("Help").route == "escalate"


@pytest.mark.asyncio
async def test_graph_routes_calculation_without_llm():
    graph = build_graph(Settings(groq_api_key=""))
    state = await graph.ainvoke({"query": "Calculate (245 * 18) / 7", "steps": []})
    assert state["route"] == "calculate"
    assert state["answer"] == "The result is 630.0."
    assert [step["node"] for step in state["steps"]] == [
        "triage", "calculation_agent", "aggregator"
    ]


@pytest.mark.asyncio
async def test_low_confidence_escalates():
    graph = build_graph(Settings(groq_api_key="", confidence_threshold=0.65))
    state = await graph.ainvoke({"query": "Help", "steps": []})
    assert state["escalated"] is True
    assert state["route"] == "escalate"

