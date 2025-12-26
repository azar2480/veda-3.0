import React, { useState, useEffect } from 'react';
import api from '../../api/axios';
import { notifySuccess, notifyError } from '../../utils/toast';
import { useNavigate } from 'react-router-dom';
import { jwtDecode } from 'jwt-decode';
import { useTheme } from '../../contexts/ThemeContext';

// Helper to clear all user-related keys from both storages
export function clearAuthStorage() {
  const keys = ['token', 'refresh_token', 'user_id', 'role_id', 'user_name', 'user_email'];
  keys.forEach(key => {
    localStorage.removeItem(key);
    sessionStorage.removeItem(key);
  });
}

// Helper to check if user is logged in (returns token or null)
export function getAuthToken() {
  return localStorage.getItem('token') || sessionStorage.getItem('token');
}

const LoginForm = ({ onLogin }) => {
  const { theme, themeStyles } = useTheme();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(false);
  const [error, setError] = useState('');
  const [isForgotPassword, setIsForgotPassword] = useState(false);
  const [forgotEmail, setForgotEmail] = useState('');
  const [forgotMessage, setForgotMessage] = useState('');
  const [hasSentForgot, setHasSentForgot] = useState(false);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [resendType, setResendType] = useState(''); // 'verification' or 'reset'
  const [isSubmitting, setIsSubmitting] = useState(false);
  const navigate = useNavigate();

  // Handle cooldown countdown
  useEffect(() => {
    let interval;
    if (resendCooldown > 0) {
      interval = setInterval(() => {
        setResendCooldown(prev => {
          if (prev <= 1) {
            setResendType('');
            return 0;
          }
          return prev - 1;
        });
      }, 1000);
    }
    return () => clearInterval(interval);
  }, [resendCooldown]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setIsSubmitting(true);
    console.log('Attempting login for email:', email);
    if (!email || !password) {
      setError('Please enter both email and password.');
      setIsSubmitting(false);
      return;
    }
    try {
      const res = await api.post('/auth/login', {
        email,
        password,
        remember_me: rememberMe,
      });
      console.log('Login response:', res.data);
      if (res.data.error) {
        setError(res.data.error);
        notifyError(res.data.error);
      } else if (res.data.access_token) {
        console.log('Login response received, has token:', !!res.data.access_token);
        // Always clear both storages before setting new values
        clearAuthStorage();
        const storage = rememberMe ? localStorage : sessionStorage;
        storage.setItem('token', res.data.access_token);
        if (res.data.refresh_token) {
          storage.setItem('refresh_token', res.data.refresh_token);
        }
        storage.setItem('user_email', email); // Save email
        // Decode JWT to get user_id and role_id
        try {
          const decoded = jwtDecode(res.data.access_token);
          console.log('Decoded JWT, user_id:', decoded.user_id, 'role_id:', decoded.role_id);
          if (!decoded.user_id) {
            setError('Invalid token: missing user_id.');
            notifyError('Invalid token: missing user_id.');
            return;
          }
          storage.setItem('user_id', decoded.user_id);
          storage.setItem('role_id', decoded.role_id || '1');
          storage.setItem('user_name', res.data.user.user_name);
          console.log('Storage set for user_id, role_id, and user_name, navigating to /chat');
        } catch (error) {
          console.error('Failed to decode JWT:', error);
          setError('Failed to decode token.');
          notifyError('Failed to decode token.');
          return;
        }
        notifySuccess('Login successful!');
        console.log('Navigation to /chat initiated');
        navigate('/chat');
      }
    } catch (err) {
      const errorMessage = err.response?.data?.detail || 'Login failed. Please try again.';
      setError(errorMessage);
      notifyError(errorMessage);
      // Automatically resend verification email if needed
      if (errorMessage.includes('verify your email') && email) {
        handleResendVerification();
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleResendVerification = async () => {
    const cooldownKey = `resend_verification_${email}`;
    const lastSent = localStorage.getItem(cooldownKey);
    const now = Date.now();
    const cooldownMs = 5 * 60 * 1000; // 5 minutes

    if (lastSent && (now - parseInt(lastSent)) < cooldownMs) {
      const remainingMs = cooldownMs - (now - parseInt(lastSent));
      const remainingMins = Math.ceil(remainingMs / (60 * 1000));
      setError(`You can resend verification email after ${remainingMins} minute${remainingMins > 1 ? 's' : ''}.`);
      return;
    }

    try {
      const res = await api.post('/auth/resend-verification', { email });
      if (res.data.success) {
        localStorage.setItem(cooldownKey, now.toString());
        setResendCooldown(300); // 5 minutes in seconds
        setResendType('verification');
        notifySuccess('Verification email sent successfully!');
        setError('');
      } else {
        setError(res.data.error || 'Failed to send verification email.');
      }
    } catch (err) {
      const errorMessage = err.response?.data?.detail || 'Failed to send verification email.';
      setError(errorMessage);
    }
  };

  const handleResendResetPassword = async () => {
    const cooldownKey = `resend_reset_${forgotEmail}`;
    const lastSent = localStorage.getItem(cooldownKey);
    const now = Date.now();
    const cooldownMs = 2 * 60 * 1000; // 2 minutes

    if (lastSent && (now - parseInt(lastSent)) < cooldownMs) {
      const remainingMs = cooldownMs - (now - parseInt(lastSent));
      const remainingMins = Math.ceil(remainingMs / (60 * 1000));
      setForgotMessage(`You can resend reset email after ${remainingMins} minute${remainingMins > 1 ? 's' : ''}.`);
      return;
    }

    try {
      const res = await api.post('/auth/forgot-password', { email: forgotEmail });
      if (res.data.success || res.data.message) {
        localStorage.setItem(cooldownKey, now.toString());
        setResendCooldown(120); // 2 minutes in seconds
        setResendType('reset');
        notifySuccess('Reset password email sent successfully!');
        setForgotMessage('');
      } else {
        setForgotMessage(res.data.error || 'Failed to send reset email.');
      }
    } catch (err) {
      const errorMessage = err.response?.data?.detail || 'Failed to send reset email.';
      setForgotMessage(errorMessage);
    }
  };

  const handleForgotSubmit = async (e) => {
    e.preventDefault();
    setForgotMessage('');
    if (!forgotEmail) {
      setForgotMessage('Please enter your email.');
      return;
    }
    try {
      const res = await api.post('/auth/forgot-password', { email: forgotEmail });
      if (res.data.success || res.data.message) {
        setForgotMessage('Reset password email sent successfully!');
        setHasSentForgot(true);
        notifySuccess('Reset password email sent successfully!');
      } else {
        setForgotMessage(res.data.error || 'Failed to send reset email.');
      }
    } catch (err) {
      const errorMessage = err.response?.data?.detail || 'Failed to send reset email.';
      setForgotMessage(errorMessage);
    }
  };

  return (
    <form className="auth-form" onSubmit={isForgotPassword ? (e) => e.preventDefault() : handleSubmit}>
      <div style={{ display: "flex", justifyContent: "center", alignItems: "center", marginBottom: "1rem" }}>
        <h2 style={{ fontSize: "1.5rem", fontWeight: 700, textAlign: "center", color: themeStyles.color, margin: 0 }}>{isForgotPassword ? 'Forgot Password' : 'Login - Veda'}</h2>
      </div>
      {!isForgotPassword ? (
        <>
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
            <div style={{ position: "relative" }}>
              <input
                type={showPassword ? "text" : "password"}
                style={{ width: "100%", padding: "0.75rem", border: `1px solid ${themeStyles.border}`, borderRadius: "0.25rem", outline: "none", fontSize: "1rem", background: themeStyles.inputBg, color: themeStyles.color, transition: "border-color 0.2s" }}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
                onFocus={(e) => e.target.style.borderColor = themeStyles.accent}
                onBlur={(e) => e.target.style.borderColor = themeStyles.border}
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                style={{
                  position: "absolute",
                  right: "0.75rem",
                  top: "50%",
                  transform: "translateY(-50%)",
                  background: "none",
                  border: "none",
                  color: themeStyles.color,
                  cursor: "pointer",
                  fontSize: "1.2rem"
                }}
              >
                {showPassword ? "🙈" : "👁️"}
              </button>
            </div>
          </div>
          <div style={{ marginBottom: "1.25rem", display: "flex", alignItems: "center" }}>
            <input
              type="checkbox"
              id="rememberMe"
              checked={rememberMe}
              onChange={(e) => setRememberMe(e.target.checked)}
              style={{ marginRight: "0.5rem" }}
            />
            <label htmlFor="rememberMe" style={{ fontSize: "0.875rem", color: themeStyles.color, cursor: "pointer" }}>Remember me</label>
          </div>
          {error && (
            <div style={{ color: themeStyles.error, marginBottom: "0.75rem", fontSize: "0.875rem" }}>
              {error}
              {error.includes('verify your email') && email && (
                <div style={{ marginTop: "0.5rem" }}>
                  <button
                    type="button"
                    onClick={handleResendVerification}
                    disabled={resendType === 'verification' && resendCooldown > 0}
                    style={{
                      background: resendType === 'verification' && resendCooldown > 0 ? themeStyles.muted : themeStyles.buttonBg,
                      color: themeStyles.buttonText,
                      padding: "0.5rem 1rem",
                      borderRadius: "0.25rem",
                      fontSize: "0.875rem",
                      border: "none",
                      cursor: resendType === 'verification' && resendCooldown > 0 ? "not-allowed" : "pointer",
                      marginTop: "0.5rem"
                    }}
                  >
                    {resendType === 'verification' && resendCooldown > 0
                      ? `Resend in ${Math.floor(resendCooldown / 60)}:${(resendCooldown % 60).toString().padStart(2, '0')}`
                      : 'Resend Verification Email'
                    }
                  </button>
                </div>
              )}
            </div>
          )}
          <button
            type="submit"
            disabled={isSubmitting}
            style={{ width: "100%", background: isSubmitting ? "#6b7280" : themeStyles.buttonBg, color: themeStyles.buttonText, padding: "0.75rem", borderRadius: "0.25rem", fontWeight: 700, fontSize: "1.125rem", transition: "background 0.2s", border: "none", cursor: isSubmitting ? "not-allowed" : "pointer" }}
            onMouseEnter={(e) => { if (!isSubmitting) e.currentTarget.style.background = themeStyles.buttonHover; }}
            onMouseLeave={(e) => { if (!isSubmitting) e.currentTarget.style.background = themeStyles.buttonBg; }}
          >
            {isSubmitting ? 'Signing In...' : 'Sign In'}
          </button>
        </>
      ) : (
        <>
          <div style={{ marginBottom: "1.25rem" }}>
            <label style={{ display: "block", fontSize: "1rem", fontWeight: 600, marginBottom: "0.5rem", color: themeStyles.color }}>Email</label>
            <input
              type="email"
              style={{ width: "100%", padding: "0.75rem", border: `1px solid ${themeStyles.border}`, borderRadius: "0.25rem", outline: "none", fontSize: "1rem", background: themeStyles.inputBg, color: themeStyles.color, transition: "border-color 0.2s" }}
              value={forgotEmail}
              onChange={(e) => setForgotEmail(e.target.value)}
              placeholder="Enter your email"
              onFocus={(e) => e.target.style.borderColor = themeStyles.accent}
              onBlur={(e) => e.target.style.borderColor = themeStyles.border}
            />
          </div>
          {forgotMessage && (
            <div style={{ color: forgotMessage.includes('error') || forgotMessage.includes('after') ? themeStyles.error : themeStyles.success, marginBottom: "0.75rem", fontSize: "0.875rem" }}>
              {forgotMessage}
            </div>
          )}
          <div style={{ marginBottom: "0.75rem" }}>
            <button
              type="button"
              onClick={hasSentForgot ? handleResendResetPassword : handleForgotSubmit}
              disabled={hasSentForgot && resendType === 'reset' && resendCooldown > 0}
              style={{ width: "100%", background: hasSentForgot && resendType === 'reset' && resendCooldown > 0 ? "#6b7280" : themeStyles.buttonBg, color: themeStyles.buttonText, padding: "0.75rem", borderRadius: "0.25rem", fontWeight: 700, fontSize: "1.125rem", transition: "background 0.2s", border: "none", cursor: hasSentForgot && resendType === 'reset' && resendCooldown > 0 ? "not-allowed" : "pointer" }}
              onMouseEnter={(e) => { if (!(hasSentForgot && resendType === 'reset' && resendCooldown > 0)) e.currentTarget.style.background = themeStyles.buttonHover; }}
              onMouseLeave={(e) => { if (!(hasSentForgot && resendType === 'reset' && resendCooldown > 0)) e.currentTarget.style.background = themeStyles.buttonBg; }}
            >
              {hasSentForgot
                ? (resendType === 'reset' && resendCooldown > 0
                    ? `${Math.floor(resendCooldown / 60)}:${(resendCooldown % 60).toString().padStart(2, '0')}`
                    : 'Resend')
                : 'Send Reset Email'
              }
            </button>
          </div>
        </>
      )}
      <div style={{ marginTop: "1.25rem", textAlign: "center" }}>
        {!isForgotPassword ? (
          <button
            type="button"
            style={{ color: themeStyles.accent, textDecoration: "underline", fontSize: "1rem", background: "transparent", border: "none", cursor: "pointer" }}
            onClick={() => setIsForgotPassword(true)}
          >
            Forgot Password?
          </button>
        ) : (
          <button
            type="button"
            style={{ color: themeStyles.accent, textDecoration: "underline", fontSize: "1rem", background: "transparent", border: "none", cursor: "pointer" }}
            onClick={() => { setIsForgotPassword(false); setHasSentForgot(false); setForgotMessage(''); }}
          >
            Back to Login
          </button>
        )}
      </div>
      <div style={{ marginTop: "0.5rem", textAlign: "center" }}>
        <button
          type="button"
          style={{ color: themeStyles.accent, textDecoration: "underline", fontSize: "1rem", background: "transparent", border: "none", cursor: "pointer" }}
          onClick={() => navigate('/signup')}
        >
          Don't have an account? Sign up
        </button>
      </div>
    </form>
  );
};

export default LoginForm;
// Example usage: Check roleId for hardcoded values (1, 23)
// const roleId = parseInt(sessionStorage.getItem('role_id'));
// if ([1, 23].includes(roleId)) {
//   // Show admin features
// }
