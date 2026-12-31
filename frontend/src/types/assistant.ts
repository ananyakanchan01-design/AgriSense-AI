export interface AssistantCitation {
  title: string;
  publisher: string;
  source_url: string;
  document_name: string;
  category: string;
  page_number: number | null;
}

export interface AssistantChatRequest {
  question: string;
  crop?: string;
  location?: string;
  conversation_id?: string;
  top_k?: number;
}

export interface AssistantChatResponse {
  success: boolean;
  conversation_id: string;
  answer: string;
  sources: AssistantCitation[];
  insufficient_information: boolean;
  generation_mode: string;
  follow_up_questions: string[] | null;
  disclaimer: string;
}

export interface AssistantHealthResponse {
  success: boolean;
  ready: boolean;
  embedding_model: string;
  vector_store: string;
  generation_mode: string;
  llm_available: boolean;
  documents_indexed: number;
  chunks_indexed: number;
  min_similarity: number;
  top_k: number;
  error: string | null;
}

export interface AssistantSourceEntry {
  document_name: string;
  title: string;
  publisher: string;
  source_url: string;
  category: string;
  access_date: string;
  document_version: string;
}

export interface AssistantSourcesResponse {
  success: boolean;
  count: number;
  sources: AssistantSourceEntry[];
}
