import { Route, Routes } from 'react-router'
import Stock from './pages/Stock.tsx'
import StaffOnly from './auth/StaffOnly.tsx'
import Gate from './auth/Gate.tsx'
import AppShell from './components/AppShell.tsx'
import PublicLayout from './components/PublicLayout.tsx'
import ForgotPassword from './pages/ForgotPassword.tsx'
import CustomerOnly from './auth/CustomerOnly.tsx'
import Customer from './pages/Customer.tsx'
import Home from './pages/Home.tsx'
import Login from './pages/Login.tsx'
import Mfa from './pages/Mfa.tsx'
import NotFound from './pages/NotFound.tsx'
import Notifications from './pages/Notifications.tsx'
import Products from './pages/Products.tsx'
import Records from './pages/Records.tsx'
import Register from './pages/Register.tsx'
import ResetPassword from './pages/ResetPassword.tsx'
import Status from './pages/Status.tsx'
import VerifyEmail from './pages/VerifyEmail.tsx'

export default function App() {
  return (
    <Routes>
      <Route element={<Gate />}> {/* no path: it only guards the routes inside */}
        <Route element={<AppShell />}> {/* signed-in pages: sidebar, phone menu, logout */}
          <Route path="/" element={<Home />} />
          <Route path="/notifications" element={<Notifications />} /> {/* both roles */}
          <Route element={<StaffOnly />}>
            <Route path="/products" element={<Products />} />
            <Route path="/customers/:id" element={<Customer />} /> {/* :id is filled in by the address */}
          </Route>
          <Route element={<CustomerOnly />}>
            <Route path="/stock" element={<Stock />} />
            <Route path="/records" element={<Records />} />
          </Route>
        </Route>
        <Route element={<PublicLayout />}> {/* pages without the sidebar (they keep their own logout where needed) */}
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/mfa" element={<Mfa />} />
          <Route path="/status" element={<Status />} />
        </Route>
      </Route>
      <Route element={<PublicLayout />}>
        <Route path="/verify-email" element={<VerifyEmail />} /> {/* outside the Gate: works logged in or out */}
        <Route path="/reset-password" element={<ResetPassword />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}