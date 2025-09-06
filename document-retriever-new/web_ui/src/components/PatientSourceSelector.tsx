import React, { useState } from 'react';
import {
  Box,
  Card,
  CardContent,
  TextField,
  Button,
  Typography,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  Grid,
  Alert,
} from '@mui/material';
import { useDispatch, useSelector } from 'react-redux';
import { useNavigate } from 'react-router-dom';
import { RootState, AppDispatch } from '../store';
import { setSelectedPatientId, setSelectedSource } from '../store/authSlice';

const PatientSourceSelector: React.FC = () => {
  const dispatch = useDispatch<AppDispatch>();
  const navigate = useNavigate();
  const { authenticatedSources, selectedPatientId, selectedSource } = useSelector((state: RootState) => state.auth);
  
  const [patientId, setPatientId] = useState(selectedPatientId || '');
  const [source, setSource] = useState(selectedSource || '');
  const [error, setError] = useState('');

  const availableSources = ['synedra', 'epic', 'cerner', 'allscripts']; // Add your available sources

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!patientId.trim()) {
      setError('Please enter a patient ID');
      return;
    }
    
    if (!source) {
      setError('Please select a source');
      return;
    }

    // Set the selected values in Redux
    dispatch(setSelectedPatientId(patientId.trim()));
    dispatch(setSelectedSource(source));
    
    // Navigate to chat
    navigate(`/chat/${patientId.trim()}/${source}`);
  };

  return (
    <Box
      sx={{
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        bgcolor: 'grey.100',
        p: 2,
      }}
    >
      <Card sx={{ maxWidth: 500, width: '100%' }}>
        <CardContent sx={{ p: 4 }}>
          <Typography variant="h4" component="h1" gutterBottom align="center">
            Select Patient & Source
          </Typography>
          <Typography variant="body2" color="text.secondary" align="center" sx={{ mb: 3 }}>
            Choose the patient ID and source to start chatting
          </Typography>

          {error && (
            <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError('')}>
              {error}
            </Alert>
          )}

          <Box component="form" onSubmit={handleSubmit}>
            <Grid container spacing={3}>
              <Grid item xs={12}>
                <TextField
                  fullWidth
                  label="Patient ID"
                  value={patientId}
                  onChange={(e) => setPatientId(e.target.value)}
                  placeholder="Enter patient ID"
                  required
                  autoFocus
                />
              </Grid>
              
              <Grid item xs={12}>
                <FormControl fullWidth required>
                  <InputLabel>Source</InputLabel>
                  <Select
                    value={source}
                    label="Source"
                    onChange={(e) => setSource(e.target.value)}
                  >
                    {availableSources.map((sourceOption) => (
                      <MenuItem key={sourceOption} value={sourceOption}>
                        {sourceOption.charAt(0).toUpperCase() + sourceOption.slice(1)}
                        {authenticatedSources.includes(sourceOption) && (
                          <Typography variant="caption" color="primary" sx={{ ml: 1 }}>
                            (Authenticated)
                          </Typography>
                        )}
                      </MenuItem>
                    ))}
                  </Select>
                </FormControl>
              </Grid>

              <Grid item xs={12}>
                <Button
                  type="submit"
                  fullWidth
                  variant="contained"
                  size="large"
                  disabled={!patientId.trim() || !source}
                >
                  Start Chat
                </Button>
              </Grid>
            </Grid>
          </Box>

          {authenticatedSources.length > 0 && (
            <Box sx={{ mt: 3 }}>
              <Typography variant="body2" color="text.secondary" align="center">
                Available authenticated sources:
              </Typography>
              <Box sx={{ display: 'flex', justifyContent: 'center', gap: 1, mt: 1, flexWrap: 'wrap' }}>
                {authenticatedSources.map((source) => (
                  <Typography
                    key={source}
                    variant="caption"
                    sx={{
                      bgcolor: 'primary.main',
                      color: 'primary.contrastText',
                      px: 1,
                      py: 0.5,
                      borderRadius: 1,
                    }}
                  >
                    {source}
                  </Typography>
                ))}
              </Box>
            </Box>
          )}
        </CardContent>
      </Card>
    </Box>
  );
};

export default PatientSourceSelector;
