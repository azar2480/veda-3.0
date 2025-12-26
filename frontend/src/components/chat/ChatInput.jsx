import { useState, useEffect } from 'react';
import { useTheme } from '../../contexts/ThemeContext';

export default function ChatInput({ inputRef, handleSendMessage, handleKeyDown, sidebarOpen, disabled = false, chatMode, setChatMode, isStreaming }) {
  const { themeStyles } = useTheme();
  const [inputValue, setInputValue] = useState('');
  return (
    <div className="chat-input-wrapper">
      <div style={{ background: themeStyles.cardBg, padding: '12px 20px', marginBottom: '12px', flexShrink: 0, width: '100%', borderRadius: '16px 16px 0 0' }}>
        <div style={{ width: '100%', maxWidth: '800px', margin: '0 auto' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '16px', width: '100%' }}>
            <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: '12px' }}>
              <div style={{ position: 'relative' }}>
                <textarea
                  ref={inputRef}
                  value={inputValue}
                  onChange={(e) => setInputValue(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                      e.preventDefault();
                      if (inputRef.current.value.trim() && !disabled) {
                        handleSendMessage();
                      }
                    }
                    if (handleKeyDown) handleKeyDown(e);
                  }}
                  onPaste={e => {
                    const pasteText = e.clipboardData.getData('text');
                    const newValue = inputValue + pasteText;
                    setInputValue(newValue);
                    e.preventDefault();
                  }}
                  placeholder={disabled ? 'Select a project to start chatting' : 'Ask a question about the documents...'}
                  style={{
                    width: '100%',
                    padding: '12px 16px',
                    paddingRight: window.innerWidth < 768 ? '60px' : '120px',
                    border: `1px solid ${themeStyles.border}`,
                    borderRadius: '12px',
                    outline: 'none',
                    fontSize: '16px',
                    minHeight: '48px',
                    maxHeight: '160px',
                    resize: 'none',
                    background: themeStyles.inputBg,
                    color: themeStyles.color,
                    transition: 'all 0.2s ease',
                    fontFamily: 'inherit',
                    lineHeight: '1.5',
                    boxShadow: `0 2px 8px ${themeStyles.shadow}`,
                  }}
                  onFocus={(e) => { e.target.style.borderColor = themeStyles.accent; e.target.style.boxShadow = `0 0 0 3px ${themeStyles.accent}20`; }}
                  onBlur={(e) => { e.target.style.borderColor = themeStyles.border; e.target.style.boxShadow = `0 2px 8px ${themeStyles.shadow}`; }}
                  disabled={disabled}
                />
                <div style={{
                  position: 'absolute',
                  right: '16px',
                  top: '50%',
                  transform: 'translateY(-50%)',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '8px',
                  zIndex: 10
                }}>
                  {isStreaming && (
                    <div className="streaming-indicator" style={{
                      width: '20px',
                      height: '20px',
                      border: `2px solid ${themeStyles.accent}`,
                      borderTopColor: 'transparent',
                      borderRadius: '50%',
                      animation: 'spin 1s linear infinite',
                      flexShrink: 0
                    }} title="Generating answer..." />
                  )}
                  {window.innerWidth < 768 && (
                    <button
                      onClick={() => {
                        if (inputValue.trim() && !disabled && !isStreaming) {
                          handleSendMessage();
                        }
                      }}
                      disabled={!inputValue.trim() || disabled || isStreaming}
                      style={{
                        background: 'none',
                        border: 'none',
                        cursor: (!inputValue.trim() || disabled || isStreaming) ? 'not-allowed' : 'pointer',
                        color: (!inputValue.trim() || disabled || isStreaming) ? themeStyles.muted : themeStyles.accent || '#007bff',
                        fontSize: '20px',
                        padding: '8px',
                        borderRadius: '50%',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        opacity: (!inputValue.trim() || disabled || isStreaming) ? 0.6 : 1,
                        transition: 'all 0.2s ease',
                        flexShrink: 0,
                        pointerEvents: (!inputValue.trim() || disabled || isStreaming) ? 'none' : 'auto'
                      }}
                    >
                      ➤
                    </button>
                  )}
                  {window.innerWidth >= 768 && (
                    <button
                      onClick={() => {
                        if (inputValue.trim() && !disabled && !isStreaming) {
                          handleSendMessage();
                        }
                      }}
                      disabled={!inputValue.trim() || disabled || isStreaming}
                      style={{
                        padding: '8px 16px',
                        border: `1px solid ${(!inputValue.trim() || disabled || isStreaming) ? themeStyles.border : themeStyles.accent || '#007bff'}`,
                        borderRadius: '8px',
                        background: (!inputValue.trim() || disabled || isStreaming) ? 'transparent' : themeStyles.accent || '#007bff',
                        color: (!inputValue.trim() || disabled || isStreaming) ? themeStyles.muted : '#ffffff',
                        fontSize: '14px',
                        fontWeight: '500',
                        cursor: (!inputValue.trim() || disabled || isStreaming) ? 'not-allowed' : 'pointer',
                        transition: 'all 0.2s ease',
                        flexShrink: 0,
                        pointerEvents: (!inputValue.trim() || disabled || isStreaming) ? 'none' : 'auto'
                      }}
                    >
                      {isStreaming ? 'Generating...' : 'Submit'}
                    </button>
                  )}
                  <select
                    value={chatMode}
                    onChange={(e) => setChatMode(e.target.value)}
                    style={{
                      padding: '6px 12px',
                      border: `1px solid ${themeStyles.border}`,
                      borderRadius: '8px',
                      outline: 'none',
                      fontSize: '14px',
                      background: themeStyles.inputBg,
                      color: themeStyles.muted,
                      cursor: 'pointer',
                      minWidth: '120px',
                      display: 'none',
                      fontWeight: '500'
                    }}
                  >
                    <option value="Expert">Expert ⚡</option>
                    <option value="Pro">Pro 📚</option>
                  </select>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
