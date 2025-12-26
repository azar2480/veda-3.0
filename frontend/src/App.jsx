import React, { useEffect } from 'react';
import { ToastContainer } from 'react-toastify';
import { BrowserRouter as Router, Routes, Route, Navigate, useNavigate } from 'react-router-dom';
import LoginPage from './pages/LoginPage';
import AskPage from './pages/AskPage';
import SignupPage from './pages/SignupPage';
import AdminDashboard from './pages/AdminDashboard';
import ResetPasswordPage from './pages/ResetPasswordPage';
import VerifyEmailPage from './pages/VerifyEmailPage';
import CrmLoginPage from './pages/CrmLoginPage';
import './App.css';
import CreateProjectPage from './pages/CreateProjectPage';
import { ThemeProvider, useTheme } from './contexts/ThemeContext';

function AppContent() {
  const navigate = useNavigate();
  const { theme } = useTheme();

  useEffect(() => {
    const token = sessionStorage.getItem('token') || localStorage.getItem('token');
    console.log('App useEffect: pathname:', window.location.pathname, 'token:', !!token);
    if (token && window.location.pathname === '/login') {
      console.log('Redirecting from /login to /chat');
      navigate('/chat');
    } else if (!token && window.location.pathname !== '/login' && window.location.pathname !== '/crm-login' && window.location.pathname !== '/signup' && window.location.pathname !== '/reset-password' && window.location.pathname !== '/verify-email') {
      // If no token and not on auth pages, redirect to login
      navigate('/login');
    }
  }, [navigate]);

  return (
    <>
      <ToastContainer theme={theme} />
      <Routes>
        <Route path="/" element={<Navigate to="/login" />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/crm-login" element={<CrmLoginPage />} />
        <Route path="/signup" element={<SignupPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
        <Route path="/admin" element={<AdminDashboard />} />
        <Route path="/chat" element={<AskPage />} />
        <Route path="/create-project/:project_id?" element={<CreateProjectPage />} />
      </Routes>
    </>
  );
}

function App() {
  return (
    <ThemeProvider>
      <Router>
        <AppContent />
      </Router>
    </ThemeProvider>
  );
}

export default App;
