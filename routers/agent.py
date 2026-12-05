from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials

from bill_agent import ask_agent, create_initial_messages
from dependencies import bearer_scheme, get_current_user
from models import User
from schemas import AgentChatInput, AgentChatResponse

router = APIRouter(prefix="/agent")

user_sessions: dict[int, list] = {}


@router.post("/chat", response_model=AgentChatResponse)
def chat_with_agent(
    chat_data: AgentChatInput,
    current_user: User = Depends(get_current_user),
    auth: HTTPAuthorizationCredentials = Depends(bearer_scheme),
):
    if current_user.id not in user_sessions:
        user_sessions[current_user.id] = create_initial_messages()

    reply = ask_agent(
        auth.credentials,
        user_sessions[current_user.id],
        chat_data.message,
    )
    return {"reply": reply}


@router.post("/reset")
def reset_agent_chat(
    current_user: User = Depends(get_current_user),
):
    user_sessions[current_user.id] = create_initial_messages()
    return {"message": "对话历史已清空"}
