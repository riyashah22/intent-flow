import ast
import operator

import httpx

OPERATORS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
    ast.USub: operator.neg,
}


def calculate(expression: str) -> str:
    """Evaluate arithmetic without eval, imports, names, or function calls."""
    def visit(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
            return float(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](visit(node.left), visit(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](visit(node.operand))
        raise ValueError("Only arithmetic expressions are allowed")

    return str(visit(ast.parse(expression, mode="eval")))


async def research(query: str) -> str:
    """Fetch bounded public search context from DuckDuckGo's instant-answer API."""
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(
            "https://api.duckduckgo.com/",
            params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
        )
        response.raise_for_status()
        data = response.json()
    items = [data.get("AbstractText", "")]
    items.extend(topic.get("Text", "") for topic in data.get("RelatedTopics", [])[:4])
    context = "\n".join(item for item in items if item)
    return context or "No reliable instant-answer context was found."

