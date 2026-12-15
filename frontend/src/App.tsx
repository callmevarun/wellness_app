import { Route, Routes } from 'react-router'
import ThemeToggle from './components/ThemeToggle.tsx'
import Gate from './auth/Gate.tsx'
import ForgotPassword from './pages/ForgotPassword.tsx'
import Home from './pages/Home.tsx'
import Login from './pages/Login.tsx'
import Mfa from './pages/Mfa.tsx'
import NotFound from './pages/NotFound.tsx'
import Register from './pages/Register.tsx'
import ResetPassword from './pages/ResetPassword.tsx'
import Status from './pages/Status.tsx'
import VerifyEmail from './pages/VerifyEmail.tsx'

export default function App() {
  return (
    <>
    <div className="page"><ThemeToggle /></div> {/* on every screen */}
    <Routes>
      <Route element={<Gate />}> {/* no path: it only guards the routes inside */}
        <Route path="/" element={<Home />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/mfa" element={<Mfa />} />
        <Route path="/status" element={<Status />} />
      </Route>
      <Route path="/verify-email" element={<VerifyEmail />} /> {/* outside the Gate: works logged in or out */}
      <Route path="/reset-password" element={<ResetPassword />} />
      <Route path="*" element={<NotFound />} />
    </Routes>
    </>
  )
}