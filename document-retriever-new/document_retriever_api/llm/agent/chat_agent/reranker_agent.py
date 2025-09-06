from typing import Dict, Any, List, Tuple
from langchain_core.documents import Document
from document_retriever_api.llm.agent.chat_agent.base_agent import BaseAgent
from document_retriever_api.llm.agent.reranker.llm_reranker_highlight import LLMHighlightReranker

import logging

logger = logging.getLogger(__name__)

MAX_RADIOLOGY_REPORTS = 20
MAX_MEDICAL_DOCUMENTS = 20
MAX_REANK_DOCUMENTS = 20
MIN_REANK_SCORE = 5

class RerankerAgent(BaseAgent):
    """Agent responsible for reranking documents for patient queries"""
    
    def __init__(self):
        super().__init__("reranker")
    
    async def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the reranker agent logic"""
        try:
            self._log_execution(state)
            
            # The orchestrator ensures this agent is only called for PATIENT queries with documents
            documents = state["documents"]


            if not documents or len(documents) == 0:
                # No documents to rerank
                self._send_event(
                    "rerank_complete",
                    message="No documents for reranking",
                    stream_id=state["stream_id"]
                )
                
                self._log_completion(state)

                prompt_args = state.get("prompt_args", {})
                prompt_args["context"] = "Keine Dokumente für den Patienten vorhanden"
                prompt_args["query"] = state["user_input"]
                return {
                    **state,
                    "prompt_args": prompt_args
                }
            
            radiology_reports = documents.get("radiology", [])
            medical_documents = documents.get("medical", [])


            
            # Send rerank start event
            self._send_event(
                "rerank_start",
                message="Reranking documents for relevance...",
                stream_id=state["stream_id"]
            )
            
            # Create documents for reranking
            rerank_documents = []
            if radiology_reports:
                sorted_reformatted_reports = self._format_reports_for_prompt(radiology_reports)[:MAX_RADIOLOGY_REPORTS]
                rerank_documents.extend(sorted_reformatted_reports)
            if medical_documents:
                sorted_reformatted_documents = self._format_documents_for_prompt(medical_documents)[:MAX_MEDICAL_DOCUMENTS]
                rerank_documents.extend(sorted_reformatted_documents)

            if rerank_documents:
                # Create a progress tracking function that yields updates
                progress_updates = []
                
                def progress_callback(current: int, total: int):
                    progress_updates.append({
                        "type": "rerank_progress",
                        "content": f"Reranking documents... {current}/{total}",
                        "stream_id": state["stream_id"]
                    })
                
                # reranker = LLMHighlightReranker(google_llm_lite, with_highlight=True, progress_callback=progress_callback)
                
                # # Perform reranking
                # reranked = await reranker.ascore_documents(
                #     documents=rerank_documents,
                #     query=state["user_input"],
                #     top_n=MAX_REANK_DOCUMENTS,
                #     with_highlight=True
                # )

                reranked = []
                
                # Send all progress updates
                for progress_data in progress_updates:
                    event_type = progress_data.pop("type")
                    self._send_event(event_type, **progress_data)
                
                reranked_documents = [doc for doc, score in reranked if score > MIN_REANK_SCORE]

                #logger.info(f"Reranked documents: {reranked}")

                document_ids_with_highlight_and_score = [
                    {
                        "id": doc.metadata["id"], 
                        "highlight": doc.metadata["highlight"], 
                        "score": score
                    } 
                    for doc, score in reranked if score > MIN_REANK_SCORE
                ]

                self._send_event(
                    "rerank_documents",
                    document_ids=document_ids_with_highlight_and_score,
                    stream_id=state["stream_id"]
                )
                
                # Update prompt args with reranked context
                context = "\n\n".join([doc.page_content for doc in reranked_documents])
                if context == "":
                    context = "Keine relevanten Dokumente gefunden"
                
                prompt_args = state.get("prompt_args", {})
                prompt_args["context"] = context
                prompt_args["query"] = state["user_input"]
                
                # Send rerank complete event
                self._send_event(
                    "rerank_complete",
                    message=f"Reranked {len(reranked_documents)} documents",
                    stream_id=state["stream_id"]
                )
                
                self._log_completion(state)
                
                return {
                    **state,
                    "prompt_args": prompt_args
                }
            else:
                # No documents to rerank
                self._send_event(
                    "rerank_complete",
                    message="No documents available for reranking",
                    stream_id=state["stream_id"]
                )
                
                self._log_completion(state)

                prompt_args = state.get("prompt_args", {})
                prompt_args["context"] = "Keine relevanten Dokumente gefunden"
                prompt_args["query"] = state["user_input"]
                return {
                    **state,
                    "prompt_args": prompt_args
                }
            
        except Exception as e:
            return self._handle_error(e, state)
    
    def _format_reports_for_prompt(self, reports: List[Dict]) -> List[Document]:
        """Format radiology reports for prompt"""
        # Sort reports by date in descending order
        sorted_reports = sorted(reports, key=lambda x: x.get('date', '00000000'), reverse=True)
        
        result: List[Document] = []
        for report in sorted_reports:
            lines = [
                f"### Bericht: {report.get('title', 'Ohne Titel')}",
                f"- Datum: {report.get('date', 'Unbekannt')}"
            ]
            if report.get("modality"):
                lines.append(f"- Modalität: {report['modality']}")
            if report.get("category"):
                lines.append(f"- Kategorie: {report['category']}")
            if report.get("status"):
                lines.append(f"- Status: {report['status']}")
            if report.get("beurteilung"):
                lines.append(f"- Beurteilung: {report['beurteilung']}")
            if report.get("befund"):
                lines.append(f"- Befund: {report['befund']}")
            if report.get("content"):
                lines.append("- Inhalt:")
                for line in report["content"]:
                    lines.append(f"  - {line.strip()}")
            result.append(Document(
                page_content="\n".join(lines), 
                metadata={
                    "id": report.get('id', ''), 
                    "modality": report.get('modality', 'Unbekannt'), 
                    "category": report.get('category', 'Unbekannt'), 
                    "status": report.get('status', 'Unbekannt'), 
                    "date": report.get('date', 'Unbekannt')
                }
            ))
        return result

    def _format_documents_for_prompt(self, documents: List[Dict]) -> List[Document]:
        """Format medical documents for prompt"""
        result: List[Document] = []
        for doc in documents:
            lines = [
                f"### Dokument: {doc.get('title', 'Ohne Titel')}",
                f"- Datum: {doc.get('date', 'Unbekannt')}",
                f"- Abteilung: {doc.get('abteilung', 'Unbekannt')}",
                "- Inhalt:"
            ]
            for line in doc.get("content", "").split("\n"):
                lines.append(f"  - {line.strip()}")
            result.append(Document(
                page_content="\n".join(lines), 
                metadata={
                    "id": doc.get('id', ''), 
                    "title": doc.get('title', 'Ohne Titel'), 
                    "date": doc.get('date', 'Unbekannt'), 
                    "abteilung": doc.get('abteilung', 'Unbekannt')
                }
            ))
        return result 