import React, { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../api/axios';
import { notifySuccess, notifyError } from '../utils/toast';
import { clearAuthStorage } from '../components/auth/LoginForm';
import { jwtDecode } from 'jwt-decode';

const CrmLoginPage = () => {
  const navigate = useNavigate();

  useEffect(() => {
    const urlParams = new URLSearchParams(window.location.search);
    const email = urlParams.get('email');
    const password = urlParams.get('password');
    const userName = urlParams.get('user_name');

    if (!email || !password || !userName) {
      notifyError('Missing email, password, or user_name in URL');
      navigate('/login');
      return;
    }

    const performCrmLogin = async () => {
      try {
        const res = await api.get('/auth/crm-login', {
          params: {
            email,
            password,
            user_name: userName,
            login_from_crm: 'true'
          }
        });

        if (res.data.error) {
          notifyError(res.data.error);
          navigate('/login');
        } else if (res.data.access_token) {
          // Clear and set storage
          clearAuthStorage();
          const storage = localStorage; // Use sessionStorage for CRM login
          storage.setItem('token', res.data.access_token);
          if (res.data.refresh_token) {
            storage.setItem('refresh_token', res.data.refresh_token);
          }
          storage.setItem('user_email', email);

          // Decode JWT
          try {
            const decoded = jwtDecode(res.data.access_token);
            storage.setItem('user_id', decoded.user_id);
            storage.setItem('role_id', decoded.role_id || '1');
            storage.setItem('user_name', res.data.user.user_name);
          } catch (error) {
            console.error('Failed to decode JWT:', error);
            notifyError('Failed to decode token.');
            navigate('/login');
            return;
          }

          navigate('/chat');
        }
      } catch (err) {
  const errorMessage = err.response?.data?.detail || 'CRM Login failed.';
  notifyError(errorMessage);
  navigate('/login');
      }
    };

    performCrmLogin();
  }, [navigate]);

  return (
    <div style={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center" }}>
      <p>Logging in via CRM...</p>
    </div>
  );
};

export default CrmLoginPage;