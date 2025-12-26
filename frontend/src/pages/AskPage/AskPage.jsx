import { useNavigate, useLocation, useSearchParams } from 'react-router-dom';
import { FiGrid, FiShoppingCart, FiUsers, FiInbox, FiBox, FiLogIn, FiEdit, FiChevronDown, FiLogOut, FiFileText, FiDownload, FiTrash2, FiPlus, FiSettings, FiClock, FiUser, FiAlertTriangle, FiThumbsUp, FiThumbsDown, FiCopy, FiSun, FiMoon, FiEye, FiHelpCircle, FiZap } from 'react-icons/fi';
import ChatInput from '../components/ChatInput';
import EvidenceModal from '../components/EvidenceModal';
import { useState, useRef, useEffect, useMemo, memo } from 'react';
import { flushSync } from 'react-dom';
import ReactMarkdown from 'react-markdown';
const MemoizedReactMarkdown = memo(ReactMarkdown);
import remarkGfm from 'remark-gfm';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { oneDark, oneLight } from 'react-syntax-highlighter/dist/esm/styles/prism';
import api from '../api/axios';
import { getToken, getUserId, getRoleId, getUserEmail, getUserName, clearStorage } from '../utils/storage';
import { jwtDecode } from 'jwt-decode';
import AdminDashboard from './AdminDashboard';
import DomainExpertProjectsTab from './DomainExpertProjectsTab';
import MyDislikeReportsPage from './MyDislikeReportsPage';
import ProjectSelectionDialog from './ProjectSelectionDialog';
import { toast } from 'react-toastify';
import { useTheme } from '../utils/ThemeContext';

