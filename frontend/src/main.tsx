import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import '@fontsource-variable/hanken-grotesk' // font is served by our app, not by Google
import './styles/tokens.css'
import './styles/base.css'
import './styles/components.css'
import './styles/shell.css' // the sidebar / phone-menu layout; loaded last so it wins ties
import App from './App.tsx'
import ToastProvider from './components/ToastProvider.tsx'

// Keeps a copy of every answer from the server so screens share data and don't ask twice
const queryClient = new QueryClient()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <ToastProvider> {/* lets any screen show a short "saved" message */}
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </ToastProvider>
    </QueryClientProvider>
  </StrictMode>,
)