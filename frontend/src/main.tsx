import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import { QueryClientProvider } from '@tanstack/react-query'
import '@fontsource-variable/hanken-grotesk' // font is served by our app, not by Google
import './styles/tokens.css'
import './styles/base.css'
import './styles/components.css'
import './styles/shell.css' // the sidebar / phone-menu layout; loaded last so it wins ties
import App from './App.tsx'
import ErrorBoundary from './components/ErrorBoundary.tsx'
import ToastProvider from './components/ToastProvider.tsx'
import { queryClient } from './queryClient'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <ToastProvider> {/* lets any screen show a short "saved" message */}
        <ErrorBoundary> {/* last resort: even if the app frame itself crashes, show a message and a way back */}
          <BrowserRouter>
            <App />
          </BrowserRouter>
        </ErrorBoundary>
      </ToastProvider>
    </QueryClientProvider>
  </StrictMode>,
)