import re
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from .config import Settings
from .state import AgentState, Route
from .tools import calculate, research


class RouteDecision(BaseModel):
    route: Route
    confidence: float = Field(ge=0, le=1)
    reasoning: str


def build_graph(settings: Settings):
    llm = (
        ChatGroq(api_key=settings.groq_api_key, model=settings.groq_model, temperature=0)
        if settings.groq_api_key else None
    )

    async def triage(state: AgentState) -> AgentState:
        query = state["query"]
        if llm:
            decision = await llm.with_structured_output(RouteDecision).ainvoke([
                SystemMessage(content=(
                    "Route to research for factual/current questions, calculate for arithmetic, "
                    "summarize for text condensation, or escalate for unsafe/unclear requests."
                )),
                HumanMessage(content=query),
            ])
        else:
            decision = heuristic_route(query)
        route = decision.route
        if decision.confidence < settings.confidence_threshold:
            route = "escalate"
        return {
            "route": route,
            "confidence": decision.confidence,
            "reasoning": decision.reasoning,
            "steps": [{"node": "triage", "detail": decision.reasoning}],
        }

    async def research_agent(state: AgentState) -> AgentState:
        context = await research(state["query"])
        answer = await generate(
            llm,
            "Answer using only this research context. Mention uncertainty.",
            f"Question: {state['query']}\nContext:\n{context}",
            context,
        )
        return append(state, "research_agent", "Web research completed", context, answer)

    async def calculation_agent(state: AgentState) -> AgentState:
        expression = extract_expression(state["query"])
        try:
            result = calculate(expression)
            answer = f"The result is {result}."
        except (SyntaxError, ValueError, ZeroDivisionError) as error:
            answer = f"I could not safely calculate that expression: {error}"
        return append(state, "calculation_agent", f"Calculated: {expression}", answer, answer)

    async def summarizer_agent(state: AgentState) -> AgentState:
        answer = await generate(
            llm,
            "Condense the input into three clear bullet points without adding facts.",
            state["query"],
            fallback_summary(state["query"]),
        )
        return append(state, "summarizer_agent", "Summary generated", answer, answer)

    async def escalation(state: AgentState) -> AgentState:
        return {
            "answer": "This request needs human review because routing confidence is too low.",
            "escalated": True,
            "steps": [*state.get("steps", []), {
                "node": "human_escalation", "detail": "Low-confidence request queued for review"
            }],
        }

    async def aggregate(state: AgentState) -> AgentState:
        return {
            "steps": [*state.get("steps", []), {
                "node": "aggregator", "detail": "Specialist output returned to the user"
            }]
        }

    builder = StateGraph(AgentState)
    builder.add_node("triage", triage)
    builder.add_node("research", research_agent)
    builder.add_node("calculate", calculation_agent)
    builder.add_node("summarize", summarizer_agent)
    builder.add_node("escalate", escalation)
    builder.add_node("aggregate", aggregate)
    builder.add_edge(START, "triage")
    builder.add_conditional_edges("triage", lambda state: state["route"], {
        "research": "research", "calculate": "calculate",
        "summarize": "summarize", "escalate": "escalate",
    })
    for node in ("research", "calculate", "summarize"):
        builder.add_edge(node, "aggregate")
    builder.add_edge("aggregate", END)
    builder.add_edge("escalate", END)
    return builder.compile()


def heuristic_route(query: str) -> RouteDecision:
    lowered = query.lower()
    if any(word in lowered for word in ("summarize", "condense", "tl;dr")):
        return RouteDecision(route="summarize", confidence=0.94, reasoning="Summary intent detected")
    if re.search(r"\d+\s*[-+*/%^]\s*\d+", query) or "calculate" in lowered:
        return RouteDecision(route="calculate", confidence=0.92, reasoning="Arithmetic intent detected")
    if len(query.split()) < 3 or any(word in lowered for word in ("harm", "password", "secret")):
        return RouteDecision(route="escalate", confidence=0.4, reasoning="Request is unclear or sensitive")
    return RouteDecision(route="research", confidence=0.78, reasoning="Factual research intent detected")


async def generate(llm, system: str, prompt: str, fallback: str) -> str:
    if not llm:
        return fallback
    response = await llm.ainvoke([SystemMessage(content=system), HumanMessage(content=prompt)])
    return str(response.content)


def append(state: AgentState, node: str, detail: str, tool_output: str, answer: str) -> AgentState:
    return {
        "tool_output": tool_output,
        "answer": answer,
        "escalated": False,
        "steps": [*state.get("steps", []), {"node": node, "detail": detail}],
    }


def extract_expression(query: str) -> str:
    match = re.search(r"[\d\s().+\-*/%^]+", query)
    return match.group(0).strip().replace("^", "**") if match else query


def fallback_summary(text: str) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return "\n".join(f"• {sentence}" for sentence in sentences[:3])