export default function AskPage() {
  // Check if user is admin
  const roleIdStr = getRoleId();
  const roleId = roleIdStr ? parseInt(roleIdStr) : null;
  const isAdmin = roleId === 2;
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const { themeStyles, theme, toggleTheme } = useTheme();

  useEffect(() => {
    const token = getToken();
    const userId = getUserId();
    const roleIdCheck = getRoleId();
    if (!token || !userId || !roleIdCheck) {
      navigate('/login');
      return;
    }
    // Check if token is expired
    try {
      const decoded = jwtDecode(token);
      const currentTime = Date.now() / 1000;
      if (decoded.exp < currentTime) {
        // Token is expired, clear storage and redirect to login
        clearStorage();
        navigate('/login');
      }
    } catch (error) {
      console.error('Error decoding token:', error);
      clearStorage();
      navigate('/login');
    }
  }, [navigate]);

  // Periodic check for token expiration every 60 seconds
  useEffect(() => {
    const interval = setInterval(() => {
      const token = getToken();
      if (token) {
        try {
          const decoded = jwtDecode(token);
          const currentTime = Date.now() / 1000;
          if (decoded.exp < currentTime) {
            clearStorage();
            navigate('/login');
          }
        } catch (error) {
          console.error('Error decoding token in interval:', error);
          clearStorage();
          navigate('/login');
        }
      }
    }, 60000); // Check every 60 seconds

    return () => clearInterval(interval);
  }, [navigate]);

  // Dummy data
  const [projects, setProjects] = useState([]);
  const [loadingProjects, setLoadingProjects] = useState(false);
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
  const [showProjectsMenu, setShowProjectsMenu] = useState(false);
  const [messages, setMessages] = useState([]);
  const [typingResponse, setTypingResponse] = useState("");
  const [inputMessage, setInputMessage] = useState('');
  const [showDocuments, setShowDocuments] = useState(false);
  const [showProjectDropdown, setShowProjectDropdown] = useState(false);
  const [showDocumentDropdown, setShowDocumentDropdown] = useState(false);
  const [documentSearch, setDocumentSearch] = useState('');
  const [currentProject, setCurrentProject] = useState(null);
  const [projectDocuments, setProjectDocuments] = useState([]);
  const [selectedDocumentIds, setSelectedDocumentIds] = useState([]);
  const [loadingDocuments, setLoadingDocuments] = useState(false);
  const documentCache = useRef(new Map()); // Cache documents per project_id
  const [selectedProjectForConversations, setSelectedProjectForConversations] = useState(null);
  const [isStreaming, setIsStreaming] = useState(false); // streaming state
  const [selectedMenu, setSelectedMenu] = useState('New Chat');
  const [showAdminDashboard, setShowAdminDashboard] = useState(false);
  const [userEmail, setUserEmail] = useState('');
  const [userRole, setUserRole] = useState('');
  const [userName, setUserName] = useState('');
  const [userId, setUserId] = useState('');
  const [tempLoadingMessage, setTempLoadingMessage] = useState(null);
  const [loadingDots, setLoadingDots] = useState('');
  const [dotCounter, setDotCounter] = useState(0);
  const [chatMode, setChatMode] = useState('Expert'); // 'Expert' or 'Pro'
  const [agentSteps, setAgentSteps] = useState([]);
  const [showEvidenceModal, setShowEvidenceModal] = useState(false);
  const [evidenceChunkIds, setEvidenceChunkIds] = useState([]);
  const [hasAssignedFeedbacks, setHasAssignedFeedbacks] = useState(false);
  const [showProjectDialog, setShowProjectDialog] = useState(false);
  const [suggestions, setSuggestions] = useState([]);
  const messagesEndRef = useRef(null);

  const fixMarkdownLists = (text) => {
    return text.replace(/(\d+)\.\n/g, '$1. ');
  };

  const capitalizeFirst = (str) => str.charAt(0).toUpperCase() + str.slice(1).toLowerCase();

  const suggestionColors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7', '#DDA0DD', '#98D8C8', '#F7DC6F', '#BB8FCE', '#85C1E9'];

  const getProjectColor = (projectId) => {
    const colors = [
      '#10B981', // Green
      '#3B82F6', // Blue
      '#F59E0B', // Yellow
      '#EF4444', // Red
      '#8B5CF6', // Purple
      '#06B6D4', // Cyan
      '#84CC16', // Lime
      '#F97316', // Orange
      '#EC4899', // Pink
      '#6B7280'  // Gray
    ];
    const index = projectId % colors.length;
    return colors[index];
  };

  const getUserColor = (userId) => {
    const colors = [
      '#10B981', // Green
      '#3B82F6', // Blue
      '#F59E0B', // Yellow
      '#EF4444', // Red
      '#8B5CF6', // Purple
      '#06B6D4', // Cyan
      '#84CC16', // Lime
      '#F97316', // Orange
      '#EC4899', // Pink
      '#6B7280'  // Gray
    ];
    const index = userId % colors.length;
    return colors[index];
  };

  const markdownComponents = useMemo(() => ({
    p: ({ children }) => (
      <p style={{ marginBottom: '0.5rem', color: themeStyles.color }}>
        {children}
      </p>
    ),
    ol: ({ children }) => (
      <ol style={{ listStyleType: 'decimal', listStylePosition: 'outside', marginLeft: '1.0rem', marginBottom: '0.5rem', color: themeStyles.color }}>
        {children}
      </ol>
    ),
    ul: ({ children }) => (
      <ul style={{ listStyleType: 'none', listStylePosition: 'inside', marginBottom: '0.5rem', color: themeStyles.color, paddingLeft: '1rem' }}>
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
  }), [themeStyles, theme]);

  const streamingMarkdownComponents = useMemo(() => ({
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
      <ul style={{ listStyleType: 'none', listStylePosition: 'inside', marginBottom: '0.5rem', color: themeStyles.color }}>
        {children}
      </ul>
    ),
    ol: ({ children }) => (
      <ol style={{ listStyleType: 'decimal', listStylePosition: 'outside', marginLeft: '1.0rem', marginBottom: '0.5rem', color: themeStyles.color }}>
        {children}
      </ol>
    ),
    li: ({ children, ...props }) => {
      const isOrdered = props.parentElement && props.parentElement.tagName === 'OL';
      const listIndex = props.index !== undefined ? props.index + 1 : null;

      return (
        <li style={{ marginBottom: '0.25rem', color: themeStyles.color, display: 'flex', alignItems: 'flex-start', gap: '0.5rem' }}>
          {isOrdered && listIndex ? (
            <span style={{ color: '#10B981', fontSize: '0.8rem', marginTop: '0.1rem', fontWeight: 'bold' }}>{listIndex}.</span>
          ) : (
            <span style={{ color: '#10B981', fontSize: '0.8rem', marginTop: '0.1rem' }}>●</span>
          )}
          <span>{children}</span>
        </li>
      );
    },
    input: ({ type, checked, ...props }) => {
      if (type === 'checkbox') {
        return (
          <span style={{
            display: 'inline-block',
            width: '16px',
            height: '16px',
            border: '2px solid #10B981',
            borderRadius: '3px',
            backgroundColor: checked ? '#10B981' : 'transparent',
            marginRight: '0.5rem',
            position: 'relative',
            verticalAlign: 'middle'
          }}>
            {checked && (
              <span style={{
                position: 'absolute',
                top: '1px',
                left: '3px',
                width: '6px',
                height: '10px',
                border: 'solid white',
                borderWidth: '0 2px 2px 0',
                transform: 'rotate(45deg)'
              }} />
            )}
          </span>
        );
      }
      return <input type={type} {...props} />;
    },
    code: ({ node, inline, className, children, ...props }) => {
      const match = /language-(\w+)/.exec(className || '');
      return !inline && match ? (
        <SyntaxHighlighter
          style={theme === 'light' ? oneLight : oneDark}
          language={match[1]}
          PreTag="div"
          {...props}
        >
          {String(children).replace(/\n$/, '')}
        </SyntaxHighlighter>
      ) : (
        <code style={{ backgroundColor: theme === 'light' ? '#f3f4f6' : '#374151', color: '#10B981', padding: '0.125rem 0.25rem', borderRadius: '0.25rem', fontSize: '0.875em' }} {...props}>
          {children}
        </code>
      );
    },
    blockquote: ({ children }) => (
      <blockquote style={{ borderLeft: `4px solid #10B981`, paddingLeft: '1rem', margin: '1rem 0', color: themeStyles.color, fontStyle: 'italic' }}>
        {children}
      </blockquote>
    ),
    h1: ({ children }) => (
      <h1 style={{ fontSize: '2rem', fontWeight: 'bold', marginBottom: '1rem', color: '#3B82F6' }}>{children}</h1>
    ),
    h2: ({ children }) => (
      <h2 style={{ fontSize: '1.5rem', fontWeight: 'bold', marginBottom: '0.75rem', color: '#3B82F6' }}>{children}</h2>
    ),
    h3: ({ children }) => (
      <h3 style={{ fontSize: '1.25rem', fontWeight: 'bold', marginBottom: '0.5rem', color: '#3B82F6' }}>{children}</h3>
    ),
  }), [themeStyles, theme]);

  // Fetch projects function
  const fetchProjects = async () => {
    setLoadingProjects(true);
    const token = getToken();
    try {
      let res;
      if (token) {
        // Authenticated user - get all accessible projects
        res = await api.get('/projects?for_chat=true');
      } else {
        // Non-authenticated user - get only public projects
        res = await api.get('/projects?for_chat=true');
      }
      const projectsData = res.data.projects || res.data || [];
      setProjects(projectsData);
      const projectIdParam = searchParams.get('project_id');
      if (projectIdParam) {
        const project = projectsData.find(p => p.project_id === parseInt(projectIdParam));
        if (project) {
          setCurrentProject(project);
          return;
        }
      }
      if (projectsData.length > 0 && !currentProject) {
        setCurrentProject(projectsData[0]);
      }
    } catch (error) {
      console.error('Error fetching projects:', error);
      setProjects([]);
      // If authenticated and got 401, token might be invalid
      if (token && error.response?.status === 401) {
        // Token invalid, clear and redirect
        clearStorage();
        navigate('/login');
      }
    } finally {
      setLoadingProjects(false);
    }
  };

  // Fetch project documents
  const fetchProjectDocuments = async (projectId) => {
    if (!projectId) return;
    if (documentCache.current.has(projectId)) {
      setProjectDocuments(documentCache.current.get(projectId));
      return;
    }
    setLoadingDocuments(true);
    const token = getToken();
    try {
      const res = await api.get(`/projects/${projectId}/documents`, {
        headers: token ? { 'Authorization': `Bearer ${token}` } : {},
      });
      if (res.data.success) {
        const docs = res.data.documents;
        documentCache.current.set(projectId, docs);
        setProjectDocuments(docs);
      } else {
        console.error('Failed to fetch documents:', res.data.error);
        setProjectDocuments([]);
      }
    } catch (error) {
      console.error('Error fetching project documents:', error);
      setProjectDocuments([]);
    } finally {
      setLoadingDocuments(false);
    }
  };

  // Fetch projects (public + assigned private for authenticated users, public only for non-authenticated)
  useEffect(() => {
    if (location.pathname === '/login') return;
    fetchProjects();
  }, [location.pathname]);

  // Show project selection dialog when clicking "New Chat"
  useEffect(() => {
    if (selectedMenu === 'New Chat' && projects.length > 0 && !currentConversationId) {
      setShowProjectDialog(true);
    }
  }, [selectedMenu, projects, currentConversationId]);

  // Fetch documents when current project changes
  useEffect(() => {
    if (currentProject) {
      fetchProjectDocuments(currentProject.project_id);
      setSelectedDocumentIds([]); // Reset selection to all documents
      setShowDocumentDropdown(false); // Don't auto-open dropdown
      setDocumentSearch(''); // Reset search
    } else {
      setProjectDocuments([]);
      setShowDocumentDropdown(false);
    }
  }, [currentProject]);

  // Fetch conversations when switching to Recent Conversations
  useEffect(() => {
    if (location.pathname === '/login') return;
    const token = getToken();
    if (!token) return;
    if (selectedMenu === 'Recent Conversations') {
      const userId = getUserId();
      if (!userId) {
        navigate('/login');
        return;
      }
      api.get(`/conversations?user_id=${userId}`)
        .then(res => {
          if (res.data.success) {
            setConversations(res.data.conversations);
          }
        })
        .catch((error) => {
          console.error('[UI] Error fetching conversations:', error);
          setConversations([]);
        });
    }
  }, [selectedMenu, navigate, location.pathname]);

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
  }, [currentConversationId]);

  // Fetch suggestions when chat is empty and project is selected
  useEffect(() => {
    if (messages.length === 0 && currentProject) {
      fetchSuggestions();
    }
  }, [messages.length, currentProject]);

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

  // Check for assigned feedbacks
  const checkAssignedFeedbacks = async () => {
    try {
      const api = (await import("../api/axios")).default;
      const params = new URLSearchParams({
        user_id: getUserId(),
        role_id: getRoleId(),
        only_disliked: "true"
      });
      const response = await api.get(`/feedback-reports?${params.toString()}`);
      const feedbacks = (response.data.feedbacks || []).filter(fb => fb.assigned_to === parseInt(getUserId()));
      setHasAssignedFeedbacks(feedbacks.length > 0);
    } catch (error) {
      setHasAssignedFeedbacks(false);
    }
  };

  const handleProjectDialogClose = () => {
    setShowProjectDialog(false);
  };

  const handleProjectSelect = (project) => {
    setCurrentProject(project);
    setShowProjectDialog(false);
    // Reset chat state when switching projects
    setMessages([]);
    setCurrentConversationId(null);
    setInputMessage('');
    setSelectedMenu('New Chat');
    setTypingResponse('');
    setIsStreaming(false);
    setFeedbacks({});
    setErrorMessage('');
  };

  useEffect(() => {
    checkAssignedFeedbacks();
  }, []);
  const projectDropdownRef = useRef(null);
  const documentDropdownRef = useRef(null);
  // Close dropdown when clicking outside
  useEffect(() => {
    function handleClickOutside(event) {
      if (projectDropdownRef.current && !projectDropdownRef.current.contains(event.target)) {
        setShowProjectDropdown(false);
      }
      if (documentDropdownRef.current && !documentDropdownRef.current.contains(event.target)) {
        setShowDocumentDropdown(false);
      }
    }
    if (showProjectDropdown || showDocumentDropdown) {
      document.addEventListener("mousedown", handleClickOutside);
    }
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
    };
  }, [showProjectDropdown, showDocumentDropdown]);

  // Animation for loading dots
  useEffect(() => {
    if (tempLoadingMessage === null) {
      setLoadingDots('');
      setDotCounter(0);
      return;
    }

    const interval = setInterval(() => {
      setDotCounter(prev => {
        const next = (prev + 1) % 4; // 0, 1, 2, 3
        const dots = '.'.repeat(next);
        setLoadingDots(dots);
        return next;
      });
    }, 500);

    return () => {
      clearInterval(interval);
    };
  }, [tempLoadingMessage]);

  const fetchSuggestions = async () => {
    try {
      const response = await api.get(`/feedback/project-liked-questions/${currentProject.project_id}`);
      if (response.data.success) {
        setSuggestions(response.data.questions);
      } else {
        setSuggestions([]);
      }
    } catch (error) {
      console.error('Error fetching suggestions:', error);
      setSuggestions([]);
    }
  };

  // Streaming handler for sending message to backend and receiving SSE
  const handleSendMessage = async (message = null) => {
    const msgToSend = message || inputMessage.trim();
    if (!msgToSend || !currentProject) return;
    if (!message) setInputMessage('');
    const userMsg = { id: Date.now() + Math.random(), role: 'user', content: msgToSend, timestamp: new Date() };
    setMessages((prev) => [...prev, userMsg]);
    setInputMessage('');
    setAgentSteps([]);
    setTempLoadingMessage(null);
    setTypingResponse("");
    setErrorMessage("");
    setIsStreaming(true); // Start streaming
    setTimeout(() => messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }), 0);

    const payload = {
      query: msgToSend,
      SearchInDocument: currentProject ? currentProject.project_id : 0,
      EntryId: (currentConversationId || 0).toString(),
      user_id: parseInt(getUserId()) || 0,
      AgentId: 0,
      document_ids: selectedDocumentIds.length > 0 && selectedDocumentIds.length < projectDocuments.length ? selectedDocumentIds : null,
    };

    try {
      const token = getToken();
      const url = chatMode === 'Expert' ? '/searchGpt/stream' : '/searchGpt/stream_with_thinking';

      if (chatMode === 'Expert') {
        // Use fetch with proper SSE parsing for Expert mode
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
        // Add timeout to prevent infinite streaming
        const timeoutId = setTimeout(() => {
          console.warn('[STREAMING] Timeout triggered after 1 minute');
          if (isStreaming) {
            console.warn('[STREAMING] Force completing stream due to timeout');
            setTypingResponse("");
            setIsStreaming(false);
            setErrorMessage('Response timeout. Please try again.');
            setTempLoadingMessage(null);
          }
        }, 60000); // 1 minute timeout

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let done = false;
        let buffer = '';
        let fullResponse = '';
        let firstToken = true;
        let eventCount = 0;
        let tokenCount = 0;
        let lastEventTime = Date.now();

        console.log('[STREAMING] Starting SSE stream processing');

        while (!done) {
          const { value, done: readerDone } = await reader.read();
          done = readerDone;
          if (value) {
            const chunkText = decoder.decode(value, { stream: true });
            buffer += chunkText;

            // Process complete events from buffer
            let eventEndIndex;
            while ((eventEndIndex = buffer.indexOf('\n\n')) !== -1) {
              eventCount++;
              const eventBlock = buffer.slice(0, eventEndIndex);
              buffer = buffer.slice(eventEndIndex + 2);

              const lines = eventBlock.split('\n');
              let currentEvent = '';
              let currentData = '';

              for (const line of lines) {
                if (line.startsWith('event: ')) {
                  currentEvent = line.slice(7).trim();
                } else if (line.startsWith('data: ')) {
                  currentData += line.slice(6);
                }
              }

              const timeSinceLastEvent = Date.now() - lastEventTime;
              lastEventTime = Date.now();

              console.log(`[STREAMING] Event #${eventCount}: ${currentEvent} (${timeSinceLastEvent}ms since last event)`);

              if (currentData) {
                try {
                  const parsed = JSON.parse(currentData);

                  if (currentEvent === 'token') {
                    tokenCount++;
                    if (firstToken) {
                      console.log(`[STREAMING] First token received after ${timeSinceLastEvent}ms`);
                      firstToken = false;
                    }
                    if (tokenCount % 20 === 0) { // Reduced logging frequency
                      console.log(`[STREAMING] Received ${tokenCount} tokens so far`);
                    }
                    // Process token with optimized UI updates
                    fullResponse += parsed.token;
                    setTypingResponse(fullResponse);

                    // Throttle scroll updates to every 5 tokens for better performance
                    if (tokenCount % 5 === 0) {
                      setTimeout(() => messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }), 0);
                    }
                  } else if (currentEvent === 'connected') {
                    setTempLoadingMessage(prev => prev ? prev + "\n" + parsed.message : parsed.message);
                  } else if (currentEvent === 'status') {
                    setTempLoadingMessage(prev => prev ? prev + "\n" + parsed.message : parsed.message);
                  } else if (currentEvent === 'thinking') {
                    setTempLoadingMessage(prev => prev ? prev + "\n" + parsed.thought : parsed.thought);
                  } else if (currentEvent === 'self_review') {
                    setTempLoadingMessage('🔍 ' + parsed.message);
                  } else if (currentEvent === 'action') {
                    if (parsed.query_number) {
                      setTempLoadingMessage(`🔎 ${parsed.message}`);
                    }
                    setAgentSteps(prev => [...prev, { type: 'action', content: parsed.message || JSON.stringify(parsed) }]);
                  } else if (currentEvent === 'observation') {
                    setAgentSteps(prev => [...prev, { type: 'observation', content: JSON.stringify(parsed) }]);
                  } else if (currentEvent === 'token') {
                    if (firstToken) {
                      // Do NOT clear tempLoadingMessage on first token; let status persist
                      firstToken = false;
                    }
                    fullResponse += parsed.token;
                    setTypingResponse(fullResponse);
                    // Throttle scroll updates to every 5 tokens for better performance
                    if (tokenCount % 5 === 0) {
                      setTimeout(() => messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }), 0);
                    }
                  } else if (currentEvent === 'done') {
                    // Clear timeout on successful completion
                    clearTimeout(timeoutId);
                    console.log(`[STREAMING] Stream completed successfully. Total events: ${eventCount}, Total tokens: ${tokenCount}, Total response length: ${fullResponse.length}`);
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
                      setAgentSteps([]);
                      setTempLoadingMessage(""); // Clear tempLoadingMessage ONLY when done
                      // Additional scroll to ensure we're at the bottom after completion
                      setTimeout(() => messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }), 50);
                      setTimeout(() => messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }), 200);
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
                  } else if (currentEvent === 'error') {
                    // Error - clear timeout
                    clearTimeout(timeoutId);
                    console.error(`[STREAMING] Stream error received: ${parsed.Message}`);
                    setErrorMessage(parsed.Message || 'An error occurred during streaming.');
                    setTypingResponse("");
                    setIsStreaming(false);
                    setTempLoadingMessage(""); // Clear tempLoadingMessage ONLY on error
                    setAgentSteps([]);
                  }
                } catch (e) {
                  console.error('[STREAMING] Error parsing SSE data:', e, 'data:', currentData);
                  // Clear timeout on parse error
                  clearTimeout(timeoutId);
                  setTypingResponse("");
                  setIsStreaming(false);
                  setTempLoadingMessage('');
                  setAgentSteps([]);
                }
              }
            }
          }
        }
      } else {
        // Use fetch with SSE parsing for Pro mode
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
        // Add timeout to prevent infinite streaming
        const timeoutId = setTimeout(() => {
          if (isStreaming) {
            console.warn('Streaming timeout - forcing completion');
            setTypingResponse("");
            setIsStreaming(false);
            setErrorMessage('Response timeout. Please try again.');
            setTempLoadingMessage(null);
          }
        }, 60000); // 1 minute timeout

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let done = false;
        let fullResponse = '';
        let currentEvent = '';
        let currentData = '';
        let firstToken = true;

        while (!done) {
          const { value, done: readerDone } = await reader.read();
          done = readerDone;
          if (value) {
            const chunk = decoder.decode(value, { stream: true });
            const lines = chunk.split('\n');
            for (const line of lines) {
              if (line.startsWith('event: ')) {
                currentEvent = line.slice(7).trim();
              } else if (line.startsWith('data: ')) {
                currentData += line.slice(6);
              } else if (line.trim() === '') {
                // End of event, parse accumulated data
                if (currentData) {
                  try {
                    const parsed = JSON.parse(currentData);
                    if (currentEvent === 'thinking') {
                      setAgentSteps(prev => [...prev, { type: 'thought', content: parsed.thought }]);
                    } else if (currentEvent === 'action') {
                      setAgentSteps(prev => [...prev, { type: 'action', content: parsed.input || JSON.stringify(parsed) }]);
                    } else if (currentEvent === 'observation') {
                      setAgentSteps(prev => [...prev, { type: 'observation', content: JSON.stringify(parsed) }]);
                    } else if (currentEvent === 'token') {
                      if (firstToken) {
                        setTempLoadingMessage('');
                        firstToken = false;
                      }
                      fullResponse += parsed.token;
                      setTypingResponse(fullResponse);
                      setTimeout(() => messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }), 0);
                    } else if (currentEvent === 'done') {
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
                        setAgentSteps([]);
                        // Additional scroll to ensure we're at the bottom after completion
                        setTimeout(() => messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }), 50);
                        setTimeout(() => messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }), 200);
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
                    } else if (currentEvent === 'error') {
                      // Error - clear timeout
                      clearTimeout(timeoutId);
                      setErrorMessage(parsed.Message || 'An error occurred during streaming.');
                      setTypingResponse("");
                      setIsStreaming(false);
                      setTempLoadingMessage('');
                      setAgentSteps([]);
                    }
                    currentEvent = '';
                    currentData = '';
                  } catch (e) {
                    console.error('Error parsing SSE data:', e);
                    // Clear timeout on parse error
                    clearTimeout(timeoutId);
                    setTypingResponse("");
                    setIsStreaming(false);
                    setTempLoadingMessage('');
                    setAgentSteps([]);
                  }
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
      setTempLoadingMessage(null);
      setAgentSteps([]);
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
        {/* Side Nav Bar - professional design */}
        <nav
          style={{
            width: sidebarOpen ? "280px" : "72px",
            background: themeStyles.cardBg,
            color: themeStyles.color,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            position: "fixed",
            left: 0,
            top: 0,
            bottom: 0,
            transition: "width 0.3s cubic-bezier(0.4, 0, 0.2, 1)",
            zIndex: 10,
            borderRight: "none",
            borderRadius: "0 16px 0px 0",
            boxShadow: `0 4px 6px -1px ${themeStyles.shadow}, 0 2px 4px -1px ${themeStyles.shadow}`,
          }}
        >
          <div style={{ padding: "20px 0 0 0", textAlign: "center" }}>
            <button
              onClick={() => setSidebarOpen((open) => !open)}
              style={{
                background: "none",
                color: themeStyles.color,
                border: "none",
                borderRadius: "12px",
                padding: "16px 20px",
                cursor: "pointer",
                marginBottom: "32px",
                width: sidebarOpen ? "85%" : "100%",
                fontSize: "1.5rem",
                display: "flex",
                alignItems: "center",
                justifyContent: "flex-start",
                gap: "12px",
                transition: "all 0.2s ease",
                fontWeight: 600,
              }}
              aria-label={sidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
            >
              <span style={{ fontSize: "1.5rem", color: themeStyles.color }}>☰</span>
              {sidebarOpen && <span style={{ fontSize: "1.4rem", fontWeight: 700, color: themeStyles.color, letterSpacing: "-0.02em" }}>Veda</span>}
            </button>
            <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
              <li style={{ display: "flex", alignItems: "center", gap: "16px", margin: "6px 0", padding: "14px 20px", borderRadius: "12px", background: selectedMenu === 'New Chat' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "all 0.2s ease", border: selectedMenu === 'New Chat' ? `1px solid ${themeStyles.accent}20` : "none", boxShadow: selectedMenu === 'New Chat' ? `0 2px 8px ${themeStyles.shadow}` : "none" }} onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "translateX(2px)"; }} onMouseLeave={(e) => { e.currentTarget.style.background = selectedMenu === 'New Chat' ? themeStyles.selectedBg : "transparent"; e.currentTarget.style.transform = "translateX(0)"; }} onClick={() => { console.log('New Chat clicked'); setSelectedMenu('New Chat'); setShowAdminDashboard(false); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); setSelectedDocumentIds([]); setDocumentSearch(''); setCurrentProject(null); setShowProjectDialog(true); fetchProjects(); }}>
                <div style={{ width: "24px", height: "24px", borderRadius: "8px", background: themeStyles.success, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  <FiPlus style={{ color: "white", fontSize: "1rem" }} />
                </div>
                {sidebarOpen && <span style={{ fontSize: "0.95rem", fontWeight: 500 }}>New Chat</span>}
              </li>
              {(roleId === 2 || roleId === 9) && (
                <li style={{ display: "flex", alignItems: "center", gap: "16px", margin: "6px 0", padding: "14px 20px", borderRadius: "12px", background: selectedMenu === 'Console' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "all 0.2s ease", border: selectedMenu === 'Console' ? `1px solid ${themeStyles.accent}20` : "none", boxShadow: selectedMenu === 'Console' ? `0 2px 8px ${themeStyles.shadow}` : "none" }} onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "translateX(2px)"; }} onMouseLeave={(e) => { e.currentTarget.style.background = selectedMenu === 'Console' ? themeStyles.selectedBg : "transparent"; e.currentTarget.style.transform = "translateX(0)"; }} onClick={() => { setSelectedMenu('Console'); setShowAdminDashboard(true); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); }}>
                  <div style={{ width: "24px", height: "24px", borderRadius: "8px", background: themeStyles.buttonBg, display: "flex", alignItems: "center", justifyContent: "center" }}>
                    <FiSettings style={{ color: "white", fontSize: "1rem" }} />
                  </div>
                  {sidebarOpen && <span style={{ fontSize: "0.95rem", fontWeight: 500 }}>Console</span>}
                </li>
              )}
              <li style={{ display: "flex", alignItems: "center", gap: "16px", margin: "6px 0", padding: "14px 20px", borderRadius: "12px", background: selectedMenu === 'Recent Conversations' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "all 0.2s ease", border: selectedMenu === 'Recent Conversations' ? `1px solid ${themeStyles.accent}20` : "none", boxShadow: selectedMenu === 'Recent Conversations' ? `0 2px 8px ${themeStyles.shadow}` : "none" }} onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "translateX(2px)"; }} onMouseLeave={(e) => { e.currentTarget.style.background = selectedMenu === 'Recent Conversations' ? themeStyles.selectedBg : "transparent"; e.currentTarget.style.transform = "translateX(0)"; }} onClick={() => { setSelectedMenu('Recent Conversations'); setShowAdminDashboard(false); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); }}>
                <div style={{ width: "24px", height: "24px", borderRadius: "8px", background: themeStyles.warning, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  <FiClock style={{ color: "white", fontSize: "1rem" }} />
                </div>
                {sidebarOpen && <span style={{ fontSize: "0.95rem", fontWeight: 500 }}>Recent Conversations</span>}
              </li>
              <li style={{ display: "flex", alignItems: "center", gap: "16px", margin: "6px 0", padding: "14px 20px", borderRadius: "12px", background: selectedMenu === 'Feedback awaited' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "all 0.2s ease", border: selectedMenu === 'Feedback awaited' ? `1px solid ${themeStyles.accent}20` : "none", boxShadow: selectedMenu === 'Feedback awaited' ? `0 2px 8px ${themeStyles.shadow}` : "none" }} onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "translateX(2px)"; }} onMouseLeave={(e) => { e.currentTarget.style.background = selectedMenu === 'Feedback awaited' ? themeStyles.selectedBg : "transparent"; e.currentTarget.style.transform = "translateX(0)"; }} onClick={() => { setSelectedMenu('Feedback awaited'); }}>
                <div style={{ width: "24px", height: "24px", borderRadius: "8px", background: themeStyles.error, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  <FiThumbsDown style={{ color: "white", fontSize: "1rem" }} />
                </div>
                {sidebarOpen && <span style={{ fontSize: "0.95rem", fontWeight: 500 }}>Feedback Awaited</span>}
              </li>
            </ul>
          </div>
          <div style={{ padding: "0 0 16px 0" }}>
            <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
              <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = "transparent"} onClick={toggleTheme}>
                {theme === 'dark' ? <FiSun style={{ color: "#F59E0B", fontSize: "1.2rem" }} /> : <FiMoon style={{ color: "#6366F1", fontSize: "1.2rem" }} />}
                {sidebarOpen && (theme === 'dark' ? "Light Mode" : "Dark Mode")}
              </li>
              <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: selectedMenu === 'Logout' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = selectedMenu === 'Logout' ? themeStyles.selectedBg : "transparent"} onClick={async () => {
                try {
                  await api.post('/auth/logout');
                } catch (error) {
                  console.error('Logout error:', error);
                }
                const keys = ['token', 'user_id', 'role_id', 'user_email', 'user_name'];
                keys.forEach(key => {
                  localStorage.removeItem(key);
                  sessionStorage.removeItem(key);
                });
                navigate('/login');
              }}>
                <FiLogOut style={{ color: "#DC2626", fontSize: "1.2rem" }} />
                {sidebarOpen && "Logout"}
              </li>
            </ul>
          </div>
        </nav>
        <div style={{ marginLeft: sidebarOpen ? "280px" : "72px", flex: 1, height: "100vh" }}>
          {selectedMenu === 'Feedback awaited' ? (
            <div style={{ height: '100vh', overflow: 'auto', background: themeStyles.background }}>
              <MyDislikeReportsPage />
            </div>
          ) : roleId === 2 ? (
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
        {/* Side Nav Bar - professional design */}
        <nav
          style={{
            width: sidebarOpen ? "280px" : "72px",
            background: themeStyles.cardBg,
            color: themeStyles.color,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            position: "fixed",
            left: 0,
            top: 0,
            bottom: 0,
            transition: "width 0.3s cubic-bezier(0.4, 0, 0.2, 1)",
            zIndex: 10,
            borderRight: "none",
            borderRadius: "0 16px 16px 0",
            boxShadow: `0 4px 6px -1px ${themeStyles.shadow}, 0 2px 4px -1px ${themeStyles.shadow}`,
          }}
        >
          <div style={{ padding: "20px 0 0 0", textAlign: "center" }}>
            <button
              onClick={() => setSidebarOpen((open) => !open)}
              style={{
                background: "none",
                color: themeStyles.color,
                border: "none",
                borderRadius: "12px",
                padding: "16px 20px",
                cursor: "pointer",
                marginBottom: "32px",
                width: sidebarOpen ? "85%" : "100%",
                fontSize: "1.5rem",
                display: "flex",
                alignItems: "center",
                justifyContent: "flex-start",
                gap: "12px",
                transition: "all 0.2s ease",
                fontWeight: 600,
              }}
              aria-label={sidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
            >
              <span style={{ fontSize: "1.5rem", color: themeStyles.color, display: "flex", alignItems: "center", justifyContent: "center" }}>☰</span>
              {sidebarOpen && <span style={{ fontSize: "1.4rem", fontWeight: 700, color: themeStyles.color, letterSpacing: "-0.02em" }}>Veda</span>}
            </button>
            <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
              <li style={{ display: "flex", alignItems: "center", gap: "16px", margin: "6px 0", padding: "14px 20px", borderRadius: "12px", background: selectedMenu === 'New Chat' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "all 0.2s ease", border: selectedMenu === 'New Chat' ? `1px solid ${themeStyles.accent}20` : "none", boxShadow: selectedMenu === 'New Chat' ? `0 2px 8px ${themeStyles.shadow}` : "none" }} onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "translateX(2px)"; }} onMouseLeave={(e) => { e.currentTarget.style.background = selectedMenu === 'New Chat' ? themeStyles.selectedBg : "transparent"; e.currentTarget.style.transform = "translateX(0)"; }} onClick={() => { console.log('New Chat clicked'); setSelectedMenu('New Chat'); setShowAdminDashboard(false); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); setSelectedDocumentIds([]); setDocumentSearch(''); setCurrentProject(null); setShowProjectDialog(true); fetchProjects(); }}>
                <div style={{ width: "24px", height: "24px", borderRadius: "8px", background: themeStyles.success, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  <FiPlus style={{ color: "white", fontSize: "1rem" }} />
                </div>
                {sidebarOpen && <span style={{ fontSize: "0.95rem", fontWeight: 500 }}>New Chat</span>}
              </li>
              {(roleId === 2 || roleId === 9) && (
                <li style={{ display: "flex", alignItems: "center", gap: "16px", margin: "6px 0", padding: "14px 20px", borderRadius: "12px", background: selectedMenu === 'Console' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "all 0.2s ease", border: selectedMenu === 'Console' ? `1px solid ${themeStyles.accent}20` : "none", boxShadow: selectedMenu === 'Console' ? `0 2px 8px ${themeStyles.shadow}` : "none" }} onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "translateX(2px)"; }} onMouseLeave={(e) => { e.currentTarget.style.background = selectedMenu === 'Console' ? themeStyles.selectedBg : "transparent"; e.currentTarget.style.transform = "translateX(0)"; }} onClick={() => { setSelectedMenu('Console'); setShowAdminDashboard(true); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); }}>
                  <div style={{ width: "24px", height: "24px", borderRadius: "8px", background: themeStyles.buttonBg, display: "flex", alignItems: "center", justifyContent: "center" }}>
                    <FiSettings style={{ color: "white", fontSize: "1rem" }} />
                  </div>
                  {sidebarOpen && <span style={{ fontSize: "0.95rem", fontWeight: 500 }}>Console</span>}
                </li>
              )}
              <li style={{ display: "flex", alignItems: "center", gap: "16px", margin: "6px 0", padding: "14px 20px", borderRadius: "12px", background: selectedMenu === 'Recent Conversations' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "all 0.2s ease", border: selectedMenu === 'Recent Conversations' ? `1px solid ${themeStyles.accent}20` : "none", boxShadow: selectedMenu === 'Recent Conversations' ? `0 2px 8px ${themeStyles.shadow}` : "none" }} onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "translateX(2px)"; }} onMouseLeave={(e) => { e.currentTarget.style.background = selectedMenu === 'Recent Conversations' ? themeStyles.selectedBg : "transparent"; e.currentTarget.style.transform = "translateX(0)"; }} onClick={() => { setSelectedMenu('Recent Conversations'); setShowAdminDashboard(false); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); }}>
                <div style={{ width: "24px", height: "24px", borderRadius: "8px", background: themeStyles.warning, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  <FiClock style={{ color: "white", fontSize: "1rem" }} />
                </div>
                {sidebarOpen && <span style={{ fontSize: "0.95rem", fontWeight: 500 }}>Recent Conversations</span>}
              </li>
              <li style={{ display: "flex", alignItems: "center", gap: "16px", margin: "6px 0", padding: "14px 20px", borderRadius: "12px", background: selectedMenu === 'Feedback awaited' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "all 0.2s ease", border: selectedMenu === 'Feedback awaited' ? `1px solid ${themeStyles.accent}20` : "none", boxShadow: selectedMenu === 'Feedback awaited' ? `0 2px 8px ${themeStyles.shadow}` : "none" }} onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "translateX(2px)"; }} onMouseLeave={(e) => { e.currentTarget.style.background = selectedMenu === 'Feedback awaited' ? themeStyles.selectedBg : "transparent"; e.currentTarget.style.transform = "translateX(0)"; }} onClick={() => { setSelectedMenu('Feedback awaited'); }}>
                <div style={{ width: "24px", height: "24px", borderRadius: "8px", background: themeStyles.error, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  <FiThumbsDown style={{ color: "white", fontSize: "1rem" }} />
                </div>
                {sidebarOpen && <span style={{ fontSize: "0.95rem", fontWeight: 500 }}>Feedback Awaited</span>}
              </li>
            </ul>
          </div>
          <div style={{ padding: "0 0 16px 0" }}>
            <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
              <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = "transparent"} onClick={toggleTheme}>
                {theme === 'dark' ? <FiSun style={{ color: "#F59E0B", fontSize: "1.2rem" }} /> : <FiMoon style={{ color: "#6366F1", fontSize: "1.2rem" }} />}
                {sidebarOpen && (theme === 'dark' ? "Light Mode" : "Dark Mode")}
              </li>
              <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: selectedMenu === 'Logout' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = selectedMenu === 'Logout' ? themeStyles.selectedBg : "transparent"} onClick={async () => {
                try {
                  await api.post('/auth/logout');
                } catch (error) {
                  console.error('Logout error:', error);
                }
                const keys = ['token', 'user_id', 'role_id', 'user_email', 'user_name'];
                keys.forEach(key => {
                  localStorage.removeItem(key);
                  sessionStorage.removeItem(key);
                });
                navigate('/login');
              }}>
                <FiLogOut style={{ color: "#DC2626", fontSize: "1.2rem" }} />
                {sidebarOpen && "Logout"}
              </li>
            </ul>
          </div>
        </nav>
        <div style={{ marginLeft: sidebarOpen ? "280px" : "72px", flex: 1, height: "100vh", padding: "16px" }}>
          <div style={{ background: themeStyles.cardBg, borderRadius: "16px", padding: "24px", height: "100%", overflowY: "auto" }}>
            <h2 style={{ color: themeStyles.color, marginBottom: "16px" }}>Recent Conversations</h2>
            <div style={{ marginBottom: "16px" }}>
              <label style={{ color: themeStyles.color, marginRight: "8px", fontWeight: "bold" }}>Filter by Project:</label>
              <select
                value={selectedProjectForConversations ? selectedProjectForConversations.project_id : ''}
                onChange={(e) => {
                  const projectId = e.target.value;
                  if (projectId === '') {
                    setSelectedProjectForConversations(null);
                  } else {
                    const project = projects.find(p => p.project_id === parseInt(projectId));
                    setSelectedProjectForConversations(project);
                  }
                }}
                disabled={loadingProjects}
                style={{
                  padding: "8px 12px",
                  borderRadius: "8px",
                  border: `1px solid ${themeStyles.border}`,
                  background: themeStyles.inputBg,
                  color: themeStyles.color,
                  fontSize: "1rem",
                  opacity: loadingProjects ? 0.6 : 1,
                }}
              >
                <option value="">All Projects</option>
                {loadingProjects ? (
                  <option>Loading projects...</option>
                ) : projects.length === 0 ? (
                  <option>No projects available</option>
                ) : (
                  projects.map(project => (
                    <option key={project.project_id} value={project.project_id}>
                      {project.project_name}
                    </option>
                  ))
                )}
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
                {(() => {
                  const filteredConversations = selectedProjectForConversations
                    ? conversations.filter(conv => conv.project_id === selectedProjectForConversations.project_id)
                    : conversations;
                  return filteredConversations.filter(conv => conv.title.toLowerCase().includes(conversationSearch.toLowerCase())).map((conv) => (
                    <tr
                      key={conv.id}
                      style={{ cursor: "pointer" }}
                      onClick={() => {
                        setCurrentConversationId(conv.id);
                        const project = projects.find(p => p.project_id === conv.project_id);
                        if (project) {
                          setCurrentProject(project);
                        }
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
                        setSelectedMenu('Chat'); // Switch to chat view
                        setSelectedDocumentIds([]); // Reset document selection to all
                        setDocumentSearch(''); // Clear document search
                      }}
                    >
                      <td style={{ padding: "12px", border: `1px solid ${themeStyles.border}` }}>{new Date(conv.updated_at).toLocaleDateString()}</td>
                      <td style={{ padding: "12px", border: `1px solid ${themeStyles.border}` }}>{conv.title.replace(/\b\w/g, l => l.toUpperCase())}</td>
                      <td style={{ padding: "12px", border: `1px solid ${themeStyles.border}`, textAlign: "center", display: "flex", justifyContent: "center", alignItems: "center" }}><FiEye style={{ color: themeStyles.color, fontSize: "1.2rem" }} /></td>
                    </tr>
                  ));
                })()}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    );
  }

  if (selectedMenu === 'Feedback awaited') {
    return (
      <div style={{ display: "flex", height: "100vh", background: themeStyles.background }}>
        {/* Side Nav Bar - professional design */}
        <nav
          style={{
            width: sidebarOpen ? "280px" : "72px",
            background: themeStyles.cardBg,
            color: themeStyles.color,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            position: "fixed",
            left: 0,
            top: 0,
            bottom: 0,
            transition: "width 0.3s cubic-bezier(0.4, 0, 0.2, 1)",
            zIndex: 10,
            borderRight: "none",
            borderRadius: "0 16px 16px 0",
            boxShadow: `0 4px 6px -1px ${themeStyles.shadow}, 0 2px 4px -1px ${themeStyles.shadow}`,
          }}
        >
          <div style={{ padding: "20px 0 0 0", textAlign: "center" }}>
            <button
              onClick={() => setSidebarOpen((open) => !open)}
              style={{
                background: "none",
                color: themeStyles.color,
                border: "none",
                borderRadius: "12px",
                padding: "16px 20px",
                cursor: "pointer",
                marginBottom: "32px",
                width: sidebarOpen ? "85%" : "100%",
                fontSize: "1.5rem",
                display: "flex",
                alignItems: "center",
                justifyContent: "flex-start",
                gap: "12px",
                transition: "all 0.2s ease",
                fontWeight: 600,
              }}
              aria-label={sidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
            >
              <span style={{ fontSize: "1.5rem", color: themeStyles.color }}>☰</span>
              {sidebarOpen && <span style={{ fontSize: "1.4rem", fontWeight: 700, color: themeStyles.color, letterSpacing: "-0.02em" }}>Veda</span>}
            </button>
            <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
              <li style={{ display: "flex", alignItems: "center", gap: "16px", margin: "6px 0", padding: "14px 20px", borderRadius: "12px", background: selectedMenu === 'New Chat' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "all 0.2s ease", border: selectedMenu === 'New Chat' ? `1px solid ${themeStyles.accent}20` : "none", boxShadow: selectedMenu === 'New Chat' ? `0 2px 8px ${themeStyles.shadow}` : "none" }} onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "translateX(2px)"; }} onMouseLeave={(e) => { e.currentTarget.style.background = selectedMenu === 'New Chat' ? themeStyles.selectedBg : "transparent"; e.currentTarget.style.transform = "translateX(0)"; }} onClick={() => { console.log('New Chat clicked'); setSelectedMenu('New Chat'); setShowAdminDashboard(false); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); setSelectedDocumentIds([]); setDocumentSearch(''); setCurrentProject(null); setShowProjectDialog(true); fetchProjects(); }}>
                <div style={{ width: "24px", height: "24px", borderRadius: "8px", background: themeStyles.success, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  <FiPlus style={{ color: "white", fontSize: "1rem" }} />
                </div>
                {sidebarOpen && <span style={{ fontSize: "0.95rem", fontWeight: 500 }}>New Chat</span>}
              </li>
              {(roleId === 2 || roleId === 9) && (
                <li style={{ display: "flex", alignItems: "center", gap: "16px", margin: "6px 0", padding: "14px 20px", borderRadius: "12px", background: selectedMenu === 'Console' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "all 0.2s ease", border: selectedMenu === 'Console' ? `1px solid ${themeStyles.accent}20` : "none", boxShadow: selectedMenu === 'Console' ? `0 2px 8px ${themeStyles.shadow}` : "none" }} onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "translateX(2px)"; }} onMouseLeave={(e) => { e.currentTarget.style.background = selectedMenu === 'Console' ? themeStyles.selectedBg : "transparent"; e.currentTarget.style.transform = "translateX(0)"; }} onClick={() => { setSelectedMenu('Console'); setShowAdminDashboard(true); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); }}>
                  <div style={{ width: "24px", height: "24px", borderRadius: "8px", background: themeStyles.buttonBg, display: "flex", alignItems: "center", justifyContent: "center" }}>
                    <FiSettings style={{ color: "white", fontSize: "1rem" }} />
                  </div>
                  {sidebarOpen && <span style={{ fontSize: "0.95rem", fontWeight: 500 }}>Console</span>}
                </li>
              )}
              <li style={{ display: "flex", alignItems: "center", gap: "16px", margin: "6px 0", padding: "14px 20px", borderRadius: "12px", background: selectedMenu === 'Recent Conversations' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "all 0.2s ease", border: selectedMenu === 'Recent Conversations' ? `1px solid ${themeStyles.accent}20` : "none", boxShadow: selectedMenu === 'Recent Conversations' ? `0 2px 8px ${themeStyles.shadow}` : "none" }} onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "translateX(2px)"; }} onMouseLeave={(e) => { e.currentTarget.style.background = selectedMenu === 'Recent Conversations' ? themeStyles.selectedBg : "transparent"; e.currentTarget.style.transform = "translateX(0)"; }} onClick={() => { setSelectedMenu('Recent Conversations'); setShowAdminDashboard(false); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); }}>
                <div style={{ width: "24px", height: "24px", borderRadius: "8px", background: themeStyles.warning, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  <FiClock style={{ color: "white", fontSize: "1rem" }} />
                </div>
                {sidebarOpen && <span style={{ fontSize: "0.95rem", fontWeight: 500 }}>Recent Conversations</span>}
              </li>
              <li style={{ display: "flex", alignItems: "center", gap: "16px", margin: "6px 0", padding: "14px 20px", borderRadius: "12px", background: selectedMenu === 'Feedback awaited' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "all 0.2s ease", border: selectedMenu === 'Feedback awaited' ? `1px solid ${themeStyles.accent}20` : "none", boxShadow: selectedMenu === 'Feedback awaited' ? `0 2px 8px ${themeStyles.shadow}` : "none" }} onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "translateX(2px)"; }} onMouseLeave={(e) => { e.currentTarget.style.background = selectedMenu === 'Feedback awaited' ? themeStyles.selectedBg : "transparent"; e.currentTarget.style.transform = "translateX(0)"; }} onClick={() => { setSelectedMenu('Feedback awaited'); }}>
                <div style={{ width: "24px", height: "24px", borderRadius: "8px", background: themeStyles.error, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  <FiThumbsDown style={{ color: "white", fontSize: "1rem" }} />
                </div>
                {sidebarOpen && <span style={{ fontSize: "0.95rem", fontWeight: 500 }}>Feedback Awaited</span>}
              </li>
            </ul>
          </div>
          <div style={{ padding: "0 0 16px 0" }}>
            {sidebarOpen && <div style={{ fontSize: "0.8rem", color: "#4169E1", textAlign: "center", marginBottom: "8px", padding: "12px 16px", lineHeight: "1.4", backgroundColor: theme === 'light' ? '#fef3c7' : '#fef3c7', borderRadius: "8px", border: `1px solid ${theme === 'light' ? '#fbbf24' : '#d97706'}`, boxShadow: "0 2px 4px rgba(0,0,0,0.1)", display: "flex", flexDirection: "column", alignItems: "center", gap: "8px" }}>
              <FiAlertTriangle style={{ color: theme === 'light' ? '#dc2626' : 'Black', fontSize: "1.5rem", flexShrink: 0 }} />
              <div>
                <div style={{ fontWeight: "bold", marginBottom: "4px", color: theme === 'light' ? '#dc2626' : 'Black' }}>⚠️ Beta Version Notice</div>
                <div style={{ color: theme === 'light' ? 'inherit' : 'black' }}>Hi! I'm Veda, your AI assistant. I'm currently in beta, so while I try my best to give accurate and helpful answers, I might sometimes be wrong, incomplete, or misleading. If an answer doesn't sit right, please hit the dislike button to report it—it helps me get better. Use me responsibly, and always double-check important information!</div>
              </div>
            </div>}
            <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
              <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = "transparent"} onClick={toggleTheme}>
                {theme === 'dark' ? <FiSun style={{ color: "#855606ff", fontSize: "1.2rem" }} /> : <FiMoon style={{ color: "#6366F1", fontSize: "1.2rem" }} />}
                {sidebarOpen && (theme === 'dark' ? "Light Mode" : "Dark Mode")}
              </li>
              <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: selectedMenu === 'Logout' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = selectedMenu === 'Logout' ? themeStyles.selectedBg : "transparent"} onClick={async () => {
                try {
                  await api.post('/auth/logout');
                } catch (error) {
                  console.error('Logout error:', error);
                }
                const keys = ['token', 'user_id', 'role_id', 'user_email', 'user_name'];
                keys.forEach(key => {
                  localStorage.removeItem(key);
                  sessionStorage.removeItem(key);
                });
                navigate('/login');
              }}>
                <FiLogOut style={{ color: "#DC2626", fontSize: "1.2rem" }} />
                {sidebarOpen && "Logout"}
              </li>
            </ul>
          </div>
        </nav>
        <div style={{ marginLeft: sidebarOpen ? "280px" : "72px", flex: 1, height: "100vh" }}>
          <MyDislikeReportsPage />
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: "flex", height: "100vh", background: themeStyles.background }}>
      {/* Side Nav Bar - professional design */}
      <nav
        style={{
          width: sidebarOpen ? "280px" : "72px",
          background: themeStyles.cardBg,
          color: themeStyles.color,
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          position: "fixed",
          left: 0,
          top: 0,
          bottom: 0,
          transition: "width 0.3s cubic-bezier(0.4, 0, 0.2, 1)",
          zIndex: 10,
          borderRight: `1px solid ${themeStyles.border}`,
          boxShadow: `0 4px 6px -1px ${themeStyles.shadow}, 0 2px 4px -1px ${themeStyles.shadow}`,
        }}
      >
        <div style={{ padding: "20px 0 0 0", textAlign: "center" }}>
          <button
            onClick={() => setSidebarOpen((open) => !open)}
            style={{
              background: "none",
              color: themeStyles.color,
              border: "none",
              borderRadius: "12px",
              padding: "16px 20px",
              cursor: "pointer",
              marginBottom: "32px",
              width: sidebarOpen ? "85%" : "100%",
              fontSize: "1.5rem",
              display: "flex",
              alignItems: "center",
              justifyContent: "flex-start",
              gap: "12px",
              transition: "all 0.2s ease",
              fontWeight: 600,
            }}
            aria-label={sidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
          >
            <span style={{ fontSize: "1.5rem", color: themeStyles.color }}>☰</span>
            {sidebarOpen && <span style={{ fontSize: "1.4rem", fontWeight: 700, color: themeStyles.color, letterSpacing: "-0.02em" }}>Veda</span>}
          </button>
          <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
            <li style={{ display: "flex", alignItems: "center", gap: "16px", margin: "6px 0", padding: "14px 20px", borderRadius: "12px", background: selectedMenu === 'New Chat' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "all 0.2s ease", border: selectedMenu === 'New Chat' ? `1px solid ${themeStyles.accent}20` : "none", boxShadow: selectedMenu === 'New Chat' ? `0 2px 8px ${themeStyles.shadow}` : "none" }} onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "translateX(2px)"; }} onMouseLeave={(e) => { e.currentTarget.style.background = selectedMenu === 'New Chat' ? themeStyles.selectedBg : "transparent"; e.currentTarget.style.transform = "translateX(0)"; }} onClick={() => { setSelectedMenu('New Chat'); setShowAdminDashboard(false); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); setSelectedDocumentIds([]); setDocumentSearch(''); fetchProjects(); }}>
              <div style={{ width: "24px", height: "24px", borderRadius: "8px", background: themeStyles.success, display: "flex", alignItems: "center", justifyContent: "center" }}>
                <FiPlus style={{ color: "white", fontSize: "1rem" }} />
              </div>
              {sidebarOpen && <span style={{ fontSize: "0.95rem", fontWeight: 500 }}>New Chat</span>}
            </li>
            {(roleId === 2 || roleId === 9) && (
              <li style={{ display: "flex", alignItems: "center", gap: "16px", margin: "6px 0", padding: "14px 20px", borderRadius: "12px", background: selectedMenu === 'Console' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "all 0.2s ease", border: selectedMenu === 'Console' ? `1px solid ${themeStyles.accent}20` : "none", boxShadow: selectedMenu === 'Console' ? `0 2px 8px ${themeStyles.shadow}` : "none" }} onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "translateX(2px)"; }} onMouseLeave={(e) => { e.currentTarget.style.background = selectedMenu === 'Console' ? themeStyles.selectedBg : "transparent"; e.currentTarget.style.transform = "translateX(0)"; }} onClick={() => { setSelectedMenu('Console'); setShowAdminDashboard(true); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); }}>
                <div style={{ width: "24px", height: "24px", borderRadius: "8px", background: themeStyles.buttonBg, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  <FiSettings style={{ color: "white", fontSize: "1rem" }} />
                </div>
                {sidebarOpen && <span style={{ fontSize: "0.95rem", fontWeight: 500 }}>Console</span>}
              </li>
            )}
            <li style={{ display: "flex", alignItems: "center", gap: "16px", margin: "6px 0", padding: "14px 20px", borderRadius: "12px", background: selectedMenu === 'Recent Conversations' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "all 0.2s ease", border: selectedMenu === 'Recent Conversations' ? `1px solid ${themeStyles.accent}20` : "none", boxShadow: selectedMenu === 'Recent Conversations' ? `0 2px 8px ${themeStyles.shadow}` : "none" }} onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "translateX(2px)"; }} onMouseLeave={(e) => { e.currentTarget.style.background = selectedMenu === 'Recent Conversations' ? themeStyles.selectedBg : "transparent"; e.currentTarget.style.transform = "translateX(0)"; }} onClick={() => { setSelectedMenu('Recent Conversations'); setShowAdminDashboard(false); setShowDocuments(false); setCurrentConversationId(null); setMessages([]); setTypingResponse(''); setErrorMessage(''); }}>
              <div style={{ width: "24px", height: "24px", borderRadius: "8px", background: themeStyles.warning, display: "flex", alignItems: "center", justifyContent: "center" }}>
                <FiClock style={{ color: "white", fontSize: "1rem" }} />
              </div>
              {sidebarOpen && <span style={{ fontSize: "0.95rem", fontWeight: 500 }}>Recent Conversations</span>}
            </li>
            <li style={{ display: "flex", alignItems: "center", gap: "16px", margin: "6px 0", padding: "14px 20px", borderRadius: "12px", background: selectedMenu === 'Feedback awaited' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "all 0.2s ease", border: selectedMenu === 'Feedback awaited' ? `1px solid ${themeStyles.accent}20` : "none", boxShadow: selectedMenu === 'Feedback awaited' ? `0 2px 8px ${themeStyles.shadow}` : "none" }} onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "translateX(2px)"; }} onMouseLeave={(e) => { e.currentTarget.style.background = selectedMenu === 'Feedback awaited' ? themeStyles.selectedBg : "transparent"; e.currentTarget.style.transform = "translateX(0)"; }} onClick={() => { setSelectedMenu('Feedback awaited'); }}>
              <div style={{ width: "24px", height: "24px", borderRadius: "8px", background: themeStyles.error, display: "flex", alignItems: "center", justifyContent: "center" }}>
                <FiThumbsDown style={{ color: "white", fontSize: "1rem" }} />
              </div>
              {sidebarOpen && <span style={{ fontSize: "0.95rem", fontWeight: 500 }}>Feedback Awaited</span>}
            </li>
          </ul>
        </div>
        <div style={{ padding: "0 0 16px 0" }}>
          {sidebarOpen && <div style={{ fontSize: "0.8rem", color: "#4169E1", textAlign: "center", marginBottom: "8px", padding: "12px 16px", lineHeight: "1.4", backgroundColor: theme === 'light' ? '#fef3c7' : '#fef3c7', borderRadius: "8px", border: `1px solid ${theme === 'light' ? '#fbbf24' : '#d97706'}`, boxShadow: "0 2px 4px rgba(0,0,0,0.1)", display: "flex", flexDirection: "column", alignItems: "center", gap: "8px" }}>
            <FiAlertTriangle style={{ color: theme === 'light' ? '#dc2626' : 'black', fontSize: "1.5rem", flexShrink: 0 }} />
            <div>
              <div style={{ fontWeight: "bold", marginBottom: "4px", color: theme === 'light' ? '#dc2626' : 'Black' }}>⚠️ Beta Version Notice</div>
              <div style={{ color: theme === 'light' ? 'inherit' : 'Black' }}>Hi! I'm Veda, your AI assistant. I'm currently in beta, so while I try my best to give accurate and helpful answers, I might sometimes be wrong, incomplete, or misleading. If an answer doesn't sit right, please hit the dislike button to report it—it helps me get better. Use me responsibly, and always double-check important information!</div>
            </div>
          </div>}
          <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
            <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = "transparent"} onClick={toggleTheme}>
              {theme === 'dark' ? <FiSun style={{ color: "#F59E0B", fontSize: "1.2rem" }} /> : <FiMoon style={{ color: "#6366F1", fontSize: "1.2rem" }} />}
              {sidebarOpen && (theme === 'dark' ? "Light Mode" : "Dark Mode")}
            </li>
            <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", background: selectedMenu === 'Logout' ? themeStyles.selectedBg : "transparent", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.background = selectedMenu === 'Logout' ? themeStyles.selectedBg : "transparent"} onClick={async () => {
              try {
                await api.post('/auth/logout');
              } catch (error) {
                console.error('Logout error:', error);
              }
              const keys = ['token', 'user_id', 'role_id', 'user_email', 'user_name'];
              keys.forEach(key => {
                localStorage.removeItem(key);
                sessionStorage.removeItem(key);
              });
              navigate('/login');
            }}>
              <FiLogOut style={{ color: "#DC2626", fontSize: "1.2rem" }} />
              {sidebarOpen && "Logout"}
            </li>
          </ul>
        </div>
      </nav>
      {/* Main Content */}
      <div style={{ marginLeft: sidebarOpen ? "280px" : "72px", flex: 1, display: "flex", flexDirection: "column", height: "100vh", transition: "margin-left 0.3s cubic-bezier(0.4, 0, 0.2, 1)", zIndex: 1 }}>
        {/* Top Bar - professional design with subtle shadows */}
        <div style={{ background: themeStyles.cardBg, padding: "16px 24px", display: "flex", alignItems: "center", justifyContent: "space-between", position: "relative", zIndex: 1, boxShadow: `0 2px 8px ${themeStyles.shadow}`, marginBottom: "0", border: "none" }}>
          {/* Project selector - dark, rounded, with icon and dropdown */}
          <div style={{ display: "flex", alignItems: "center", gap: "16px", flexWrap: "wrap" }}>
            <div
              ref={projectDropdownRef}
              onClick={() => currentConversationId === null && projects.length > 1 && setShowProjectDropdown(!showProjectDropdown)}
              style={{ display: "flex", alignItems: "center", gap: "12px", background: themeStyles.inputBg, padding: "12px 20px", borderRadius: "12px", cursor: currentConversationId !== null ? "not-allowed" : (projects.length === 1 ? "default" : "pointer"), opacity: currentConversationId !== null ? 0.5 : 1, position: "relative", boxShadow: `0 1px 3px ${themeStyles.shadow}`, transition: "all 0.2s ease" }}
              onMouseEnter={(e) => { if (currentConversationId === null && projects.length > 1) { e.currentTarget.style.boxShadow = `0 4px 12px ${themeStyles.shadow}`; e.currentTarget.style.transform = "translateY(-1px)"; } }}
              onMouseLeave={(e) => { if (currentConversationId === null && projects.length > 1) { e.currentTarget.style.boxShadow = `0 1px 3px ${themeStyles.shadow}`; e.currentTarget.style.transform = "translateY(0)"; } }}
            >
              <div style={{ width: "32px", height: "32px", borderRadius: "10px", background: currentProject ? getProjectColor(currentProject.project_id) : themeStyles.muted, display: "flex", alignItems: "center", justifyContent: "center" }}>
                <FiBox style={{ color: "white", fontSize: "1.1rem" }} />
              </div>
              <span style={{ color: themeStyles.color, fontWeight: 600, fontSize: "0.95rem" }}>{currentProject ? currentProject.project_name : 'Select Project'}</span>
              {/* Dropdown indicator - chevron down icon */}
              {projects.length > 1 && currentConversationId === null && <FiChevronDown style={{ color: themeStyles.muted, fontSize: "1.1rem", transition: "transform 0.2s ease", transform: showProjectDropdown ? "rotate(180deg)" : "rotate(0deg)" }} />}
              {/* Professional dropdown */}
              <div style={{ position: "absolute", top: "100%", left: 0, background: themeStyles.cardBg, borderRadius: "12px", boxShadow: `0 8px 32px ${themeStyles.shadow}`, border: `1px solid ${themeStyles.border}`, marginTop: "12px", minWidth: "320px", display: showProjectDropdown ? "block" : "none", zIndex: 100, overflow: "hidden" }}>
                {projects.map((proj, index) => (
                  <div
                    key={proj.project_id}
                    style={{ padding: "16px 20px", color: themeStyles.color, cursor: "pointer", borderBottom: index < projects.length - 1 ? `1px solid ${themeStyles.border}` : "none", background: currentProject && currentProject.project_id === proj.project_id ? themeStyles.selectedBg : "inherit", transition: "all 0.2s ease" }}
                    onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; }}
                    onMouseLeave={(e) => { e.currentTarget.style.background = currentProject && currentProject.project_id === proj.project_id ? themeStyles.selectedBg : "inherit"; }}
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
                    <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
                      <div style={{ width: "32px", height: "32px", borderRadius: "8px", background: getProjectColor(proj.project_id), display: "flex", alignItems: "center", justifyContent: "center" }}>
                        <FiBox style={{ color: "white", fontSize: "1rem" }} />
                      </div>
                      <div style={{ flex: 1 }}>
                        <div style={{ fontWeight: 600, fontSize: "0.95rem", marginBottom: "2px" }}>{proj.project_name}</div>
                        <div style={{ fontSize: "0.8rem", color: themeStyles.muted }}>
                          {proj.is_public ? "Public Project" : "Private Project"}
                        </div>
                      </div>
                      {currentProject && currentProject.project_id === proj.project_id && (
                        <div style={{ width: "8px", height: "8px", borderRadius: "50%", background: themeStyles.accent }}></div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
            {/* Document selector - hidden as per user request */}
            {/* Document selection combobox is now hidden on the chat page. */}
          </div>
          {/* User profile area - professional design */}
          <div style={{ display: "flex", alignItems: "center", gap: "16px" }}>
            {/* User avatar - profile icon */}
            <div style={{ width: "44px", height: "44px", borderRadius: "12px", background: `linear-gradient(135deg, ${getUserColor(parseInt(userId))}, ${getUserColor(parseInt(userId))}dd)`, display: "flex", alignItems: "center", justifyContent: "center", boxShadow: `0 2px 8px ${themeStyles.shadow}` }}>
              <FiUser style={{ color: "white", fontSize: "1.4rem" }} />
            </div>
            {/* User info - email and role */}
            <div style={{ display: "flex", flexDirection: "column", color: themeStyles.color }}>
              <span style={{ fontSize: "0.95rem", fontWeight: 600, lineHeight: "1.2" }}>{userName}</span>
              <span style={{ fontSize: "0.8rem", color: themeStyles.muted, fontWeight: 500 }}>{userRole}</span>
            </div>
          </div>
        </div>

        {/* Chat and Document area - professional layout */}
        <div style={{ flexGrow: 1, display: "flex", gap: "24px", overflow: "hidden", padding: "16px 0", marginBottom: "100px" }}>
          {/* Chat area - professional design with subtle shadows */}
          <div style={{ flexGrow: 1, padding: "28px", display: "flex", flexDirection: "column", position: "relative", boxShadow: `0 4px 16px ${themeStyles.shadow}`, marginTop: "0", border: "none" }}>
            {/* Messages list - professional scrolling area */}
            <div style={{ flexGrow: 1, overflowY: "auto", paddingBottom: "20px", marginBottom: "20px" }}>
              {/* Message divs - question and answer */}
              {!currentProject ? (
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: '#fff' }}>
                  No project assigned. Contact your administrator.
                </div>
              ) : (
                <>
                  {agentSteps.length > 0 && (
                    <div style={{ background: 'white', padding: '16px', borderRadius: '8px', boxShadow: '0 2px 8px rgba(0,0,0,0.1)', marginBottom: '16px', display: 'none' }}>
                      {agentSteps.map((step, index) => (
                        <div key={index} style={{ marginBottom: '8px' }}>
                          <strong style={{ color: '#2563eb' }}>{step.type.charAt(0).toUpperCase() + step.type.slice(1)}:</strong> {step.content}
                        </div>
                      ))}
                    </div>
                  )}
                  {messages.length === 0 && (
                    <div style={{ marginBottom: "16px" }}>
                      {suggestions.length > 0 ? (
                        <>
                          <div style={{ marginBottom: "16px", color: themeStyles.color, fontWeight: "bold", textAlign: "center" }}>Suggested questions from liked responses:</div>
                          <div style={{ display: "flex", flexWrap: "wrap", gap: "12px", justifyContent: "center" }}>
                            {suggestions.map((suggestion, index) => (
                              <div
                                key={index}
                                onClick={() => handleSendMessage(suggestion.question)}
                                style={{
                                  width: "250px",
                                  padding: "16px 20px",
                                  borderRadius: "16px",
                                  background: 'transparent',
                                  border: '2px solid #007bff',
                                  color: themeStyles.color,
                                  cursor: "pointer",
                                  display: "flex",
                                  flexDirection: "column",
                                  alignItems: "center",
                                  gap: "8px",
                                  fontSize: "15px",
                                  fontWeight: "600",
                                  boxShadow: "0 6px 12px rgba(0,0,0,0.15)",
                                  transition: "all 0.3s ease",
                                  textAlign: "center",
                                  justifyContent: "center"
                                }}
                                onMouseEnter={(e) => {
                                  e.currentTarget.style.transform = "translateY(-4px)";
                                  e.currentTarget.style.boxShadow = "0 10px 20px rgba(0,0,0,0.2)";
                                }}
                                onMouseLeave={(e) => {
                                  e.currentTarget.style.transform = "translateY(0)";
                                  e.currentTarget.style.boxShadow = "0 6px 12px rgba(0,0,0,0.15)";
                                }}
                              >
                                <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                                  Do ask question - {capitalizeFirst(suggestion.question)}
                                </div>
                                <div style={{ fontSize: "12px", color: "#666", marginTop: "4px" }}>By {suggestion.user_name}</div>
                              </div>
                            ))}
                          </div>
                        </>
                      ) : (
                        <div style={{ marginBottom: "16px", color: themeStyles.color, fontWeight: "bold", textAlign: "center" }}>Select a project to see suggestions or start typing your question.</div>
                      )}
                    </div>
                  )}
                  {messages.map((msg) => (
                    <div key={msg.id} style={{ marginBottom: "24px" }}>
                      {msg.role === 'user' ? (
                        <div style={{ textAlign: "right", marginBottom: "12px", display: "flex", alignItems: "center", justifyContent: "flex-end", gap: "12px" }}>
                          <div style={{ display: "inline-block", padding: "16px 20px", borderRadius: "18px 18px 4px 18px", background: themeStyles.buttonBg, color: "white", maxWidth: "75%", boxShadow: `0 2px 8px ${themeStyles.shadow}`, fontSize: "0.95rem", lineHeight: "1.5" }}>
                            {msg.content}
                          </div>
                          <div style={{ width: "32px", height: "32px", borderRadius: "50%", background: `linear-gradient(135deg, ${getUserColor(parseInt(userId))}, ${getUserColor(parseInt(userId))}dd)`, display: "flex", alignItems: "center", justifyContent: "center", boxShadow: `0 2px 8px ${themeStyles.shadow}`, flexShrink: 0 }}>
                            <FiUser style={{ color: "white", fontSize: "1.1rem" }} />
                          </div>
                        </div>
                      ) : (
                        <div style={{ textAlign: "left", marginBottom: "12px", display: "flex", alignItems: "center", gap: "12px" }}>
                          <div style={{ width: "32px", height: "32px", borderRadius: "50%", background: `linear-gradient(135deg, #10B981, #34D399)`, display: "flex", alignItems: "center", justifyContent: "center", boxShadow: `0 2px 8px ${themeStyles.shadow}`, flexShrink: 0 }}>
                            <FiZap style={{ color: "white", fontSize: "1.1rem" }} />
                          </div>
                          <div style={{ padding: "16px 20px", borderRadius: "18px 18px 18px 4px", background: themeStyles.inputBg, color: themeStyles.color, maxWidth: "75%", boxShadow: `0 2px 8px ${themeStyles.shadow}`, border: `1px solid ${themeStyles.border}`, fontSize: "0.95rem", lineHeight: "1.5" }}>
                            <MemoizedReactMarkdown
                              remarkPlugins={[remarkGfm, remarkMath]}
                              rehypePlugins={[rehypeKatex]}
                              components={markdownComponents}
                            >
                              {fixMarkdownLists(msg.content)}
                            </MemoizedReactMarkdown>
                            <div style={{ display: "flex", justifyContent: "flex-end", gap: "12px", marginTop: "12px", paddingTop: "8px", borderTop: `1px solid ${themeStyles.border}40`, marginRight: "44px" }}>
                              <button
                                style={{ background: "none", border: "none", color: (feedbacks[msg.id]?.liked ? themeStyles.success : themeStyles.muted), cursor: (feedbacks[msg.id]?.liked || feedbacks[msg.id]?.disliked) ? "not-allowed" : "pointer", fontSize: "18px", padding: "6px", borderRadius: "8px", transition: "all 0.2s ease", opacity: (feedbacks[msg.id]?.liked || feedbacks[msg.id]?.disliked) ? 0.5 : 1 }}
                                title="Like"
                                disabled={feedbacks[msg.id]?.liked || feedbacks[msg.id]?.disliked}
                                onMouseEnter={(e) => { if (!(feedbacks[msg.id]?.liked || feedbacks[msg.id]?.disliked)) { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "scale(1.1)"; } }}
                                onMouseLeave={(e) => { if (!(feedbacks[msg.id]?.liked || feedbacks[msg.id]?.disliked)) { e.currentTarget.style.background = "none"; e.currentTarget.style.transform = "scale(1)"; } }}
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
                                style={{ background: "none", border: "none", color: (feedbacks[msg.id]?.disliked ? themeStyles.error : themeStyles.muted), cursor: (feedbacks[msg.id]?.liked || feedbacks[msg.id]?.disliked) ? "not-allowed" : "pointer", fontSize: "18px", padding: "6px", borderRadius: "8px", transition: "all 0.2s ease", opacity: (feedbacks[msg.id]?.liked || feedbacks[msg.id]?.disliked) ? 0.5 : 1 }}
                                title="Dislike"
                                disabled={feedbacks[msg.id]?.liked || feedbacks[msg.id]?.disliked}
                                onMouseEnter={(e) => { if (!(feedbacks[msg.id]?.liked || feedbacks[msg.id]?.disliked)) { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "scale(1.1)"; } }}
                                onMouseLeave={(e) => { if (!(feedbacks[msg.id]?.liked || feedbacks[msg.id]?.disliked)) { e.currentTarget.style.background = "none"; e.currentTarget.style.transform = "scale(1)"; } }}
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
                              <button style={{ background: "none", border: "none", color: themeStyles.muted, cursor: "pointer", fontSize: "18px", padding: "6px", borderRadius: "8px", transition: "all 0.2s ease" }} title="Copy" onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "scale(1.1)"; e.currentTarget.style.color = themeStyles.accent; }} onMouseLeave={(e) => { e.currentTarget.style.background = "none"; e.currentTarget.style.transform = "scale(1)"; e.currentTarget.style.color = themeStyles.muted; }} onClick={() => { navigator.clipboard.writeText(msg.content); toast.success("Copied to clipboard!"); }}><FiCopy /></button>
                            </div>
                            {msg.analysisSummary && msg.analysisSummary.chunk_ids && msg.analysisSummary.chunk_ids.length > 0 && (
                              <div style={{ marginTop: "12px", paddingTop: "12px", borderTop: `1px solid ${themeStyles.border}60`, marginRight: "44px" }}>
                                <button
                                  onClick={() => {
                                    setEvidenceChunkIds(msg.analysisSummary.chunk_ids);
                                    setShowEvidenceModal(true);
                                  }}
                                  style={{ color: themeStyles.accent, textDecoration: "none", fontSize: "0.85rem", fontWeight: "600", background: "none", border: "none", cursor: "pointer", padding: "6px 12px", borderRadius: "8px", transition: "all 0.2s ease", display: "inline-flex", alignItems: "center", gap: "6px" }}
                                  onMouseEnter={(e) => { e.currentTarget.style.background = themeStyles.hoverBg; e.currentTarget.style.transform = "translateY(-1px)"; }}
                                  onMouseLeave={(e) => { e.currentTarget.style.background = "none"; e.currentTarget.style.transform = "translateY(0)"; }}
                                >
                                  <FiEye style={{ fontSize: "0.9rem" }} />
                                  View Evidence
                                </button>
                              </div>
                            )}
                          </div>
                        </div>
                      )}
                    </div>
                  ))}

                  {/* Temporary loading message */}
                  {tempLoadingMessage && tempLoadingMessage.trim() !== '' && (
                    <div style={{ marginBottom: "20px" }}>
                      <div style={{ textAlign: "left", marginBottom: "8px", display: "flex", alignItems: "center", gap: "12px" }}>
                        <div style={{ width: "32px", height: "32px", borderRadius: "50%", background: `linear-gradient(135deg, #10B981, #34D399)`, display: "flex", alignItems: "center", justifyContent: "center", boxShadow: `0 2px 8px ${themeStyles.shadow}`, flexShrink: 0 }}>
                          <FiZap style={{ color: "white", fontSize: "1.1rem" }} />
                        </div>
                        <div style={{ padding: "16px 20px", borderRadius: "18px 18px 18px 4px", background: themeStyles.inputBg, color: themeStyles.color, maxWidth: "75%", fontStyle: "italic", border: `1px solid ${themeStyles.border}`, boxShadow: `0 2px 8px ${themeStyles.shadow}`, position: "relative" }}>
                          <div style={{ position: "absolute", top: "-8px", left: "16px", width: "0", height: "0", borderLeft: "8px solid transparent", borderRight: "8px solid transparent", borderBottom: `8px solid ${themeStyles.inputBg}` }}></div>
                          <div style={{ position: "absolute", top: "-9px", left: "16px", width: "0", height: "0", borderLeft: "8px solid transparent", borderRight: "8px solid transparent", borderBottom: `9px solid ${themeStyles.border}` }}></div>
                          {(() => {
                            // Show all status messages, last in bold
                            const lines = tempLoadingMessage.split('\n').filter(Boolean);
                            return lines.map((line, idx) => (
                              <div key={idx} style={{ marginBottom: '6px', opacity: idx === lines.length - 1 ? 1 : 0.7, fontWeight: idx === lines.length - 1 ? '600' : 'normal', fontSize: "0.9rem", lineHeight: "1.4" }}>
                                {line}{idx === lines.length - 1 ? loadingDots : ''}
                              </div>
                            ));
                          })()}
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Streaming assistant message */}
                  {isStreaming && (
                    <div style={{ marginBottom: "20px" }}>
                      <div style={{ textAlign: "left", marginBottom: "8px", display: "flex", alignItems: "center", gap: "12px" }}>
                        <div style={{ width: "32px", height: "32px", borderRadius: "50%", background: `linear-gradient(135deg, #10B981, #34D399)`, display: "flex", alignItems: "center", justifyContent: "center", boxShadow: `0 2px 8px ${themeStyles.shadow}`, flexShrink: 0 }}>
                          <FiZap style={{ color: "white", fontSize: "1.1rem" }} />
                        </div>
                        <div style={{ padding: "16px 20px", borderRadius: "18px 18px 18px 4px", background: themeStyles.inputBg, color: themeStyles.color, maxWidth: "75%", border: `1px solid ${themeStyles.border}`, boxShadow: `0 2px 8px ${themeStyles.shadow}`, position: "relative" }}>
                          <div style={{ position: "absolute", top: "-8px", left: "16px", width: "0", height: "0", borderLeft: "8px solid transparent", borderRight: "8px solid transparent", borderBottom: `8px solid ${themeStyles.inputBg}` }}></div>
                          <div style={{ position: "absolute", top: "-9px", left: "16px", width: "0", height: "0", borderLeft: "8px solid transparent", borderRight: "8px solid transparent", borderBottom: `9px solid ${themeStyles.border}` }}></div>
                          {typingResponse ? (
                            <MemoizedReactMarkdown
                              remarkPlugins={[remarkGfm, remarkMath]}
                              rehypePlugins={[rehypeKatex]}
                              components={streamingMarkdownComponents}
                            >
                              {fixMarkdownLists(typingResponse)}
                            </MemoizedReactMarkdown>
                          ) : (
                            <div>
                              <div className="w-5 h-5 border-2 border-gray-500 border-t-transparent rounded-full animate-spin"></div>
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  )}                {/* Error message */}
                  {errorMessage && (
                    <div style={{ marginBottom: "16px" }}>
                      <div style={{ textAlign: "left", marginBottom: "8px", display: "flex", alignItems: "flex-start", gap: "12px" }}>
                        <div style={{ width: "32px", height: "32px", borderRadius: "50%", background: `linear-gradient(135deg, #10B981, #34D399)`, display: "flex", alignItems: "center", justifyContent: "center", boxShadow: `0 2px 8px ${themeStyles.shadow}`, flexShrink: 0 }}>
                          <FiZap style={{ color: "white", fontSize: "1.1rem" }} />
                        </div>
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
          height: "100px",
          background: themeStyles.cardBg,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          borderTop: `1px solid ${themeStyles.border}`,
          position: "fixed",
          bottom: 0,
          left: sidebarOpen ? "280px" : "72px",
          right: "17px",
          zIndex: 1,
          boxShadow: `0 -4px 16px ${themeStyles.shadow}`,
          transition: "left 0.3s cubic-bezier(0.4, 0, 0.2, 1)",
          borderRadius: "16px 16px 0 0",
        }}>
          <ChatInput
            inputMessage={inputMessage}
            setInputMessage={setInputMessage}
            handleSendMessage={handleSendMessage}
            handleKeyDown={handleKeyDown}
            sidebarOpen={sidebarOpen}
            disabled={!currentProject}
            chatMode={chatMode}
            setChatMode={setChatMode}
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
            backgroundColor: 'rgba(0,0,0,0.6)',
            backdropFilter: 'blur(4px)',
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center',
            zIndex: 1000,
            padding: '20px'
          }}>
            <div style={{
              backgroundColor: themeStyles.cardBg,
              color: themeStyles.color,
              padding: '32px',
              borderRadius: '20px',
              width: '480px',
              maxWidth: '90%',
              boxShadow: `0 20px 40px ${themeStyles.shadow}`,
              border: `1px solid ${themeStyles.border}`,
              animation: 'modalSlideIn 0.3s ease-out'
            }}>
              <div style={{ marginBottom: '24px' }}>
                <h3 style={{ margin: '0 0 8px 0', fontSize: '1.5rem', fontWeight: '600', color: themeStyles.color }}>Why did you dislike this response?</h3>
                <p style={{ margin: '0', fontSize: '0.9rem', color: themeStyles.muted }}>Your feedback helps us improve the AI responses.</p>
              </div>
              <textarea
                value={dislikeReason}
                onChange={(e) => setDislikeReason(e.target.value)}
                placeholder="Please provide a reason..."
                style={{
                  width: '100%',
                  height: '120px',
                  marginBottom: '24px',
                  padding: '16px',
                  border: `2px solid ${themeStyles.border}`,
                  borderRadius: '12px',
                  backgroundColor: themeStyles.inputBg,
                  color: themeStyles.color,
                  fontSize: '0.95rem',
                  lineHeight: '1.5',
                  resize: 'vertical',
                  outline: 'none',
                  transition: 'border-color 0.2s ease',
                  fontFamily: 'inherit'
                }}
                onFocus={(e) => e.target.style.borderColor = themeStyles.accent}
                onBlur={(e) => e.target.style.borderColor = themeStyles.border}
              />
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '12px' }}>
                <button
                  onClick={() => {
                    setShowDislikeModal(false);
                    setFeedbacks({ ...feedbacks, [dislikeMessageId]: { liked: false, disliked: false } });
                  }}
                  style={{
                    padding: '12px 24px',
                    backgroundColor: 'transparent',
                    color: themeStyles.muted,
                    border: `1px solid ${themeStyles.border}`,
                    borderRadius: '10px',
                    cursor: 'pointer',
                    fontSize: '0.95rem',
                    fontWeight: '500',
                    transition: 'all 0.2s ease'
                  }}
                  onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = themeStyles.hoverBg; e.currentTarget.style.borderColor = themeStyles.color; }}
                  onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = 'transparent'; e.currentTarget.style.borderColor = themeStyles.border; }}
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
                    padding: '12px 24px',
                    backgroundColor: themeStyles.error,
                    color: 'white',
                    border: 'none',
                    borderRadius: '10px',
                    cursor: 'pointer',
                    fontSize: '0.95rem',
                    fontWeight: '600',
                    transition: 'all 0.2s ease',
                    boxShadow: `0 2px 8px ${themeStyles.shadow}`
                  }}
                  onMouseEnter={(e) => { e.currentTarget.style.transform = 'translateY(-1px)'; e.currentTarget.style.boxShadow = `0 4px 12px ${themeStyles.shadow}`; }}
                  onMouseLeave={(e) => { e.currentTarget.style.transform = 'translateY(0)'; e.currentTarget.style.boxShadow = `0 2px 8px ${themeStyles.shadow}`; }}
                >
                  Submit Feedback
                </button>
              </div>
            </div>
          </div>
        )}
        {showEvidenceModal && (
          <EvidenceModal
            chunkIds={evidenceChunkIds}
            onClose={() => setShowEvidenceModal(false)}
          />
        )}
        <ProjectSelectionDialog
          isOpen={showProjectDialog}
          onClose={handleProjectDialogClose}
          onProjectSelect={handleProjectSelect}
        />
      </div>
    </div>
  );
}
