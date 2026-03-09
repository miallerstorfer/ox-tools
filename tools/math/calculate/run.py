#!/usr/bin/env python3
"""calculate — Safe mathematical expression evaluator using AST parsing."""

import ast
import json
import math
import operator
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

MAX_EXPRESSION_LENGTH = 500
MAX_RESULT_MAGNITUDE = 10 ** 15  # prevent overflow / DoS
MAX_POWER_EXPONENT = 1000

SAFE_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

SAFE_FUNCTIONS = {
    "sqrt": lambda x: Decimal(str(math.sqrt(float(x)))),
    "abs": lambda x: abs(x),
    "round": lambda x, n=0: Decimal(str(round(float(x), int(n)))),
    "min": lambda *args: min(args),
    "max": lambda *args: max(args),
    "ceil": lambda x: Decimal(str(math.ceil(float(x)))),
    "floor": lambda x: Decimal(str(math.floor(float(x)))),
    "log": lambda x: Decimal(str(math.log(float(x)))),
    "log10": lambda x: Decimal(str(math.log10(float(x)))),
    "pow": lambda x, y: _safe_pow(x, y),
}


def _safe_pow(base, exp):
    """Power with overflow protection."""
    if abs(float(exp)) > MAX_POWER_EXPONENT:
        raise ValueError(f"Exponent too large: {exp} (max {MAX_POWER_EXPONENT})")
    return Decimal(str(float(base) ** float(exp)))


def _eval_node(node):
    """Recursively evaluate an AST node safely."""
    # Number literal
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return Decimal(str(node.value))

    # Unary operator (-x, +x)
    if isinstance(node, ast.UnaryOp):
        op_type = type(node.op)
        if op_type not in SAFE_OPERATORS:
            raise ValueError(f"Unsupported unary operator: {op_type.__name__}")
        operand = _eval_node(node.operand)
        return SAFE_OPERATORS[op_type](operand)

    # Binary operator (x + y, x * y, etc.)
    if isinstance(node, ast.BinOp):
        op_type = type(node.op)
        if op_type not in SAFE_OPERATORS:
            raise ValueError(f"Unsupported operator: {op_type.__name__}")
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        # Overflow protection for power
        if op_type == ast.Pow and abs(float(right)) > MAX_POWER_EXPONENT:
            raise ValueError(f"Exponent too large: {right} (max {MAX_POWER_EXPONENT})")
        result = SAFE_OPERATORS[op_type](left, right)
        if isinstance(result, (int, float, Decimal)) and abs(float(result)) > MAX_RESULT_MAGNITUDE:
            raise ValueError(f"Result too large (>{MAX_RESULT_MAGNITUDE})")
        return result

    # Function call — only whitelisted
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name):
            raise ValueError("Only simple function calls allowed (no methods, no attributes)")
        func_name = node.func.id
        if func_name not in SAFE_FUNCTIONS:
            raise ValueError(f"Function not allowed: {func_name}")
        args = [_eval_node(arg) for arg in node.args]
        return SAFE_FUNCTIONS[func_name](*args)

    raise ValueError(f"Unsupported expression element: {type(node).__name__}")


def safe_eval(expression: str) -> Decimal:
    """Parse and evaluate a mathematical expression safely."""
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as e:
        raise ValueError(f"Invalid expression syntax: {e}")

    return _eval_node(tree.body)


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    expression = input_data.get("expression", "").strip()
    precision = min(input_data.get("precision", 10), 20)

    if not expression:
        json.dump({"error": "No expression provided"}, sys.stdout)
        sys.exit(1)

    if len(expression) > MAX_EXPRESSION_LENGTH:
        json.dump({"error": f"Expression too long ({len(expression)} chars, max {MAX_EXPRESSION_LENGTH})"}, sys.stdout)
        sys.exit(1)

    try:
        result = safe_eval(expression)
        # Round to requested precision
        if precision >= 0:
            quantize_str = "1." + "0" * precision if precision > 0 else "1"
            result = result.quantize(Decimal(quantize_str), rounding=ROUND_HALF_UP)

        json.dump({
            "expression": expression,
            "result": str(result),
            "numeric": float(result),
        }, sys.stdout, ensure_ascii=False)

    except (ValueError, InvalidOperation, ZeroDivisionError, OverflowError) as e:
        json.dump({"error": str(e)}, sys.stdout)
        sys.exit(1)


if __name__ == "__main__":
    main()
