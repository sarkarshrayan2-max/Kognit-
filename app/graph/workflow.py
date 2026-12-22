import hashlib
import logging
import uuid
from typing import Any, Dict, List, Optional, TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph

from app.services.llm.gateway import LLMGateway
from app.services.memory.long_term import long_term_memory
from app.services.rag.citations import (
    build_validated_citations,
    estimate_grounding,
)
from app.services.rag.condenser import QueryCondenser
from app.services.rag.crag import CRAGEvaluator
from app.services.retrieval.fusion import HybridRetriever

logger = logging.getLogger("kognit.workflow")

retriever = HybridRetriever()
crag_evaluator = CRAGEvaluator()
condenser = QueryCondenser()
llm_gateway = LLMGateway()


class GraphState(TypedDict, total=False):
    query: str
    course_code: str
    history: List[Dict[str, str]]
    top_k: int
    user_id: str
    session_id: str
    intent: str
    standalone_query: str
    off_topic_parts: List[str]
    long_term_memories: List[Dict[str, Any]]
    local_chunks: List[Dict[str, Any]]
    final_context: List[Dict[str, Any]]
    crag_decision: str
    citations: List[Dict[str, Any]]
    grounding: Dict[str, Any]
    response_type: str
    answer: Optional[str]
    previous_state: Dict[str, Any]


def condense_node(
    state: GraphState,
) -> Dict[str, Any]:
    intent, standalone_query, off_topic_parts = condenser.analyze_detailed(
        query=state["query"],
        history=state.get("history", []),
        course_code=state["course_code"],
    )

    if not standalone_query:
        standalone_query = state["query"]

    logger.info(
        "Intent=%s | Query=%s | Standalone=%s | OffTopicParts=%s",
        intent,
        state["query"],
        standalone_query,
        off_topic_parts,
    )

    return {
        "intent": intent,
        "standalone_query": standalone_query,
        "off_topic_parts": off_topic_parts,
    }


def conversational_node(
    state: GraphState,
) -> Dict[str, Any]:
    answer = (
        "Understood! Let me know if you want to explore "
        "more examples or dive into another topic."
    )

    writer = get_stream_writer()

    writer(
        {
            "type": "token",
            "content": answer,
        }
    )

    return {
        "response_type": "CONVERSATIONAL",
        "answer": answer,
        "crag_decision": "CONVERSATIONAL",
        "final_context": [],
        "citations": [],
    }


def off_topic_node(
    state: GraphState,
) -> Dict[str, Any]:
    answer = (
        "That's outside what I can help with here — I'm built to "
        "assist with technical and academic questions for your "
        "engineering courses. Feel free to ask me something related "
        "to your coursework instead."
    )

    writer = get_stream_writer()

    writer(
        {
            "type": "token",
            "content": answer,
        }
    )

    return {
        "response_type": "OFF_TOPIC",
        "answer": answer,
        "crag_decision": "OFF_TOPIC",
        "final_context": [],
        "citations": [],
    }


def out_of_scope_node(
    state: GraphState,
) -> Dict[str, Any]:
    course_code = state.get(
        "course_code",
        "the selected course",
    )

    answer = (
        f"That question is outside the scope of the selected "
        f"{course_code} course. Please ask a question related "
        f"to {course_code}."
    )

    writer = get_stream_writer()

    writer(
        {
            "type": "token",
            "content": answer,
        }
    )

    return {
        "response_type": "OUT_OF_SCOPE",
        "answer": answer,
        "crag_decision": "OUT_OF_SCOPE",
        "final_context": [],
        "citations": [],
    }


def memory_retrieval_node(
    state: GraphState,
    config: RunnableConfig,
) -> Dict[str, Any]:
    configurable = config.get(
        "configurable",
        {},
    )

    db = configurable.get("db")

    user_id = state.get(
        "user_id"
    )

    if db is None or not user_id:
        logger.warning(
            "Long-term memory retrieval skipped: "
            "db/user_id missing"
        )

        return {
            "long_term_memories": []
        }

    try:
        memories = long_term_memory.get_memories(
            db=db,
            user_id=uuid.UUID(
                str(user_id)
            ),
            limit=5,
        )

        serialized = []

        for memory in memories:
            serialized.append(
                {
                    "memory_key": memory.memory_key,
                    "memory_value": memory.memory_value,
                    "memory_type": memory.memory_type,
                    "importance": memory.importance,
                }
            )

        logger.info(
            "Retrieved %d long-term memories for user=%s",
            len(serialized),
            user_id,
        )

        return {
            "long_term_memories": serialized
        }

    except Exception:
        logger.exception(
            "Long-term memory retrieval failed"
        )

        return {
            "long_term_memories": []
        }


