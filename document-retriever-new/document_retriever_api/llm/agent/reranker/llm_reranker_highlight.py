from typing import List, Tuple, Sequence, TypedDict, Optional, Callable
import logging
from pydantic import Field
from langchain_core.documents import Document
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.runnables import RunnableSerializable
from langchain.retrievers.document_compressors.base import BaseDocumentCompressor
from langchain.retrievers.document_compressors.cross_encoder import BaseCrossEncoder
from langchain.retrievers.document_compressors.cross_encoder_rerank import CrossEncoderReranker
from langchain_core.prompts import PromptTemplate, ChatPromptTemplate, HumanMessagePromptTemplate

logger = logging.getLogger(__name__)

#############

######TODO The resulting list is too long and to many answers are generated!!

############


highlight_prompt = PromptTemplate(
    template="""
You are a medical assistant trained to evaluate documents based on their relevance to a specific medical query.

Your tasks:
1. Rate each document on a scale of 0 to 10 for how relevant it is to the query.
2. Highlight the **shortest** and **most medically precise** sentence or phrase that best supports the query.
3. Return your answer in structured JSON.

Keep highlights **short** (ideally 1–2 sentences). Only include direct quotes from the document.



Now do the same for the following documents:

---

**Query:** {query}

**Documents:**
{doc_text}

---
""",
    input_variables=["query", "doc_text"],
)

# **Example:**

# Query: Was sind typische Symptome eines Vitamin-B12-Mangels?

# Ein Mangel an Vitamin B12 kann neurologische Symptome wie Kribbeln, Gedächtnisstörungen und Gangunsicherheit verursachen. Auch Blutarmut ist häufig.
# Vitamin B12 ist wichtig für die DNA-Synthese und Zellteilung.

# Your response:
# [ {{
#     "relevance_score": 9.5,
#     "highlight": "Ein Mangel an Vitamin B12 kann neurologische Symptome wie Kribbeln, Gedächtnisstörungen und Gangunsicherheit verursachen."
#   }},
# ]

non_highlight_prompt = PromptTemplate(
    template="""
You are a medical assistant trained to evaluate documents based on their relevance to a specific medical query.

Your task:
Rate each document on a scale of 0 to 10 for how relevant it is to the query.

Return your answer in structured JSON format. Only return the document index and its relevance score.

---

**Query:** {query}

**Documents:**
{doc_text}

---

""",
    input_variables=["query", "doc_text"],
)


# **Example:**

# Query: Was sind typische Symptome eines Vitamin-B12-Mangels?

# Ein Mangel an Vitamin B12 kann neurologische Symptome wie Kribbeln, Gedächtnisstörungen und Gangunsicherheit verursachen. Auch Blutarmut ist häufig.


# Your response:
# [
#   {{
#     "relevance_score": 9.5
#   }},
# ]

# Now do the same for the following documents:

class RerankedHighlightedDocument(TypedDict):
    relevance_score: float = Field(
        ...,
        description="A numeric score (0 to 10) indicating how relevant the document is to the user query. Higher means more relevant."
    )
    highlight: List[str] = Field(
        ...,
        description="A list of short excerpt or passage from the document that best answers or supports the query. Must be directly taken from the document."
    )

class RerankerHiglightedResponse(TypedDict):
    items: List[RerankedHighlightedDocument]


class RerankedDocument(TypedDict):
    relevance_score: float = Field(
        ...,
        description="A numeric score (0 to 10) indicating how relevant the document is to the user query. Higher means more relevant."
    )

class RerankerResponse(TypedDict):
    items: List[RerankedDocument]

# Progress callback type
ProgressCallback = Callable[[int, int], None]  # (current, total) -> None


