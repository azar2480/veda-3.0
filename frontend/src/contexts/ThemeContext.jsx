import React, { createContext, useContext, useState, useEffect } from 'react';

const ThemeContext = createContext();

export const useTheme = () => {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error('useTheme must be used within a ThemeProvider');
  }
  return context;
};

export const ThemeProvider = ({ children }) => {
  const [theme, setTheme] = useState('light');

  useEffect(() => {
    const savedTheme = localStorage.getItem('theme');
    if (savedTheme) {
      setTheme(savedTheme);
    }
  }, []);

  const toggleTheme = () => {
    const newTheme = theme === 'dark' ? 'light' : 'dark';
    setTheme(newTheme);
    localStorage.setItem('theme', newTheme);
  };

  return (
    <ThemeContext.Provider value={{ theme, toggleTheme, themeStyles: {
      color: theme === 'dark' ? '#ffffff' : '#000000',
      background: theme === 'dark' ? '#1a1a1a' : '#ffffff',
      cardBg: theme === 'dark' ? '#1e293b' : '#ffffff',
      border: theme === 'dark' ? '#475569' : '#e2e8f0',
      inputBg: theme === 'dark' ? '#334155' : '#f8fafc',
      buttonBg: theme === 'dark' ? '#3b82f6' : '#3b82f6',
      buttonText: '#ffffff',
      buttonHover: theme === 'dark' ? '#2563eb' : '#2563eb',
      selectedBg: theme === 'dark' ? '#1e40af' : '#e5e7eb',
      hoverBg: theme === 'dark' ? '#2b3a60' : '#eff6ff',
      accent: theme === 'dark' ? '#06b6d4' : '#3b82f6',
      success: theme === 'dark' ? '#10b981' : '#10b981',
      warning: theme === 'dark' ? '#f59e0b' : '#f59e0b',
      error: theme === 'dark' ? '#ef4444' : '#ef4444',
      muted: theme === 'dark' ? '#94a3b8' : '#64748b',
      shadow: theme === 'dark' ? '0 10px 15px -3px rgba(0, 0, 0, 0.3)' : '0 10px 15px -3px rgba(0, 0, 0, 0.1)',
      overlay: theme === 'dark' ? 'rgba(0, 0, 0, 0.7)' : 'rgba(0, 0, 0, 0.5)'
    } }}>
      {children}
    </ThemeContext.Provider>
  );
};