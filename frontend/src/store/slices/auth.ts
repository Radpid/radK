import { createSlice, PayloadAction } from "@reduxjs/toolkit";

type AuthState = {
  user?: string;
  role?: string;
  token?: string;
  isAuthenticated: boolean;
};

const initialState: AuthState = {
  isAuthenticated: false,
};

const authSlice = createSlice({
  name: "auth",
  initialState,
  reducers: {
    setAuth(state, action: PayloadAction<{ user?: string; role?: string; token?: string }>) {
      state.user = action.payload.user;
      state.role = action.payload.role;
      state.token = action.payload.token;
      state.isAuthenticated = true;
      
      // Store token in localStorage
      if (action.payload.token) {
        localStorage.setItem('access_token', action.payload.token);
      }
    },
    clearAuth(state) {
      state.user = undefined;
      state.role = undefined;
      state.token = undefined;
      state.isAuthenticated = false;
      
      // Remove token from localStorage
      localStorage.removeItem('access_token');
    },
    initializeAuth(state) {
      // Initialize auth state from localStorage
      const token = localStorage.getItem('access_token');
      if (token) {
        state.token = token;
        state.isAuthenticated = true;
        // Note: user and role would need to be fetched from token or stored separately
      }
    },
  },
});

export const { setAuth, clearAuth, initializeAuth } = authSlice.actions;
export default authSlice.reducer;
