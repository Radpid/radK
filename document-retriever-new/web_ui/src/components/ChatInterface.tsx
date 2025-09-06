import React, { useState, useEffect, useRef } from 'react';
import {
  Box,
  Paper,
  TextField,
  Button,
  Typography,
  CircularProgress,
  Alert,
  Chip,
  Divider,
  IconButton,
  Tooltip,
} from '@mui/material';
import {
  Send as SendIcon,
  Stop as StopIcon,
  Clear as ClearIcon,
  Info as InfoIcon,
} from '@mui/icons-material';
import { useDispatch, useSelector } from 'react-redux';
import { RootState, AppDispatch } from '../store';
import {
  addMessage,
  clearMessages,
  setStreaming,
  setCurrentStreamId,
  addStreamEvent,
  clearStreamEvents,
  clearError,
  updateLastMessage,
  setLastMessage,
} from '../store/chatSlice';
import { apiService, LangGraphChatRequest } from '../services/apiService';
import { ChatMessage } from '../types';
import { v4 as uuidv4 } from 'uuid';

interface ChatInterfaceProps {
  patientId: string;
  source: string;
}

const ChatInterface: React.FC<ChatInterfaceProps> = ({ patientId, source }) => {
  const dispatch = useDispatch<AppDispatch>();
  const { messages, isStreaming, currentStreamId, isLoading, error, streamEvents } = useSelector(
    (state: RootState) => state.chat
  );
  
  const [inputValue, setInputValue] = useState('');
  const [isProcessing, setIsProcessing] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Initialize chat with patient and source info
  useEffect(() => {
    if (patientId && source) {
      dispatch(clearMessages());
      dispatch(clearStreamEvents());
      dispatch(clearError());
      
      // Add welcome message
      const welcomeMessage: ChatMessage = {
        id: uuidv4(),
        role: 'assistant',
        content: `Hello! I'm here to help you with document retrieval for patient ${patientId} from source ${source}. How can I assist you today?`,
        timestamp: new Date().toISOString(),
      };
      dispatch(addMessage(welcomeMessage));
    }
  }, [patientId, source, dispatch]);

  const handleSendMessage = async () => {
    if (!inputValue.trim() || isProcessing) return;

    const userMessage: ChatMessage = {
      id: uuidv4(),
      role: 'user',
      content: inputValue.trim(),
      timestamp: new Date().toISOString(),
    };

    dispatch(addMessage(userMessage));
    setInputValue('');
    setIsProcessing(true);
    dispatch(clearError());

    try {
      // Create assistant message placeholder
      const assistantMessage: ChatMessage = {
        id: uuidv4(),
        role: 'assistant',
        content: '',
        timestamp: new Date().toISOString(),
      };
      dispatch(addMessage(assistantMessage));

      // Prepare chat request
      const chatRequest: LangGraphChatRequest = {
        messages: [...messages, userMessage].map(msg => ({
          role: msg.role,
          content: msg.content,
        })),
        patient_id: patientId,
        source: source,
        user_input: inputValue.trim(),
        documents: [], // You can add document context here if needed
      };

      // Start the chat session
      const response = await apiService.startLangGraphChat(chatRequest);
      dispatch(setCurrentStreamId(response.stream_id));
      dispatch(setStreaming(true));

      // Create abort controller for this stream
      abortControllerRef.current = new AbortController();

      // Start streaming
      await apiService.langGraphChatStream(
        response.stream_id,
        chatRequest,
        abortControllerRef.current,
        {
          onPlannerStart: (data) => {
            dispatch(addStreamEvent(data));
            dispatch(setLastMessage('🤔 Planning your request...'));
          },
          onPlannerThinking: (data) => {
            dispatch(addStreamEvent(data));
            if (data.content) {
              dispatch(setLastMessage(`🤔 ${data.content}`));
            }
          },
          onPlannerComplete: (data) => {
            dispatch(addStreamEvent(data));
            dispatch(setLastMessage('📋 Plan complete, searching documents...'));
          },
          onRerankStart: (data) => {
            dispatch(addStreamEvent(data));
            dispatch(setLastMessage('🔍 Searching and ranking relevant documents...'));
          },
          onRerankProgress: (data) => {
            dispatch(addStreamEvent(data));
            if (data.content) {
              dispatch(setLastMessage(`🔍 ${data.content}`));
            }
          },
          onRerankDocuments: (data) => {
            dispatch(addStreamEvent(data));
            const docCount = data.document_ids?.length || 0;
            dispatch(setLastMessage(`📄 Found ${docCount} relevant documents`));
          },
          onRerankComplete: (data) => {
            dispatch(addStreamEvent(data));
            dispatch(setLastMessage('✅ Document analysis complete, generating response...'));
          },
          onExecutorStart: (data) => {
            dispatch(addStreamEvent(data));
            dispatch(setLastMessage('💭 Generating response...'));
          },
          onExecutorResponse: (data) => {
            dispatch(addStreamEvent(data));
            if (data.content) {
              dispatch(updateLastMessage(data.content));
            }
          },
          onComplete: () => {
            dispatch(setStreaming(false));
            dispatch(setCurrentStreamId(null));
            setIsProcessing(false);
            abortControllerRef.current = null;
          },
          onError: (error) => {
            dispatch(setStreaming(false));
            dispatch(setCurrentStreamId(null));
            setIsProcessing(false);
            dispatch(setLastMessage(`❌ Error: ${error.message}`));
            abortControllerRef.current = null;
          },
          onAbort: () => {
            dispatch(setStreaming(false));
            dispatch(setCurrentStreamId(null));
            setIsProcessing(false);
            dispatch(setLastMessage('⏹️ Request cancelled'));
            abortControllerRef.current = null;
          },
        }
      );
    } catch (error: any) {
      setIsProcessing(false);
      dispatch(setStreaming(false));
      dispatch(setCurrentStreamId(null));
      dispatch(setLastMessage(`❌ Error: ${error.message}`));
      abortControllerRef.current = null;
    }
  };

  const handleStopGeneration = async () => {
    if (currentStreamId && abortControllerRef.current) {
      abortControllerRef.current.abort();
      try {
        await apiService.cancelLangGraphChat(currentStreamId);
      } catch (error) {
        console.error('Failed to cancel chat:', error);
      }
    }
  };

  const handleClearChat = () => {
    dispatch(clearMessages());
    dispatch(clearStreamEvents());
    dispatch(clearError());
    
    // Add welcome message back
    const welcomeMessage: ChatMessage = {
      id: uuidv4(),
      role: 'assistant',
      content: `Hello! I'm here to help you with document retrieval for patient ${patientId} from source ${source}. How can I assist you today?`,
      timestamp: new Date().toISOString(),
    };
    dispatch(addMessage(welcomeMessage));
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  return (
    <Box sx={{ height: '100vh', display: 'flex', flexDirection: 'column' }}>
      {/* Header */}
      <Paper elevation={1} sx={{ p: 2, borderRadius: 0 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
            <Typography variant="h6">Document Retriever Chat</Typography>
            <Chip label={`Patient: ${patientId}`} color="primary" size="small" />
            <Chip label={`Source: ${source}`} color="secondary" size="small" />
          </Box>
          <Box sx={{ display: 'flex', gap: 1 }}>
            <Tooltip title="Clear chat">
              <IconButton onClick={handleClearChat} disabled={isProcessing}>
                <ClearIcon />
              </IconButton>
            </Tooltip>
            <Tooltip title="Chat information">
              <IconButton>
                <InfoIcon />
              </IconButton>
            </Tooltip>
          </Box>
        </Box>
      </Paper>

      {/* Messages */}
      <Box sx={{ flex: 1, overflow: 'auto', p: 2 }}>
        {messages.map((message) => (
          <Box
            key={message.id}
            sx={{
              mb: 2,
              display: 'flex',
              justifyContent: message.role === 'user' ? 'flex-end' : 'flex-start',
            }}
          >
            <Paper
              elevation={1}
              sx={{
                p: 2,
                maxWidth: '70%',
                bgcolor: message.role === 'user' ? 'primary.main' : 'grey.100',
                color: message.role === 'user' ? 'primary.contrastText' : 'text.primary',
              }}
            >
              <Typography variant="body1" sx={{ whiteSpace: 'pre-wrap' }}>
                {message.content}
              </Typography>
              <Typography
                variant="caption"
                sx={{
                  display: 'block',
                  mt: 1,
                  opacity: 0.7,
                  fontSize: '0.75rem',
                }}
              >
                {new Date(message.timestamp).toLocaleTimeString()}
              </Typography>
            </Paper>
          </Box>
        ))}
        
        {isProcessing && (
          <Box sx={{ display: 'flex', justifyContent: 'flex-start', mb: 2 }}>
            <Paper elevation={1} sx={{ p: 2, bgcolor: 'grey.100' }}>
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                <CircularProgress size={16} />
                <Typography variant="body2">Processing...</Typography>
              </Box>
            </Paper>
          </Box>
        )}
        
        <div ref={messagesEndRef} />
      </Box>

      {/* Error Display */}
      {error && (
        <Box sx={{ p: 2 }}>
          <Alert severity="error" onClose={() => dispatch(clearError())}>
            {error}
          </Alert>
        </Box>
      )}

      <Divider />

      {/* Input */}
      <Paper elevation={1} sx={{ p: 2, borderRadius: 0 }}>
        <Box sx={{ display: 'flex', gap: 1, alignItems: 'flex-end' }}>
          <TextField
            fullWidth
            multiline
            maxRows={4}
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="Ask about documents, patient information, or any medical queries..."
            disabled={isProcessing}
            variant="outlined"
            size="small"
          />
          {isProcessing ? (
            <Button
              variant="contained"
              color="error"
              onClick={handleStopGeneration}
              startIcon={<StopIcon />}
            >
              Stop
            </Button>
          ) : (
            <Button
              variant="contained"
              onClick={handleSendMessage}
              disabled={!inputValue.trim() || isLoading}
              startIcon={<SendIcon />}
            >
              Send
            </Button>
          )}
        </Box>
      </Paper>
    </Box>
  );
};

export default ChatInterface;
