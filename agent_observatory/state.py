from typing import Literal, TypedDict

Route = Literal["research", "calculate", "summarize", "escalate"]


class AgentState(TypedDict, total=False):
    query: str
    route: Route
    confidence: float
    reasoning: str
    tool_output: str
    answer: str
    escalated: bool
    steps: list[dict[str, object]]