def retrieve_node(
    state: GraphState,
) -> Dict[str, Any]:
    top_k = state.get("top_k", 3)

    chunks = retriever.search(
        query=state["standalone_query"],
        course_code=state["course_code"],
        top_k=top_k,
        candidate_limit=20,
    )

    logger.info(
        "Retrieved %d local chunks for course=%s",
        len(chunks),
        state["course_code"],
    )

    return {
        "local_chunks": chunks,
    }


def deduplicate_chunks(
    chunks: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    unique = {}

    for chunk in chunks:
        metadata = chunk.get("metadata", {})

        document_id = metadata.get("document_id", "")
        source = metadata.get("source", "")
        page = metadata.get("page", "")
        chunk_index = metadata.get("chunk_index", "")

        text = " ".join(
            chunk.get("text", "").split()
        ).strip()

        if document_id or chunk_index:
            key = (
                "metadata",
                document_id,
                source,
                page,
                chunk_index,
            )
        else:
            text_hash = hashlib.sha256(
                text.lower().encode("utf-8")
            ).hexdigest()

            key = (
                "text",
                source,
                page,
                text_hash,
            )

        existing = unique.get(key)

        if existing is None:
            unique[key] = chunk
            continue

        existing_score = float(
            existing.get("score", 0.0)
        )

        current_score = float(
            chunk.get("score", 0.0)
        )

        if current_score > existing_score:
            unique[key] = chunk

    return list(unique.values())


def crag_eval_node(
    state: GraphState,
) -> Dict[str, Any]:
    decision, routed_context = crag_evaluator.evaluate_and_route(
        query=state["standalone_query"],
        local_chunks=state.get("local_chunks", []),
        course_code=state["course_code"],
    )

    routed_context = deduplicate_chunks(
        routed_context
    )

    citations = build_validated_citations(routed_context)

    return {
        "response_type": "TECHNICAL",
        "crag_decision": decision,
        "final_context": routed_context,
        "citations": citations,
    }


def generation_node(
    state: GraphState,
) -> Dict[str, Any]:
    decision = state.get(
        "crag_decision",
        "UNKNOWN",
    )

    if decision == "OUT_OF_SCOPE":
        return out_of_scope_node(state)

    final_context = state.get(
        "final_context",
        [],
    )

    if not final_context:
        answer = (
            "I could not find sufficient information "
            "in the selected course material or the "
            "permitted subject-specific external sources."
        )

        writer = get_stream_writer()

        writer(
            {
                "type": "token",
                "content": answer,
            }
        )

        return {
            "answer": answer,
            "response_type": "TECHNICAL",
        }

    writer = get_stream_writer()
    answer_parts: List[str] = []

    off_topic_parts = state.get("off_topic_parts") or []
    if off_topic_parts:
        joined = ", ".join(off_topic_parts)
        notice = (
            f"*Note: I can only help with technical and academic coursework, "
            f"so I skipped the off-topic part ({joined}). "
            f"Here is the answer to your technical question:*\n\n"
        )
        answer_parts.append(notice)
        writer({"type": "token", "content": notice})

    try:
        for token in llm_gateway.stream_answer(
            query=state.get("standalone_query", state.get("query", "")),
            retrieved_chunks=final_context,
            history=state.get(
                "history",
                [],
            ),
            crag_decision=decision,
            long_term_memories=state.get(
                "long_term_memories",
                [],
            ),
        ):
            if not token:
                continue

            answer_parts.append(token)

            writer(
                {
                    "type": "token",
                    "content": token,
                }
            )

    except Exception:
        logger.exception(
            "LLM generation failed"
        )

        error_message = (
            "I encountered an error while generating "
            "the answer."
        )

        writer(
            {
                "type": "token",
                "content": error_message,
            }
        )

        return {
            "answer": error_message,
            "response_type": "ERROR",
        }

    return {
        "answer": "".join(answer_parts),
        "response_type": "TECHNICAL",
    }


def finalize_node(
    state: GraphState,
) -> Dict[str, Any]:
    answer = state.get("answer")
    final_context = state.get("final_context", [])
    response_type = state.get("response_type", "UNKNOWN")
    grounding = (
        estimate_grounding(answer, final_context)
        if response_type == "TECHNICAL" and answer and final_context
        else {"support_ratio": 0.0, "supported_sentences": 0, "total_sentences": 0}
    )

    logger.info(
        "Finalizing response | type=%s | crag=%s | citations=%d | grounding=%.2f",
        response_type,
        state.get("crag_decision"),
        len(state.get("citations", [])),
        grounding["support_ratio"],
    )

    return {
        "answer": answer,
        "response_type": response_type,
        "crag_decision": state.get(
            "crag_decision",
            "UNKNOWN",
        ),
        "final_context": final_context,
        "citations": state.get(
            "citations",
            [],
        ),
        "grounding": grounding,
        "off_topic_parts": state.get("off_topic_parts", []),
    }


def conversation_history_node(
    state: GraphState,
    config: RunnableConfig,
) -> Dict[str, Any]:
    configurable = config.get("configurable", {})
    db = configurable.get("db")
    user_id = state.get("user_id")
    session_id = state.get("session_id")
    messages: List[Dict[str, str]] = []

    if db is not None and user_id and session_id:
        try:
            from sqlalchemy import select
            from app.models.chat import Conversation
            from app.services.chat.persistence import chat_persistence

            conv = db.scalar(
                select(Conversation).where(
                    Conversation.user_id == uuid.UUID(str(user_id)),
                    Conversation.session_id == session_id,
                )
            )
            if conv is not None:
                stored = chat_persistence.get_messages(db=db, conversation_id=conv.id, limit=100)
                messages = [
                    {"role": m.role, "content": m.content}
                    for m in stored
                    if m.role in {"user", "assistant"} and m.content
                ]
        except Exception:
            logger.exception("Failed loading full conversation history from DB")

    if not messages:
        messages = [
            {"role": m.get("role", "user"), "content": m.get("content", "")}
            for m in state.get("history", [])
            if m.get("content")
        ]

    query = state.get("query", "")
    user_turns = [m["content"].strip() for m in messages if m["role"] == "user" and m["content"].strip()]

    if not messages:
        answer = "We haven't exchanged any earlier messages in this session yet."
    elif condenser.client is not None:
        transcript = "\n".join(
            f"{m['role'].capitalize()}: {m['content'][:500]}"
            for m in messages[-30:]
        )
        try:
            resp = condenser.client.chat.completions.create(
                model=condenser.model_name,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You answer questions about the student's current chat session "
                            "strictly using the provided conversation transcript. "
                            "Be concise and accurate. Do not invent messages that are not in the transcript."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"CONVERSATION TRANSCRIPT (oldest to newest):\n{transcript}\n\n"
                            f"STUDENT QUESTION:\n{query}"
                        ),
                    },
                ],
                temperature=0.0,
                max_completion_tokens=300,
                reasoning_effort="none",
            )
            answer = (resp.choices[0].message.content or "").strip() if resp.choices else ""
        except Exception:
            logger.exception("Conversation history LLM reply failed")
            answer = ""

        if not answer and user_turns:
            answer = f'The first question in this session was: "{user_turns[0]}"'
    else:
        answer = (
            f'The first question in this session was: "{user_turns[0]}"'
            if user_turns
            else "We haven't exchanged any earlier messages in this session yet."
        )

    writer = get_stream_writer()
    writer({"type": "token", "content": answer})

    return {
        "response_type": "CONVERSATION_HISTORY",
        "answer": answer,
        "crag_decision": "CONVERSATION_HISTORY",
        "final_context": [],
        "citations": [],
    }


