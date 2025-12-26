import React from 'react';
import ResetPasswordForm from '../components/auth/ResetPasswordForm';
import { useTheme } from '../contexts/ThemeContext';

const ResetPasswordPage = () => {
  const { themeStyles, theme } = useTheme();
  return (
    <div className={`auth-page-container ${theme}`}>
      <ResetPasswordForm />
    </div>
  );
};

export default ResetPasswordPage;
