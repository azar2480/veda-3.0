import React, { useEffect, useState, useMemo, useRef } from "react";
import { DataGrid, GridRow, GridToolbar } from '@mui/x-data-grid';
import { createTheme, ThemeProvider } from '@mui/material/styles';
import { Box, Select, MenuItem, FormControl, InputLabel, TextField, Typography, IconButton } from '@mui/material';
import KeyboardArrowDownIcon from '@mui/icons-material/KeyboardArrowDown';
import KeyboardArrowUpIcon from '@mui/icons-material/KeyboardArrowUp';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { toast } from 'react-toastify';
import { getUserId, getRoleId } from "../utils/storage";

// Create MUI theme based on current theme
const createMuiTheme = (isDark) => createTheme({
  palette: {
    mode: isDark ? 'dark' : 'light',
    primary: { main: isDark ? '#90caf9' : '#1976d2' },
    background: {
      default: isDark ? '#121212' : '#ffffff',
      paper: isDark ? '#1e1e1e' : '#f5f5f5',
    },
  },
  typography: {
    fontFamily: "'Inter', 'Segoe UI', 'Arial', sans-serif",
  },
});

// This page shows only Dislike Reports assigned to the logged-in user, with ability to close or reassign
export default function MyDislikeReportsPage() {
  const [users, setUsers] = useState([]);
  const [dislikeFeedbacks, setDislikeFeedbacks] = useState([]);
  const [loading, setLoading] = useState(false);
  const [statusFilter, setStatusFilter] = useState('open'); // Default to 'open'
  const [isDarkTheme, setIsDarkTheme] = useState(false);
  const [expandedRowId, setExpandedRowId] = useState(null);

  // Local state for remark edits
  const [remarkEdits, setRemarkEdits] = useState({});

  // Filter feedbacks based on status
  const filteredFeedbacks = useMemo(() => {
    if (statusFilter === 'all') return dislikeFeedbacks;
    return dislikeFeedbacks.filter(fb => fb.status === statusFilter);
  }, [dislikeFeedbacks, statusFilter]);

  // Detect theme
  useEffect(() => {
    const detectTheme = () => {
      const isDark = document.documentElement.classList.contains('dark') ||
        window.matchMedia('(prefers-color-scheme: dark)').matches;
      setIsDarkTheme(isDark);
    };
    detectTheme();
    const observer = new MutationObserver(detectTheme);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    return () => observer.disconnect();
  }, []);

  // Fetch users and feedbacks
  useEffect(() => {
    fetchUsers();
    fetchDislikeFeedbacks();
  }, []);

  const fetchUsers = async () => {
    try {
      const response = await import("../api/axios").then(m => m.default.get("/auth/users"));
      setUsers(response.data.users || []);
    } catch (error) {
      setUsers([]);
    }
  };

  // Fetch only dislikes assigned to this user
  const fetchDislikeFeedbacks = async () => {
    setLoading(true);
    try {
      const api = (await import("../api/axios")).default;
      const params = new URLSearchParams({
        user_id: getUserId(),
        role_id: getRoleId(),
        only_disliked: "true"
      });
      const response = await api.get(`/feedback-reports?${params.toString()}`);
      // Filter: only assigned_to == my user id
      const feedbacks = (response.data.feedbacks || []).filter(fb => fb.assigned_to === parseInt(getUserId()));
      setDislikeFeedbacks(feedbacks);
      // Reset remark edits to match server data
      const remarkMap = {};
      feedbacks.forEach(fb => { remarkMap[fb.feedback_id] = fb.remark || ""; });
      setRemarkEdits(remarkMap);
    } catch (error) {
      setDislikeFeedbacks([]);
      setRemarkEdits({});
    } finally {
      setLoading(false);
    }
  };

  // Update feedback (close or assign)
  const updateFeedback = async (feedbackId, updates) => {
    try {
      const api = (await import("../api/axios")).default;
      await api.put(`/feedback/${feedbackId}`, updates);
      fetchDislikeFeedbacks();
      if (updates.status) {
        toast.success(`Status updated to '${updates.status}' successfully.`);
      } else if (typeof updates.assigned_to !== 'undefined') {
        toast.success('Assignment updated successfully.');
      }
    } catch (error) {
      toast.error('Failed to update feedback.');
    }
  };

  // Custom row component with expansion
  const CustomRow = (props) => {
    const { row } = props;
    const isExpanded = row.feedback_id === expandedRowId;
    const rowRef = useRef(null);

    useEffect(() => {
      if (isExpanded && rowRef.current) {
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
            bgcolor: isDarkTheme ? 'rgba(255,255,255,0.03)' : 'rgba(0,0,0,0.02)',
            borderBottom: `1px solid ${isDarkTheme ? '#333' : '#e0e0e0'}`,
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
              background: isDarkTheme ? 'rgba(255,255,255,0.05)' : 'rgba(0,0,0,0.05)',
              borderRadius: '3px',
            },
            '&::-webkit-scrollbar-thumb': {
              background: isDarkTheme ? 'rgba(255,255,255,0.2)' : 'rgba(0,0,0,0.2)',
              borderRadius: '3px',
            },
            '&::-webkit-scrollbar-thumb:hover': {
              background: isDarkTheme ? 'rgba(255,255,255,0.3)' : 'rgba(0,0,0,0.3)',
            },
          }}>
            <Box sx={{
              color: isDarkTheme ? '#e0e0e0' : '#333',
              fontSize: '0.95rem',
              lineHeight: 1.6,
              '& p': { margin: '0 0 16px 0' },
              '& p:last-child': { margin: 0 },
              '& ul, & ol': { paddingLeft: '24px', marginBottom: '16px' },
              '& code': { bgcolor: isDarkTheme ? '#2a2a2a' : '#f5f5f5', px: 0.8, py: 0.2, borderRadius: 1, fontFamily: 'monospace', fontSize: '0.85em' },
              '& pre': { bgcolor: isDarkTheme ? '#1e1e1e' : '#f9f9f9', p: 2, borderRadius: 2, overflow: 'auto', mb: 2 }
            }}>
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {(row.dislike_reason ? `**Dislike Reason:** ${row.dislike_reason}\n\n---\n\n` : '') + (row.answer || 'No detailed content available')}
              </ReactMarkdown>
            </Box>
          </Box>
        )}
      </Box>
    );
  };

  // Handle row click
  const handleRowClick = (params) => {
    setExpandedRowId(prev => (prev === params.id ? null : params.id));
  };

  // Get row height
  const getRowHeight = (params) => {
    return params.id === expandedRowId ? 'auto' : 80;
  };

  // DataGrid columns
  const columns = [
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
          sx={{ color: '#ef4444' }}
        >
          {expandedRowId === params.id ? <KeyboardArrowUpIcon /> : <KeyboardArrowDownIcon />}
        </IconButton>
      )
    },
    {
      field: 'project_name',
      headerName: 'Project',
      width: 150,
      sortable: true,
    },
    {
      field: 'user_name',
      headerName: 'User',
      width: 120,
      sortable: true,
    },
    {
      field: 'question',
      headerName: 'Question',
      flex: 1,
      minWidth: 300,
      sortable: true,
      renderCell: (params) => (
        <Box sx={{
          py: 1,
          whiteSpace: 'normal',
          wordWrap: 'break-word',
          fontWeight: '500',
          lineHeight: 1.4
        }}>
          {params.value || ''}
        </Box>
      ),
    },
    {
      field: 'remark',
      headerName: 'Remark',
      width: 200,
      sortable: false,
      renderCell: (params) => (
        <TextField
          multiline
          rows={2}
          value={remarkEdits[params.row.feedback_id] ?? params.value ?? ''}
          onChange={(e) => {
            const value = e.target.value;
            setRemarkEdits(prev => ({ ...prev, [params.row.feedback_id]: value }));
          }}
          onBlur={async (e) => {
            const prev = params.value || '';
            const next = remarkEdits[params.row.feedback_id] ?? '';
            if (next !== prev && (next.trim() !== '' || prev.trim() !== '')) {
              setRemarkEdits(prev => ({ ...prev, [params.row.feedback_id]: next }));
              try {
                const api = (await import("../api/axios")).default;
                await api.put(`/feedback/${params.row.feedback_id}`, { remark: next });
              } catch (error) {
                // No toast on error
              }
              fetchDislikeFeedbacks();
            }
          }}
          placeholder="Enter remark"
          size="small"
          fullWidth
          variant="outlined"
        />
      ),
    },
    {
      field: 'assigned_to',
      headerName: 'Assign To',
      width: 180,
      sortable: false,
      renderCell: (params) => (
        <FormControl fullWidth size="small">
          <InputLabel>Assign To</InputLabel>
          <Select
            value={params.value || ''}
            label="Assign To"
            onChange={(e) => updateFeedback(params.row.feedback_id, { assigned_to: e.target.value ? parseInt(e.target.value) : null })}
          >
            <MenuItem value="">
              <em>Unassigned</em>
            </MenuItem>
            {users.map(user => (
              <MenuItem key={user.id} value={user.id}>{user.user_name}</MenuItem>
            ))}
          </Select>
        </FormControl>
      ),
    },
    {
      field: 'status',
      headerName: 'Status',
      width: 120,
      sortable: false,
      renderCell: (params) => (
        <FormControl fullWidth size="small">
          <InputLabel>Status</InputLabel>
          <Select
            value={params.value || 'open'}
            label="Status"
            onChange={(e) => updateFeedback(params.row.feedback_id, { status: e.target.value })}
          >
            <MenuItem value="open">Open</MenuItem>
            <MenuItem value="closed">Closed</MenuItem>
          </Select>
        </FormControl>
      ),
    },
  ];

  return (
    <>
      <div style={{ display: "flex", height: "100vh" }}>
        <div style={{ flex: 1, padding: "2rem", overflow: "auto" }}>
          <h2 style={{ fontWeight: 700, fontSize: 24, marginBottom: 24, color: isDarkTheme ? '#e0e0e0' : '#333' }}>Feedback awaiting status from you</h2>
          <div style={{ borderRadius: 12, padding: 24 }}>
            {/* Status Filter Dropdown */}
            <div style={{ marginBottom: "16px", display: "flex", alignItems: "center", gap: "12px" }}>
              <label style={{ fontWeight: "bold", color: isDarkTheme ? '#e0e0e0' : '#333' }}>Filter by Status:</label>
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                style={{
                  padding: "8px 12px",
                  border: "1px solid #ccc",
                  borderRadius: "4px",
                  backgroundColor: isDarkTheme ? '#2a2a2a' : "#f9f9f9",
                  color: isDarkTheme ? '#e0e0e0' : "#333",
                  fontSize: "14px",
                  minWidth: "120px"
                }}
              >
                <option value="open">Open</option>
                <option value="closed">Closed</option>
                <option value="all">All</option>
              </select>
            </div>
            <ThemeProvider theme={createMuiTheme(isDarkTheme)}>
              <Box sx={{ width: '100%' }}>
                <DataGrid
                  rows={filteredFeedbacks}
                  columns={columns}
                  getRowId={(row) => row.feedback_id}
                  loading={loading}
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
                    backgroundColor: 'transparent',
                    '& .MuiDataGrid-main': {
                      backgroundColor: 'transparent',
                    },
                    '& .MuiDataGrid-virtualScroller': {
                      backgroundColor: 'transparent',
                    },
                    '& .MuiDataGrid-cell': {
                      borderBottom: `1px solid ${isDarkTheme ? '#333' : '#e0e0e0'}`,
                      display: 'flex',
                      alignItems: 'center',
                      px: 2,
                    },
                    '& .MuiDataGrid-cell:focus, & .MuiDataGrid-cell:focus-within': {
                      outline: 'none !important',
                    },
                    '& .MuiDataGrid-columnHeaders': {
                      borderBottom: `2px solid ${isDarkTheme ? '#333' : '#e0e0e0'}`,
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
                      backgroundColor: isDarkTheme ? 'rgba(255,255,255,0.05)' : 'rgba(0,0,0,0.02)',
                      borderLeft: `4px solid #ef4444`,
                    },
                    '& .MuiDataGrid-row.Mui-selected': {
                      backgroundColor: `${isDarkTheme ? 'rgba(255,255,255,0.05)' : 'rgba(0,0,0,0.02)'} !important`,
                    },
                    '& .MuiDataGrid-footerContainer': {
                      borderTop: `1px solid ${isDarkTheme ? '#333' : '#e0e0e0'}`,
                    }
                  }}
                />
              </Box>
            </ThemeProvider>
          </div>
        </div>
      </div>
    </>
  );
}
