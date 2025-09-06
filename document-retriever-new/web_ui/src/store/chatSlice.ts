import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit';
import { apiService, LangGraphChatRequest } from '../services/apiService';
import { ChatState, ChatMessage, StreamEvent } from '../types';
import { v4 as uuidv4 } from 'uuid';

const initialState: ChatState = {
  messages: [],
  isStreaming: false,
  currentStreamId: null,
  isLoading: false,
  error: null,
  streamEvents: [],
  patientId: null,
  source: null,
};

export const startChat = createAsyncThunk(
  'chat/startChat',
  async (request: LangGraphChatRequest, { rejectWithValue }) => {
    try {
      const response = await apiService.startLangGraphChat(request);
      return response;
    } catch (error: any) {
      return rejectWithValue(error.message || 'Failed to start chat');
    }
  }
);

export const cancelChat = createAsyncThunk(
  'chat/cancelChat',
  async (streamId: string, { rejectWithValue }) => {
    try {
      const response = await apiService.cancelLangGraphChat(streamId);
      return response;
    } catch (error: any) {
      return rejectWithValue(error.message || 'Failed to cancel chat');
    }
  }
);

const chatSlice = createSlice({
  name: 'chat',
  initialState,
  reducers: {
    addMessage: (state, action: PayloadAction<Omit<ChatMessage, 'id' | 'timestamp'>>) => {
      const message: ChatMessage = {
        ...action.payload,
        id: uuidv4(),
        timestamp: new Date().toISOString(),
      };
      state.messages.push(message);
    },
    clearMessages: (state) => {
      state.messages = [];
    },
    setPatientId: (state, action: PayloadAction<string>) => {
      state.patientId = action.payload;
    },
    setSource: (state, action: PayloadAction<string>) => {
      state.source = action.payload;
    },
    setStreaming: (state, action: PayloadAction<boolean>) => {
      state.isStreaming = action.payload;
    },
    setCurrentStreamId: (state, action: PayloadAction<string | null>) => {
      state.currentStreamId = action.payload;
    },
    addStreamEvent: (state, action: PayloadAction<StreamEvent>) => {
      state.streamEvents.push(action.payload);
    },
    clearStreamEvents: (state) => {
      state.streamEvents = [];
    },
    clearError: (state) => {
      state.error = null;
    },
    updateLastMessage: (state, action: PayloadAction<string>) => {
      if (state.messages.length > 0) {
        const lastMessage = state.messages[state.messages.length - 1];
        if (lastMessage.role === 'assistant') {
          lastMessage.content += action.payload;
        }
      }
    },
    setLastMessage: (state, action: PayloadAction<string>) => {
      if (state.messages.length > 0) {
        const lastMessage = state.messages[state.messages.length - 1];
        if (lastMessage.role === 'assistant') {
          lastMessage.content = action.payload;
        }
      }
    },
  },
  extraReducers: (builder) => {
    builder
      // Start chat
      .addCase(startChat.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(startChat.fulfilled, (state, action) => {
        state.isLoading = false;
        state.currentStreamId = action.payload.stream_id;
        state.error = null;
      })
      .addCase(startChat.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
      })
      // Cancel chat
      .addCase(cancelChat.fulfilled, (state) => {
        state.isStreaming = false;
        state.currentStreamId = null;
        state.error = null;
      })
      .addCase(cancelChat.rejected, (state, action) => {
        state.error = action.payload as string;
      });
  },
});

export const {
  addMessage,
  clearMessages,
  setPatientId,
  setSource,
  setStreaming,
  setCurrentStreamId,
  addStreamEvent,
  clearStreamEvents,
  clearError,
  updateLastMessage,
  setLastMessage,
} = chatSlice.actions;

export default chatSlice.reducer;
