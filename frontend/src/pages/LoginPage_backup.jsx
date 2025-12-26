import React from 'react';
import LoginForm from '../components/LoginForm';
import { useTheme } from '../utils/ThemeContext';

const LoginPage = () => {
  const { themeStyles } = useTheme();
  // You can add logic for handling login here
  const handleLogin = (credentials) => {
    // TODO: Integrate with backend API
    console.log('Login attempt:', credentials);
  };

  return (
    <div style={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", background: themeStyles.background }}>
      <LoginForm onLogin={handleLogin} />
    </div>
  );
};

export default LoginPage;