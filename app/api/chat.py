import json
import logging
from typing import Any, AsyncIterator, Dict

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.database import get_db
from app.core.rate_limit import RateLimitResult, check_chat_rate_limit
from app.graph.workflow import (
    kognit_graph,
    llm_gateway,
)
from app.models.chat import Conversation
from app.models.course import Course
from app.models.user import User
from app.schemas.chat import ChatRequest
from app.services.chat.persistence import chat_persistence
from app.services.management.permissions import can_access_course
from app.services.management.quota_manager import (
    enforce_user_chat_quota,
    record_chat_usage,
)
from app.services.memory.extractor import memory_extractor
from app.services.memory.long_term import long_term_memory
from app.services.rag.verifier import AnswerVerifier
from app.services.session.manager import session_manager

router = APIRouter(
    prefix="/chat",
    tags=["Chat"],
)

logger = logging.getLogger("kognit.chat")
answer_verifier = AnswerVerifier()


def sse_event(
    payload: Dict[str, Any],
) -> str:
    return (
        f"data: "
        f"{json.dumps(payload, ensure_ascii=False)}"
        f"\n\n"
    )


def rate_limit_chat(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RateLimitResult:
    return enforce_user_chat_quota(db, current_user)


@router.post("/stream")
async def chat_stream_endpoint(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    rate_limit: RateLimitResult = Depends(rate_limit_chat),
):
    course_obj = db.scalar(
        select(Course).where(Course.code == payload.course_code.strip().upper())
    )
    if course_obj is not None and not can_access_course(db, current_user, course_obj.id):
        raise HTTPException(
            status_code=403,
            detail="You are not enrolled in or assigned to this course.",
        )

    session_id = (
        payload.session_id
        or "default_session"
    )

    conversation = (
        chat_persistence.get_or_create_conversation(
            db=db,
            session_id=session_id,
            user_id=current_user.id,
            course_code=payload.course_code,
        )
    )

    server_history = (
        session_manager.get_context(
            current_user.id,
            session_id,
            payload.course_code,
        )
    )

    previous_state = session_manager.get_state(
        current_user.id,
        session_id,
    ) or {}

    if server_history:
        history = server_history
    else:
        history = (
            chat_persistence.get_history(
                db=db,
                conversation_id=conversation.id,
                limit=12,
            )
        )

    if not history:
        history = []

    if (
        not history
        and previous_state.get(
            "course_code",
            "",
        ).upper()
        == payload.course_code.upper()
    ):
        previous_query = previous_state.get("query")
        previous_answer = previous_state.get("answer")

        if previous_query and previous_answer:
            history = [
                {
                    "role": "user",
                    "content": previous_query,
                },
                {
                    "role": "assistant",
                    "content": previous_answer,
                },
            ]

    initial_state = {
        "query": payload.query,
        "course_code": payload.course_code,
        "history": history,
        "top_k": payload.top_k or 3,
        "user_id": str(current_user.id),
        "session_id": session_id,
        "previous_state": previous_state,
    }

    async def event_generator() -> AsyncIterator[str]:
        accumulated_answer = ""
        metadata_sent = False
        standalone_query = payload.query
        response_type = "TECHNICAL"
        decision = "UNKNOWN"
        citations = []
        final_context = []
        grounding = {}
        off_topic_parts = []
        verification = None

        try:
            async for chunk in (
                kognit_graph.astream(
                    initial_state,
                    config={
                        "configurable": {
                            "db": db,
                        }
                    },
                    stream_mode=[
                        "custom",
                        "updates",
                    ],
                    version="v2",
                )
            ):
                chunk_type = chunk.get("type")

                if chunk_type == "custom":
                    data = chunk.get("data", {})

                    if not isinstance(data, dict):
                        continue

                    if data.get("type") != "token":
                        continue

                    content = data.get("content", "")

                    if not content:
                        continue

                    accumulated_answer += content

                    yield sse_event(
                        {
                            "type": "token",
                            "content": content,
                        }
                    )

                    continue

                if chunk_type != "updates":
                    continue

                update_data = chunk.get("data", {})

                if not isinstance(update_data, dict):
                    continue

                for node_name, node_update in update_data.items():
                    if not isinstance(node_update, dict):
                        continue

                    if node_name == "condenser":
                        standalone_query = node_update.get(
                            "standalone_query",
                            standalone_query,
                        )
                        continue

                    if node_name == "crag":
                        decision = node_update.get(
                            "crag_decision",
                            "UNKNOWN",
                        )

                        citations = node_update.get(
                            "citations",
                            [],
                        )

                        response_type = node_update.get(
                            "response_type",
                            "TECHNICAL",
                        )

                        if not metadata_sent:
                            metadata_sent = True

                            yield sse_event(
                                {
                                    "type": "metadata",
                                    "crag_decision": decision,
                                    "citations": citations,
                                    "model_used": llm_gateway.model_name,
                                    "standalone_query": standalone_query,
                                    "response_type": response_type,
                                }
                            )

                        continue

                    if node_name == "conversational_handler":
                        response_type = node_update.get(
                            "response_type",
                            "CONVERSATIONAL",
                        )

                        decision = node_update.get(
                            "crag_decision",
                            "CONVERSATIONAL",
                        )

                        citations = node_update.get(
                            "citations",
                            [],
                        )

                        answer = node_update.get(
                            "answer",
                            "",
                        )

                        if not metadata_sent:
                            metadata_sent = True

                            yield sse_event(
                                {
                                    "type": "metadata",
                                    "crag_decision": decision,
                                    "citations": citations,
                                    "model_used": llm_gateway.model_name,
                                    "standalone_query": standalone_query,
                                    "response_type": response_type,
                                }
                            )

                        if answer and not accumulated_answer:
                            accumulated_answer = answer

                            yield sse_event(
                                {
                                    "type": "token",
                                    "content": answer,
                                }
                            )

                        continue

                    if node_name == "generator":
                        final_answer = node_update.get(
                            "answer",
                            "",
                        )

                        if final_answer and not accumulated_answer:
                            accumulated_answer = final_answer

                            yield sse_event(
                                {
                                    "type": "token",
                                    "content": final_answer,
                                }
                            )

                        continue

                    if node_name == "finalize":
                        response_type = node_update.get(
                            "response_type",
                            response_type,
                        )

                        decision = node_update.get(
                            "crag_decision",
                            decision,
                        )

                        citations = node_update.get(
                            "citations",
                            citations,
                        )

                        final_context = node_update.get(
                            "final_context",
                            final_context,
                        )

                        grounding = node_update.get(
                            "grounding",
                            grounding,
                        )

                        off_topic_parts = node_update.get(
                            "off_topic_parts",
                            off_topic_parts,
                        )

                        final_answer = node_update.get(
                            "answer",
                            "",
                        )

                        if final_answer and not accumulated_answer:
                            accumulated_answer = final_answer

                        if not metadata_sent:
                            metadata_sent = True

                            yield sse_event(
                                {
                                    "type": "metadata",
                                    "crag_decision": decision,
                                    "citations": citations,
                                    "grounding": grounding,
                                    "model_used": llm_gateway.model_name,
                                    "standalone_query": standalone_query,
                                    "response_type": response_type,
                                }
                            )

                        if (
                            response_type == "TECHNICAL"
                            and accumulated_answer
                            and final_context
                        ):
                            try:
                                verify_question = (
                                    standalone_query
                                    if off_topic_parts and standalone_query
                                    else payload.query
                                )
                                verification = answer_verifier.verify(
                                    question=verify_question,
                                    answer=accumulated_answer,
                                    evidence_chunks=final_context,
                                )
                            except Exception:
                                logger.exception(
                                    "Post-stream answer verification failed"
                                )
                                verification = None

                            if verification is not None:
                                yield sse_event(
                                    {
                                        "type": "verification",
                                        "verification": verification,
                                        "grounding": grounding,
                                    }
                                )

                        continue

            if accumulated_answer:
                is_unanswered = decision in {"NOT_FOUND", "INSUFFICIENT"}
                user_msg = chat_persistence.save_message(
                    db=db,
                    conversation_id=conversation.id,
                    role="user",
                    content=payload.query,
                )
                if is_unanswered:
                    user_msg.is_unanswered = True
                    db.commit()

                chat_persistence.save_message(
                    db=db,
                    conversation_id=conversation.id,
                    role="assistant",
                    content=accumulated_answer,
                    metadata={
                        "citations": citations,
                        "crag_decision": decision,
                        "response_type": response_type,
                        "standalone_query": standalone_query,
                        "grounding": grounding,
                        "verification": verification,
                    },
                )
                approx_tokens = max(
                    1, (len(payload.query) + len(accumulated_answer)) // 4
                )
                try:
                    record_chat_usage(
                        db,
                        user_id=current_user.id,
                        course_code=payload.course_code,
                        tokens=approx_tokens,
                    )
                except Exception:
                    logger.warning("Failed recording chat usage metrics")

                session_manager.add_message(
                    current_user.id,
                    session_id,
                    "user",
                    payload.query,
                    payload.course_code,
                )

                session_manager.add_message(
                    current_user.id,
                    session_id,
                    "assistant",
                    accumulated_answer,
                    payload.course_code,
                    metadata={
                        "citations": citations,
                        "crag_decision": decision,
                        "response_type": response_type,
                        "grounding": grounding,
                        "verification": verification,
                    },
                )

                redis_state = {
                    "user_id": str(current_user.id),
                    "session_id": session_id,
                    "course_code": payload.course_code,
                    "query": payload.query,
                    "intent": (
                        response_type
                        if response_type in {
                            "CONVERSATIONAL",
                            "OFF_TOPIC",
                            "OUT_OF_SCOPE",
                        }
                        else "TECHNICAL"
                    ),
                    "standalone_query": standalone_query,
                    "response_type": response_type,
                    "crag_decision": decision,
                    "citations": citations,
                    "answer": accumulated_answer,
                }

                session_manager.set_state(
                    current_user.id,
                    session_id,
                    redis_state,
                )

                extracted_memories = memory_extractor.extract(payload.query)

                for memory in extracted_memories:
                    existing_memory = long_term_memory.get_memory(
                        db=db,
                        user_id=current_user.id,
                        memory_key=memory.memory_key,
                    )

                    if existing_memory:
                        existing_memory.memory_value = memory.memory_value
                        existing_memory.memory_type = memory.memory_type
                        existing_memory.importance = memory.importance

                        db.commit()
                        db.refresh(existing_memory)

                    else:
                        long_term_memory.save_memory(
                            db=db,
                            user_id=current_user.id,
                            memory_key=memory.memory_key,
                            memory_value=memory.memory_value,
                            memory_type=memory.memory_type,
                            importance=memory.importance,
                        )

            yield sse_event(
                {
                    "type": "done",
                }
            )

        except Exception:
            logger.exception("LangGraph streaming failed")

            yield sse_event(
                {
                    "type": "error",
                    "content": (
                        "An internal error occurred "
                        "while processing your request."
                    ),
                }
            )
            return

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "X-Content-Type-Options": "nosniff",
            "X-RateLimit-Limit": str(rate_limit.limit),
            "X-RateLimit-Remaining": str(rate_limit.remaining),
            "X-RateLimit-Reset": str(rate_limit.retry_after),
        },
    )


