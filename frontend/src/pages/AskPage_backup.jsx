import { useNavigate, useLocation } from 'react-router-dom';
import { FiGrid, FiShoppingCart, FiUsers, FiInbox, FiBox, FiLogIn, FiEdit, FiChevronDown, FiLogOut, FiFileText, FiDownload, FiTrash2, FiPlus, FiSettings, FiClock, FiUser, FiAlertTriangle, FiThumbsUp, FiThumbsDown, FiCopy, FiSun, FiMoon, FiEye } from 'react-icons/fi';
import ChatInput from '../components/ChatInput';
import { useState, useRef, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';
import api from '../api/v1/axios';
import { getToken, getUserId, getRoleId, getUserEmail, getUserName, clearStorage } from '../utils/storage';
import AdminDashboard from './AdminDashboard';
import DomainExpertProjectsTab from './DomainExpertProjectsTab';
import { toast } from 'react-toastify';
import { useTheme } from '../utils/ThemeContext';

export default function AskPage() {
  // Check if user is admin
  const roleIdStr = getRoleId();
  const roleId = roleIdStr ? parseInt(roleIdStr) : null;
  const isAdmin = roleId === 2;
  const navigate = useNavigate();
  const location = useLocation();
  const { themeStyles, theme, toggleTheme } = useTheme();

  useEffect(() => {
    const token = getToken();
    const userId = getUserId();
    const roleIdCheck = getRoleId();
    if (!token || !userId || !roleIdCheck) {
      navigate('/login');
    }
  }, [navigate]);

  // Dummy data
  const [projects, setProjects] = useState([]);
  const [conversations, setConversations] = useState([]);
  const [currentConversationId, setCurrentConversationId] = useState(null);
  const [feedbacks, setFeedbacks] = useState({}); // { [messageId]: { liked: bool, disliked: bool } }
  const [showDislikeModal, setShowDislikeModal] = useState(false);
  const [dislikeMessageId, setDislikeMessageId] = useState(null);
  const [dislikeReason, setDislikeReason] = useState('');
  const [errorMessage, setErrorMessage] = useState('');
  const [conversationSearch, setConversationSearch] = useState('');
  const dummyDocuments = [
    { id: 'd1', filename: 'HR_Policy_Manual_2024.pdf', status: 'Active', size_bytes: 102400, created_at: new Date() },
    { id: 'd2', filename: 'Employee_Handbook.pdf', status: 'Active', size_bytes: 204800, created_at: new Date() },
  ];
  // No default messages; start with empty chat

  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [messages, setMessages] = useState([]);
  const [typingResponse, setTypingResponse] = useState("");
  const [inputMessage, setInputMessage] = useState('');
  const [showDocuments, setShowDocuments] = useState(false);
  const [showProjectDropdown, setShowProjectDropdown] = useState(false);
  const [currentProject, setCurrentProject] = useState(null);
  const [selectedProjectForConversations, setSelectedProjectForConversations] = useState(null);
  const [isStreaming, setIsStreaming] = useState(false); // streaming state
  const [selectedMenu, setSelectedMenu] = useState('New Chat');
  const [showAdminDashboard, setShowAdminDashboard] = useState(false);
  const [userEmail, setUserEmail] = useState('');
  const [userRole, setUserRole] = useState('');
  const [userName, setUserName] = useState('');
  const [userId, setUserId] = useState('');
  const [tempLoadingMessage, setTempLoadingMessage] = useState('');
  const [loadingDots, setLoadingDots] = useState('');
  const messagesEndRef = useRef(null);

  const fixMarkdownLists = (text) => {
    return text.replace(/(\d+)\.\n/g, '$1. ');
  };

  const markdownComponents = {
    ol: ({ children }) => (
      <ol style={{ listStyleType: 'decimal', listStylePosition: 'outside', marginLeft: '1.0rem', marginBottom: '0.5rem', color: themeStyles.color }}>
        {children}
      </ol>
    ),
    ul: ({ children }) => (
      <ul style={{ listStyleType: 'disc', listStylePosition: 'inside', marginBottom: '0.5rem', color: themeStyles.color }}>
        {children}
      </ul>
    ),
    table: ({ children }) => (
      <div style={{ overflowX: 'auto', marginBottom: '1rem', marginTop: '0.5rem' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', color: themeStyles.color, backgroundColor: themeStyles.cardBg }}>
          {children}
        </table>
      </div>
    ),
    thead: ({ children }) => (
      <thead style={{ backgroundColor: theme === 'light' ? '#f3f4f6' : '#374151' }}>
        {children}
      </thead>
    ),
    tbody: ({ children }) => (
      <tbody>
        {children}
      </tbody>
    ),
    tr: ({ children }) => (
      <tr>
        {children}
      </tr>
    ),
    th: ({ children }) => (
      <th style={{ padding: '0.5rem', border: `1px solid ${theme === 'light' ? '#d1d5db' : '#4b5563'}`, textAlign: 'left', fontWeight: 'bold' }}>
        {children}
      </th>
    ),
    td: ({ children }) => (
      <td style={{ padding: '0.5rem', border: `1px solid ${theme === 'light' ? '#d1d5db' : '#4b5563'}` }}>
        {children}
      </td>
    ),
    };

  // Fetch projects function
  const fetchProjects = () => {
    const token = getToken();
    if (token) {
      // Authenticated user - get all accessible projects
      api.get('/projects?for_chat=true', {
        headers: {
          'Authorization': `Bearer ${token}`
        }
      })
        .then(res => {
          setProjects(res.data);
          console.log('Projects:', res.data);
          if (res.data.length > 0 && !currentProject) {
            setCurrentProject(res.data[0]);
          }
        })
        .catch(() => {
          setProjects([]);
        });
    } else {
      // Non-authenticated user - get only public projects
      api.get('/projects?for_chat=true')
        .then(res => {
          setProjects(res.data);
          console.log('Projects:', res.data);
          if (res.data.length > 0 && !currentProject) {
            setCurrentProject(res.data[0]);
          }
        })
        .catch(() => {
          setProjects([]);
        });
    }
  };

  // Fetch projects (public + assigned private for authenticated users, public only for non-authenticated)
  useEffect(() => {
    if (location.pathname === '/login') return;
    fetchProjects();
  }, [location.pathname]);

  // Fetch conversations when selected project for conversations changes
  useEffect(() => {
    if (location.pathname === '/login') return;
    const token = getToken();
    if (!token) return;
    if (selectedProjectForConversations) {
      const userId = getUserId();
      if (!userId) {
        navigate('/login');
        return;
      }
      api.get(`/conversations?user_id=${userId}&project_id=${selectedProjectForConversations.project_id}`)
        .then(res => {
          if (res.data.success) {
            setConversations(res.data.conversations);
          }
        })
        .catch((error) => {
          console.error('[UI] Error fetching conversations:', error);
          setConversations([]);
        });
    } else {
      setConversations([]);
    }
  }, [selectedProjectForConversations, navigate, location.pathname]);

  // Load feedback and messages for current conversation
  useEffect(() => {
    const token = getToken();
    if (!token) return;
    if (currentConversationId && messages.length === 0) {
      const userId = getUserId();
      // Load feedbacks
      api.get(`/conversations/${currentConversationId}/feedbacks?user_id=${userId}`)
        .then(res => {
          if (res.data.success) {
            setFeedbacks(res.data.feedbacks);
          } else {
            setFeedbacks({});
          }
        })
        .catch(() => {
          setFeedbacks({});
        });
      // Load messages
      api.get(`/conversations/${currentConversationId}/messages`)
        .then(res => {
          if (res.data.success) {
            setMessages(res.data.messages.map(msg => ({ ...msg, id: msg.id.toString() }))); // Ensure id is string
          } else {
            setMessages([]);
          }
        })
        .catch(() => {
          setMessages([]);
        });
    } else if (!currentConversationId) {
      setFeedbacks({});
      setMessages([]);
    }
  }, [currentConversationId, messages.length]);

  // Set user info
  useEffect(() => {
    const email = getUserEmail() || '';
    const name = getUserName() || email;
    const userId = getUserId() || '1';
    const roleIdStr = getRoleId();
    const roleId = roleIdStr ? parseInt(roleIdStr) : null;
    let roleName = '';
    if (roleId === 2) roleName = 'Admin';
    else if (roleId === 9) roleName = 'Domain Expert';
    else if (roleId === 1 || roleId === 24) roleName = 'User';
    else roleName = 'Unknown';
    setUserEmail(email);
    setUserName(name);
    setUserId(userId);
    setUserRole(roleName);
  }, []);

  // Handle click outside for dropdown
  const projectDropdownRef = useRef(null);
  // Close dropdown when clicking outside
  useEffect(() => {
    function handleClickOutside(event) {
      if (projectDropdownRef.current && !projectDropdownRef.current.contains(event.target)) {
        setShowProjectDropdown(false);
      }
    }
    if (showProjectDropdown) {
      document.addEventListener("mousedown", handleClickOutside);
    }
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
    };
  }, [showProjectDropdown]);

  // Animation for loading dots
  useEffect(() => {
    if (!tempLoadingMessage) {
      setLoadingDots('');
      return;
    }
    
    const interval = setInterval(() => {
      setLoadingDots(prev => {
        if (prev === '...') return '';
        return prev + '.';
      });
    }, 500);
    
    return () => clearInterval(interval);
  }, [tempLoadingMessage]);

  // Streaming handler for sending message to backend and receiving SSE
  const handleSendMessage = async () => {
    if (!inputMessage.trim() || !currentProject) return;
    const userMsg = { id: Date.now() + Math.random(), role: 'user', content: inputMessage, timestamp: new Date() };
    setMessages((prev) => [...prev, userMsg]);
    setInputMessage('');
    // Check if this is the first message in the conversation
    const isFirstMessage = messages.length === 0; // Before adding, messages doesn't include the new one yet
    const baseMessage = isFirstMessage 
      ? `${userName || 'User'} I am preparing my knowledge base. Please wait`
      : `${userName || 'User'} is asking "${inputMessage}. Ok let me validate user request"`;
    setTempLoadingMessage(baseMessage);
    setTypingResponse("");
    setErrorMessage("");
    setIsStreaming(true); // Start streaming
    setTimeout(() => messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }), 0);

    const payload = {
      query: inputMessage,
      SearchInDocument: currentProject ? currentProject.project_id : 0,
      EntryId: (currentConversationId || 0).toString(),
      user_id: parseInt(getUserId()) || 0,
      AgentId: 0,
    };

    // Simulate streaming for now, replace with actual SSE
    try {
      const token = getToken();
      const url = '/searchGpt/stream';
      const response = await fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token && { 'Authorization': `Bearer ${token}` }),
        },
        credentials: 'include',
        body: JSON.stringify(payload),
      });

      // Add timeout to prevent infinite streaming
      const timeoutId = setTimeout(() => {
        if (isStreaming) {
          console.warn('Streaming timeout - forcing completion');
          setTypingResponse("");
          setIsStreaming(false);
          setErrorMessage('Response timeout. Please try again.');
          setTempLoadingMessage('');
        }
      }, 120000); // 2 minutes timeout

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let done = false;
      let fullResponse = '';
      let currentData = '';
      let firstToken = true;

      while (!done) {
        const { value, done: readerDone } = await reader.read();
        done = readerDone;
        if (value) {
          const chunk = decoder.decode(value, { stream: true });
          const lines = chunk.split('\n');
          for (const line of lines) {
            if (line.startsWith('data: ')) {
              currentData += line.slice(6);
            } else if (line.trim() === '') {
              // End of event, parse accumulated data
              if (currentData) {
                if (!currentData.trim().endsWith('}')) {
                  currentData = '';
                  continue;
                }
                currentData = currentData.replace(/\n/g, ' ');
                try {
                  const parsed = JSON.parse(currentData);
                  if (parsed.token) {
                    if (firstToken) {
                      setTempLoadingMessage('');
                      firstToken = false;
                    }
                    fullResponse += parsed.token;
                    setTypingResponse(fullResponse);
                    setTimeout(() => messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }), 0);
                  } else if (parsed.StatusCode === 200 && parsed.Data) {
                    // Clear timeout on successful completion
                    clearTimeout(timeoutId);
                    // Done - ensure message is properly saved
                    const messageId = parsed.Data.message_id ? parsed.Data.message_id.toString() : `msg_${Date.now()}_${Math.random()}`;
                    const aiMsg = {
                      id: messageId,
                      role: 'assistant',
                      content: fullResponse || typingResponse,
                      analysisSummary: parsed.Data.AnalysisSummary,
                      timestamp: new Date()
                    };

                    setMessages((prev) => [...prev, aiMsg]);

                    // Small delay to ensure message is rendered before clearing streaming state
                    setTimeout(() => {
                      setTypingResponse("");
                      setIsStreaming(false);
                      setTimeout(() => messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }), 0);
                    }, 100);

                    // Set conversation id if new
                    if (!currentConversationId && parsed.Data.Id) {
                      setCurrentConversationId(parsed.Data.Id);
                      // Refresh conversations
                      const userId = getUserId();
                      api.get(`/conversations?user_id=${userId}&project_id=${currentProject.project_id}`)
                        .then(res => {
                          if (res.data.success) {
                            setConversations(res.data.conversations);
                          }
                        })
                        .catch(err => {
                          console.error('[UI] Error refreshing conversations:', err);
                        });
                    }
                  } else if (parsed.StatusCode === 500) {
                    // Error - clear timeout
                    clearTimeout(timeoutId);
                    setErrorMessage(parsed.Message || 'An error occurred during streaming.');
                    setTypingResponse("");
                    setIsStreaming(false);
                    setTempLoadingMessage('');
                  }
                  currentData = '';
                } catch (e) {
                  console.error('Error parsing SSE data:', e);
                  // Clear timeout on parse error
                  clearTimeout(timeoutId);
                  setTypingResponse("");
                  setIsStreaming(false);
                  setTempLoadingMessage('');
                }
              }
            }
          }
        }
      }
    } catch (error) {
      console.error('[UI] Error sending message:', error);
      setErrorMessage('Failed to send message. Please try again.');
      setTypingResponse("");
      setIsStreaming(false);
      setTempLoadingMessage('');
    }
  };

  // Handle Enter key to send message
  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  if (selectedMenu === 'Console') {
    return (
      <div style={{ display: "flex", height: "100vh", background: themeStyles.background }}>
        {/* Side Nav Bar - collapsible, dark/blue theme */}
        <nav
          style={{
            width: sidebarOpen ? "240px" : "64px",
            background: themeStyles.cardBg,
            color: themeStyles.color,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            position: "fixed",
            left: 0,
            top: 0,
            bottom: 0,
            transition: "width 0.2s",
            zIndex: 10,
            borderRight: `1px solid ${themeStyles.border}`,
            borderRadius: "16px 0 0 16px",
          }}
        >
          <div style={{ padding: "16px 0 0 0", textAlign: "center" }}>
            <button
              onClick={() => setSidebarOpen((open) => !open)} 
              style={{
                background: "none",
                color: themeStyles.color,
                border: "none",
                borderRadius: "8px",
                padding: "12px 20px",
                cursor: "pointer",
                marginBottom: "24px",
                width: sidebarOpen ? "80%" : "100%",
                fontSize: "1.5rem",
                display: "flex",
                alignItems: "center",
                justifyContent: "flex-start",
                gap: "12px",
              }}
              aria-label={sidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
            >
              <span style={{ fontSize: "1.5rem" }}>☰</span>
              {sidebarOpen && <span style={{ fontSize: "1.2rem", fontWeight: 700, color: themeStyles.color }}>Antra GPT</span>}
            </button>
            <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
              <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: selectedMenu === 'New Chat' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = selectedMenu === 'New Chat' ? themeStyles.selectedBg : "transparent"} onClick={() => { console.log('New Chat clicked'); setSelectedMenu('New Chat'); setShowAdminDashboard(false); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); fetchProjects(); }}>
                <FiPlus style={{ color: themeStyles.color, fontSize: "1.2rem" }} />
                {sidebarOpen && "New Chat"}
              </li>
              {(roleId === 2 || roleId === 9) && (
              <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: selectedMenu === 'Console' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = selectedMenu === 'Console' ? themeStyles.selectedBg : "transparent"} onClick={() => { setSelectedMenu('Console'); setShowAdminDashboard(true); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); }}>
                <FiSettings style={{ color: themeStyles.color, fontSize: "1.2rem" }} />
                {sidebarOpen && "Console"}
              </li>
              )}
              <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: selectedMenu === 'Recent Conversations' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = selectedMenu === 'Recent Conversations' ? themeStyles.selectedBg : "transparent"} onClick={() => { setSelectedMenu('Recent Conversations'); setShowAdminDashboard(false); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); }}>
                <FiClock style={{ color: themeStyles.color, fontSize: "1.2rem" }} />
                {sidebarOpen && "Recent Conversations"}
              </li>
            </ul>
          </div>
          <div style={{ padding: "0 0 16px 0" }}>
            <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
              <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = "transparent"} onClick={toggleTheme}>
                {theme === 'dark' ? <FiSun style={{ color: themeStyles.color, fontSize: "1.2rem" }} /> : <FiMoon style={{ color: themeStyles.color, fontSize: "1.2rem" }} />}
                {sidebarOpen && (theme === 'dark' ? "Light Mode" : "Dark Mode")}
              </li>
              <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: selectedMenu === 'Logout' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = selectedMenu === 'Logout' ? themeStyles.selectedBg : "transparent"} onClick={() => { 
                const keys = ['token', 'user_id', 'role_id', 'user_email', 'user_name'];
                keys.forEach(key => {
                  localStorage.removeItem(key);
                  sessionStorage.removeItem(key);
                });
                navigate('/login'); 
              }}>
                <FiLogOut style={{ color: themeStyles.color, fontSize: "1.2rem" }} />
                {sidebarOpen && "Logout"}
              </li>
            </ul>
          </div>
        </nav>
        <div style={{ marginLeft: sidebarOpen ? "240px" : "64px", flex: 1, height: "100vh" }}>
          {roleId === 2 ? (
            <AdminDashboard isInline={false} />
          ) : roleId === 9 ? (
            <DomainExpertProjectsTab />
          ) : null}
        </div>
      </div>
    );
  }

  if (selectedMenu === 'Recent Conversations') {
    return (
      <div style={{ display: "flex", height: "100vh", background: themeStyles.background }}>
        {/* Side Nav Bar - collapsible, dark/blue theme */}
        <nav
          style={{
            width: sidebarOpen ? "240px" : "64px",
            background: themeStyles.cardBg,
            color: themeStyles.color,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            position: "fixed",
            left: 0,
            top: 0,
            bottom: 0,
            transition: "width 0.2s",
            zIndex: 10,
            borderRight: `1px solid ${themeStyles.border}`,
            borderRadius: "16px 0 0 16px",
          }}
        >
          <div style={{ padding: "16px 0 0 0", textAlign: "center" }}>
            <button
              onClick={() => setSidebarOpen((open) => !open)} 
              style={{
                background: "none",
                color: themeStyles.color,
                border: "none",
                borderRadius: "8px",
                padding: "12px 20px",
                cursor: "pointer",
                marginBottom: "24px",
                width: sidebarOpen ? "80%" : "100%",
                fontSize: "1.5rem",
                display: "flex",
                alignItems: "center",
                justifyContent: "flex-start",
                gap: "12px",
              }}
              aria-label={sidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
            >
              <span style={{ fontSize: "1.5rem" }}>☰</span>
              {sidebarOpen && <span style={{ fontSize: "1.2rem", fontWeight: 700, color: themeStyles.color }}>Antra GPT</span>}
            </button>
            <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
              <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: selectedMenu === 'New Chat' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = selectedMenu === 'New Chat' ? themeStyles.selectedBg : "transparent"} onClick={() => { console.log('New Chat clicked'); setSelectedMenu('New Chat'); setShowAdminDashboard(false); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); fetchProjects(); }}>
                <FiPlus style={{ color: themeStyles.color, fontSize: "1.2rem" }} />
                {sidebarOpen && "New Chat"}
              </li>
              {(roleId === 2 || roleId === 9) && (
              <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: selectedMenu === 'Console' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = selectedMenu === 'Console' ? themeStyles.selectedBg : "transparent"} onClick={() => { setSelectedMenu('Console'); setShowAdminDashboard(true); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); }}>
                <FiSettings style={{ color: themeStyles.color, fontSize: "1.2rem" }} />
                {sidebarOpen && "Console"}
              </li>
              )}
              <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: selectedMenu === 'Recent Conversations' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = selectedMenu === 'Recent Conversations' ? themeStyles.selectedBg : "transparent"} onClick={() => { setSelectedMenu('Recent Conversations'); setShowAdminDashboard(false); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); }}>
                <FiClock style={{ color: themeStyles.color, fontSize: "1.2rem" }} />
                {sidebarOpen && "Recent Conversations"}
              </li>
            </ul>
          </div>
          <div style={{ padding: "0 0 16px 0" }}>
            <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
              <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = "transparent"} onClick={toggleTheme}>
                {theme === 'dark' ? <FiSun style={{ color: themeStyles.color, fontSize: "1.2rem" }} /> : <FiMoon style={{ color: themeStyles.color, fontSize: "1.2rem" }} />}
                {sidebarOpen && (theme === 'dark' ? "Light Mode" : "Dark Mode")}
              </li>
              <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: selectedMenu === 'Logout' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = selectedMenu === 'Logout' ? themeStyles.selectedBg : "transparent"} onClick={() => { 
                const keys = ['token', 'user_id', 'role_id', 'user_email', 'user_name'];
                keys.forEach(key => {
                  localStorage.removeItem(key);
                  sessionStorage.removeItem(key);
                });
                navigate('/login'); 
              }}>
                <FiLogOut style={{ color: themeStyles.color, fontSize: "1.2rem" }} />
                {sidebarOpen && "Logout"}
              </li>
            </ul>
          </div>
        </nav>
        <div style={{ marginLeft: sidebarOpen ? "240px" : "64px", flex: 1, height: "100vh", padding: "16px" }}>
          <div style={{ background: themeStyles.cardBg, borderRadius: "16px", padding: "24px", height: "100%", overflowY: "auto" }}>
            <h2 style={{ color: themeStyles.color, marginBottom: "16px" }}>Recent Conversations</h2>
            <div style={{ marginBottom: "16px" }}>
              <label style={{ color: themeStyles.color, marginRight: "8px", fontWeight: "bold" }}>Select Project:</label>
              <select
                value={selectedProjectForConversations ? selectedProjectForConversations.project_id : ''}
                onChange={(e) => {
                  const projectId = e.target.value;
                  const project = projects.find(p => p.project_id === parseInt(projectId));
                  setSelectedProjectForConversations(project);
                }}
                style={{
                  padding: "8px 12px",
                  borderRadius: "8px",
                  border: `1px solid ${themeStyles.border}`,
                  background: themeStyles.inputBg,
                  color: themeStyles.color,
                  fontSize: "1rem"
                }}
              >
                {projects.map(project => (
                  <option key={project.project_id} value={project.project_id}>
                    {project.project_name}
                  </option>
                ))}
              </select>
            </div>
            <input
              type="text"
              placeholder="Search conversations..."
              value={conversationSearch}
              onChange={(e) => setConversationSearch(e.target.value)}
              style={{
                width: "100%",
                padding: "12px",
                borderRadius: "8px",
                border: `1px solid ${themeStyles.border}`,
                background: themeStyles.inputBg,
                color: themeStyles.color,
                marginBottom: "16px",
                fontSize: "1rem"
              }}
            />
            <table style={{ width: "100%", borderCollapse: "collapse", color: themeStyles.color }}>
              <thead>
                <tr style={{ backgroundColor: themeStyles.selectedBg }}>
                  <th style={{ padding: "12px", border: `1px solid ${themeStyles.border}`, textAlign: "left" }}>Date</th>
                  <th style={{ padding: "12px", border: `1px solid ${themeStyles.border}`, textAlign: "left" }}>Title</th>
                  <th style={{ padding: "12px", border: `1px solid ${themeStyles.border}`, textAlign: "center" }}>Details</th>
                </tr>
              </thead>
              <tbody>
                {conversations.filter(conv => conv.title.toLowerCase().includes(conversationSearch.toLowerCase())).map((conv) => (
                  <tr 
                    key={conv.id} 
                    style={{ cursor: "pointer" }}
                    onClick={() => {
                      setCurrentConversationId(conv.id);
                      // Fetch messages
                      api.get(`/conversation/messages?conversation_id=${conv.id}`)
                        .then(res => {
                          if (res.data.success) {
                            const msgs = res.data.messages.map(m => ({
                              id: Date.now() + Math.random(),
                              role: m.role,
                              content: m.content,
                              timestamp: new Date(m.created_at)
                            }));
                            setMessages(msgs);
                          }
                        })
                        .catch((error) => {
                          console.error('[UI] Error loading conversation messages:', error);
                        });
                      setSelectedMenu('New Chat'); // Switch to chat view
                    }}
                  >
                    <td style={{ padding: "12px", border: `1px solid ${themeStyles.border}` }}>{new Date(conv.updated_at).toLocaleDateString()}</td>
                    <td style={{ padding: "12px", border: `1px solid ${themeStyles.border}` }}>{conv.title.replace(/\b\w/g, l => l.toUpperCase())}</td>
                    <td style={{ padding: "12px", border: `1px solid ${themeStyles.border}`, textAlign: "center", display: "flex", justifyContent: "center", alignItems: "center" }}><FiEye style={{ color: themeStyles.color, fontSize: "1.2rem" }} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: "flex", height: "100vh", background: themeStyles.background }}>
      {/* Side Nav Bar - collapsible, dark/blue theme */}
      <nav
        style={{
          width: sidebarOpen ? "240px" : "64px",
          background: themeStyles.cardBg,
          color: themeStyles.color,
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          position: "fixed",
          left: 0,
          top: 0,
          bottom: 0,
          transition: "width 0.2s",
          zIndex: 10,
          borderRight: `1px solid ${themeStyles.border}`,
          borderRadius: "16px 0 0 16px",
        }}
      >
        <div style={{ padding: "16px 0 0 0", textAlign: "center" }}>
          <button
            onClick={() => setSidebarOpen((open) => !open)} 
            style={{
              background: "none",
              color: themeStyles.color,
              border: "none",
              borderRadius: "8px",
              padding: "12px 20px",
              cursor: "pointer",
              marginBottom: "24px",
              width: sidebarOpen ? "80%" : "100%",
              fontSize: "1.5rem",
              display: "flex",
              alignItems: "center",
              justifyContent: "flex-start",
              gap: "12px",
            }}
            aria-label={sidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
          >
            <span style={{ fontSize: "1.5rem" }}>☰</span>
            {sidebarOpen && <span style={{ fontSize: "1.2rem", fontWeight: 700, color: themeStyles.color }}>Antra GPT</span>}
          </button>
          <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
            <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: selectedMenu === 'New Chat' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = selectedMenu === 'New Chat' ? themeStyles.selectedBg : "transparent"} onClick={() => { console.log('New Chat clicked'); setSelectedMenu('New Chat'); setShowAdminDashboard(false); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); fetchProjects(); }}>
              <FiPlus style={{ color: themeStyles.color, fontSize: "1.2rem" }} />
              {sidebarOpen && "New Chat"}
            </li>
            {(roleId === 2 || roleId === 9) && (
            <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: selectedMenu === 'Console' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = selectedMenu === 'Console' ? themeStyles.selectedBg : "transparent"} onClick={() => { setSelectedMenu('Console'); setShowAdminDashboard(true); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); }}>
              <FiSettings style={{ color: themeStyles.color, fontSize: "1.2rem" }} />
              {sidebarOpen && "Console"}
            </li>
            )}
            <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: selectedMenu === 'Recent Conversations' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = selectedMenu === 'Recent Conversations' ? themeStyles.selectedBg : "transparent"} onClick={() => { setSelectedMenu('Recent Conversations'); setShowAdminDashboard(false); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); }}>
              <FiClock style={{ color: themeStyles.color, fontSize: "1.2rem" }} />
              {sidebarOpen && "Recent Conversations"}
            </li>
          </ul>
        </div>
        <div style={{ padding: "0 0 16px 0" }}>
          <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
            <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = "transparent"} onClick={toggleTheme}>
              {theme === 'dark' ? <FiSun style={{ color: themeStyles.color, fontSize: "1.2rem" }} /> : <FiMoon style={{ color: themeStyles.color, fontSize: "1.2rem" }} />}
              {sidebarOpen && (theme === 'dark' ? "Light Mode" : "Dark Mode")}
            </li>
            <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: selectedMenu === 'Logout' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = selectedMenu === 'Logout' ? themeStyles.selectedBg : "transparent"} onClick={() => { 
              const keys = ['token', 'user_id', 'role_id', 'user_email', 'user_name'];
              keys.forEach(key => {
                localStorage.removeItem(key);
                sessionStorage.removeItem(key);
              });
              navigate('/login'); 
            }}>
              <FiLogOut style={{ color: themeStyles.color, fontSize: "1.2rem" }} />
              {sidebarOpen && "Logout"}
            </li>
          </ul>
        </div>
      </nav>
      {/* Main Content */}
      <div style={{ marginLeft: sidebarOpen ? "240px" : "64px", flex: 1, display: "flex", flexDirection: "column", height: "calc(100vh - 70px)", transition: "margin-left 0.2s", zIndex: 1 }}>
        {/* Top Bar - dark, with project and conversation selectors */}
        <div style={{ background: theme === 'light' ? '#ffffff' : themeStyles.cardBg, padding: "16px", borderRadius: "16px", display: "flex", alignItems: "center", justifyContent: "space-between", position: "relative", zIndex: 1 }}>
          {/* Project selector - dark, rounded, with icon and dropdown */}
          <div style={{ display: "flex", alignItems: "center", gap: "16px", flexWrap: "wrap" }}>
            <div 
              ref={projectDropdownRef}
              onClick={() => projects.length > 1 && setShowProjectDropdown(!showProjectDropdown)}
              style={{ display: "flex", alignItems: "center", gap: "8px", background: themeStyles.inputBg, padding: "8px 16px", borderRadius: "16px", cursor: projects.length === 1 ? "default" : "pointer", position: "relative" }}
            >
              <FiBox style={{ color: themeStyles.color, fontSize: "1.2rem" }} />
              <span style={{ color: themeStyles.color, fontWeight: 500 }}>{currentProject ? currentProject.project_name : 'Select Project'}</span>
              {/* Dropdown indicator - chevron down icon */}
              {projects.length > 1 && <FiChevronDown style={{ color: themeStyles.color, fontSize: "1rem" }} />}
              {/* Dummy dropdown data */}
              <div style={{ position: "absolute", top: "100%", left: 0, background: themeStyles.cardBg, borderRadius: "8px", boxShadow: "0 2px 8px rgba(0,0,0,0.15)", marginTop: "8px", minWidth: "180px", display: showProjectDropdown ? "block" : "none", zIndex: 100 }}>
                {projects.map((proj) => (
                  <div 
                    key={proj.project_id} 
                    style={{ padding: "8px 16px", color: themeStyles.color, cursor: "pointer", borderBottom: `1px solid ${themeStyles.border}`, background: currentProject && currentProject.project_id === proj.project_id ? themeStyles.selectedBg : "inherit" }}
                    onClick={(e) => {
                      e.stopPropagation();
                      setCurrentProject(proj);
                      setShowProjectDropdown(false);
                      // Reset chat state when switching projects
                      setMessages([]);
                      setCurrentConversationId(null);
                      setInputMessage('');
                      setSelectedMenu('New Chat');
                      setTypingResponse('');
                      setIsStreaming(false);
                      setFeedbacks({});
                      setErrorMessage('');
                    }}
                  >
                    <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                      {proj.is_public ? (
                        <span style={{ fontSize: "1rem" }} title="Public Project">🌐</span>
                      ) : (
                        <span style={{ fontSize: "1rem" }} title="Private Project">🔒</span>
                      )}
                      <span>{proj.project_name}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
          {/* User profile area - avatar, name, role, and dropdown */}
          <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
            {/* User avatar - profile icon */}
            <div style={{ width: "40px", height: "40px", borderRadius: "50%", background: themeStyles.inputBg, display: "flex", alignItems: "center", justifyContent: "center" }}>
              <FiUser style={{ color: themeStyles.color, fontSize: "1.5rem" }} />
            </div>
            {/* User info - email and role */}
            <div style={{ display: "flex", flexDirection: "column", color: themeStyles.color, fontWeight: 500 }}>
              <span style={{ fontSize: "0.875rem", fontWeight: "bold" }}>{userName} ({userRole})</span>
            </div>
          </div>
        </div>

        {/* Chat and Document area - flex-grow, padding, dark theme */}
        <div style={{ flexGrow: 1, display: "flex", gap: "24px", overflow: "hidden" }}>
          {/* Chat area - flex-grow, dark background, rounded corners, shadow */}
          <div style={{ flexGrow: 1, background: themeStyles.cardBg, borderRadius: "16px", padding: "24px", display: "flex", flexDirection: "column", position: "relative" }}>
              {/* Messages list - flex-grow, overflow-y-auto, padding-bottom for spacer */}
              <div style={{ flexGrow: 1, overflowY: "auto", paddingBottom: "16px", marginBottom: "16px", borderBottom: "1px solid rgba(52, 152, 219, 0.2)" }}>
                {/* Message divs - question and answer */}
                {!currentProject ? (
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: '#fff' }}>
                    No project assigned. Contact your administrator.
                  </div>
                ) : (
                  <>
                    {messages.map((msg) => (
                  <div key={msg.id} style={{ marginBottom: "16px" }}>
                    {msg.role === 'user' ? (
                      <div style={{ textAlign: "right", marginBottom: "8px" }}>
                        <div style={{ display: "inline-block", padding: "12px 16px", borderRadius: "16px", background: themeStyles.inputBg, color: themeStyles.color, maxWidth: "70%" }}>
                          {msg.content}
                        </div>
                      </div>
                    ) : (
                      <div style={{ textAlign: "left", marginBottom: "8px" }}>
                      <div style={{ padding: "12px 16px", borderRadius: "16px", background: themeStyles.inputBg, color: themeStyles.color, maxWidth: "70%" }}>
                          <ReactMarkdown
                            remarkPlugins={[remarkGfm, remarkMath]}
                            rehypePlugins={[rehypeKatex]}
                            components={markdownComponents}
                          >
                            {fixMarkdownLists(msg.content)}
                          </ReactMarkdown>
                          <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "8px" }}>
                            <button 
                              style={{ background: "none", border: "none", color: (feedbacks[msg.id]?.liked ? "#374151" : "#9ca3af"), cursor: (feedbacks[msg.id]?.liked || feedbacks[msg.id]?.disliked) ? "not-allowed" : "pointer", fontSize: "16px" }} 
                              title="Like" 
                              disabled={feedbacks[msg.id]?.liked || feedbacks[msg.id]?.disliked}
                              onClick={async () => {
                                const current = feedbacks[msg.id] || { liked: false, disliked: false };
                                const newLiked = !current.liked;
                                const newDisliked = false;
                                setFeedbacks({ ...feedbacks, [msg.id]: { liked: newLiked, disliked: newDisliked } });
                                try {
                                  const msgIndex = messages.findIndex(m => m.id === msg.id);
                                  let question = '';
                                  for (let i = msgIndex - 1; i >= 0; i--) {
                                    if (messages[i].role === 'user') {
                                      question = messages[i].content;
                                      break;
                                    }
                                  }
                                  await api.post('/feedback', {
                                    entry_id: msg.id,
                                    user_id: parseInt(getUserId()),
                                    project_id: parseInt(currentProject.project_id),
                                    liked: newLiked,
                                    disliked: newDisliked,
                                    question,
                                    dislike_reason: null
                                  });
                                  if (newLiked) toast.success("Liked the response!");
                                } catch (error) {
                                  console.error('Feedback error:', error);
                                  setFeedbacks({ ...feedbacks, [msg.id]: current });
                                }
                              }}
                            ><FiThumbsUp /></button>
                            <button 
                              style={{ background: "none", border: "none", color: (feedbacks[msg.id]?.disliked ? "red" : "#9ca3af"), cursor: (feedbacks[msg.id]?.liked || feedbacks[msg.id]?.disliked) ? "not-allowed" : "pointer", fontSize: "16px" }} 
                              title="Dislike" 
                              disabled={feedbacks[msg.id]?.liked || feedbacks[msg.id]?.disliked}
                              onClick={async () => {
                                const current = feedbacks[msg.id] || { liked: false, disliked: false };
                                const newLiked = false;
                                const newDisliked = !current.disliked;
                                if (newDisliked) {
                                  setDislikeMessageId(msg.id);
                                  setDislikeReason('');
                                  setShowDislikeModal(true);
                                  setFeedbacks({ ...feedbacks, [msg.id]: { liked: newLiked, disliked: newDisliked } });
                                } else {
                                  setFeedbacks({ ...feedbacks, [msg.id]: { liked: newLiked, disliked: newDisliked } });
                                  try {
                                    const msgIndex = messages.findIndex(m => m.id === msg.id);
                                    let question = '';
                                    for (let i = msgIndex - 1; i >= 0; i--) {
                                      if (messages[i].role === 'user') {
                                        question = messages[i].content;
                                        break;
                                      }
                                    }
                                    await api.post('/feedback', {
                                      entry_id: msg.id,
                                      user_id: parseInt(getUserId()),
                                      project_id: parseInt(currentProject.project_id),
                                      liked: newLiked,
                                      disliked: newDisliked,
                                      question,
                                      dislike_reason: null
                                    });
                                  } catch (error) {
                                    console.error('Feedback error:', error);
                                    setFeedbacks({ ...feedbacks, [msg.id]: current });
                                  }
                                }
                              }}
                            ><FiThumbsDown /></button>
                            <button style={{ background: "none", border: "none", color: "#9ca3af", cursor: "pointer", fontSize: "16px" }} title="Copy" onClick={() => { navigator.clipboard.writeText(msg.content); toast.success("Copied to clipboard!"); }}><FiCopy /></button>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                ))}
                
                {/* Temporary loading message */}
                {tempLoadingMessage && (
                  <div style={{ marginBottom: "16px" }}>
                    <div style={{ textAlign: "left", marginBottom: "8px" }}>
                      <div style={{ padding: "12px 16px", borderRadius: "16px", background: themeStyles.inputBg, color: themeStyles.color, maxWidth: "70%", fontStyle: "italic" }}>
                        {tempLoadingMessage}{loadingDots}
                      </div>
                    </div>
                  </div>
                )}
                
                {/* Streaming assistant message */}
                {isStreaming && (
                  <div style={{ marginBottom: "16px" }}>
                    <div style={{ textAlign: "left", marginBottom: "8px" }}>
                      <div style={{ padding: "12px 16px", borderRadius: "16px", background: themeStyles.inputBg, color: "#000", maxWidth: "70%" }}>
                        {typingResponse ? (
                          <ReactMarkdown
                            remarkPlugins={[remarkGfm, remarkMath]}
                            rehypePlugins={[rehypeKatex]}
                            components={{
                              table: ({ children }) => (
                                <div className="overflow-x-auto my-2">
                                  <table className="min-w-full border-collapse border border-gray-400 text-sm">
                                    {children}
                                  </table>
                                </div>
                              ),
                              thead: ({ children }) => (
                                <thead style={{ backgroundColor: theme === 'light' ? '#e8e8e8' : '#374151' }}>
                                  {children}
                                </thead>
                              ),
                              tbody: ({ children }) => (
                                <tbody className="divide-y divide-gray-500">
                                  {children}
                                </tbody>
                              ),
                              tr: ({ children }) => (
                                <tr style={{ backgroundColor: 'transparent' }}>
                                  {children}
                                </tr>
                              ),
                              th: ({ children }) => (
                                <th style={{ padding: '0.75rem 0.75rem', textAlign: 'left', fontSize: '0.75rem', fontWeight: 500, color: themeStyles.color, textTransform: 'uppercase', letterSpacing: '0.05em', border: '1px solid #9ca3af' }}>
                                  {children}
                                </th>
                              ),
                              td: ({ children }) => (
                                <td style={{ padding: '0.75rem 0.75rem', whiteSpace: 'nowrap', fontSize: '0.875rem', color: themeStyles.color, border: '1px solid #9ca3af' }}>
                                  {children}
                                </td>
                              ),
                              p: ({ children }) => (
                                <p style={{ marginBottom: '0.5rem', color: themeStyles.color }}>{children}</p>
                              ),
                              ul: ({ children }) => (
                                <ul style={{ listStyleType: 'disc', listStylePosition: 'inside', marginBottom: '0.5rem', color: themeStyles.color }}>
                                  {children}
                                </ul>
                              ),
                              ol: ({ children }) => (
                                <ol style={{ listStyleType: 'decimal', listStylePosition: 'inside', marginBottom: '0.5rem', color: themeStyles.color }}>
                                  {children}
                                </ol>
                              ),
                              li: ({ children }) => (
                                <li style={{ marginBottom: '0.25rem', color: themeStyles.color }}>{children}</li>
                              ),
                              code: ({ inline, children }) => (
                                inline ? (
                                  <code style={{ backgroundColor: theme === 'light' ? '#f3f4f6' : '#374151', color: themeStyles.color, padding: '0.125rem 0.25rem', borderRadius: '0.25rem', fontSize: '0.875em' }}>
                                    {children}
                                  </code>
                                ) : (
                                  <pre style={{ backgroundColor: theme === 'light' ? '#f3f4f6' : '#1f2937', color: themeStyles.color, padding: '1rem', borderRadius: '0.5rem', overflow: 'auto', margin: '1rem 0' }}>
                                    <code>{children}</code>
                                  </pre>
                                )
                              ),
                              blockquote: ({ children }) => (
                                <blockquote style={{ borderLeft: `4px solid ${theme === 'light' ? '#d1d5db' : '#4b5563'}`, paddingLeft: '1rem', margin: '1rem 0', color: themeStyles.color, fontStyle: 'italic' }}>
                                  {children}
                                </blockquote>
                              ),
                              h1: ({ children }) => (
                                <h1 style={{ fontSize: '2rem', fontWeight: 'bold', marginBottom: '1rem', color: themeStyles.color }}>{children}</h1>
                              ),
                              h2: ({ children }) => (
                                <h2 style={{ fontSize: '1.5rem', fontWeight: 'bold', marginBottom: '0.75rem', color: themeStyles.color }}>{children}</h2>
                              ),
                              h3: ({ children }) => (
                                <h3 style={{ fontSize: '1.25rem', fontWeight: 'bold', marginBottom: '0.5rem', color: themeStyles.color }}>{children}</h3>
                              ),
                            }}
                          >
                            {fixMarkdownLists(typingResponse)}
                          </ReactMarkdown>
                        ) : (
                          <div>
                            <div className="w-5 h-5 border-2 border-gray-500 border-t-transparent rounded-full animate-spin"></div>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                )}
                
                {/* Error message */}
                {errorMessage && (
                  <div style={{ marginBottom: "16px" }}>
                    <div style={{ textAlign: "left", marginBottom: "8px" }}>
                      <div style={{ padding: "12px 16px", borderRadius: "16px", background: "#ffdddd", color: "#d00", maxWidth: "70%", display: "flex", alignItems: "center", gap: "8px" }}>
                        <FiAlertTriangle style={{ color: "#d00" }} />
                        {errorMessage}
                      </div>
                    </div>
                  </div>
                )}
                <div ref={messagesEndRef} />
                </>
                )}
              </div>            {/* No input area; use ChatInput component at the bottom */}
          </div>

          {/* Documents area - collapsible, dark background, rounded corners, shadow */}
          {showAdminDashboard ? (
            <AdminDashboard isInline={true} />
          ) : showDocuments && (
            <div style={{ width: "300px", background: themeStyles.cardBg, borderRadius: "16px", padding: "24px", display: "flex", flexDirection: "column", position: "relative" }}>
              {/* Section title - white, bold, with top margin */}
              <div style={{ color: themeStyles.color, fontWeight: 600, marginBottom: "16px" }}>
                Documents
              </div>
              
              {/* Document items - list style, with icon, name, status, and actions */}
              <div style={{ display: "flex", flexDirection: "column", gap: "12px", overflowY: "auto", flexGrow: 1 }}>
                {dummyDocuments.map((doc) => (
                  <div key={doc.id} style={{ display: "flex", alignItems: "center", gap: "12px", padding: "12px", borderRadius: "8px", background: themeStyles.inputBg, color: themeStyles.color, position: "relative" }}>
                    {/* Document icon - different colors for different statuses */}
                    <div style={{ width: "32px", height: "32px", borderRadius: "8px", display: "flex", alignItems: "center", justifyContent: "center", background: doc.status === 'Active' ? "#2ECC71" : "#E74C3C" }}>
                      <FiFileText style={{ color: themeStyles.color, fontSize: "1.2rem" }} />
                    </div>
                    {/* Document details - flex-grow, with name, status, and size */}
                    <div style={{ flexGrow: 1 }}>
                      <div style={{ fontWeight: 500 }}>{doc.filename}</div>
                      <div style={{ fontSize: "0.875rem", color: "#B0BEC5" }}>
                        {doc.status} • {Math.round(doc.size_bytes / 1024)} KB
                      </div>
                    </div>
                    {/* Action buttons - download and delete, with tooltips */}
                    <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                      <button style={{ background: "transparent", border: "none", cursor: "pointer", position: "relative", color: "#3498db" }} aria-label="Download">
                        <FiDownload style={{ fontSize: "1.2rem" }} />
                        {/* Tooltip - hidden by default, shown on hover */}
                        <div style={{ position: "absolute", bottom: "100%", left: "50%", transform: "translateX(-50%)", background: "#3498db", color: "#fff", padding: "4px 8px", borderRadius: "4px", fontSize: "0.75rem", whiteSpace: "nowrap", opacity: 0, pointerEvents: "none", transition: "opacity 0.2s" }}>
                          Download
                        </div>
                      </button>
                      <button style={{ background: "transparent", border: "none", cursor: "pointer", position: "relative", color: "#E74C3C" }} aria-label="Delete">
                        <FiTrash2 style={{ fontSize: "1.2rem" }} />
                        {/* Tooltip - hidden by default, shown on hover */}
                        <div style={{ position: "absolute", bottom: "100%", left: "50%", transform: "translateX(-50%)", background: "#E74C3C", color: "#fff", padding: "4px 8px", borderRadius: "4px", fontSize: "0.75rem", whiteSpace: "nowrap", opacity: 0, pointerEvents: "none", transition: "opacity 0.2s" }}>
                          Delete
                        </div>
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Bottom Send Button */}
        <div style={{
          height: "70px",
          background: themeStyles.cardBg,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          borderTop: `1px solid ${themeStyles.border}`,
          position: "fixed",
          bottom: 0,
          left: sidebarOpen ? "240px" : "64px",
          right: "17px",
          zIndex: 1,
          boxShadow: "0 -2px 8px rgba(0,0,0,0.15)",
          transition: "left 0.2s",
        }}>
          <ChatInput
            inputMessage={inputMessage}
            setInputMessage={setInputMessage}
            handleSendMessage={handleSendMessage}
            handleKeyDown={handleKeyDown}
            sidebarOpen={sidebarOpen}
            disabled={!currentProject}
          />
        </div>

        {/* Dislike Reason Modal */}
        {showDislikeModal && (
          <div style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            backgroundColor: 'rgba(0,0,0,0.5)',
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center',
            zIndex: 1000
          }}>
            <div style={{
              backgroundColor: themeStyles.background,
              color: themeStyles.color,
              padding: '20px',
              borderRadius: '8px',
              width: '400px',
              maxWidth: '90%'
            }}>
              <h3>Why did you dislike this response?</h3>
              <textarea
                value={dislikeReason}
                onChange={(e) => setDislikeReason(e.target.value)}
                placeholder="Please provide a reason..."
                style={{
                  width: '100%',
                  height: '100px',
                  marginTop: '10px',
                  padding: '8px',
                  border: '1px solid #ccc',
                  borderRadius: '4px',
                  backgroundColor: themeStyles.inputBackground,
                  color: themeStyles.color
                }}
              />
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px', marginTop: '10px' }}>
                <button
                  onClick={() => {
                    setShowDislikeModal(false);
                    setFeedbacks({ ...feedbacks, [dislikeMessageId]: { liked: false, disliked: false } });
                  }}
                  style={{
                    padding: '8px 16px',
                    backgroundColor: '#ccc',
                    border: 'none',
                    borderRadius: '4px',
                    cursor: 'pointer'
                  }}
                >
                  Cancel
                </button>
                <button
                  onClick={async () => {
                    try {
                      const msgIndex = messages.findIndex(m => m.id === dislikeMessageId);
                      let question = '';
                      for (let i = msgIndex - 1; i >= 0; i--) {
                        if (messages[i].role === 'user') {
                          question = messages[i].content;
                          break;
                        }
                      }
                      await api.post('/feedback', {
                        entry_id: dislikeMessageId,
                        user_id: parseInt(getUserId()),
                        project_id: parseInt(currentProject.project_id),
                        liked: false,
                        disliked: true,
                        question,
                        dislike_reason: dislikeReason
                      });
                      toast.error("Sorry, we'll work better. Thanks for reporting!");
                      setShowDislikeModal(false);
                    } catch (error) {
                      console.error('Feedback error:', error);
                      setFeedbacks({ ...feedbacks, [dislikeMessageId]: { liked: false, disliked: false } });
                      setShowDislikeModal(false);
                    }
                  }}
                  style={{
                    padding: '8px 16px',
                    backgroundColor: '#dc3545',
                    color: 'white',
                    border: 'none',
                    borderRadius: '4px',
                    cursor: 'pointer'
                  }}
                >
                  Submit
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
