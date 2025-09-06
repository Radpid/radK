from typing import Dict, List, Any, Optional, TypedDict
from pydantic import BaseModel
from enum import Enum
from langchain_core.messages import BaseMessage

class ChatType(str, Enum):
    CHAT = "chat"
    WEB = "web"
    REPORT = "report"
    PATIENT = "patient"
    SUMMARY = "summary"
    MEDICALSUMMARY = "medical_summary"



class ChatAgentState(TypedDict):
    messages: List[BaseMessage]
    patient_id: str
    source: str
    user_input: str
    chat_type: Optional[ChatType]
    prompt_template: Optional[str]
    prompt_args: Optional[Dict[str, Any]]
    response: Optional[str]
    error: Optional[str]
    stream_id: str
    documents: Optional[Dict[str, List[Dict[str, Any]]]]