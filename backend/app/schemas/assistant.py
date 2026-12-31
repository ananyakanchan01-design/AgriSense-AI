from pydantic import BaseModel, Field


class AssistantChatRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=3,
        max_length=1000,
        description="Agricultural question grounded in the local knowledge base.",
        examples=["How can I improve soil health before planting rice?"],
    )
    crop: str | None = Field(default=None, max_length=80, description="Optional crop name.")
    location: str | None = Field(default=None, max_length=120, description="Optional region or climate.")
    conversation_id: str | None = Field(default=None, max_length=80, description="Optional conversation identifier.")
    top_k: int | None = Field(default=None, ge=1, le=8, description="Optional override for retrieved chunks.")


class AssistantCitation(BaseModel):
    title: str
    publisher: str
    source_url: str
    document_name: str
    category: str
    page_number: int | None = None


class AssistantChatResponse(BaseModel):
    success: bool = True
    conversation_id: str
    answer: str
    sources: list[AssistantCitation]
    insufficient_information: bool
    generation_mode: str = "extractive_retrieval"
    follow_up_questions: list[str] | None = None
    disclaimer: str = (
        "Grounded in retrieved extension references via extractive retrieval (no local LLM). "
        "Retrieving a document does not guarantee applicability to your exact field; verify "
        "crop-specific dosages and treatments locally."
    )


class AssistantSourceEntry(BaseModel):
    document_name: str
    title: str
    publisher: str
    source_url: str
    category: str
    access_date: str
    document_version: str


class AssistantSourcesResponse(BaseModel):
    success: bool = True
    count: int
    sources: list[AssistantSourceEntry]


class AssistantHealthResponse(BaseModel):
    success: bool = True
    ready: bool
    embedding_model: str
    vector_store: str
    generation_mode: str
    llm_available: bool
    documents_indexed: int
    chunks_indexed: int
    min_similarity: float
    top_k: int
    error: str | None = None