@router.get("/sessions")
def list_chat_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Return all persisted conversations belonging to the
    currently authenticated user.

    PostgreSQL is the source of truth for durable chat history.
    """

    conversations = db.scalars(
        select(Conversation)
        .where(
            Conversation.user_id == current_user.id
        )
        .order_by(
            Conversation.updated_at.desc()
        )
    ).all()

    sessions = []

    for conversation in conversations:
        messages = chat_persistence.get_messages(
            db=db,
            conversation_id=conversation.id,
            limit=100,
        )

        first_user_message = next(
            (
                message
                for message in messages
                if message.role == "user"
            ),
            None,
        )

        title = (
            conversation.title
            or (
                first_user_message.content
                if first_user_message
                else None
            )
            or "New session"
        )

        sessions.append(
            {
                "session_id": conversation.session_id,
                "title": title[:255],
                "course_code": (
                    conversation.course.code
                    if conversation.course
                    else None
                ),
                "message_count": len(messages),
                "created_at": (
                    conversation.created_at.isoformat()
                    if conversation.created_at
                    else None
                ),
                "updated_at": (
                    conversation.updated_at.isoformat()
                    if conversation.updated_at
                    else None
                ),
            }
        )

    return {
        "sessions": sessions,
        "count": len(sessions),
    }


@router.get("/session/{session_id}")
def get_chat_session(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Return one complete persisted conversation.

    Access is scoped to the authenticated user.
    """

    conversation = db.scalar(
        select(Conversation).where(
            Conversation.user_id == current_user.id,
            Conversation.session_id == session_id,
        )
    )

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    messages = chat_persistence.get_messages(
        db=db,
        conversation_id=conversation.id,
        limit=100,
    )

    return {
        "session_id": conversation.session_id,
        "title": (
            conversation.title
            or "New session"
        ),
        "course_code": (
            conversation.course.code
            if conversation.course
            else None
        ),
        "messages": [
            {
                "id": message.id,
                "role": message.role,
                "content": message.content,
                "metadata": (
                    message.message_metadata
                    or {}
                ),
                "created_at": (
                    message.created_at.isoformat()
                    if message.created_at
                    else None
                ),
            }
            for message in messages
        ],
    }


@router.delete("/session/{session_id}")
def clear_session_endpoint(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Permanently delete a persisted conversation belonging to the
    currently authenticated user, then clear its Redis session state.
    """

    conversation = db.scalar(
        select(Conversation).where(
            Conversation.user_id == current_user.id,
            Conversation.session_id == session_id,
        )
    )

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    db.delete(conversation)
    db.commit()

    session_manager.clear_session(
        current_user.id,
        session_id,
    )

    return {
        "status": "cleared",
        "session_id": session_id,
        "user_id": str(current_user.id),
    }