"""
AI Chat endpoint — Gemini 2.5 Flash with tool calling + persistent threads.

- Provider specifics live in api/llm.py (Gemini generateContent + function calling).
- Tools call our own FastAPI report/dashboard endpoints via httpx.
- Conversations persist in chat_threads / chat_messages (SQLite).
"""

import json
import asyncio
from datetime import date, datetime
from typing import List, Optional, AsyncGenerator

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from api.auth import Principal, get_current_user, oauth2_scheme
from api.database import get_db
from api.models import ChatThread, ChatMessage
from api.schemas.chat import (
    ChatThreadSummary, ChatThreadDetail, ChatMessageOut,
    ChatThreadRename, ChatSendRequest,
)
from api import llm
import ai_tools  # shared tool spec (single source for chat + MCP)

router = APIRouter(prefix="/ai", tags=["ai"])

# Tools come from the shared spec; execution is a generic pass-through dispatcher.
TOOLS = ai_tools.openai_tools()
TOOL_LABELS = ai_tools.tool_labels()
execute_tool = ai_tools.call_tool

SYSTEM_PROMPT = f"""You are an AI assistant for TechCorp's Employee Management ERP system. Today is {date.today().strftime("%B %d, %Y")}.

You help HR managers, administrators, and executives query real data across 2,000+ employees, 14 departments, 25 teams, and 8 offices (India + Singapore + Australia).

You have tools for: org counts, headcount breakdowns, salary analytics & comparisons, top earners / rankings, individual compensation, payroll reports & trends, attendance reports & rankings, leave analytics, teams, departments & heads, employee lookup & filtered search, skills/certifications, and demographics.

RULES:
- ALWAYS call a tool to fetch real data before answering. Never invent numbers.
- For superlatives ("highest paid", "most absences", "largest team") use the ranking tools (get_top_earners, get_attendance_ranking, etc.) — do NOT guess.
- Pass filters by NAME (e.g. department="Software", level="L9"); you don't need numeric IDs.
- Data ranges: payroll covers 2025–2026 (use year=2025 for "last year"); attendance covers 2026 (Jan–Jun) only. If a tool returns no data for a period, say so.
- VPs = level L9, C-suite = level L10, Directors = L8.
- After receiving tool results, answer concisely in **Markdown**: use **bold** for key figures and **tables** for any list/ranking. Format INR sensibly (e.g. "₹1.6 Cr", "₹18,00,000").
- You may call multiple tools across turns to fully answer (e.g. compare two departments).
- If the question needs no data, answer directly."""

def sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"


# ─────────────────────────────────────────────────────────────────────────────
# Thread CRUD
# ─────────────────────────────────────────────────────────────────────────────

def _owned_thread(thread_id: int, db: Session, principal: Principal) -> ChatThread:
    """Threads are private to their owner (admin can access all)."""
    thread = db.get(ChatThread, thread_id)
    if not thread or (thread.user_id != principal.id and principal.role != "admin"):
        raise HTTPException(status_code=404, detail="Thread not found")
    return thread


