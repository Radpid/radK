import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit';
import { apiService, LoginData, LoginResponse } from '../services/apiService';
import { AuthState, User } from '../types';

const initialState: AuthState = {
  user: null,
  token: null,
  isAuthenticated: false,
  isLoading: false,
  error: null,
  authenticatedSources: [],
  selectedPatientId: null,
  selectedSource: null,
};

// Load user from localStorage on app start
const loadUserFromStorage = (): Partial<AuthState> => {
  try {
    const savedUser = localStorage.getItem('user');
    if (savedUser) {
      const parsedUser = JSON.parse(savedUser);
      return {
        user: parsedUser.user ? {
          username: parsedUser.user,
          email: `${parsedUser.user}@uniklinik-freiburg.de`,
          is_active: true,
          is_superuser: parsedUser.role === 'admin'
        } : null,
        token: parsedUser.access_token || null,
        isAuthenticated: !!parsedUser.access_token,
        authenticatedSources: parsedUser.authenticated_sources || [],
      };
    }
  } catch (error) {
    console.error('Error loading user from storage:', error);
  }
  return {};
};

// Initialize state with stored data
const storedData = loadUserFromStorage();
Object.assign(initialState, storedData);

export const login = createAsyncThunk(
  'auth/login',
  async (loginData: LoginData, { rejectWithValue }) => {
    try {
      const response = await apiService.login(loginData);
      // Store user data in localStorage
      localStorage.setItem('user', JSON.stringify(response));
      return response;
    } catch (error: any) {
      return rejectWithValue(error.message || 'Login failed');
    }
  }
);

export const loginWithSource = createAsyncThunk(
  'auth/loginWithSource',
  async ({ source, credentials }: { source: string; credentials: Record<string, any> }, { rejectWithValue }) => {
    try {
      const response = await apiService.loginWithSource(source, credentials);
      // Update stored user data
      const currentUser = JSON.parse(localStorage.getItem('user') || '{}');
      const updatedUser = { ...currentUser, ...response };
      localStorage.setItem('user', JSON.stringify(updatedUser));
      return response;
    } catch (error: any) {
      return rejectWithValue(error.message || `Login with ${source} failed`);
    }
  }
);

export const getCurrentUser = createAsyncThunk(
  'auth/getCurrentUser',
  async (_, { rejectWithValue }) => {
    try {
      const user = await apiService.getCurrentUser();
      return user;
    } catch (error: any) {
      return rejectWithValue(error.message || 'Failed to get current user');
    }
  }
);

const authSlice = createSlice({
  name: 'auth',
  initialState,
  reducers: {
    logout: (state) => {
      state.user = null;
      state.token = null;
      state.isAuthenticated = false;
      state.error = null;
      state.authenticatedSources = [];
      localStorage.removeItem('user');
      apiService.logout();
    },
    clearError: (state) => {
      state.error = null;
    },
    setAuthenticatedSources: (state, action: PayloadAction<string[]>) => {
      state.authenticatedSources = action.payload;
    },
    setSelectedPatientId: (state, action: PayloadAction<string>) => {
      state.selectedPatientId = action.payload;
    },
    setSelectedSource: (state, action: PayloadAction<string>) => {
      state.selectedSource = action.payload;
    },
  },
  extraReducers: (builder) => {
    builder
      // Login
      .addCase(login.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(login.fulfilled, (state, action: PayloadAction<LoginResponse>) => {
        state.isLoading = false;
        state.isAuthenticated = true;
        state.token = action.payload.access_token;
        state.user = {
          username: action.payload.user,
          email: `${action.payload.user}@uniklinik-freiburg.de`,
          is_active: true,
          is_superuser: action.payload.role === 'admin'
        };
        state.authenticatedSources = action.payload.authenticated_sources || [];
        state.error = null;
      })
      .addCase(login.rejected, (state, action) => {
        state.isLoading = false;
        state.isAuthenticated = false;
        state.error = action.payload as string;
      })
      // Login with source
      .addCase(loginWithSource.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(loginWithSource.fulfilled, (state, action: PayloadAction<LoginResponse>) => {
        state.isLoading = false;
        state.token = action.payload.access_token;
        state.authenticatedSources = action.payload.authenticated_sources || [];
        state.error = null;
      })
      .addCase(loginWithSource.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
      })
      // Get current user
      .addCase(getCurrentUser.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(getCurrentUser.fulfilled, (state, action: PayloadAction<User>) => {
        state.isLoading = false;
        state.user = action.payload;
        state.error = null;
      })
      .addCase(getCurrentUser.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
      });
  },
});

export const { logout, clearError, setAuthenticatedSources, setSelectedPatientId, setSelectedSource } = authSlice.actions;
export default authSlice.reducer;
