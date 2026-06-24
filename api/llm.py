"""
LLM provider adapter — Gemini 2.5 Flash via the stable generateContent REST API.

All provider-specific logic lives here so the chat router stays provider-agnostic.
Our internal tool/message format is OpenAI-style; this module converts to/from
Gemini's `functionDeclarations` / `functionCall` / `functionResponse` shapes.
"""

import os
import asyncio
from typing import Optional
import httpx
from dotenv import load_dotenv

load_dotenv()  # load GEMINI_API_KEY from project .env

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-pro")
# If the primary model is rate-limited (429) or overloaded (503), fall back to a
# higher-quota model so the chat keeps working. Pro has a small free-tier daily
# quota; flash has ~1,500 req/day.
FALLBACK_MODEL = os.environ.get("GEMINI_FALLBACK_MODEL", "gemini-2.5-flash")
API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"

# JSON-schema type -> Gemini type (Gemini accepts uppercase OpenAPI types)
_TYPE_MAP = {
    "object": "OBJECT",
    "string": "STRING",
    "integer": "INTEGER",
    "number": "NUMBER",
    "boolean": "BOOLEAN",
    "array": "ARRAY",
}


def is_configured() -> bool:
    return bool(GEMINI_API_KEY) and GEMINI_API_KEY != "your_key_here"


def _convert_schema(schema: dict) -> dict:
    """Recursively convert an OpenAI/JSON-schema params object to Gemini format."""
    out: dict = {}
    if "type" in schema:
        out["type"] = _TYPE_MAP.get(schema["type"], schema["type"].upper())
    if "description" in schema:
        out["description"] = schema["description"]
    if "enum" in schema:
        out["enum"] = schema["enum"]
    if "properties" in schema:
        out["properties"] = {k: _convert_schema(v) for k, v in schema["properties"].items()}
    if "required" in schema:
        out["required"] = schema["required"]
    if "items" in schema:
        out["items"] = _convert_schema(schema["items"])
    return out


def to_gemini_tools(openai_tools: list[dict]) -> list[dict]:
    """Convert OpenAI-style tool list -> Gemini [{functionDeclarations: [...]}]."""
    declarations = []
    for t in openai_tools:
        fn = t.get("function", t)
        params = fn.get("parameters", {"type": "object", "properties": {}})
        decl = {
            "name": fn["name"],
            "description": fn.get("description", ""),
        }
        # Gemini rejects empty parameter objects; only include when there are props
        if params.get("properties"):
            decl["parameters"] = _convert_schema(params)
        declarations.append(decl)
    return [{"functionDeclarations": declarations}]


def to_gemini_contents(history: list[dict]) -> tuple[Optional[dict], list[dict]]:
    """
    Convert our [{role, content}] history -> (system_instruction, contents).
    role "system" -> system_instruction; "user"/"assistant" -> user/model turns.
    """
    system_instruction = None
    contents: list[dict] = []
    for m in history:
        role = m.get("role")
        content = m.get("content", "")
        if role == "system":
            system_instruction = {"parts": [{"text": content}]}
        elif role == "assistant":
            contents.append({"role": "model", "parts": [{"text": content}]})
        else:  # user
            contents.append({"role": "user", "parts": [{"text": content}]})
    return system_instruction, contents


async def gemini_generate(
    contents: list[dict],
    tools: list[dict],
    system_instruction: Optional[dict] = None,
) -> dict:
    """
    Call Gemini generateContent (non-streaming) and return the first candidate's
    content dict: {"role": "model", "parts": [ {text|functionCall}, ... ]}.

    Raises httpx errors; caller handles them.
    """
    body: dict = {
        "contents": contents,
        "tools": tools,
        "generationConfig": {"temperature": 0.1},
    }
    if system_instruction:
        body["systemInstruction"] = system_instruction

    timeout = httpx.Timeout(connect=5.0, read=60.0, write=30.0, pool=5.0)
    # Retry transient overload/rate-limit errors (503/429/500) with exponential
    # backoff per model, then fall back to the lighter model if still overloaded.
    RETRYABLE = {429, 500, 503}
    MAX_ATTEMPTS = 3
    models_to_try = [MODEL] + ([FALLBACK_MODEL] if FALLBACK_MODEL != MODEL else [])
    data = None
    last_resp: Optional[httpx.Response] = None

    async with httpx.AsyncClient(timeout=timeout) as client:
        for model in models_to_try:
            url = f"{API_ROOT}/{model}:generateContent"
            for attempt in range(MAX_ATTEMPTS):
                resp = await client.post(url, params={"key": GEMINI_API_KEY}, json=body)
                last_resp = resp
                if resp.status_code in RETRYABLE:
                    if attempt < MAX_ATTEMPTS - 1:
                        await asyncio.sleep(2 ** attempt)  # 1s, 2s
                        continue
                    break  # exhausted this model's retries → try next model
                resp.raise_for_status()
                data = resp.json()
                break
            if data is not None:
                break

    if data is None:
        # All models/attempts failed — surface the last error to the caller
        if last_resp is not None:
            last_resp.raise_for_status()
        return {"role": "model", "parts": [{"text": ""}]}

    candidates = data.get("candidates", [])
    if not candidates:
        return {"role": "model", "parts": [{"text": ""}]}
    return candidates[0].get("content", {"role": "model", "parts": [{"text": ""}]})


def extract_parts(content: dict) -> tuple[str, list[dict]]:
    """Split a model content dict into (text, function_calls)."""
    text_chunks: list[str] = []
    function_calls: list[dict] = []
    for part in content.get("parts", []):
        if "functionCall" in part:
            function_calls.append(part["functionCall"])  # {name, args}
        elif "text" in part and part["text"]:
            text_chunks.append(part["text"])
    return "".join(text_chunks), function_calls


def function_response_content(name: str, response_obj: dict) -> dict:
    """Build the Gemini content turn that returns a tool result to the model."""
    return {
        "role": "user",
        "parts": [{"functionResponse": {"name": name, "response": response_obj}}],
    }
