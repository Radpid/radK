import axios, { AxiosInstance, InternalAxiosRequestConfig, AxiosRequestHeaders } from 'axios';
import { fetchEventSource } from '@microsoft/fetch-event-source';

const API_BASE_URL = (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000';

export interface LoginData {
  username: string;
  password: string;
  role?: string;
  retriever_credentials?: Record<string, any>;
}

export interface SourceCredentials {
  username: string;
  password: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: string;
  role: string;
  authenticated_sources?: string[];
}

export interface ChatMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp?: string;
}

export interface LangGraphChatRequest {
  messages: ChatMessage[];
  patient_id: string;
  source: string;
  user_input: string;
  documents?: any[];
}

export interface LangGraphChatResponse {
  success: boolean;
  chat_type?: string;
  prompt_template?: string;
  response?: string;
  error?: string;
  stream_id: string;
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

class ApiService {
  private instance: AxiosInstance;
  private token: string | null = null;

  constructor(baseURL: string) {
    this.instance = axios.create({
      baseURL,
      timeout: 10000,
    });

    // Initialize token from localStorage
    const savedUser = localStorage.getItem("user");
    if (savedUser) {
      const parsedUser = JSON.parse(savedUser);
      if (parsedUser?.access_token) {
        this.setToken(parsedUser.access_token);
      }
    }

    // Add a request interceptor to attach the token
    this.instance.interceptors.request.use(
      (config: InternalAxiosRequestConfig) => {
        if (this.token) {
          config.headers = {
            ...config.headers,
            Authorization: `Bearer ${this.token}`,
          } as AxiosRequestHeaders;
        }
        return config;
      },
      (error) => {
        return Promise.reject(error);
      }
    );

    // Add a response interceptor for handling errors
    this.instance.interceptors.response.use(
      (response) => response,
      async (error) => {
        if (error.response?.status === 401) {
          console.error('Unauthorized! Please log in again.');
          this.logout();
        }
        return Promise.reject(error);
      }
    );
  }

  setToken(token: string | null) {
    this.token = token;
  }

  async login(loginData: LoginData): Promise<LoginResponse> {
    try {
      const response = await this.instance.post('/auth/login', loginData);
      const data = response.data;
      this.setToken(data.access_token);
      return data;
    } catch (error: any) {
      console.error('Login failed:', error);
      throw new Error(error.response?.data?.detail || 'Login failed');
    }
  }

  async loginWithSource(source: string, credentials: Record<string, any>): Promise<LoginResponse> {
    try {
      const response = await this.instance.post(`/auth/login/${source}`, credentials);
      const data = response.data;
      this.setToken(data.access_token);
      return data;
    } catch (error: any) {
      console.error(`Login with ${source} failed:`, error);
      throw new Error(error.response?.data?.detail || `Login with ${source} failed`);
    }
  }

  logout(): void {
    this.token = null;
    localStorage.removeItem("user");
  }

  async getCurrentUser() {
    try {
      const response = await this.instance.get('/auth/me');
      return response.data;
    } catch (error: any) {
      console.error('Failed to get current user:', error);
      throw new Error(error.response?.data?.detail || 'Failed to get current user');
    }
  }

  async startLangGraphChat(request: LangGraphChatRequest): Promise<{ stream_id: string }> {
    try {
      const response = await this.instance.post('/chat/start', request);
      return response.data;
    } catch (error) {
      console.error('Failed to start LangGraph chat:', error);
      throw error;
    }
  }

  async cancelLangGraphChat(streamId: string): Promise<{ message: string }> {
    try {
      const response = await this.instance.post(`/chat/cancel/${streamId}`);
      return response.data;
    } catch (error) {
      console.error('Failed to cancel LangGraph chat:', error);
      throw error;
    }
  }

  async checkLangGraphChatStatus(streamId: string): Promise<{ stream_id: string; status: string; exists: boolean; timestamp: string }> {
    try {
      const response = await this.instance.get(`/chat/status/${streamId}`);
      return response.data;
    } catch (error) {
      console.error('Failed to check LangGraph chat status:', error);
      throw error;
    }
  }