class LLMHighlightReranker(BaseCrossEncoder):
    def __init__(self, llm: BaseChatModel, with_highlight: bool = False, progress_callback: Optional[ProgressCallback] = None):
        self._llm = llm
        self._with_highlight = with_highlight
        self._progress_callback = progress_callback

    def _build_prompt_for_doc(self, query: str, doc: Document) -> str:
        doc_text = f"{doc.page_content.strip()}"
        if self._with_highlight:
            return highlight_prompt.format(query=query, doc_text=doc_text)
        else:
            return non_highlight_prompt.format(query=query, doc_text=doc_text)

    def _parse_single_response(self, response: dict, doc: Document) -> Tuple[Document, float]:
        try:
            #logger.info(f"Response: {response}")
            # Handle different response structures
            if isinstance(response, dict):
                entry = response
            elif isinstance(response, tuple):
                # Handle tuple responses (common with structured output)
                logger.debug(f"Tuple response: {response}, length: {len(response)}")
                if len(response) >= 1:
                    entry = response[0]  # Take the first element of the tuple
                    logger.debug(f"First tuple element: {entry}, type: {type(entry)}")
                else:
                    logger.error(f"Empty tuple response: {response}")
                    return doc, 0.0
            elif hasattr(response, 'parsed') and response.parsed:
                entry = response.parsed
            elif hasattr(response, 'raw') and response.raw:
                # Handle raw response if needed
                entry = response.raw
            else:
                logger.error(f"Unexpected response structure: {type(response)}, value: {response}")
                return doc, 0.0
            
            # Extract score
            if isinstance(entry, dict) and "relevance_score" in entry:
                score = entry["relevance_score"]
            else:
                logger.error(f"No relevance_score found in response: {entry}")
                return doc, 0.0
            
            doc.metadata["rerank_score"] = score
            if self._with_highlight and "highlight" in entry:
                doc.metadata["highlight"] = entry["highlight"]
            return doc, score
            
        except Exception as e:
            logger.error(f"Error parsing response: {e}, response: {response}")
            return doc, 0.0

    def _update_progress(self, current: int, total: int):
        """Update progress via callback if provided"""
        if self._progress_callback:
            self._progress_callback(current, total)

    def score_documents(
        self, documents: Sequence[Document], query: str, top_n: int = 5, with_highlight: bool = False
    ) -> List[Tuple[Document, float]]:
        results = []
        total_docs = len(documents)
        
        for i, doc in enumerate(documents, start=1):
            self._update_progress(i, total_docs)
            
            prompt = self._build_prompt_for_doc(query, doc)
            structured_llm = (
                self._llm.with_structured_output(RerankedHighlightedDocument)
                if with_highlight else
                self._llm.with_structured_output(RerankedDocument)
            )
            response = structured_llm.invoke(prompt)
            parsed = self._parse_single_response(response, doc)
            results.append(parsed)

        return sorted(results, key=lambda x: x[1], reverse=True)[:top_n]

    async def ascore_documents(
        self, documents: Sequence[Document], query: str, top_n: int = 5, with_highlight: bool = False
    ) -> List[Tuple[Document, float]]:
        import asyncio
        tasks = []
        total_docs = len(documents)
        completed_count = 0

        # Create tasks with individual progress tracking
        for i, doc in enumerate(documents, start=1):
            prompt = self._build_prompt_for_doc(query, doc)
            structured_llm = (
                self._llm.with_structured_output(RerankedHighlightedDocument)
                if with_highlight else
                self._llm.with_structured_output(RerankedDocument)
            )
            
            # Create a task that updates progress when completed
            async def process_doc_with_progress(doc, prompt, structured_llm, doc_index):
                nonlocal completed_count
                try:
                    response = await structured_llm.ainvoke(prompt)
                    completed_count += 1
                    self._update_progress(completed_count, total_docs)
                    logger.debug(f"Document {doc_index} response type: {type(response)}")
                    return doc, response
                except Exception as e:
                    completed_count += 1
                    self._update_progress(completed_count, total_docs)
                    logger.error(f"Error processing document {doc_index}: {e}")
                    return doc, None
            
            tasks.append(process_doc_with_progress(doc, prompt, structured_llm, i))

        responses = await asyncio.gather(*tasks, return_exceptions=True)

        results = []
        for i, response in enumerate(responses):
            if isinstance(response, Exception):
                # Handle failed responses
                logger.error(f"Error processing document {i+1}: {response}")
                continue
            if response is None:
                # Handle None responses (from our error handling)
                logger.warning(f"No response for document {i+1}")
                continue
                
            try:
                logger.debug(f"Processing response for document {i+1}: {type(response)}")
                response_doc, response_score = response
                parsed = self._parse_single_response(response_score, response_doc)
                results.append(parsed)
            except Exception as e:
                logger.error(f"Error parsing response for document {i+1}: {e}")
                continue

        return sorted(results, key=lambda x: x[1], reverse=True)[:top_n]

    def compress_documents(
        self, documents: Sequence[Document], query: str, top_n: int = 5, with_highlight: bool = False, callbacks=None
    ) -> Sequence[Document]:
        reranked = self.score_documents(documents, query, top_n, with_highlight)
        return [doc for doc, _ in reranked]

    async def acompress_documents(
        self, documents: Sequence[Document], query: str, top_n: int = 5, with_highlight: bool = False, callbacks=None
    ) -> Sequence[Document]:
        reranked = await self.ascore_documents(documents, query, top_n, with_highlight)
        return [doc for doc, _ in reranked]

    def score(self, text_pairs: List[Tuple[str, str]], top_n: int = 5, with_highlight: bool = False) -> List[float]:
        query = text_pairs[0][0] if text_pairs else ""
        documents = [Document(page_content=doc) for _, doc in text_pairs]
        results = self.score_documents(documents, query, top_n, with_highlight)
        return [score for _, score in results]
