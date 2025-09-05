import { createBrowserRouter, RouterProvider, Navigate } from 'react-router-dom'
import { useAppSelector } from './store'
import LoginPage from './pages/LoginPage'
import SearchPage from './pages/SearchPage'
import WorkspacePage from './pages/WorkspacePage'
import Layout from './components/Layout'

function App() {
  const isAuthenticated = useAppSelector((state) => state.auth.isAuthenticated)

  const router = createBrowserRouter([
    {
      path: "/login",
      element: isAuthenticated ? <Navigate to="/suche" replace /> : <LoginPage />
    },
    {
      path: "/",
      element: isAuthenticated ? <Navigate to="/suche" replace /> : <Navigate to="/login" replace />
    },
    {
      path: "/suche",
      element: isAuthenticated ? <SearchPage /> : <Navigate to="/login" replace />
    },
    {
      path: "/arbeitsbereich/:source/:patientId",
      element: isAuthenticated ? <WorkspacePage /> : <Navigate to="/login" replace />
    }
  ], {
    future: {
      v7_startTransition: true,
      v7_relativeSplatPath: true
    }
  })

  return (
    <div className="min-h-screen bg-base-200">
      <RouterProvider router={router} future={{ v7_startTransition: true, v7_relativeSplatPath: true }} />
    </div>
  )
}

export default App