  async langGraphChatStream(
    streamId: string,
    request: LangGraphChatRequest,
    abortController: AbortController,
    handlers: {
      onPlannerStart?: (data: StreamEvent) => void;
      onPlannerThinking?: (data: StreamEvent) => void;
      onPlannerComplete?: (data: StreamEvent) => void;
      onRerankStart?: (data: StreamEvent) => void;
      onRerankProgress?: (data: StreamEvent) => void;
      onRerankDocuments?: (data: StreamEvent) => void;
      onRerankComplete?: (data: StreamEvent) => void;
      onExecutorStart?: (data: StreamEvent) => void;
      onExecutorResponse?: (data: StreamEvent) => void;
      onAbort?: () => void;
      onComplete?: () => void;
      onError?: (error: any) => void;
    },
    timeout: number = 60000
  ): Promise<void> {
    return new Promise(async (resolve, reject) => {
      console.log('Starting LangGraph chat stream', streamId);
      
      try {
        const timeoutId = timeout ? setTimeout(() => {
          if (handlers.onAbort) {
            handlers.onAbort();
          }
          abortController.abort();
          reject(new Error('LangGraph chat request timed out'));
        }, timeout) : null;

        fetchEventSource(`${API_BASE_URL}/chat/stream/${streamId}`, {
          method: 'POST',
          body: JSON.stringify(request),
          headers: {
            'Content-Type': 'application/json',
            ...(this.token ? { Authorization: `Bearer ${this.token}` } : {})
          },
          signal: abortController.signal,
          async onmessage(event) {
            try {
              console.log(event.data);
              let data: StreamEvent;
              try {
                data = JSON.parse(event.data.replace(`${streamId}: `, ''));
              } catch (e) {
                console.warn('Failed to parse event data:', e);
                return;
              }
              
              switch (data.type) {
                case 'langgraph_start':
                  console.log('LangGraph chat started');
                  break;
                  
                case 'planner_start':
                  console.log('Planner started:', data.message);
                  if (handlers.onPlannerStart) {
                    handlers.onPlannerStart(data);
                  }
                  break;
                  
                case 'planner_thinking':
                  console.log('Planner thinking:', data.content);
                  if (handlers.onPlannerThinking) {
                    handlers.onPlannerThinking(data);
                  }
                  break;
                  
                case 'planner_complete':
                  console.log('Planner completed:', data.chat_type, data.prompt_template);
                  if (handlers.onPlannerComplete) {
                    handlers.onPlannerComplete(data);
                  }
                  break;
                  
                case 'rerank_start':
                  console.log('Rerank started:', data.message);
                  if (handlers.onRerankStart) {
                    handlers.onRerankStart(data);
                  }
                  break;
                  
                case 'rerank_progress':
                  console.log('Rerank progress:', data.content);
                  if (handlers.onRerankProgress) {
                    handlers.onRerankProgress(data);
                  }
                  break;

                case 'rerank_documents':
                  console.log('Rerank documents:', data.document_ids);
                  if (handlers.onRerankDocuments) {
                    handlers.onRerankDocuments(data);
                  }
                  break;
                  
                case 'rerank_complete':
                  console.log('Rerank completed:', data.message);
                  if (handlers.onRerankComplete) {
                    handlers.onRerankComplete(data);
                  }
                  break;
                  
                case 'executor_start':
                  console.log('Executor started:', data.message);
                  if (handlers.onExecutorStart) {
                    handlers.onExecutorStart(data);
                  }
                  break;
                  
                case 'executor_response':
                  console.log('Executor response:', data.chunk_type, data.content);
                  if (handlers.onExecutorResponse) {
                    handlers.onExecutorResponse(data);
                  }
                  break;
                  
                case 'complete':
                  console.log('LangGraph chat completed');
                  if (timeoutId) clearTimeout(timeoutId);
                  if (handlers.onComplete) {
                    handlers.onComplete();
                  }
                  resolve();
                  break;
                  
                case 'error':
                  console.error('LangGraph chat error:', data.message);
                  if (timeoutId) clearTimeout(timeoutId);
                  if (handlers.onError) {
                    handlers.onError(new Error(data.message || 'Unknown error'));
                  }
                  reject(new Error(data.message || 'Unknown error'));
                  break;
                  
                default:
                  console.warn('Unknown LangGraph event type:', data.type);
              }
            } catch (error) {
              console.error('Error parsing LangGraph event:', error);
              if (timeoutId) clearTimeout(timeoutId);
              reject(error);
            }
          },
          onclose() {
            console.log('LangGraph chat stream closed');
            if (timeoutId) clearTimeout(timeoutId);
            if (!abortController.signal.aborted) {
              resolve();
            }
          },
          onerror(error) {
            console.error('LangGraph chat stream error:', error);
            if (timeoutId) clearTimeout(timeoutId);
            
            if (!abortController.signal.aborted) {
              reject(error);
            }
          }
        });
      } catch (error) {
        if (abortController.signal.aborted) {
          console.log('LangGraph chat stream aborted');
          if (streamId) {
            try {
              this.cancelLangGraphChat(streamId);
            } catch (cancelError) {
              console.error('Failed to cancel LangGraph chat session:', cancelError);
            }
          }
          resolve();
        } else {
          console.error('Failed to start LangGraph chat stream:', error);
          reject(error);
        }
      }
    });
  }
}

export const apiService = new ApiService(API_BASE_URL);
