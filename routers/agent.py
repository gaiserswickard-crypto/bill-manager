from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials

from bill_agent import ask_agent, create_initial_messages
from dependencies import bearer_scheme, get_current_user
from models import User
from schemas import AgentChatInput, AgentChatResponse

router = APIRouter(prefix="/agent")


class SessionManager:
    """按 user_id 隔离维护多轮对话历史，并按完整 user 轮次安全截断。"""

    def __init__(self, max_turns: int = 10):
        self.max_turns = max_turns
        self._sessions: dict[int, list] = {}

    def get_messages(self, user_id: int) -> list:
        if user_id not in self._sessions:
            self._sessions[user_id] = create_initial_messages()
        return self._sessions[user_id]

    def reset(self, user_id: int) -> None:
        self._sessions[user_id] = create_initial_messages()

    def trim(self, user_id: int) -> None:
        messages = self._sessions.get(user_id)
        if not messages:
            return

        user_indices = []
        for idx in range(1, len(messages)):
            msg = messages[idx]
            if isinstance(msg, dict) and msg.get("role") == "user":
                user_indices.append(idx)

        if len(user_indices) > self.max_turns:
            cut_index = user_indices[-self.max_turns]
            self._sessions[user_id] = [messages[0]] + messages[cut_index:]


session_manager = SessionManager(max_turns=10)


@router.post("/chat", response_model=AgentChatResponse)
def chat_with_agent(
    chat_data: AgentChatInput,
    current_user: User = Depends(get_current_user),
    auth: HTTPAuthorizationCredentials = Depends(bearer_scheme),
):
    messages = session_manager.get_messages(current_user.id)
    reply = ask_agent(
        auth.credentials,
        messages,
        chat_data.message,
    )
    session_manager.trim(current_user.id)
    return {"reply": reply}


@router.post("/reset")
def reset_agent_chat(
    current_user: User = Depends(get_current_user),
):
    session_manager.reset(current_user.id)
    return {"message": "对话历史已清空"}
