import React, { useState, useEffect } from 'react';
import api from '../../api/axios';
import { notifySuccess, notifyError } from '../../utils/toast';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useTheme } from '../../contexts/ThemeContext';

const ResetPasswordForm = () => {
  const { themeStyles } = useTheme();
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token');

  useEffect(() => {
    if (!token) {
      setError('Invalid reset link.');
    }
  }, [token]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setMessage('');
    if (!newPassword || !confirmPassword) {
      setError('Please fill in all fields.');
      return;
    }
    if (newPassword !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    try {
      const res = await api.post('/auth/reset-password', {
        token,
        new_password: newPassword,
      });
      if (res.data.error) {
        setError(res.data.error);
        notifyError(res.data.error);
      } else {
        setMessage(res.data.message);
        notifySuccess(res.data.message);
        setTimeout(() => navigate('/login'), 2000);
      }
    } catch (err) {
      const errorMessage = err.response?.data?.detail || 'Failed to reset password. Please try again.';
      setError(errorMessage);
      notifyError(errorMessage);
    }
  };

  return (
    <form className="auth-form" onSubmit={handleSubmit}>
      <h2 style={{ fontSize: "1.5rem", fontWeight: 700, marginBottom: "1.5rem", textAlign: "center", color: themeStyles.color }}>Reset Password</h2>
      <div style={{ marginBottom: "1.25rem" }}>
        <label style={{ display: "block", fontSize: "1rem", fontWeight: 600, marginBottom: "0.5rem", color: themeStyles.color }}>New Password</label>
        <input
          type="password"
          style={{ width: "100%", padding: "0.75rem", border: `1px solid ${themeStyles.border}`, borderRadius: "0.25rem", outline: "none", fontSize: "1rem", background: themeStyles.inputBg, color: themeStyles.color, transition: "border-color 0.2s" }}
          value={newPassword}
          onChange={(e) => setNewPassword(e.target.value)}
          placeholder="Enter new password"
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
          placeholder="Confirm new password"
          onFocus={(e) => e.target.style.borderColor = themeStyles.accent}
          onBlur={(e) => e.target.style.borderColor = themeStyles.border}
        />
      </div>
      {error && <div style={{ color: themeStyles.error, marginBottom: "0.75rem", fontSize: "0.875rem" }}>{error}</div>}
      {message && <div style={{ color: themeStyles.success, marginBottom: "0.75rem", fontSize: "0.875rem" }}>{message}</div>}
      <button
        type="submit"
        style={{ width: "100%", background: themeStyles.buttonBg, color: themeStyles.buttonText, padding: "0.75rem", borderRadius: "0.25rem", fontWeight: 700, fontSize: "1.125rem", transition: "background 0.2s", border: "none", cursor: "pointer" }}
        onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.buttonHover}
        onMouseLeave={(e) => e.currentTarget.style.background = themeStyles.buttonBg}
        disabled={!token}
      >
        Reset Password
      </button>
      <div style={{ marginTop: "1.25rem", textAlign: "center" }}>
        <button
          type="button"
          style={{ color: themeStyles.accent, textDecoration: "underline", fontSize: "1rem", background: "transparent", border: "none", cursor: "pointer" }}
          onClick={() => navigate('/login')}
        >
          Back to Login
        </button>
      </div>
    </form>
  );
};

export default ResetPasswordForm;
