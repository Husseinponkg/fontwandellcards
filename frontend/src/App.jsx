import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import Card from './card.jsx'
import Dash from './dash.jsx'
import Home from './home.jsx'
import Login from './login.jsx'
import Rsvps from './rsvps.jsx'
import Register from './register.jsx'
import './App.css'
import { getToken } from './session.js'
import Admins from './admins.jsx';
import AdminDash from './admindash.jsx';
import Sms from './admin/sms.jsx';
import Tenants from './admin/tenants.jsx';

function ProtectedRoute({ children }) {
  return getToken() ? children : <Navigate to="/login" replace />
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
        <Route path="/admindash" element={<AdminDash />} />
        <Route path='/sms'element={<Sms/>}/>
        <Route path='/tenants'element={<Tenants />}/>
      </Routes>
    </BrowserRouter>
  )
}