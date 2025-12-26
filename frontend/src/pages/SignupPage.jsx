import React from 'react';
import SignupForm from '../components/auth/SignupForm';
import { useTheme } from '../contexts/ThemeContext';

const SignupPage = () => {
  const { themeStyles } = useTheme();
  // You can add logic for handling signup here
  const handleSignup = (credentials) => {
    // TODO: Integrate with backend API
    console.log('Signup attempt:', credentials);
  };

  return (
    <div className="auth-page-container">
      <SignupForm onSignup={handleSignup} />
    </div>
  );
};

export default SignupPage;
