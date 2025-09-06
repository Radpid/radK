import React, { useState } from 'react';
import {
  Box,
  Card,
  CardContent,
  TextField,
  Button,
  Typography,
  Alert,
  CircularProgress,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  Divider,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Chip,
  Grid,
  IconButton,
} from '@mui/material';
import {
  ExpandMore as ExpandMoreIcon,
  Add as AddIcon,
  Delete as DeleteIcon,
} from '@mui/icons-material';
import { useDispatch, useSelector } from 'react-redux';
import { useNavigate } from 'react-router-dom';
import { RootState, AppDispatch } from '../store';
import { login, clearError, setSelectedPatientId } from '../store/authSlice';
import { LoginData, SourceCredentials } from '../services/apiService';

const Login: React.FC = () => {
  const dispatch = useDispatch<AppDispatch>();
  const navigate = useNavigate();
  const { isLoading, error, authenticatedSources } = useSelector((state: RootState) => state.auth);
  
  const [formData, setFormData] = useState<LoginData>({
    username: '',
    password: '',
    role: 'user',
    retriever_credentials: {},
  });
  
  const [patientId, setPatientId] = useState('');
  const [selectedSource, setSelectedSource] = useState('');
  const [sourceCredentials, setSourceCredentials] = useState<Record<string, SourceCredentials>>({});
  const [showSourceConfig, setShowSourceConfig] = useState(false);

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value,
    }));
  };

  const handleRoleChange = (e: any) => {
    setFormData(prev => ({
      ...prev,
      role: e.target.value,
    }));
  };

  const handleSourceCredentialChange = (sourceName: string, field: keyof SourceCredentials, value: string) => {
    setSourceCredentials(prev => ({
      ...prev,
      [sourceName]: {
        ...prev[sourceName],
        [field]: value,
      },
    }));
  };

  const addSourceCredential = () => {
    const newSource = `source_${Object.keys(sourceCredentials).length + 1}`;
    setSourceCredentials(prev => ({
      ...prev,
      [newSource]: { username: '', password: '' },
    }));
  };

  const removeSourceCredential = (sourceName: string) => {
    setSourceCredentials(prev => {
      const newCredentials = { ...prev };
      delete newCredentials[sourceName];
      return newCredentials;
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    dispatch(clearError());

    // Prepare retriever credentials
    const retrieverCredentials: Record<string, any> = {};
    Object.entries(sourceCredentials).forEach(([sourceName, credentials]) => {
      if (credentials.username && credentials.password) {
        retrieverCredentials[sourceName] = {
          username: credentials.username,
          password: credentials.password,
        };
      }
    });

    const loginData: LoginData = {
      ...formData,
      retriever_credentials: Object.keys(retrieverCredentials).length > 0 ? retrieverCredentials : undefined,
    };

    try {
      const result = await dispatch(login(loginData));
      
      if (login.fulfilled.match(result)) {
        // Set selected patient ID if provided
        if (patientId) {
          dispatch(setSelectedPatientId(patientId));
        }

        // Navigate to selector page
        navigate('/select');
      }
    } catch (error) {
      // Error is handled by Redux
    }
  };

  const availableSources = ['synedra', 'epic', 'cerner', 'allscripts']; // Add your available sources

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
      <Card sx={{ maxWidth: 600, width: '100%' }}>
        <CardContent sx={{ p: 4 }}>
          <Typography variant="h4" component="h1" gutterBottom align="center">
            Document Retriever
          </Typography>
          <Typography variant="body2" color="text.secondary" align="center" sx={{ mb: 3 }}>
            Sign in to access the document retrieval system
          </Typography>

          {error && (
            <Alert severity="error" sx={{ mb: 2 }} onClose={() => dispatch(clearError())}>
              {error}
            </Alert>
          )}

          <Box component="form" onSubmit={handleSubmit}>
            <Grid container spacing={2}>
              <Grid item xs={12} sm={6}>
                <TextField
                  fullWidth
                  label="Username"
                  name="username"
                  value={formData.username}
                  onChange={handleInputChange}
                  required
                  autoComplete="username"
                  autoFocus
                />
              </Grid>
              <Grid item xs={12} sm={6}>
                <TextField
                  fullWidth
                  label="Password"
                  name="password"
                  type="password"
                  value={formData.password}
                  onChange={handleInputChange}
                  required
                  autoComplete="current-password"
                />
              </Grid>
              <Grid item xs={12} sm={6}>
                <FormControl fullWidth>
                  <InputLabel>Role</InputLabel>
                  <Select
                    value={formData.role}
                    label="Role"
                    onChange={handleRoleChange}
                  >
                    <MenuItem value="user">User</MenuItem>
                    <MenuItem value="admin">Admin</MenuItem>
                  </Select>
                </FormControl>
              </Grid>
              <Grid item xs={12} sm={6}>
                <TextField
                  fullWidth
                  label="Patient ID"
                  value={patientId}
                  onChange={(e) => setPatientId(e.target.value)}
                  placeholder="Enter patient ID"
                />
              </Grid>
              <Grid item xs={12}>
                <FormControl fullWidth>
                  <InputLabel>Source</InputLabel>
                  <Select
                    value={selectedSource}
                    label="Source"
                    onChange={(e) => setSelectedSource(e.target.value)}
                  >
                    {availableSources.map((source) => (
                      <MenuItem key={source} value={source}>
                        {source.charAt(0).toUpperCase() + source.slice(1)}
                      </MenuItem>
                    ))}
                  </Select>
                </FormControl>
              </Grid>
            </Grid>

            <Divider sx={{ my: 3 }} />

            <Accordion expanded={showSourceConfig} onChange={() => setShowSourceConfig(!showSourceConfig)}>
              <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                <Typography variant="h6">Source Credentials (Optional)</Typography>
              </AccordionSummary>
              <AccordionDetails>
                <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
                  Configure additional source credentials. If not provided, the main username/password will be used.
                </Typography>
                
                {Object.entries(sourceCredentials).map(([sourceName, credentials]) => (
                  <Card key={sourceName} variant="outlined" sx={{ mb: 2 }}>
                    <CardContent sx={{ p: 2 }}>
                      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 2 }}>
                        <Typography variant="subtitle2">{sourceName}</Typography>
                        <IconButton
                          size="small"
                          onClick={() => removeSourceCredential(sourceName)}
                          color="error"
                        >
                          <DeleteIcon />
                        </IconButton>
                      </Box>
                      <Grid container spacing={2}>
                        <Grid item xs={6}>
                          <TextField
                            fullWidth
                            size="small"
                            label="Username"
                            value={credentials.username}
                            onChange={(e) => handleSourceCredentialChange(sourceName, 'username', e.target.value)}
                          />
                        </Grid>
                        <Grid item xs={6}>
                          <TextField
                            fullWidth
                            size="small"
                            label="Password"
                            type="password"
                            value={credentials.password}
                            onChange={(e) => handleSourceCredentialChange(sourceName, 'password', e.target.value)}
                          />
                        </Grid>
                      </Grid>
                    </CardContent>
                  </Card>
                ))}

                <Button
                  startIcon={<AddIcon />}
                  onClick={addSourceCredential}
                  variant="outlined"
                  size="small"
                >
                  Add Source Credentials
                </Button>
              </AccordionDetails>
            </Accordion>

            <Button
              type="submit"
              fullWidth
              variant="contained"
              sx={{ mt: 3, mb: 2 }}
              disabled={isLoading || !formData.username || !formData.password}
            >
              {isLoading ? (
                <CircularProgress size={24} color="inherit" />
              ) : (
                'Sign In'
              )}
            </Button>
          </Box>

          <Divider sx={{ my: 2 }} />
          
          <Typography variant="body2" color="text.secondary" align="center">
            This application connects to the Document Retriever API backend.
            Please ensure you have valid credentials for your organization.
          </Typography>

          {authenticatedSources.length > 0 && (
            <Box sx={{ mt: 2 }}>
              <Typography variant="body2" color="text.secondary" align="center">
                Authenticated Sources:
              </Typography>
              <Box sx={{ display: 'flex', justifyContent: 'center', gap: 1, mt: 1 }}>
                {authenticatedSources.map((source) => (
                  <Chip key={source} label={source} size="small" color="primary" />
                ))}
              </Box>
            </Box>
          )}
        </CardContent>
      </Card>
    </Box>
  );
};

export default Login;