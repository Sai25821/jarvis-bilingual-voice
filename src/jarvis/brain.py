"""Conversational brain: safe math evaluation, offline helpful responses & optional live LLM."""

from __future__ import annotations

import ast
import operator
import os
import re
from typing import Any

import httpx

_OPS: dict[type[Any], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def safe_eval_math(expr: str) -> float | None:
    """Safely evaluate basic arithmetic without Python eval()."""
    cleaned = expr.lower()
    cleaned = cleaned.replace("plus", "+").replace("minus", "-")
    cleaned = cleaned.replace("times", "*").replace("multiplied by", "*").replace("x", "*")
    cleaned = cleaned.replace("divided by", "/").replace("over", "/")
    cleaned = re.sub(r"[^0-9+\-*/().\s]", "", cleaned).strip()
    if not cleaned or not any(op in cleaned for op in "+-*/"):
        return None
    try:
        node = ast.parse(cleaned, mode="eval").body
    except SyntaxError:
        return None

    def _walk(n: ast.AST) -> float:
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return float(_OPS[type(n.op)](_walk(n.operand)))
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            left = _walk(n.left)
            right = _walk(n.right)
            if isinstance(n.op, ast.Pow) and abs(right) > 12:
                raise ValueError("Exponent too large")
            return float(_OPS[type(n.op)](left, right))
        raise ValueError("Unsupported expression")

    try:
        return _walk(node)
    except Exception:
        return None


def ask_optional_llm(query: str, lang: str = "en") -> str | None:
    """Call OpenAI-compatible or Gemini API if key is configured in environment."""
    lang_instruction = (
        "Reply briefly (1-2 spoken sentences) in natural Telugu script."
        if lang in {"te", "tenglish"}
        else "Reply briefly (1-2 spoken sentences) in clear, friendly English."
    )
    sys_prompt = f"You are Jarvis, a hands-free desktop voice assistant for Sai in Dublin, Ireland. {lang_instruction}"

    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    if openai_key:
        base = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        try:
            with httpx.Client(timeout=20.0) as client:
                r = client.post(
                    f"{base}/chat/completions",
                    headers={"Authorization": f"Bearer {openai_key}"},
                    json={
                        "model": model,
                        "temperature": 0.4,
                        "max_tokens": 180,
                        "messages": [
                            {"role": "system", "content": sys_prompt},
                            {"role": "user", "content": query},
                        ],
                    },
                )
                r.raise_for_status()
                return str(r.json()["choices"][0]["message"]["content"]).strip()
        except Exception:
            return None

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key:
        model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}"
        try:
            with httpx.Client(timeout=20.0) as client:
                r = client.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": f"{sys_prompt}\n\nUser: {query}"}]}],
                    },
                )
                r.raise_for_status()
                return str(r.json()["candidates"][0]["content"]["parts"][0]["text"]).strip()
        except Exception:
            return None

    return None
