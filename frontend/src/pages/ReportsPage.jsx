import React, { useState, useEffect, useRef } from "react";
import { useNavigate } from 'react-router-dom';
import api from "../api/axios";
import { toast } from 'react-toastify';
import { useTheme } from '../contexts/ThemeContext';
import { DataGrid, GridToolbar, GridRow } from '@mui/x-data-grid';
import { ThemeProvider, createTheme } from '@mui/material/styles';
import { Box, Paper, Typography, Accordion, AccordionSummary, AccordionDetails } from '@mui/material';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import KeyboardArrowDownIcon from '@mui/icons-material/KeyboardArrowDown';
import KeyboardArrowUpIcon from '@mui/icons-material/KeyboardArrowUp';
import IconButton from '@mui/material/IconButton';
import { getUserId, getRoleId } from '../utils/storage';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import DatePicker from 'react-datepicker';
import 'react-datepicker/dist/react-datepicker.css';
import MultiSelect from '../components/common/MultiSelect';

function ReportsPage({ userRole = null }) {
  const { theme, themeStyles } = useTheme();
  const navigate = useNavigate();

  // Create Material-UI theme based on current theme
  const muiTheme = createTheme({
    palette: {
      mode: theme === 'dark' ? 'dark' : 'light',
      primary: {
        main: themeStyles.accent || '#007bff',
      },
      background: {
        default: themeStyles.background || (theme === 'dark' ? '#111827' : '#ffffff'),
        paper: themeStyles.cardBg || (theme === 'dark' ? '#1f2937' : '#ffffff'),
      },
      text: {
        primary: themeStyles.color || (theme === 'dark' ? '#ffffff' : '#000000'),
        secondary: themeStyles.secondaryColor || (theme === 'dark' ? '#9ca3af' : '#666666'),
      },
    },
    typography: {
      fontFamily: themeStyles.fontFamily || "'Inter', 'Segoe UI', 'Arial', sans-serif",
    },
    components: {
      MuiDataGrid: {
        styleOverrides: {
          root: {
            border: `1px solid ${themeStyles.border || '#e5e7eb'}`,
            borderRadius: '12px',
            '& .MuiDataGrid-cell': {
              borderBottom: `1px solid ${themeStyles.border || '#e5e7eb'}`,
            },
            '& .MuiDataGrid-columnHeaders': {
              backgroundColor: themeStyles.inputBg || (theme === 'dark' ? '#374151' : '#f9fafb'),
              borderBottom: `2px solid ${themeStyles.border || '#e5e7eb'}`,
            },
            '& .MuiDataGrid-row:hover': {
              backgroundColor: themeStyles.hoverBg || (theme === 'dark' ? '#374151' : '#f9fafb'),
            },
          },
        },
      },
    },
  });

  // Helper function to format date as dd-MMM-yyyy
  const formatDate = (dateString) => {
    if (!dateString) return 'N/A';

    const date = new Date(dateString);

    // Check if date is valid
    if (isNaN(date.getTime())) {
      console.error('Invalid date:', dateString);
      return 'Invalid Date';
    }

    const day = date.getDate().toString().padStart(2, '0');
    const month = date.toLocaleString('en-US', { month: 'short' });
    const year = date.getFullYear();
    return `${day}-${month}-${year}`;
  };

  const formatMonth = (dateString) => {
    const date = new Date(dateString);
    const month = date.toLocaleString('en-US', { month: 'long' });
    const year = date.getFullYear();
    return `${month} ${year}`;
  };

  const [activeTab, setActiveTab] = useState("feedback");
  const [feedbacks, setFeedbacks] = useState([]);
  const [dislikeFeedbacks, setDislikeFeedbacks] = useState([]);
  const [users, setUsers] = useState([]);
  const [projects, setProjects] = useState([]);
  const [questions, setQuestions] = useState([]);
  const [loadingFeedback, setLoadingFeedback] = useState(false);
  const [loadingDislike, setLoadingDislike] = useState(false);
  const [loadingQuestions, setLoadingQuestions] = useState(false);
  const [filterText, setFilterText] = useState('');
  const [likeDislikeFilter, setLikeDislikeFilter] = useState('all');
  const [fromDate, setFromDate] = useState(() => new Date());
  const [toDate, setToDate] = useState(() => {
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    return tomorrow;
  });
  const [questionFromDate, setQuestionFromDate] = useState(() => new Date());
  const [questionToDate, setQuestionToDate] = useState(() => {
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    return tomorrow;
  });
  const [reportType, setReportType] = useState("daily");
  const [summaries, setSummaries] = useState([]);
  const [loadingSummaries, setLoadingSummaries] = useState(false);
  const [summaryFromDate, setSummaryFromDate] = useState(() => new Date());
  const [summaryToDate, setSummaryToDate] = useState(() => {
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    return tomorrow;
  });
  const [selectedProjects, setSelectedProjects] = useState([]);
  const [selectedUsers, setSelectedUsers] = useState([]);
  const [selectedStatuses, setSelectedStatuses] = useState([]);
  const [windowWidth, setWindowWidth] = useState(window.innerWidth);
  const [expandedRowId, setExpandedRowId] = useState(null);

  // Title Case helper
  const toTitleCase = (str) => {
    if (!str) return '';
    return str.toLowerCase().split(' ').map(word => {
      return word.charAt(0).toUpperCase() + word.slice(1);
    }).join(' ');
  };

  // Fetch feedback data
  const fetchFeedbacks = async () => {
    setLoadingFeedback(true);
    try {
      const params = new URLSearchParams({
        user_id: getUserId(),
        role_id: getRoleId()
      });
      if (fromDate) params.append('from_date', fromDate.toISOString().split('T')[0]);
      if (toDate) params.append('to_date', toDate.toISOString().split('T')[0]);

      const response = await api.get(`/feedback-reports?${params.toString()}`);
      setFeedbacks(response.data.feedbacks);
    } catch (error) {
      console.error('Error fetching feedbacks:', error);
      toast.error('Failed to load feedback data');
    } finally {
      setLoadingFeedback(false);
    }
  };

  // Fetch dislike feedback data
  const fetchDislikeFeedbacks = async () => {
    setLoadingDislike(true);
    try {
      const params = new URLSearchParams({
        user_id: getUserId(),
        role_id: getRoleId(),
        only_disliked: 'true'
      });
      if (fromDate) params.append('from_date', fromDate.toISOString().split('T')[0]);
      if (toDate) params.append('to_date', toDate.toISOString().split('T')[0]);

      const response = await api.get(`/feedback-reports?${params.toString()}`);
      setDislikeFeedbacks(response.data.feedbacks);
    } catch (error) {
      console.error('Error fetching dislike feedbacks:', error);
      toast.error('Failed to load dislike feedback data');
    } finally {
      setLoadingDislike(false);
    }
  };

  // Fetch users
  const fetchUsers = async () => {
    try {
      const response = await api.get('/auth/users');
      setUsers(response.data.users || []);
    } catch (error) {
      console.error('Error fetching users:', error);
    }
  };

  // Fetch projects
  const fetchProjects = async () => {
    try {
      const response = await api.get('/projects');
      setProjects(response.data.projects || response.data);
    } catch (error) {
      console.error('Error fetching projects:', error);
      setProjects([]);
    }
  };

  // Update feedback
  const updateFeedback = async (feedbackId, updates) => {
    try {
      await api.put(`/feedback/${feedbackId}`, updates);
      // Refresh the data
      if (activeTab === "dislike") {
        fetchDislikeFeedbacks();
      } else if (activeTab === "feedback") {
        fetchFeedbacks();
      }
      toast.success('Feedback updated successfully');
    } catch (error) {
      console.error('Error updating feedback:', error);
      toast.error('Failed to update feedback');
    }
  };

  // Fetch questions data
  const fetchQuestions = async () => {
    setLoadingQuestions(true);
    try {
      const params = new URLSearchParams();
      if (questionFromDate) params.append('from_date', questionFromDate.toISOString().split('T')[0]);
      if (questionToDate) params.append('to_date', questionToDate.toISOString().split('T')[0]);

      const response = await api.get(`/reports/questions?${params.toString()}`);
      setQuestions(response.data.questions);
    } catch (error) {
      console.error('Error fetching questions:', error);
      toast.error('Failed to load questions data');
    } finally {
      setLoadingQuestions(false);
    }
  };

  // Fetch summary reports
  const fetchSummaries = async () => {
    setLoadingSummaries(true);
    try {
      const params = new URLSearchParams({
        user_id: getUserId(),
        role_id: getRoleId(),
        report_type: reportType
      });
      if (reportType === "daily") {
        params.append('from_date', summaryFromDate.toISOString().split('T')[0]);
        params.append('to_date', summaryToDate.toISOString().split('T')[0]);
      } else {
        params.append('from_date', summaryFromDate.toISOString().split('T')[0]);
        params.append('to_date', summaryToDate.toISOString().split('T')[0]);
      }

      const response = await api.get(`/summary-reports?${params.toString()}`);
      setSummaries(response.data.reports);
    } catch (error) {
      console.error('Error fetching summary reports:', error);
      toast.error('Failed to load summary reports');
    } finally {
      setLoadingSummaries(false);
    }
  };

  // Load data when component mounts or dates change
  useEffect(() => {
    if (activeTab === "feedback") {
      fetchFeedbacks();
    }
  }, [fromDate, toDate, activeTab]);

  useEffect(() => {
    if (activeTab === "dislike") {
      fetchDislikeFeedbacks();
    }
  }, [fromDate, toDate, activeTab]);

  useEffect(() => {
    if (activeTab === "questions") {
      fetchQuestions();
    }
  }, [questionFromDate, questionToDate, activeTab]);

  useEffect(() => {
    if (activeTab === "summary") {
      fetchSummaries();
    }
  }, [summaryFromDate, summaryToDate, activeTab, reportType]);

  useEffect(() => {
    fetchUsers();
    fetchProjects();
  }, []);

  // Handle window resize for responsive columns
  useEffect(() => {
    const handleResize = () => setWindowWidth(window.innerWidth);
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  const CustomRow = (props) => {
    const { row } = props;
    const isExpanded = row.id === expandedRowId;
    const rowRef = useRef(null);

    useEffect(() => {
      if (isExpanded && rowRef.current) {
        // Scroll to center the expanded row for better visibility
        setTimeout(() => {
          rowRef.current.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }, 150);
      }
    }, [isExpanded]);

    return (
      <Box ref={rowRef} sx={{ display: 'flex', flexDirection: 'column', width: '100%' }}>
        <GridRow {...props} />
        {isExpanded && (
          <Box sx={{
            p: 3,
            pr: 2,
            bgcolor: theme === 'dark' ? 'rgba(255,255,255,0.03)' : 'rgba(0,0,0,0.02)',
            borderBottom: `1px solid ${themeStyles.border}`,
            width: 'calc(100% - 16px)',
            maxHeight: '400px',
            overflowY: 'auto',
            overflowX: 'hidden',
            animation: 'fadeIn 0.3s ease',
            mr: 2,
            '&::-webkit-scrollbar': {
              width: '6px',
            },
            '&::-webkit-scrollbar-track': {
              background: theme === 'dark' ? 'rgba(255,255,255,0.05)' : 'rgba(0,0,0,0.05)',
              borderRadius: '3px',
            },
            '&::-webkit-scrollbar-thumb': {
              background: theme === 'dark' ? 'rgba(255,255,255,0.2)' : 'rgba(0,0,0,0.2)',
              borderRadius: '3px',
            },
            '&::-webkit-scrollbar-thumb:hover': {
              background: theme === 'dark' ? 'rgba(255,255,255,0.3)' : 'rgba(0,0,0,0.3)',
            },
          }}>
            <Box sx={{
              color: themeStyles.color,
              fontSize: '0.95rem',
              lineHeight: 1.6,
              '& p': { margin: '0 0 16px 0' },
              '& p:last-child': { margin: 0 },
              '& ul, & ol': { paddingLeft: '24px', marginBottom: '16px' },
              '& code': { bgcolor: themeStyles.hoverBg, px: 0.8, py: 0.2, borderRadius: 1, fontFamily: 'monospace', fontSize: '0.85em' },
              '& pre': { bgcolor: themeStyles.inputBg, p: 2, borderRadius: 2, overflow: 'auto', mb: 2 }
            }}>
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {(row.dislike_reason ? `**Dislike Reason:** ${row.dislike_reason}\n\n---\n\n` : '') + (row.answer || row.question_answer || 'No detailed content available')}
              </ReactMarkdown>
            </Box>
          </Box>
        )}
      </Box>
    );
  };

  // Toggle row expansion
  const handleRowClick = (params) => {
    setExpandedRowId(prev => (prev === params.id ? null : params.id));
  };

  const getRowHeight = (params) => {
    return params.id === expandedRowId ? 'auto' : 80;
  };

  // Get responsive columns based on screen size
  const getResponsiveColumns = (baseColumns) => {
    let filteredColumns = baseColumns;

    if (windowWidth < 768) {
      // Mobile: Show only essential columns and adjust widths
      filteredColumns = baseColumns.filter(col =>
        ['Project Name', 'User Name', 'Username', 'Status', 'Like'].includes(col.name) ||
        col.name?.includes('Question') ||
        col.name?.includes('Answer')
      ).map(col => ({
        ...col,
        width: col.name?.includes('Question') || col.name?.includes('Answer') ? '200px' : '120px'
      }));
    } else if (windowWidth < 1024) {
      // Tablet: Hide some less critical columns and adjust widths
      filteredColumns = baseColumns.filter(col =>
        !['Created At', 'DateTime'].includes(col.name)
      ).map(col => ({
        ...col,
        width: typeof col.width === 'string' && col.width.includes('px') ?
          `${Math.max(parseInt(col.width) * 0.8, 100)}px` : col.width
      }));
    } else {
      // Desktop: Show all columns with optimized widths
      filteredColumns = baseColumns.map(col => ({
        ...col,
        width: col.width === 'auto' ? 'auto' :
          typeof col.width === 'string' && col.width.includes('px') ?
            `${Math.min(parseInt(col.width) * 1.2, 300)}px` : col.width
      }));
    }

    return filteredColumns;
  };

  return (
    <div style={{
      background: themeStyles.cardBg,
      borderRadius: "1.5rem",
      boxShadow: "0 2px 8px rgba(0,0,0,0.15)",
      padding: "2rem",
      height: "100%",
      display: "flex",
      flexDirection: "column"
    }}>
      {/* Tab Navigation */}
      <div style={{
        display: "flex",
        gap: "0.5rem",
        marginBottom: "2rem",
        padding: "0.5rem",
        background: themeStyles.cardBg,
        borderRadius: "12px",
        border: `1px solid ${themeStyles.border}`,
        boxShadow: `0 2px 8px ${themeStyles.shadow}`
      }}>
        <button
          onClick={() => setActiveTab("feedback")}
          style={{
            background: activeTab === "feedback" ? themeStyles.inputBg : "transparent",
            color: themeStyles.color,
            border: "none",
            borderRadius: "0px",
            padding: "10px 20px",
            fontSize: "0.9rem",
            fontFamily: themeStyles.fontFamily || 'inherit',
            fontWeight: "normal",
            cursor: "pointer",
            transition: "all 0.2s ease",
            flex: 1,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "8px"
          }}
          onMouseEnter={(e) => {
            if (activeTab !== "feedback") {
              e.currentTarget.style.background = themeStyles.hoverBg;
              e.currentTarget.style.transform = "translateY(-1px)";
            }
          }}
          onMouseLeave={(e) => {
            if (activeTab !== "feedback") {
              e.currentTarget.style.background = "transparent";
              e.currentTarget.style.transform = "translateY(0)";
            }
          }}
        >
          Feedback Reports
        </button>
        <button
          onClick={() => setActiveTab("questions")}
          style={{
            background: activeTab === "questions" ? themeStyles.inputBg : "transparent",
            color: themeStyles.color,
            border: "none",
            borderRadius: "0px",
            padding: "10px 20px",
            fontSize: "0.9rem",
            fontFamily: themeStyles.fontFamily || 'inherit',
            fontWeight: "normal",
            cursor: "pointer",
            transition: "all 0.2s ease",
            flex: 1,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "8px"
          }}
          onMouseEnter={(e) => {
            if (activeTab !== "questions") {
              e.currentTarget.style.background = themeStyles.hoverBg;
              e.currentTarget.style.transform = "translateY(-1px)";
            }
          }}
          onMouseLeave={(e) => {
            if (activeTab !== "questions") {
              e.currentTarget.style.background = "transparent";
              e.currentTarget.style.transform = "translateY(0)";
            }
          }}
        >
          Questions Report
        </button>
        {getRoleId() !== 2 && (
          <button
            onClick={() => setActiveTab("dislike")}
            style={{
              background: activeTab === "dislike" ? themeStyles.inputBg : "transparent",
              color: themeStyles.color,
              border: "none",
              borderRadius: "0px",
              padding: "10px 20px",
              fontSize: "0.9rem",
              fontFamily: themeStyles.fontFamily || 'inherit',
              fontWeight: "normal",
              cursor: "pointer",
              transition: "all 0.2s ease",
              flex: 1,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              gap: "8px"
            }}
            onMouseEnter={(e) => {
              if (activeTab !== "dislike") {
                e.currentTarget.style.background = themeStyles.hoverBg;
                e.currentTarget.style.transform = "translateY(-1px)";
              }
            }}
            onMouseLeave={(e) => {
              if (activeTab !== "dislike") {
                e.currentTarget.style.background = "transparent";
                e.currentTarget.style.transform = "translateY(0)";
              }
            }}
          >
            Dislike Report
          </button>
        )}
        <button
          onClick={() => setActiveTab("summary")}
          style={{
            background: activeTab === "summary" ? themeStyles.inputBg : "transparent",
            color: themeStyles.color,
            border: "none",
            borderRadius: "0px",
            padding: "10px 20px",
            fontSize: "0.9rem",
            fontFamily: themeStyles.fontFamily || 'inherit',
            fontWeight: "normal",
            cursor: "pointer",
            transition: "all 0.2s ease",
            flex: 1,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "8px"
          }}
          onMouseEnter={(e) => {
            if (activeTab !== "summary") {
              e.currentTarget.style.background = themeStyles.hoverBg;
              e.currentTarget.style.transform = "translateY(-1px)";
            }
          }}
          onMouseLeave={(e) => {
            if (activeTab !== "summary") {
              e.currentTarget.style.background = "transparent";
              e.currentTarget.style.transform = "translateY(0)";
            }
          }}
        >
          Summary Report
        </button>
      </div>

      {/* Detailed Data Content */}
      <>
        {/* Feedback Reports Tab */}
        {activeTab === "feedback" && (
          <div style={{ flex: 1, display: "flex", flexDirection: "column" }}>
            {/* Filter Controls */}
            <div style={{ display: 'flex', gap: '1rem', marginBottom: '1rem', alignItems: 'center', flexWrap: 'wrap' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <label style={{ color: themeStyles.color, fontSize: '14px' }}>Filter by:</label>
                <select
                  value={likeDislikeFilter}
                  onChange={(e) => setLikeDislikeFilter(e.target.value)}
                  style={{
                    padding: '6px 12px',
                    border: '1px solid #ccc',
                    borderRadius: '4px',
                    backgroundColor: themeStyles.inputBackground || themeStyles.cardBg,
                    color: themeStyles.color,
                    fontFamily: themeStyles.fontFamily || 'inherit',
                    fontSize: themeStyles.fontSize || '14px',
                  }}
                >
                  <option value="all">All Feedback</option>
                  <option value="liked">Liked Only</option>
                  <option value="disliked">Disliked Only</option>
                </select>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <label style={{ color: themeStyles.color, fontSize: '14px' }}>From:</label>
                <div style={{ position: 'relative' }}>
                  <DatePicker
                    selected={fromDate}
                    onChange={(date) => {
                      setFromDate(date);
                      // Ensure toDate is not before fromDate
                      if (toDate && date > toDate) {
                        setToDate(date);
                      }
                    }}
                    dateFormat="dd-MMM-yyyy"
                    placeholderText="dd-MMM-yyyy"
                    className="custom-datepicker"
                    style={{
                      padding: '6px 12px',
                      border: '1px solid #ccc',
                      borderRadius: '4px',
                      backgroundColor: themeStyles.inputBackground || themeStyles.cardBg,
                      color: themeStyles.color,
                      fontFamily: themeStyles.fontFamily || 'inherit',
                      fontSize: themeStyles.fontSize || '14px',
                      width: '120px',
                    }}
                  />
                </div>
                <label style={{ color: themeStyles.color, fontSize: '14px' }}>To:</label>
                <div style={{ position: 'relative' }}>
                  <DatePicker
                    selected={toDate}
                    onChange={(date) => setToDate(date)}
                    dateFormat="dd-MMM-yyyy"
                    placeholderText="dd-MMM-yyyy"
                    minDate={fromDate}
                    className="custom-datepicker"
                    style={{
                      padding: '6px 12px',
                      border: '1px solid #ccc',
                      borderRadius: '4px',
                      backgroundColor: themeStyles.inputBackground || themeStyles.cardBg,
                      color: themeStyles.color,
                      fontFamily: themeStyles.fontFamily || 'inherit',
                      fontSize: themeStyles.fontSize || '14px',
                      width: '120px',
                    }}
                  />
                </div>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <label style={{ color: themeStyles.color, fontSize: '14px' }}>Search:</label>
                <input
                  type="text"
                  placeholder="Search feedbacks..."
                  value={filterText}
                  onChange={(e) => setFilterText(e.target.value)}
                  style={{
                    padding: '6px 12px',
                    border: '1px solid #ccc',
                    borderRadius: '4px',
                    backgroundColor: themeStyles.inputBackground || themeStyles.cardBg,
                    color: themeStyles.color,
                    fontFamily: themeStyles.fontFamily || 'inherit',
                    fontSize: themeStyles.fontSize || '14px',
                    width: '450px',
                  }}
                />
              </div>
            </div>

            {/* Advanced Filters */}
            <div style={{ display: 'flex', gap: '1rem', marginBottom: '1rem', alignItems: 'center', flexWrap: 'wrap' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', minWidth: '200px' }}>
                <label style={{ color: themeStyles.color, fontSize: '14px', whiteSpace: 'nowrap' }}>Status:</label>
                <MultiSelect
                  options={[
                    { id: 'open', name: 'Open' },
                    { id: 'in_progress', name: 'In Progress' },
                    { id: 'closed', name: 'Closed' },
                    { id: 'pending', name: 'Pending' }
                  ]}
                  value={selectedStatuses}
                  onChange={setSelectedStatuses}
                  placeholder="All Statuses"
                  labelKey="name"
                  valueKey="id"
                  themeStyles={themeStyles}
                />
              </div>
            </div>

            {/* Content Area */}
            <div style={{ flex: 1, display: "flex", flexDirection: "column" }}>
              {loadingFeedback ? (
                <div style={{
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  justifyContent: "center",
                  padding: "3rem",
                  gap: "1rem"
                }}>
                  <div style={{
                    width: "48px",
                    height: "48px",
                    border: "4px solid #e5e7eb",
                    borderTop: "4px solid #667eea",
                    borderRadius: "50%",
                    animation: "spin 1s linear infinite"
                  }}></div>
                  <p style={{
                    color: themeStyles.color,
                    fontSize: "1.125rem",
                    fontWeight: "500",
                    margin: 0
                  }}>
                    Loading feedback reports...
                  </p>
                </div>
              ) : (
                <div style={{
                  flex: 1,
                  background: theme === 'light' ? 'white' : '#111827',
                  borderRadius: '12px',
                  overflow: 'hidden',
                  boxShadow: '0 2px 8px rgba(0,0,0,0.1)'
                }}>
                  <ThemeProvider theme={muiTheme}>
                    <DataGrid
                      rows={(() => {
                        const filteredData = feedbacks.filter(item => {
                          // Apply like/dislike filter
                          const matchesLikeDislike = likeDislikeFilter === 'all' ||
                            (likeDislikeFilter === 'liked' && item.liked) ||
                            (likeDislikeFilter === 'disliked' && item.disliked);

                          // Apply text search filter (only on username, project name, and dislike reason)
                          const matchesSearch = filterText === '' ||
                            (item.project_name || '').toLowerCase().includes(filterText.toLowerCase()) ||
                            (item.user_name || '').toLowerCase().includes(filterText.toLowerCase()) ||
                            (item.dislike_reason || '').toLowerCase().includes(filterText.toLowerCase());

                          // Apply status filter
                          const matchesStatus = selectedStatuses.length === 0 ||
                            selectedStatuses.includes(item.status);

                          return matchesLikeDislike && matchesSearch && matchesStatus;
                        });
                        console.log(`Feedback API row count: ${filteredData.length}`);
                        return filteredData.map((item, index) => ({ ...item, id: item.feedback_id || index }));
                      })()}
                      columns={[
                        {
                          field: 'expander',
                          headerName: '',
                          width: 50,
                          sortable: false,
                          disableColumnMenu: true,
                          renderCell: (params) => (
                            <IconButton
                              size="small"
                              onClick={(e) => {
                                e.stopPropagation();
                                handleRowClick(params);
                              }}
                              sx={{ color: themeStyles.accent || '#007bff' }}
                            >
                              {expandedRowId === params.id ? <KeyboardArrowUpIcon /> : <KeyboardArrowDownIcon />}
                            </IconButton>
                          )
                        },
                        {
                          field: 'project_name',
                          headerName: 'Project Name',
                          width: 200,
                          renderCell: (params) => (
                            <Box sx={{ py: 1.5, display: 'flex', flexDirection: 'column', height: '100%', justifyContent: 'center' }}>
                              <Typography variant="body2" fontWeight="600" sx={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', color: themeStyles.color }}>
                                {params.value}
                              </Typography>
                              <Typography variant="caption" sx={{ color: themeStyles.secondaryColor || 'text.secondary', fontSize: '11px', mt: 0.5 }}>
                                {formatDate(params.row.created_at)}
                              </Typography>
                            </Box>
                          ),
                        },
                        {
                          field: 'user_name',
                          headerName: 'User',
                          width: 130,
                          renderCell: (params) => (
                            <Typography variant="body2" sx={{ color: themeStyles.color }}>{params.value}</Typography>
                          )
                        },
                        {
                          field: 'question',
                          headerName: 'Question',
                          width: 250,
                          renderCell: (params) => (
                            <Box sx={{
                              py: 1,
                              whiteSpace: 'nowrap',
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              color: themeStyles.color,
                              fontWeight: '500'
                            }}>
                              {toTitleCase(params.value)}
                            </Box>
                          )
                        },
                        {
                          field: 'answer',
                          headerName: 'Answer',
                          flex: 1,
                          minWidth: 300,
                          renderCell: (params) => (
                            <Typography variant="body2" sx={{
                              color: themeStyles.secondaryColor || 'text.secondary',
                              whiteSpace: 'nowrap',
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              maxWidth: '100%',
                              py: 1
                            }}>
                              {params.value ? params.value : 'No answer'}
                            </Typography>
                          )
                        },
                        {
                          field: 'liked',
                          headerName: 'Rating',
                          width: 100,
                          renderCell: (params) => (
                            <Box sx={{ display: 'flex', gap: 1 }}>
                              {params.row.liked && <span title="Liked text">👍</span>}
                              {params.row.disliked && <span title="Disliked text">👎</span>}
                              {!params.row.liked && !params.row.disliked && <Typography variant="caption" sx={{ color: themeStyles.muted }}>-</Typography>}
                            </Box>
                          ),
                        }
                      ]}
                      pagination
                      initialState={{
                        pagination: {
                          paginationModel: { pageSize: 10 },
                        },
                      }}
                      pageSizeOptions={[10, 25, 50]}
                      onRowClick={handleRowClick}
                      getRowHeight={getRowHeight}
                      autoHeight={false}
                      slots={{
                        row: CustomRow,
                        toolbar: GridToolbar,
                      }}
                      sx={{
                        height: '70vh',
                        border: 'none',
                        '& .MuiDataGrid-cell': {
                          borderBottom: `1px solid ${themeStyles.border}`,
                          display: 'flex',
                          alignItems: 'center',
                          px: 2,
                          color: themeStyles.color
                        },
                        '& .MuiDataGrid-cell:focus, & .MuiDataGrid-cell:focus-within': {
                          outline: 'none !important',
                        },
                        '& .MuiDataGrid-columnHeaders': {
                          borderBottom: `2px solid ${themeStyles.border}`,
                          color: themeStyles.color,
                          fontWeight: '700',
                          fontSize: '0.8rem',
                          textTransform: 'uppercase',
                          letterSpacing: '0.05em'
                        },
                        '& .MuiDataGrid-row': {
                          cursor: 'pointer',
                          transition: 'all 0.2s ease',
                          borderLeft: '4px solid transparent',
                        },
                        '& .MuiDataGrid-row:hover': {
                          backgroundColor: themeStyles.hoverBg,
                          borderLeft: `4px solid ${themeStyles.accent || '#007bff'}`,
                        },
                        '& .MuiDataGrid-row.Mui-selected': {
                          backgroundColor: `${themeStyles.hoverBg} !important`,
                        },
                        '& .MuiDataGrid-footerContainer': {
                          borderTop: `1px solid ${themeStyles.border}`,
                        }
                      }}
                    />
                  </ThemeProvider>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Dislike Reports Tab */}
        {activeTab === "dislike" && (
          <div style={{ flex: 1, display: "flex", flexDirection: "column" }}>
            {/* Filters */}
            <div style={{ display: 'flex', gap: '1rem', marginBottom: '1rem', alignItems: 'center', flexWrap: 'wrap' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <label style={{ color: themeStyles.color, fontSize: '14px' }}>From:</label>
                <div style={{ position: 'relative' }}>
                  <DatePicker
                    selected={fromDate}
                    onChange={(date) => setFromDate(date)}
                    dateFormat="dd-MMM-yyyy"
                    placeholderText="dd-MMM-yyyy"
                    className="custom-datepicker"
                    style={{
                      padding: '6px 12px',
                      border: '1px solid #ccc',
                      borderRadius: '4px',
                      backgroundColor: themeStyles.inputBackground || themeStyles.cardBg,
                      color: themeStyles.color,
                      fontFamily: themeStyles.fontFamily || 'inherit',
                      fontSize: themeStyles.fontSize || '14px',
                      width: '120px',
                    }}
                  />
                </div>
                <label style={{ color: themeStyles.color, fontSize: '14px' }}>To:</label>
                <div style={{ position: 'relative' }}>
                  <DatePicker
                    selected={toDate}
                    onChange={(date) => setToDate(date)}
                    dateFormat="dd-MMM-yyyy"
                    placeholderText="dd-MMM-yyyy"
                    minDate={fromDate}
                    className="custom-datepicker"
                    style={{
                      padding: '6px 12px',
                      border: '1px solid #ccc',
                      borderRadius: '4px',
                      backgroundColor: themeStyles.inputBackground || themeStyles.cardBg,
                      color: themeStyles.color,
                      fontFamily: themeStyles.fontFamily || 'inherit',
                      fontSize: themeStyles.fontSize || '14px',
                      width: '120px',
                    }}
                  />
                </div>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <label style={{ color: themeStyles.color, fontSize: '14px' }}>Search:</label>
                <input
                  type="text"
                  placeholder="Search dislikes..."
                  value={filterText}
                  onChange={(e) => setFilterText(e.target.value)}
                  style={{
                    padding: '6px 12px',
                    border: '1px solid #ccc',
                    borderRadius: '4px',
                    backgroundColor: themeStyles.inputBackground || themeStyles.cardBg,
                    color: themeStyles.color,
                    fontFamily: themeStyles.fontFamily || 'inherit',
                    fontSize: themeStyles.fontSize || '14px',
                    width: '450px',
                  }}
                />
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', minWidth: '200px' }}>
                <label style={{ color: themeStyles.color, fontSize: '14px', whiteSpace: 'nowrap' }}>Status:</label>
                <MultiSelect
                  options={[
                    { id: 'open', name: 'Open' },
                    { id: 'in_progress', name: 'In Progress' },
                    { id: 'closed', name: 'Closed' },
                    { id: 'pending', name: 'Pending' }
                  ]}
                  value={selectedStatuses}
                  onChange={setSelectedStatuses}
                  placeholder="All Statuses"
                  labelKey="name"
                  valueKey="id"
                  themeStyles={themeStyles}
                />
              </div>
            </div>

            {/* Content Area */}
            <div style={{ flex: 1, display: "flex", flexDirection: "column" }}>
              {loadingDislike ? (
                <div style={{
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  justifyContent: "center",
                  padding: "3rem",
                  gap: "1rem"
                }}>
                  <div style={{
                    width: "48px",
                    height: "48px",
                    border: "4px solid #e5e7eb",
                    borderTop: "4px solid #667eea",
                    borderRadius: "50%",
                    animation: "spin 1s linear infinite"
                  }}></div>
                  <p style={{
                    color: themeStyles.color,
                    fontSize: "1.125rem",
                    fontWeight: "500",
                    margin: 0
                  }}>
                    Loading dislike reports...
                  </p>
                </div>
              ) : (
                <div style={{
                  flex: 1,
                  background: theme === 'light' ? 'white' : '#111827',
                  borderRadius: '12px',
                  overflow: 'hidden',
                  boxShadow: '0 2px 8px rgba(0,0,0,0.1)'
                }}>
                  <ThemeProvider theme={muiTheme}>
                    <DataGrid
                      rows={dislikeFeedbacks.filter(item => {
                        const matchesSearch = filterText === '' ||
                          item.project_name?.toLowerCase().includes(filterText.toLowerCase()) ||
                          item.user_name?.toLowerCase().includes(filterText.toLowerCase()) ||
                          item.question?.toLowerCase().includes(filterText.toLowerCase()) ||
                          item.dislike_reason?.toLowerCase().includes(filterText.toLowerCase());

                        const matchesStatus = selectedStatuses.length === 0 ||
                          selectedStatuses.includes(item.status);

                        return matchesSearch && matchesStatus;
                      }).map((item, index) => ({ ...item, id: item.feedback_id || index }))}
                      columns={[
                        {
                          field: 'expander',
                          headerName: '',
                          width: 50,
                          sortable: false,
                          disableColumnMenu: true,
                          renderCell: (params) => (
                            <IconButton
                              size="small"
                              onClick={(e) => {
                                e.stopPropagation();
                                handleRowClick(params);
                              }}
                              sx={{ color: themeStyles.error || '#ef4444' }}
                            >
                              {expandedRowId === params.id ? <KeyboardArrowUpIcon /> : <KeyboardArrowDownIcon />}
                            </IconButton>
                          )
                        },
                        {
                          field: 'project_name',
                          headerName: 'Project Name',
                          width: 200,
                          renderCell: (params) => (
                            <Box sx={{ py: 1.5, display: 'flex', flexDirection: 'column', height: '100%', justifyContent: 'center' }}>
                              <Typography variant="body2" fontWeight="600" sx={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', color: themeStyles.color }}>
                                {params.value}
                              </Typography>
                              <Typography variant="caption" sx={{ color: themeStyles.secondaryColor || 'text.secondary', fontSize: '11px', mt: 0.5 }}>
                                {formatDate(params.row.created_at)}
                              </Typography>
                            </Box>
                          )
                        },
                        {
                          field: 'user_name',
                          headerName: 'User',
                          width: 120,
                          renderCell: (params) => (
                            <Typography variant="body2" sx={{ color: themeStyles.color }}>{params.value}</Typography>
                          )
                        },
                        {
                          field: 'question',
                          headerName: 'Question',
                          width: 250,
                          renderCell: (params) => (
                            <Box sx={{
                              py: 1,
                              whiteSpace: 'nowrap',
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              color: themeStyles.color,
                              fontWeight: '500'
                            }}>
                              {toTitleCase(params.value)}
                            </Box>
                          )
                        },
                        {
                          field: 'dislike_reason',
                          headerName: 'Dislike Reason',
                          width: 200,
                          renderCell: (params) => (
                            <Typography variant="body2" sx={{
                              color: themeStyles.error || '#ef4444',
                              whiteSpace: 'nowrap',
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              maxWidth: '100%'
                            }}>
                              {params.value || ''}
                            </Typography>
                          )
                        },
                        {
                          field: 'answer',
                          headerName: 'Answer',
                          flex: 1,
                          minWidth: 300,
                          renderCell: (params) => (
                            <Typography variant="body2" sx={{
                              color: themeStyles.secondaryColor || 'text.secondary',
                              whiteSpace: 'nowrap',
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              maxWidth: '100%',
                              py: 1
                            }}>
                              {params.value ? params.value : 'No answer'}
                            </Typography>
                          )
                        },
                        {
                          field: 'status',
                          headerName: 'Status',
                          width: 140,
                          renderCell: (params) => {
                            const status = params.value || 'open';
                            const statusConfig = {
                              open: { color: '#ef4444', bgColor: '#fee2e2', label: 'Open' },
                              closed: { color: '#10b981', bgColor: '#d1fae5', label: 'Closed' }
                            };
                            const config = statusConfig[status] || statusConfig.open;

                            return (
                              <Box display="flex" alignItems="center" gap={1}>
                                <select
                                  value={status}
                                  onChange={(e) => updateFeedback(params.row.feedback_id, { status: e.target.value })}
                                  style={{
                                    padding: '4px 8px',
                                    border: `1px solid ${themeStyles.border}`,
                                    borderRadius: '6px',
                                    backgroundColor: themeStyles.inputBg,
                                    color: themeStyles.color,
                                    fontSize: '12px',
                                    cursor: 'pointer',
                                    outline: 'none'
                                  }}
                                >
                                  <option value="open">Open</option>
                                  <option value="closed">Closed</option>
                                </select>
                              </Box>
                            );
                          },
                        }
                      ]}
                      pagination
                      initialState={{
                        pagination: {
                          paginationModel: { pageSize: 10 },
                        },
                      }}
                      pageSizeOptions={[10, 25, 50]}
                      onRowClick={handleRowClick}
                      getRowHeight={getRowHeight}
                      autoHeight={false}
                      slots={{
                        row: CustomRow,
                        toolbar: GridToolbar,
                      }}
                      sx={{
                        height: '70vh',
                        border: 'none',
                        '& .MuiDataGrid-cell': {
                          borderBottom: `1px solid ${themeStyles.border}`,
                          display: 'flex',
                          alignItems: 'center',
                          px: 2,
                          color: themeStyles.color
                        },
                        '& .MuiDataGrid-cell:focus, & .MuiDataGrid-cell:focus-within': {
                          outline: 'none !important',
                        },
                        '& .MuiDataGrid-columnHeaders': {
                          backgroundColor: themeStyles.inputBg,
                          borderBottom: `2px solid ${themeStyles.border}`,
                          color: themeStyles.color,
                          fontWeight: '700',
                          fontSize: '0.8rem',
                          textTransform: 'uppercase',
                          letterSpacing: '0.05em'
                        },
                        '& .MuiDataGrid-row': {
                          cursor: 'pointer',
                          transition: 'all 0.2s ease',
                          borderLeft: '4px solid transparent',
                        },
                        '& .MuiDataGrid-row:hover': {
                          backgroundColor: themeStyles.hoverBg,
                          borderLeft: `4px solid ${themeStyles.error || '#ef4444'}`,
                        },
                        '& .MuiDataGrid-row.Mui-selected': {
                          backgroundColor: `${themeStyles.hoverBg} !important`,
                        },
                        '& .MuiDataGrid-footerContainer': {
                          borderTop: `1px solid ${themeStyles.border}`,
                        }
                      }}
                    />
                  </ThemeProvider>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Questions Report Tab */}
        {activeTab === "questions" && (
          <div style={{ flex: 1, display: "flex", flexDirection: "column" }}>
            {/* Date Filter Controls */}
            <div style={{ display: 'flex', gap: '1rem', marginBottom: '1rem', alignItems: 'center', flexWrap: 'wrap' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <label style={{ color: themeStyles.color, fontSize: '14px' }}>From:</label>
                <div style={{ position: 'relative' }}>
                  <DatePicker
                    selected={questionFromDate}
                    onChange={(date) => {
                      setQuestionFromDate(date);
                      // Ensure toDate is not before fromDate
                      if (questionToDate && date > questionToDate) {
                        setQuestionToDate(date);
                      }
                    }}
                    dateFormat="dd-MMM-yyyy"
                    placeholderText="dd-MMM-yyyy"
                    className="custom-datepicker"
                    style={{
                      padding: '6px 12px',
                      border: '1px solid #ccc',
                      borderRadius: '4px',
                      backgroundColor: themeStyles.inputBackground || themeStyles.cardBg,
                      color: themeStyles.color,
                      fontFamily: themeStyles.fontFamily || 'inherit',
                      fontSize: themeStyles.fontSize || '14px',
                      width: '120px',
                    }}
                  />
                </div>
                <label style={{ color: themeStyles.color, fontSize: '14px' }}>To:</label>
                <div style={{ position: 'relative' }}>
                  <DatePicker
                    selected={questionToDate}
                    onChange={(date) => setQuestionToDate(date)}
                    dateFormat="dd-MMM-yyyy"
                    placeholderText="dd-MMM-yyyy"
                    minDate={questionFromDate}
                    className="custom-datepicker"
                    style={{
                      padding: '6px 12px',
                      border: '1px solid #ccc',
                      borderRadius: '4px',
                      backgroundColor: themeStyles.inputBackground || themeStyles.cardBg,
                      color: themeStyles.color,
                      fontFamily: themeStyles.fontFamily || 'inherit',
                      fontSize: themeStyles.fontSize || '14px',
                      width: '120px',
                    }}
                  />
                </div>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <label style={{ color: themeStyles.color, fontSize: '14px' }}>Search:</label>
                <input
                  type="text"
                  placeholder="Search questions..."
                  value={filterText}
                  onChange={(e) => setFilterText(e.target.value)}
                  style={{
                    padding: '6px 12px',
                    border: '1px solid #ccc',
                    borderRadius: '4px',
                    backgroundColor: themeStyles.inputBackground || themeStyles.cardBg,
                    color: themeStyles.color,
                    fontFamily: themeStyles.fontFamily || 'inherit',
                    fontSize: themeStyles.fontSize || '14px',
                    width: '450px',
                  }}
                />
              </div>
            </div>

            {/* Content Area */}
            <div style={{ flex: 1, display: "flex", flexDirection: "column" }}>
              {loadingQuestions ? (
                <div style={{
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  justifyContent: "center",
                  padding: "3rem",
                  gap: "1rem"
                }}>
                  <div style={{
                    width: "48px",
                    height: "48px",
                    border: "4px solid #e5e7eb",
                    borderTop: "4px solid #667eea",
                    borderRadius: "50%",
                    animation: "spin 1s linear infinite"
                  }}></div>
                  <p style={{
                    color: themeStyles.color,
                    fontSize: "1.125rem",
                    fontWeight: "500",
                    margin: 0
                  }}>
                    Loading questions report...
                  </p>
                </div>
              ) : (
                <div style={{
                  flex: 1,
                  background: theme === 'light' ? 'white' : '#111827',
                  borderRadius: '12px',
                  overflow: 'hidden',
                  boxShadow: '0 2px 8px rgba(0,0,0,0.1)'
                }}>
                  <ThemeProvider theme={muiTheme}>
                    <DataGrid
                      rows={(questions || []).filter(item => {
                        const matchesSearch = filterText === '' ||
                          (item.username || '').toLowerCase().includes(filterText.toLowerCase()) ||
                          (item.projectname || '').toLowerCase().includes(filterText.toLowerCase()) ||
                          (item.question || '').toLowerCase().includes(filterText.toLowerCase());

                        return matchesSearch;
                      }).map((item, index) => ({ ...item, id: item.id || index }))}
                      columns={[
                        {
                          field: 'expander',
                          headerName: '',
                          width: 50,
                          sortable: false,
                          disableColumnMenu: true,
                          renderCell: (params) => (
                            <IconButton
                              size="small"
                              onClick={(e) => {
                                e.stopPropagation();
                                handleRowClick(params);
                              }}
                              sx={{ color: themeStyles.accent || '#007bff' }}
                            >
                              {expandedRowId === params.id ? <KeyboardArrowUpIcon /> : <KeyboardArrowDownIcon />}
                            </IconButton>
                          )
                        },
                        {
                          field: 'username',
                          headerName: 'User',
                          width: 160,
                          renderCell: (params) => (
                            <Box sx={{ py: 1.5, display: 'flex', flexDirection: 'column', height: '100%', justifyContent: 'center' }}>
                              <Typography variant="body2" fontWeight="600" sx={{ color: themeStyles.color }}>{params.value}</Typography>
                              <Typography variant="caption" sx={{ color: themeStyles.secondaryColor || 'text.secondary', fontSize: '11px', mt: 0.5 }}>
                                {formatDate(params.row.datetime)}
                              </Typography>
                            </Box>
                          )
                        },
                        {
                          field: 'projectname',
                          headerName: 'Project Name',
                          width: 180,
                          renderCell: (params) => (
                            <Typography variant="body2" sx={{ color: themeStyles.color }}>{params.value}</Typography>
                          )
                        },
                        {
                          field: 'question',
                          headerName: 'Question',
                          width: 250,
                          renderCell: (params) => (
                            <Box sx={{
                              py: 1,
                              whiteSpace: 'nowrap',
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              color: themeStyles.color,
                              fontWeight: '500'
                            }}>
                              {toTitleCase(params.value)}
                            </Box>
                          )
                        },
                        {
                          field: 'answer',
                          headerName: 'Answer',
                          flex: 1,
                          minWidth: 300,
                          renderCell: (params) => (
                            <Typography variant="body2" sx={{
                              color: themeStyles.secondaryColor || 'text.secondary',
                              whiteSpace: 'nowrap',
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              maxWidth: '100%',
                              py: 1
                            }}>
                              {params.value ? params.value : 'No answer'}
                            </Typography>
                          )
                        },
                        {
                          field: 'like_dislike',
                          headerName: 'Rating',
                          width: 120,
                          renderCell: (params) => {
                            if (!params.value) return <Typography variant="caption" sx={{ color: themeStyles.muted }}>-</Typography>;
                            return (
                              <Box sx={{ display: 'flex', gap: 1 }}>
                                {params.value.liked && <span>👍</span>}
                                {params.value.disliked && <span>👎</span>}
                              </Box>
                            );
                          }
                        }
                      ]}
                      pagination
                      initialState={{
                        pagination: {
                          paginationModel: { pageSize: 10 },
                        },
                      }}
                      pageSizeOptions={[10, 25, 50]}
                      onRowClick={handleRowClick}
                      getRowHeight={getRowHeight}
                      autoHeight={false}
                      slots={{
                        row: CustomRow,
                        toolbar: GridToolbar,
                      }}
                      sx={{
                        height: '70vh',
                        border: 'none',
                        '& .MuiDataGrid-cell': {
                          borderBottom: `1px solid ${themeStyles.border}`,
                          display: 'flex',
                          alignItems: 'center',
                          px: 2,
                          color: themeStyles.color
                        },
                        '& .MuiDataGrid-cell:focus, & .MuiDataGrid-cell:focus-within': {
                          outline: 'none !important',
                        },
                        '& .MuiDataGrid-columnHeaders': {
                          backgroundColor: themeStyles.inputBg,
                          borderBottom: `2px solid ${themeStyles.border}`,
                          color: themeStyles.color,
                          fontWeight: '700',
                          fontSize: '0.8rem',
                          textTransform: 'uppercase',
                          letterSpacing: '0.05em'
                        },
                        '& .MuiDataGrid-row': {
                          cursor: 'pointer',
                          transition: 'all 0.2s ease',
                          borderLeft: '4px solid transparent',
                        },
                        '& .MuiDataGrid-row:hover': {
                          backgroundColor: themeStyles.hoverBg,
                          borderLeft: `4px solid ${themeStyles.accent || '#007bff'}`,
                        },
                        '& .MuiDataGrid-row.Mui-selected': {
                          backgroundColor: `${themeStyles.hoverBg} !important`,
                        },
                        '& .MuiDataGrid-footerContainer': {
                          borderTop: `1px solid ${themeStyles.border}`,
                        }
                      }}
                    />
                  </ThemeProvider>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Summary Report Tab */}
        {activeTab === "summary" && (
          <div style={{ flex: 1, display: "flex", flexDirection: "column" }}>
            {/* Filters */}
            <div style={{ display: 'flex', gap: '1rem', marginBottom: '1rem', alignItems: 'center', flexWrap: 'wrap' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <label style={{ color: themeStyles.color, fontSize: '14px' }}>Report Type:</label>
                <select
                  value={reportType}
                  onChange={(e) => setReportType(e.target.value)}
                  style={{
                    padding: '6px 12px',
                    border: '1px solid #ccc',
                    borderRadius: '4px',
                    backgroundColor: themeStyles.inputBackground || themeStyles.cardBg,
                    color: themeStyles.color,
                    fontFamily: themeStyles.fontFamily || 'inherit',
                    fontSize: themeStyles.fontSize || '14px',
                  }}
                >
                  <option value="daily">Daily</option>
                  <option value="monthly">Monthly</option>
                </select>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <label style={{ color: themeStyles.color, fontSize: '14px' }}>From:</label>
                <div style={{ position: 'relative' }}>
                  <DatePicker
                    selected={summaryFromDate}
                    onChange={(date) => {
                      setSummaryFromDate(date);
                      if (summaryToDate && date > summaryToDate) {
                        setSummaryToDate(date);
                      }
                    }}
                    dateFormat="dd-MMM-yyyy"
                    placeholderText="dd-MMM-yyyy"
                    className="custom-datepicker"
                    style={{
                      padding: '6px 12px',
                      border: '1px solid #ccc',
                      borderRadius: '4px',
                      backgroundColor: themeStyles.inputBackground || themeStyles.cardBg,
                      color: themeStyles.color,
                      fontFamily: themeStyles.fontFamily || 'inherit',
                      fontSize: themeStyles.fontSize || '14px',
                      width: '120px',
                    }}
                  />
                </div>
                <label style={{ color: themeStyles.color, fontSize: '14px' }}>To:</label>
                <div style={{ position: 'relative' }}>
                  <DatePicker
                    selected={summaryToDate}
                    onChange={(date) => setSummaryToDate(date)}
                    dateFormat="dd-MMM-yyyy"
                    placeholderText="dd-MMM-yyyy"
                    minDate={summaryFromDate}
                    className="custom-datepicker"
                    style={{
                      padding: '6px 12px',
                      border: '1px solid #ccc',
                      borderRadius: '4px',
                      backgroundColor: themeStyles.inputBackground || themeStyles.cardBg,
                      color: themeStyles.color,
                      fontFamily: themeStyles.fontFamily || 'inherit',
                      fontSize: themeStyles.fontSize || '14px',
                      width: '120px',
                    }}
                  />
                </div>
              </div>
            </div>

            {/* Content Area */}
            <div style={{ flex: 1, display: "flex", flexDirection: "column" }}>
              {loadingSummaries ? (
                <div style={{
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  justifyContent: "center",
                  padding: "3rem",
                  gap: "1rem"
                }}>
                  <div style={{
                    width: "48px",
                    height: "48px",
                    border: "4px solid #e5e7eb",
                    borderTop: "4px solid #667eea",
                    borderRadius: "50%",
                    animation: "spin 1s linear infinite"
                  }}></div>
                  <p style={{
                    color: themeStyles.color,
                    fontSize: "1.125rem",
                    fontWeight: "500",
                    margin: 0
                  }}>
                    Loading summary reports...
                  </p>
                </div>
              ) : (
                <div style={{
                  flex: 1,
                  background: theme === 'light' ? 'white' : '#111827',
                  borderRadius: '12px',
                  overflow: 'auto',
                  boxShadow: '0 2px 8px rgba(0,0,0,0.1)'
                }}>
                  <DataGrid
                    rows={summaries}
                    columns={[
                      {
                        field: reportType === "daily" ? 'date' : 'month',
                        headerName: reportType === "daily" ? 'Date' : 'Month',
                        width: 150,
                        sortable: true,
                        valueGetter: (params) => reportType === "daily" ? formatDate(params.date || params.created_at) : formatMonth(params.month || params.created_at),
                      },
                      {
                        field: 'project_name',
                        headerName: 'Project Name',
                        width: 200,
                        sortable: true,
                      },
                      {
                        field: 'total_questions',
                        headerName: 'Total Questions',
                        width: 170,
                        sortable: true,
                        align: 'center',
                        headerAlign: 'center',
                        renderCell: (params) => (
                          <div
                            style={{ cursor: 'pointer', textDecoration: 'underline', color: '#007bff' }}
                            onClick={() => {
                              setActiveTab("questions");
                              if (reportType === "daily") {
                                setQuestionFromDate(new Date(params.row.date || params.row.created_at));
                                setQuestionToDate(new Date(params.row.date || params.row.created_at));
                              } else {
                                const dateStr = params.row.month || params.row.created_at;
                                const [year, month] = dateStr.split('-').map(Number);
                                setQuestionFromDate(new Date(year, month - 1, 1));
                                setQuestionToDate(new Date(year, month, 0));
                              }
                            }}
                          >
                            {params.value}
                          </div>
                        ),
                      },
                      {
                        field: 'total_likes',
                        headerName: 'Total Likes',
                        width: 160,
                        sortable: true,
                        align: 'center',
                        headerAlign: 'center',
                        renderCell: (params) => (
                          <div
                            style={{ cursor: 'pointer', textDecoration: 'underline', color: '#28a745' }}
                            onClick={() => {
                              setActiveTab("feedback");
                              if (reportType === "daily") {
                                setFromDate(new Date(params.row.date || params.row.created_at));
                                setToDate(new Date(params.row.date || params.row.created_at));
                              } else {
                                const dateStr = params.row.month || params.row.created_at;
                                const [year, month] = dateStr.split('-').map(Number);
                                setFromDate(new Date(year, month - 1, 1));
                                setToDate(new Date(year, month, 0));
                              }
                            }}
                          >
                            {params.value}
                          </div>
                        ),
                      },
                      {
                        field: 'total_dislikes',
                        headerName: 'Total Dislikes',
                        width: 170,
                        sortable: true,
                        align: 'center',
                        headerAlign: 'center',
                        renderCell: (params) => (
                          <div
                            style={{ cursor: 'pointer', textDecoration: 'underline', color: '#dc3545' }}
                            onClick={() => {
                              setActiveTab("feedback");
                              if (reportType === "daily") {
                                setFromDate(new Date(params.row.date || params.row.created_at));
                                setToDate(new Date(params.row.date || params.row.created_at));
                              } else {
                                const dateStr = params.row.month || params.row.created_at;
                                const [year, month] = dateStr.split('-').map(Number);
                                setFromDate(new Date(year, month - 1, 1));
                                setToDate(new Date(year, month, 0));
                              }
                            }}
                          >
                            {params.value}
                          </div>
                        ),
                      },
                    ]}
                    getRowId={(row) => reportType === "daily" ? row.date : row.month}
                    loading={loadingSummaries}
                    pagination
                    initialState={{
                      pagination: {
                        paginationModel: { pageSize: 10 },
                      },
                    }}
                    pageSizeOptions={[10, 25, 50]}
                    autoHeight={false}
                    sx={{
                      height: '70vh',
                      border: 'none',
                      '& .MuiDataGrid-cell': {
                        borderBottom: `1px solid ${themeStyles.border}`,
                        color: themeStyles.color,
                        display: 'flex',
                        alignItems: 'center',
                        px: 2
                      },
                      '& .MuiDataGrid-cell:focus, & .MuiDataGrid-cell:focus-within': {
                        outline: 'none !important',
                      },
                      '& .MuiDataGrid-columnHeaders': {
                        backgroundColor: themeStyles.inputBg,
                        borderBottom: `2px solid ${themeStyles.border}`,
                        color: themeStyles.color,
                        fontWeight: '700',
                        fontSize: '0.8rem',
                        textTransform: 'uppercase',
                        letterSpacing: '0.05em'
                      },
                      '& .MuiDataGrid-row': {
                        transition: 'all 0.2s ease',
                        borderLeft: '4px solid transparent',
                      },
                      '& .MuiDataGrid-row:hover': {
                        backgroundColor: themeStyles.hoverBg,
                        borderLeft: `4px solid ${themeStyles.accent || '#007bff'}`,
                      },
                      '& .MuiDataGrid-row.Mui-selected': {
                        backgroundColor: `${themeStyles.hoverBg} !important`,
                      },
                    }}
                  />
                </div>
              )}
            </div>
          </div>
        )}
        {/* Answer Modal */}
      </>
    </div>
  );
}

const styles = `
@keyframes spin {
  0% { transform: rotate(0deg); }
  100% { transform: rotate(360deg); }
}
`;

const styleSheet = document.createElement("style");
styleSheet.type = "text/css";
styleSheet.innerText = styles;
document.head.appendChild(styleSheet);

export default ReportsPage;