@router.get("/threads", response_model=List[ChatThreadSummary])
def list_threads(
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    rows = (
        db.query(
            ChatThread,
            func.count(ChatMessage.id).label("message_count"),
        )
        .outerjoin(ChatMessage, ChatMessage.thread_id == ChatThread.id)
        .filter(ChatThread.user_id == principal.id)
        .group_by(ChatThread.id)
        .order_by(ChatThread.updated_at.desc())
        .all()
    )
    out = []
    for thread, count in rows:
        summary = ChatThreadSummary.model_validate(thread)
        summary.message_count = count
        out.append(summary)
    return out


@router.post("/threads", response_model=ChatThreadSummary, status_code=201)
def create_thread(
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    thread = ChatThread(title="New Chat", user_id=principal.id)
    db.add(thread)
    db.commit()
    db.refresh(thread)
    return ChatThreadSummary.model_validate(thread)


@router.get("/threads/{thread_id}", response_model=ChatThreadDetail)
def get_thread(
    thread_id: int,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    return ChatThreadDetail.model_validate(_owned_thread(thread_id, db, principal))


@router.patch("/threads/{thread_id}", response_model=ChatThreadSummary)
def rename_thread(
    thread_id: int,
    payload: ChatThreadRename,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    thread = _owned_thread(thread_id, db, principal)
    thread.title = payload.title.strip()[:200] or "New Chat"
    db.commit()
    db.refresh(thread)
    return ChatThreadSummary.model_validate(thread)


@router.delete("/threads/{thread_id}", status_code=204)
def delete_thread(
    thread_id: int,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    thread = _owned_thread(thread_id, db, principal)
    db.delete(thread)
    db.commit()


# ─────────────────────────────────────────────────────────────────────────────
# Chat (streaming, persistent)
# ─────────────────────────────────────────────────────────────────────────────

def _title_from(message: str) -> str:
    words = message.strip().split()
    title = " ".join(words[:7])
    if len(title) > 48:
        title = title[:48].rstrip() + "…"
    return title or "New Chat"


@router.post("/chat")
async def chat(
    payload: ChatSendRequest,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
    raw_token: str = Depends(oauth2_scheme),
):
    if not llm.is_configured():
        async def err():
            yield sse({"content": "⚠️ GEMINI_API_KEY is not set. Add it to your .env file (get a free key at aistudio.google.com)."})
            yield "data: [DONE]\n\n"
        return StreamingResponse(err(), media_type="text/event-stream")

    user_text = payload.message.strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="Empty message")

    # Resolve / create thread (owner-scoped)
    thread: Optional[ChatThread] = None
    if payload.thread_id:
        thread = _owned_thread(payload.thread_id, db, principal)
    if not thread:
        thread = ChatThread(title=_title_from(user_text), user_id=principal.id)
        db.add(thread)
        db.commit()
        db.refresh(thread)
    elif thread.title == "New Chat":
        thread.title = _title_from(user_text)

    # Persist user message
    db.add(ChatMessage(thread_id=thread.id, role="user", content=user_text))
    db.commit()

    # Build history for the model (system + prior turns)
    history: List[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]
    for m in thread.messages:
        history.append({"role": m.role, "content": m.content})

    thread_id = thread.id
    thread_title = thread.title

    gemini_tools = llm.to_gemini_tools(TOOLS)

    async def stream() -> AsyncGenerator[str, None]:
        # Tell the UI which thread this is (so the sidebar updates immediately)
        yield sse({"thread_id": thread_id, "title": thread_title})

        system_instruction, contents = llm.to_gemini_contents(history)
        tools_used: List[str] = []
        final_text = ""
        empty_retries = 0

        for _ in range(6):  # tool-call rounds (+1 for an empty-response retry)
            try:
                model_content = await llm.gemini_generate(contents, gemini_tools, system_instruction)
            except httpx.ConnectError:
                final_text = "⚠️ Could not reach Gemini. Check your network connection."
                yield sse({"content": final_text})
                break
            except httpx.HTTPStatusError as e:
                detail = ""
                try:
                    detail = e.response.json().get("error", {}).get("message", "")
                except Exception:
                    detail = e.response.text[:200]
                final_text = f"⚠️ Gemini API error ({e.response.status_code}): {detail}"
                yield sse({"content": final_text})
                break
            except Exception as e:
                final_text = f"⚠️ Gemini error: {e}"
                yield sse({"content": final_text})
                break

            text, function_calls = llm.extract_parts(model_content)

            if not function_calls:
                # Gemini occasionally returns an empty candidate — retry once.
                if not text and empty_retries < 1:
                    empty_retries += 1
                    continue
                # Final answer — stream it smoothly
                final_text = text or "I couldn't generate a response. Please try again."
                buffer = ""
                for ch in final_text:
                    buffer += ch
                    if ch in (" ", "\n", ".", ",", "!", "?", ":", ";"):
                        yield sse({"content": buffer})
                        buffer = ""
                        if ch in ("\n", ".", "!", "?"):
                            await asyncio.sleep(0.008)
                if buffer:
                    yield sse({"content": buffer})
                break

            # Append the model's function-call turn, then execute each tool
            contents.append(model_content)
            for fc in function_calls:
                name = fc.get("name", "")
                args = fc.get("args", {}) or {}
                tools_used.append(name)
                yield sse({"status": TOOL_LABELS.get(name, f"Running {name}…")})
                # Tools call the API with the requester's own JWT — RBAC is
                # enforced there, so chat can never leak beyond the user's role.
                result = await execute_tool(name, args, auth_token=raw_token)
                contents.append(llm.function_response_content(name, result))
        else:
            if not final_text:
                final_text = "I was unable to complete the query after several attempts."
                yield sse({"content": final_text})

        # Persist the assistant message (use a fresh session — request session is closed by now)
        from api.database import SessionLocal
        s = SessionLocal()
        try:
            s.add(ChatMessage(
                thread_id=thread_id,
                role="assistant",
                content=final_text,
                tools_used=",".join(dict.fromkeys(tools_used)) or None,
            ))
            t = s.get(ChatThread, thread_id)
            if t:
                t.updated_at = datetime.utcnow()
            s.commit()
        finally:
            s.close()

        yield "data: [DONE]\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")
