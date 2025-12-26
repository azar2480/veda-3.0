import React from 'react';
import LoginForm from '../components/auth/LoginForm';
import { useTheme } from '../contexts/ThemeContext';

const LoginPage = () => {
  const { themeStyles, theme } = useTheme();
  // You can add logic for handling login here
  const handleLogin = (credentials) => {
    // TODO: Integrate with backend API
    console.log('Login attempt:', credentials);
  };

  return (
    <div className={`auth-page-container ${theme}`}>
      <LoginForm onLogin={handleLogin} />
    </div>
  );
};

export default LoginPage;
