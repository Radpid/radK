import React from 'react'
import ReactDOM from 'react-dom/client'
import { Provider } from 'react-redux'
import { store } from './store'
import { initializeAuth } from './store/slices/auth'
import App from './App'
import './index.css'

// Initialize auth from localStorage
store.dispatch(initializeAuth());

// Theme applier component
function ThemeApplier({ children }: { children: React.ReactNode }) {
  const theme = store.getState().ui.theme;
  
  React.useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);
  
  return <>{children}</>;
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <Provider store={store}>
      <ThemeApplier>
        <App />
      </ThemeApplier>
    </Provider>
  </React.StrictMode>,
)

