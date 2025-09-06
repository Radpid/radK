import axios, { AxiosInstance, InternalAxiosRequestConfig, AxiosRequestHeaders } from 'axios';
import { fetchEventSource } from '@microsoft/fetch-event-source';
import { ReportTemplate } from '@/types/editor';
import { v4 as uuidv4 } from 'uuid';

import { STREAMING_EVENTS } from '@/constants/chatStatus';
import { ApiStreamingRequest, ApiLangGraphChatRequest } from '@/features/chat/chatThunk';

const API_BASE_URL = import.meta.env.VITE_API_URL

interface LoginData {
  username: string;
  password: string;
  from?: string;
}


interface LangGraphChatResponse {
  success: boolean;
  chat_type?: string;
  prompt_template?: string;
  response?: string;
  error?: string;
  stream_id: string;
}

class RetriableError extends Error {}
class FatalError extends Error {}

class ApiService {
  private instance: AxiosInstance;
  private token: string | null = null;

  constructor(baseURL: string) {
    this.instance = axios.create({
      baseURL,
      timeout: 10000, // Timeout in ms
    });

    // Initialize token from localStorage
    const savedUser = localStorage.getItem("user");
    if (savedUser) {
      const parsedUser = JSON.parse(savedUser);
      if (parsedUser?.token) {
        this.setToken(parsedUser.token); // Set token if available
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
        }
        return Promise.reject(error);
      }
    );
  }

  // Method to set the token
  setToken(token: string | null) {
    this.token = token;
  }

  // Login method
  async login(loginData: LoginData): Promise<{ success: boolean; user: string; token: string; role: string; errorMessage?: string }> {
    try {
      const payload = new FormData();
      payload.append('username', loginData.username);
      payload.append('password', loginData.password);
      const response = await this.instance.post('/auth/login', payload, {
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
        },
      });
      const { success, token, user, role } = response.data;
      this.setToken(token); // Set the token for subsequent requests
      return { success: true, user, token, role };
    } catch (error: any) {
      console.error('Login failed:', error);
      return {
        errorMessage: error.response?.data?.detail || 'Login failed',
        success: false,
        user: '',
        token: '',
        role: '',
      }
    }
  }

  // Logout method
  logout(): void {
    this.token = null;
  }


  // Helper method to create requests with custom timeout
  private createRequestConfig(timeout?: number, signal?: AbortSignal) {
    const config: any = {};
    if (timeout) {
      config.timeout = timeout;
    }
    if (signal) {
      config.signal = signal;
    }
    return config;
  }

  // Generic method for requests with custom timeout
  async requestWithTimeout<T>(
    method: 'GET' | 'POST' | 'PUT' | 'DELETE',
    url: string,
    data?: any,
    timeout?: number,
    signal?: AbortSignal
  ): Promise<T> {
    const config = this.createRequestConfig(timeout, signal);
    const response = await this.instance.request({
      method,
      url,
      data,
      ...config
    });
    return response.data;
  }



  async getExamInfo(examId: string) {
    try {
      const response = await this.instance.get(`/exam/exam-info/${examId}`);
      return response.data;
    } catch (error: any) {
      console.error('Failed to fetch exam info:', error);
      const errorMessage = error.response?.data?.detail || 'Failed to fetch exam information';
      throw new Error(errorMessage);
    }
  }



  async langgraphChatSync(request: ApiLangGraphChatRequest): Promise<LangGraphChatResponse> {
    try {
      const response = await this.instance.post('/chat/langgraph_chat_sync', request);
      return response.data;
    } catch (error) {
      console.error('LangGraph chat sync failed:', error);
      throw error;
    }
  }

  async startLangGraphChat(request: ApiLangGraphChatRequest): Promise<{ stream_id: string }> {
    try {
      const response = await this.instance.post('/chat/langgraph_chat/start', request);
      return response.data;
    } catch (error) {
      console.error('Failed to start LangGraph chat:', error);
      throw error;
    }
  }

  async cancelLangGraphChat(streamId: string): Promise<{ message: string }> {
    try {
      const response = await this.instance.post(`/chat/langgraph_chat/cancel/${streamId}`);
      return response.data;
    } catch (error) {
      console.error('Failed to cancel LangGraph chat:', error);
      throw error;
    }
  }


  async langgraphChatStream(
    streamId: string,
    request: ApiLangGraphChatRequest,
    abortController: AbortController,
    handlers: {
      onPlannerStart?: (data: any) => void;
      onPlannerThinking?: (data: any) => void;
      onPlannerComplete?: (data: any) => void;
      onRerankStart?: (data: any) => void;
      onRerankProgress?: (data: any) => void;
      onRerankDocuments?: (data: any) => void;
      onRerankComplete?: (data: any) => void;
      onExecutorStart?: (data: any) => void;
      onExecutorResponse?: (data: any) => void;
      onAbort?: () => void;
      onComplete?: () => void;
      onError?: (error: any) => void;
    },
    timeout: number = 60000 // 60 seconds for LangGraph processing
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

        // Step 2: Stream the response
        fetchEventSource(`${API_BASE_URL}/chat/langgraph_chat/stream/${streamId}`, {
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
              let data;
              try {
                data = JSON.parse(event.data.replace(`${streamId}: `, ''));
              } catch (e) {
                console.warn('Failed to parse event data:', e);
                return; // Skip this event and continue with the next one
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
                    handlers.onError(new Error(data.message));
                  }
                  reject(new Error(data.message));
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
              await this.cancelLangGraphChat(streamId);
            } catch (cancelError) {
              console.error('Failed to cancel LangGraph chat session:', cancelError);
            }
          }
          resolve(); // Resolve instead of reject when aborted
        } else {
          console.error('Failed to start LangGraph chat stream:', error);
          reject(error);
        }
      }
    });
  }

  async checkLangGraphChatStatus(streamId: string): Promise<{ stream_id: string; status: string; exists: boolean; timestamp: string }> {
    try {
      const response = await this.instance.get(`/chat/langgraph_chat/status/${streamId}`);
      return response.data;
    } catch (error) {
      console.error('Failed to check LangGraph chat status:', error);
      throw error;
    }
  }

}

export const apiService = new ApiService(API_BASE_URL);
