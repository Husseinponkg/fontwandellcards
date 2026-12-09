import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import Card from './card.jsx'
import Dash from './dash.jsx'
import Home from './home.jsx'
import Login from './login.jsx'
import Rsvps from './rsvps.jsx'
import Register from './register.jsx'
import './App.css'
import { getToken, getRole, isAdmin } from './session.js'
import Admins from './admins.jsx';
import AdminDash from './admindash.jsx';
import Sms from './admin/sms.jsx';
import Tenants from './admin/tenants.jsx';
import Packages from './admin/packages.jsx';
import AdminPayments from './admin/payments.jsx';
import PackagePay from './packages.jsx';

function ProtectedRoute({ children }) {
  return getToken() && getRole() === 'tenant' ? children : <Navigate to="/login" replace />
}

function AdminRoute({ children }) {
  return isAdmin() ? children : <Navigate to="/admins" replace />
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route
          path="/dashboard"
          element={
            <ProtectedRoute>
              <Dash />
            </ProtectedRoute>
          }
        />
        <Route
          path="/card"
          element={
            <ProtectedRoute>
              <Card />
            </ProtectedRoute>
          }
        />
        <Route
          path="/rsvps"
          element={
            <ProtectedRoute>
              <Rsvps />
            </ProtectedRoute>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
        <Route path="/admin" element={<Navigate to="/admins" replace />} />
        <Route path="/admins" element={<Admins />} />
        <Route path="/admindash" element={<AdminRoute><AdminDash /></AdminRoute>} />
        <Route path='/sms' element={<AdminRoute><Sms/></AdminRoute>}/>
        <Route path='/tenants' element={<AdminRoute><Tenants /></AdminRoute>}/>
        <Route path='/packages' element={<AdminRoute><Packages /></AdminRoute>}/>

        <Route path='/package-pay' element={
          <ProtectedRoute>
            <PackagePay />
          </ProtectedRoute>
        }/>
        <Route path='/admin/payments' element={<AdminRoute><AdminPayments /></AdminRoute>}/>
      </Routes>
    </BrowserRouter>
  )
}