def route_by_intent(
    state: GraphState,
) -> str:
    intent = state.get("intent")

    if intent == "CONVERSATIONAL":
        return "handle_conversational"

    if intent == "OFF_TOPIC":
        return "handle_off_topic"

    if intent == "CONVERSATION_HISTORY":
        return "handle_conversation_history"

    return "execute_retrieval"


workflow = StateGraph(GraphState)

workflow.add_node(
    "condenser",
    condense_node,
)

workflow.add_node(
    "conversational_handler",
    conversational_node,
)

workflow.add_node(
    "off_topic_handler",
    off_topic_node,
)

workflow.add_node(
    "conversation_history_handler",
    conversation_history_node,
)

workflow.add_node(
    "out_of_scope_handler",
    out_of_scope_node,
)

workflow.add_node(
    "memory_retrieval",
    memory_retrieval_node,
)

workflow.add_node(
    "retriever",
    retrieve_node,
)

workflow.add_node(
    "crag",
    crag_eval_node,
)

workflow.add_node(
    "generator",
    generation_node,
)

workflow.add_node(
    "finalize",
    finalize_node,
)

workflow.add_edge(
    START,
    "condenser",
)

workflow.add_conditional_edges(
    "condenser",
    route_by_intent,
    {
        "handle_conversational": "conversational_handler",
        "handle_off_topic": "off_topic_handler",
        "handle_conversation_history": "conversation_history_handler",
        "execute_retrieval": "memory_retrieval",
    },
)

workflow.add_edge(
    "memory_retrieval",
    "retriever",
)

workflow.add_edge(
    "retriever",
    "crag",
)

workflow.add_edge(
    "crag",
    "generator",
)

workflow.add_edge(
    "generator",
    "finalize",
)

workflow.add_edge(
    "conversational_handler",
    "finalize",
)

workflow.add_edge(
    "off_topic_handler",
    "finalize",
)

workflow.add_edge(
    "conversation_history_handler",
    "finalize",
)

workflow.add_edge(
    "finalize",
    END,
)

kognit_graph = workflow.compile()