export interface User {
  username: string;
  email: string;
  is_active: boolean;
  is_superuser: boolean;
}

export interface AuthState {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;
  authenticatedSources: string[];
  selectedPatientId: string | null;
  selectedSource: string | null;
}

export interface ChatMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: string;
  id: string;
}

export interface StreamEvent {
  type: string;
  content?: string;
  message?: string;
  chat_type?: string;
  prompt_template?: string;
  document_ids?: string[];
  chunk_type?: string;
  stream_id?: string;
}

export interface ChatState {
  messages: ChatMessage[];
  isStreaming: boolean;
  currentStreamId: string | null;
  isLoading: boolean;
  error: string | null;
  streamEvents: StreamEvent[];
  patientId: string | null;
  source: string | null;
}

export interface RootState {
  auth: AuthState;
  chat: ChatState;
}
