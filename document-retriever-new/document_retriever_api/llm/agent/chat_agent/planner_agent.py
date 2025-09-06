from typing import Dict, Any, List
from document_retriever_api.llm.agent.chat_agent.base_agent import BaseAgent
from document_retriever_api.llm.agent.chat_agent.models import ChatType
from document_retriever_api.llm.agent.async_vertex_ai_streamer import AsyncVertexAIStreamer
from document_retriever_api.llm.prompt_loader import PromptLoader
import logging

logger = logging.getLogger(__name__)

AGENT_PROMPT_FOLDER = 'document_retriever_api/llm/agent/prompts'

class PlannerAgent(BaseAgent):
    """Agent responsible for planning and deciding which prompt template to use"""
    
    def __init__(self):
        super().__init__("planner")
        self.prompt_loader = PromptLoader(AGENT_PROMPT_FOLDER)
        
        # Define prompt templates for each chat type
        self.chat_templates = {
            ChatType.CHAT: "general_chat",
            ChatType.WEB: "web_query",
            ChatType.REPORT: "radiology_report_chat_input",
            ChatType.PATIENT: "patient_query",
            ChatType.SUMMARY: "summary_chat_query",
            ChatType.MEDICALSUMMARY: "medical_summary",
        }
    
    async def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        try:
            self._log_execution(state)
            self._send_event(
                "planner_start",
                message="Planning chat interaction...",
                stream_id=state["stream_id"]
            )

            messages = state["messages"]
            messages_context = "\n".join([
                f"{msg.role}: {msg.content} (id={idx})" for idx, msg in enumerate(messages[-10:])
            ])

            prompt_args = {
                "messages_context": messages_context,
                "user_input": state["user_input"]
            }

            planner_prompt = self.prompt_loader.format_prompt("planner_agent", **prompt_args)
            schema = self.prompt_loader.get_output_schema("planner_agent")
            logger.info(f"Schema: {schema}")

            streamer = AsyncVertexAIStreamer(
                model="gemini-2.0-flash",
                enable_thinking=False,
                enable_google_search=False,
                response_schema=schema,
                response_mime_type="application/json"
            )



            structured_response = await streamer.generate_structured_response(planner_prompt)
            logger.info(f"Result: {structured_response}")
            #structured = result.get('final_result', {})

            # Parse structured output
            chat_type_str = structured_response.get("chat_type", "CHAT").upper()
            relevant_message_ids = structured_response.get("relevant_message_ids", [])

            # Map string to ChatType enum
            chat_type = {
                "REPORT": ChatType.REPORT,
                "PATIENT": ChatType.PATIENT,
                "WEB": ChatType.WEB,
                "CHAT": ChatType.CHAT,
                "SUMMARY": ChatType.SUMMARY,
                "MEDICALSUMMARY": ChatType.MEDICALSUMMARY
            }.get(chat_type_str, ChatType.CHAT)

            prompt_template = self.chat_templates.get(chat_type, "general_chat")
            prompt_args = self._prepare_prompt_args(state, chat_type, relevant_message_ids)

            self._send_event(
                "planner_complete",
                chat_type=chat_type.value,
                prompt_template=prompt_template,
                relevant_message_ids=relevant_message_ids,
                stream_id=state["stream_id"]
            )

            self._log_completion(state)

            return {
                **state,
                "chat_type": chat_type,
                "prompt_template": prompt_template,
                "prompt_args": prompt_args,
                "relevant_message_ids": relevant_message_ids
            }

        except Exception as e:
            return self._handle_error(e, state)

    
    def _prepare_prompt_args(self, state: Dict[str, Any], chat_type: ChatType, relevant_message_ids: List[str]) -> Dict[str, Any]:
        """Prepare prompt arguments based on the chat type"""
        base_args = {
            "user_input": state["user_input"],
            "messages": [state["messages"][msg_id].dict() for msg_id in relevant_message_ids]
        }
        
        editor_state = state['editor_state']
        
        if chat_type == ChatType.REPORT:
            base_args.update({
                "neue_informationen": state["user_input"],
                "templateContent": editor_state.selectedTemplate["content"] if editor_state.selectedTemplate else "keine Vorlage ausgewählt",
                "reportContent": editor_state.reportContent,
                "selectedVorbefundContent": editor_state.selectedVorbefundContent or "",
                "templateExplanation": editor_state.selectedTemplate["description"] if editor_state.selectedTemplate else ""
            })
        elif chat_type == ChatType.PATIENT:
            base_args.update({
                "question": state["user_input"],
                "patient_history": editor_state.historyContent
            })
        elif chat_type == ChatType.WEB:
            base_args.update({
                "question": state["user_input"]
            })
        elif chat_type == ChatType.SUMMARY:
            base_args.update({
                "question": state["user_input"],
                "chat_messages": "\n\n".join([f"{msg.role}: {msg.content} (id={msg.id})" for msg in state["messages"] if msg.category in ["patientHistoryQuestion", "generalMedicalQuestion"]])
            })
        elif chat_type == ChatType.MEDICALSUMMARY:
            base_args.update({
                "question": state["user_input"],
                "patient_history": editor_state.historyContent
            })
        else:  # CHAT
            base_args.update({
                "question": state["user_input"]
            })
        
        return base_args 