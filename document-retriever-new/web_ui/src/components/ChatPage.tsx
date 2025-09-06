import React, { useEffect } from 'react';
import { useParams, Navigate } from 'react-router-dom';
import { useDispatch, useSelector } from 'react-redux';
import { RootState, AppDispatch } from '../store';
import { setPatientId, setSource } from '../store/chatSlice';
import ChatInterface from './ChatInterface';
import { Box, Alert, Typography } from '@mui/material';

const ChatPage: React.FC = () => {
  const { patientId, source } = useParams<{ patientId: string; source: string }>();
  const dispatch = useDispatch<AppDispatch>();
  const { isAuthenticated } = useSelector((state: RootState) => state.auth);

  useEffect(() => {
    if (patientId && source) {
      dispatch(setPatientId(patientId));
      dispatch(setSource(source));
    }
  }, [patientId, source, dispatch]);

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (!patientId || !source) {
    return (
      <Box sx={{ p: 3 }}>
        <Alert severity="error">
          <Typography variant="h6">Invalid URL Parameters</Typography>
          <Typography>
            The URL must include both patient_id and source parameters.
            Expected format: /chat/{'{patient_id}'}/{'{source}'}
          </Typography>
        </Alert>
      </Box>
    );
  }

  return <ChatInterface patientId={patientId} source={source} />;
};

export default ChatPage;
