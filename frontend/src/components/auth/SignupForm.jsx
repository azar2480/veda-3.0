import React, { useState } from 'react';
import api from '../../api/axios';
import { notifySuccess, notifyError } from '../../utils/toast';
import { useNavigate } from 'react-router-dom';
import { jwtDecode } from 'jwt-decode';
import { useTheme } from '../../contexts/ThemeContext';

const SignupForm = ({ onSignup }) => {
  const { themeStyles } = useTheme();
  const [userName, setUserName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!userName || !email || !password || !confirmPassword) {
      setError('Please fill in all fields.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    // API call to backend
    console.log('Sending signup request:', { user_name: userName, email, password });
    try {
      const res = await api.post('/auth/signup', {
        user_name: userName,
        email,
        password,
      });
      if (res.data.error) {
        setError(res.data.error);
        notifyError(res.data.error);
      } else if (res.data.access_token) {
        sessionStorage.setItem('token', res.data.access_token);
        // Decode JWT to get user_id and role_id
        try {
          const decoded = jwtDecode(res.data.access_token);
          sessionStorage.setItem('user_id', decoded.user_id || decoded.id);
          sessionStorage.setItem('role_id', decoded.role_id);
        } catch (error) {
          console.error('Failed to decode JWT:', error);
          // Fallback to response data if available
          if (res.data.user && res.data.user.id) {
            sessionStorage.setItem('user_id', res.data.user.id);
          }
          if (res.data.user && res.data.user.role_id !== undefined) {
            sessionStorage.setItem('role_id', res.data.user.role_id);
          }
        }
        notifySuccess('Signup successful!');
        // navigate('/dashboard');
      } else {
        notifySuccess('Signup successful! Please check your email to verify your account.');
        navigate('/login');
      }
    } catch (err) {
      const errorMessage = err.response?.data?.detail || 'Signup failed. Please try again.';
      setError(errorMessage);
      notifyError(errorMessage);
    }
  };

  return (
    <form className="auth-form" onSubmit={handleSubmit}>
      <h2 style={{ fontSize: "1.5rem", fontWeight: 700, marginBottom: "1.5rem", textAlign: "center", color: themeStyles.color }}>Create Your Account</h2>
      <div style={{ marginBottom: "1.25rem" }}>
        <label style={{ display: "block", fontSize: "1rem", fontWeight: 600, marginBottom: "0.5rem", color: themeStyles.color }}>User Name</label>
        <input
          type="text"
          style={{ width: "100%", padding: "0.75rem", border: `1px solid ${themeStyles.border}`, borderRadius: "0.25rem", outline: "none", fontSize: "1rem", background: themeStyles.inputBg, color: themeStyles.color, transition: "border-color 0.2s" }}
          value={userName}
          onChange={(e) => setUserName(e.target.value)}
          placeholder="Enter your user name"
          onFocus={(e) => e.target.style.borderColor = themeStyles.accent}
          onBlur={(e) => e.target.style.borderColor = themeStyles.border}
        />
      </div>
      <div style={{ marginBottom: "1.25rem" }}>
        <label style={{ display: "block", fontSize: "1rem", fontWeight: 600, marginBottom: "0.5rem", color: themeStyles.color }}>Email</label>
        <input
          type="email"
          style={{ width: "100%", padding: "0.75rem", border: `1px solid ${themeStyles.border}`, borderRadius: "0.25rem", outline: "none", fontSize: "1rem", background: themeStyles.inputBg, color: themeStyles.color, transition: "border-color 0.2s" }}
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="Enter your email"
          onFocus={(e) => e.target.style.borderColor = themeStyles.accent}
          onBlur={(e) => e.target.style.borderColor = themeStyles.border}
        />
      </div>
      <div style={{ marginBottom: "1.25rem" }}>
        <label style={{ display: "block", fontSize: "1rem", fontWeight: 600, marginBottom: "0.5rem", color: themeStyles.color }}>Password</label>
        <input
          type="password"
          style={{ width: "100%", padding: "0.75rem", border: `1px solid ${themeStyles.border}`, borderRadius: "0.25rem", outline: "none", fontSize: "1rem", background: themeStyles.inputBg, color: themeStyles.color, transition: "border-color 0.2s" }}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="Enter your password"
          onFocus={(e) => e.target.style.borderColor = themeStyles.accent}
          onBlur={(e) => e.target.style.borderColor = themeStyles.border}
        />
      </div>
      <div style={{ marginBottom: "1.25rem" }}>
        <label style={{ display: "block", fontSize: "1rem", fontWeight: 600, marginBottom: "0.5rem", color: themeStyles.color }}>Confirm Password</label>
        <input
          type="password"
          style={{ width: "100%", padding: "0.75rem", border: `1px solid ${themeStyles.border}`, borderRadius: "0.25rem", outline: "none", fontSize: "1rem", background: themeStyles.inputBg, color: themeStyles.color, transition: "border-color 0.2s" }}
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          placeholder="Confirm your password"
          onFocus={(e) => e.target.style.borderColor = themeStyles.accent}
          onBlur={(e) => e.target.style.borderColor = themeStyles.border}
        />
      </div>
      {error && <div style={{ color: themeStyles.error, marginBottom: "0.75rem", fontSize: "0.875rem" }}>{error}</div>}
      <button
        type="submit"
        style={{ width: "100%", background: themeStyles.buttonBg, color: themeStyles.buttonText, padding: "0.75rem", borderRadius: "0.25rem", fontWeight: 700, fontSize: "1.125rem", transition: "background 0.2s", border: "none", cursor: "pointer" }}
        onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.buttonHover}
        onMouseLeave={(e) => e.currentTarget.style.background = themeStyles.buttonBg}
      >
        Sign Up
      </button>
      <div style={{ marginTop: "1.25rem", textAlign: "center" }}>
        <button
          type="button"
          style={{ color: themeStyles.accent, textDecoration: "underline", fontSize: "1rem", background: "transparent", border: "none", cursor: "pointer" }}
          onClick={() => navigate('/login')}
        >
          Already have an account? Sign in
        </button>
      </div>
    </form>
  );
};

export default SignupForm;
