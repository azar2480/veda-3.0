import React, { useState, useEffect } from "react";
import { useNavigate } from 'react-router-dom';
import api from "../api/axios";
import { toast } from 'react-toastify';
import AddProjectForm from '../components/admin/AddProjectForm';
import { useTheme } from '../contexts/ThemeContext';
import { getUserId, getRoleId } from '../utils/storage';
import ReportsPage from "./ReportsPage";

function DomainExpertProjectsTab() {
  const { theme, themeStyles } = useTheme();
  const navigate = useNavigate();

  // Helper function to format date as dd-MMM-yyyy
  const formatDate = (dateString) => {
    const date = new Date(dateString);
    const day = date.getDate().toString().padStart(2, '0');
    const month = date.toLocaleString('en-US', { month: 'short' });
    const year = date.getFullYear();
    return `${day}-${month}-${year}`;
  };

  const selectedBg = theme === 'light' ? '#d1d5db' : '#3b82f6';
  const [activeTab, setActiveTab] = useState("projects");
  const [projects, setProjects] = useState([]);
  const [projectSearch, setProjectSearch] = useState("");
  const [debouncedProjectSearch, setDebouncedProjectSearch] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [selectedProject, setSelectedProject] = useState(null);
  const [selectedUsers, setSelectedUsers] = useState([]);
  const [allUsers, setAllUsers] = useState([]);
  const [userSearch, setUserSearch] = useState("");
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [showEditModal, setShowEditModal] = useState(false);
  const [editingProject, setEditingProject] = useState(null);
  const [indexJobs, setIndexJobs] = useState([]);
  const [loadingJobs, setLoadingJobs] = useState(false);

  const userId = parseInt(getUserId());

  const handleProjectCreated = () => {
    setShowCreateModal(false);
    // Refresh projects list
    api.get("/projects")
      .then((res) => {
        const projectsData = res.data.projects || res.data || [];
        const mapped = projectsData.map((project) => ({
          ...project,
          id: project.project_id,
          name: project.project_name,
          owner_id: project.owner_id,
          visibility: project.is_public === 1 ? "public" : "private",
          status:
            project.is_approved === 1
              ? "approved"
              : project.is_approved === -1
                ? "rejected"
                : "pending for approval",
        })).filter(project => project.owner_id === userId);
        setProjects(mapped);
      })
      .catch((err) => {
        console.error("Failed to refresh projects", err);
      });
  };

  const handleProjectUpdated = () => {
    setShowEditModal(false);
    setEditingProject(null);
    // Refresh projects list
    api.get("/projects")
      .then((res) => {
        const projectsData = res.data.projects || res.data || [];
        const mapped = projectsData.map((project) => ({
          ...project,
          id: project.project_id,
          name: project.project_name,
          owner_id: project.owner_id,
          visibility: project.is_public === 1 ? "public" : "private",
          status:
            project.is_approved === 1
              ? "approved"
              : project.is_approved === -1
                ? "rejected"
                : "pending for approval",
        })).filter(project => project.owner_id === userId);
        setProjects(mapped);
      })
      .catch((err) => {
        console.error("Failed to refresh projects", err);
      });
  };

  useEffect(() => {
    api.get("/projects")
      .then((res) => {
        // API returns {success: true, projects: [...]}
        const projectsData = res.data.projects || res.data || [];

        // Map visibility: 1 -> "public", 0 -> "private"
        // Map status from is_approved: 1 -> "approved", -1 -> "rejected", 0/other -> "pending"
        const mapped = projectsData.map((project) => ({
          ...project,
          id: project.project_id,
          name: project.project_name,
          owner_id: project.owner_id,
          visibility: project.is_public === 1 ? "public" : "private",
          status:
            project.is_approved === 1
              ? "approved"
              : project.is_approved === -1
                ? "rejected"
                : "pending for approval",
        })).filter(project => project.owner_id === userId); // Filter by owner_id
        setProjects(mapped);
      })
      .catch((err) => {
        console.error("Failed to fetch projects", err);
      });
  }, [userId]);

  const fetchIndexJobs = () => {
    if (isNaN(userId)) return;
    setLoadingJobs(true);
    api.get("/index-jobs", { params: { user_id: userId } })
      .then((res) => {
        if (res.data.success) {
          setIndexJobs(res.data.jobs);
        }
      })
      .catch((err) => {
        console.error("Failed to fetch index jobs", err);
      })
      .finally(() => {
        setLoadingJobs(false);
      });
  };

  const retryIndexJob = async (documentId) => {
    try {
      const token = localStorage.getItem('token');
      const response = await api.post(`/documents/${documentId}/reprocess`, {}, {
        headers: {
          'Authorization': `Bearer ${token}`
        }
      });

      if (response.data.success) {
        toast.success('Index job retry initiated successfully');
        // Refresh the jobs list
        fetchIndexJobs();
      } else {
        toast.error(response.data.error || 'Failed to retry index job');
      }
    } catch (error) {
      console.error('Error retrying index job:', error);
      toast.error('Failed to retry index job');
    }
  };

  useEffect(() => {
    if (activeTab === "jobs") {
      fetchIndexJobs();
      // Poll every 10 seconds for real-time updates
      const interval = setInterval(fetchIndexJobs, 10000);
      return () => clearInterval(interval);
    }
  }, [activeTab, userId]);

  useEffect(() => {
    // Fetch all users for assignment
    api.get('/auth/users')
      .then(res => {
        setAllUsers(res.data.users || []);
      })
      .catch(() => {
        setAllUsers([]);
      });
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedProjectSearch(projectSearch);
    }, 300);
    return () => clearTimeout(timer);
  }, [projectSearch]);

  const updateProjectVisibility = async (projectId, newVisibility) => {
    // Check if project has running jobs
    try {
      const res = await api.get(`/projects/${projectId}/has-running-jobs`);
      if (res.data.success && res.data.has_running_jobs) {
        toast.error('Cannot change project visibility: A job is currently running for this project.');
        return;
      }
    } catch (err) {
      console.error('Error checking running jobs:', err);
      toast.error('Error checking project status. Please try again.');
      return;
    }

    try {
      const isPublic = newVisibility === "public";
      const res = await api.post(`/projects/${projectId}/public`, null, {
        params: { is_public: isPublic }
      });
      if (res.data.success) {
        setProjects((prev) =>
          prev.map((project) =>
            project.id === projectId ? { ...project, visibility: newVisibility } : project
          )
        );
        toast.success('Project visibility updated');
      } else {
        toast.error(res.data.error || 'Failed to update visibility.');
      }
    } catch (err) {
      toast.error('Error updating visibility.');
      console.error(err);
    }
  };

  const deleteProject = async (projectId) => {
    if (!window.confirm('Are you sure you want to delete this project? This action cannot be undone.')) {
      return;
    }

    // Check if project has running jobs
    try {
      const res = await api.get(`/projects/${projectId}/has-running-jobs`);
      if (res.data.success && res.data.has_running_jobs) {
        toast.error('Cannot delete project: A job is currently running for this project.');
        return;
      }
    } catch (err) {
      console.error('Error checking running jobs:', err);
      toast.error('Error checking project status. Please try again.');
      return;
    }

    try {
      const res = await api.delete(`/projects/${projectId}`);
      if (res.data.success) {
        setProjects((prev) => prev.filter((project) => project.id !== projectId));
        toast.success('Project deleted successfully');
      } else {
        toast.error(res.data.error || 'Failed to delete project.');
      }
    } catch (err) {
      toast.error('Error deleting project.');
      console.error(err);
    }
  };

  const openAssignModal = async (project) => {
    setSelectedProject(project);
    setUserSearch("");
    try {
      const res = await api.get(`/projects/${project.id}/assigned-users`);
      if (res.data.success) {
        setSelectedUsers(res.data.assigned_users);
      } else {
        // Fallback to pre-select owner and admins
        const preSelected = allUsers
          .filter(user => user.id === project.owner_id || user.role === 'Admin')
          .map(user => user.id);
        setSelectedUsers(preSelected);
      }
    } catch (err) {
      console.error("Failed to fetch assigned users", err);
      // Fallback
      const preSelected = allUsers
        .filter(user => user.id === project.owner_id || user.role === 'Admin')
        .map(user => user.id);
      setSelectedUsers(preSelected);
    }
    setShowModal(true);
  };

  const handleUserSelect = (userId) => {
    const user = allUsers.find(u => u.id === userId);
    if (user && (user.id === selectedProject?.owner_id || user.role === 'Admin')) {
      // Cannot uncheck owner or admin
      return;
    }
    setSelectedUsers(prev =>
      prev.includes(userId)
        ? prev.filter(id => id !== userId)
        : [...prev, userId]
    );
  };

  const handleSelectAll = () => {
    const nonDisabledUsers = allUsers.filter(user => user.id !== selectedProject?.owner_id && user.role !== 'Admin');
    const allSelected = nonDisabledUsers.every(user => selectedUsers.includes(user.id));
    if (allSelected) {
      // Deselect all non-disabled
      setSelectedUsers(prev => prev.filter(id => {
        const user = allUsers.find(u => u.id === id);
        return user && (user.id === selectedProject?.owner_id || user.role === 'Admin');
      }));
    } else {
      // Select all non-disabled
      const newSelected = [...new Set([...selectedUsers, ...nonDisabledUsers.map(u => u.id)])];
      setSelectedUsers(newSelected);
    }
  };

  const assignUsers = async () => {
    if (!selectedProject || selectedUsers.length === 0) return;
    try {
      await api.post(`/projects/${selectedProject.id}/assign-users`, {
        user_ids: selectedUsers,
        assigned_by: userId
      });
      toast.success('Users Loaded successfully');
      // Refresh assigned users to update the UI
      const oldSelected = [...selectedUsers];
      api.get(`/projects/${selectedProject.id}/assigned-users`)
        .then(res => {
          if (res.data.success) {
            const newAssigned = res.data.assigned_users;
            const allAssigned = oldSelected.every(id => newAssigned.includes(id));
            if (!allAssigned) {
              toast.error('Some users could not be assigned. Please check permissions or try again.');
            }
            setSelectedUsers(newAssigned);
          }
        })
        .catch(err => {
          console.error("Failed to refresh assigned users", err);
        });
      setShowModal(false);
    } catch (err) {
      toast.error('Failed to assign users');
      console.error(err);
    }
  };

  return (
    <div style={{ height: "100%", display: "flex", flexDirection: "column" }}>
      {/* Tab Navigation */}
      <div style={{ display: "flex", borderBottom: "1px solid #374151", background: themeStyles.cardBg }}>
        <button
          onClick={() => setActiveTab("projects")}
          style={{
            padding: "12px 24px",
            background: activeTab === "projects" ? selectedBg : "transparent",
            color: themeStyles.color,
            border: "none",
            cursor: "pointer",
            fontSize: "1rem",
            fontWeight: activeTab === "projects" ? 600 : 400
          }}
        >
          Create Project
        </button>
        <button
          onClick={() => setActiveTab("jobs")}
          style={{
            padding: "12px 24px",
            background: activeTab === "jobs" ? selectedBg : "transparent",
            color: themeStyles.color,
            border: "none",
            cursor: "pointer",
            fontSize: "1rem",
            fontWeight: activeTab === "jobs" ? 600 : 400
          }}
        >
          Project Jobs
        </button>
        <button
          onClick={() => setActiveTab("reports")}
          style={{
            padding: "12px 24px",
            background: activeTab === "reports" ? selectedBg : "transparent",
            color: themeStyles.color,
            border: "none",
            cursor: "pointer",
            fontSize: "1rem",
            fontWeight: activeTab === "reports" ? 600 : 400
          }}
        >
          Reports
        </button>
      </div>

      {activeTab === "projects" && (
        <>
          {/* Sticky Admin Dashboard Header */}
          <div style={{ position: "sticky", top: 0, zIndex: 10, background: themeStyles.cardBg, padding: "24px", borderBottom: "1px solid #374151", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div>
              <h2 style={{ fontSize: "1.25rem", fontWeight: 600, color: themeStyles.color, margin: 0 }}>My Projects</h2>
              <div style={{ fontSize: "0.875rem", color: themeStyles.color }}>Projects Table</div>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: "16px" }}>
              <input
                type="text"
                placeholder="Search projects..."
                value={projectSearch}
                onChange={(e) => setProjectSearch(e.target.value)}
                style={{
                  padding: "0.5rem 1rem",
                  borderRadius: "0.5rem",
                  border: "1px solid #374151",
                  background: themeStyles.inputBg,
                  color: themeStyles.color,
                  fontSize: "1rem",
                  width: "200px"
                }}
              />
              <button
                onClick={() => setShowCreateModal(true)}
                style={{
                  padding: "0.5rem 1rem",
                  borderRadius: "0.5rem",
                  border: "none",
                  background: "#3b82f6",
                  color: "#fff",
                  fontSize: "1rem",
                  cursor: "pointer"
                }}
              >
                Create Project
              </button>
            </div>
          </div>
          {/* Scrollable Table Container */}
          <div style={{ flexGrow: 1, overflow: "auto" }}>
            <table style={{ minWidth: "100%", borderCollapse: "collapse" }}>
              <thead style={{ background: themeStyles.inputBg, position: "sticky", top: 0, zIndex: 20 }}>
                <tr>
                  <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: 500, color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>ID</th>
                  <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: 500, color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>Name</th>
                  <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: 500, color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>Visibility</th>
                  <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: 500, color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>Status</th>
                  <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: 500, color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>Actions</th>
                  <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: 500, color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>Assign Users</th>
                </tr>
              </thead>
              <tbody style={{ background: themeStyles.cardBg }}>
                {projects.filter(project =>
                  project.name.toLowerCase().includes(debouncedProjectSearch.toLowerCase()) ||
                  project.id.toString().includes(debouncedProjectSearch) ||
                  project.owner_id.toString().includes(debouncedProjectSearch) ||
                  project.visibility.toLowerCase().includes(debouncedProjectSearch.toLowerCase()) ||
                  project.status.toLowerCase().includes(debouncedProjectSearch.toLowerCase())
                ).map((project) => (
                  <tr key={project.id} style={{ borderBottom: "1px solid #374151" }}>
                    <td style={{ padding: "16px 24px", whiteSpace: "nowrap", fontSize: "0.875rem", color: themeStyles.color }}>{project.id}</td>
                    <td style={{ padding: "16px 24px", whiteSpace: "nowrap", fontSize: "0.875rem", color: themeStyles.color }}>{project.name}</td>
                    <td style={{ padding: "16px 24px", whiteSpace: "nowrap", fontSize: "0.875rem", color: themeStyles.color }}>
                      <select
                        value={project.visibility}
                        onChange={(e) => updateProjectVisibility(project.id, e.target.value)}
                        disabled={getRoleId() !== 2}
                        style={{ border: "1px solid #374151", borderRadius: "4px", padding: "4px 8px", background: themeStyles.inputBg, color: themeStyles.color }}
                      >
                        <option value="private">Private</option>
                        <option value="public">Public</option>
                      </select>
                    </td>
                    <td style={{ padding: "16px 24px", whiteSpace: "nowrap", fontSize: "0.875rem", color: themeStyles.color }}>
                      <span style={{
                        background: project.status === 'approved' ? '#4CAF50' : project.status === 'rejected' ? '#F44336' : '#FF9800',
                        color: '#fff',
                        padding: '4px 8px',
                        borderRadius: '4px',
                        textTransform: 'capitalize'
                      }}>
                        {project.status}
                      </span>
                    </td>
                    <td style={{ padding: "16px 24px", whiteSpace: "nowrap", fontSize: "0.875rem", color: themeStyles.color }}>
                      <button
                        onClick={() => {
                          // Check if project has running jobs
                          api.get(`/projects/${project.id}/has-running-jobs`)
                            .then((res) => {
                              if (res.data.success && res.data.has_running_jobs) {
                                toast.error('Job is working please wait to complete');
                              } else {
                                console.log('Setting editing project:', project);
                                setEditingProject(project);
                                setShowEditModal(true);
                              }
                            })
                            .catch((err) => {
                              console.error('Error checking running jobs:', err);
                              toast.error('Error checking project status. Please try again.');
                            });
                        }}
                        style={{ color: "#3b82f6", background: "none", border: "none", cursor: "pointer", marginRight: "8px" }}
                        onMouseEnter={(e) => e.currentTarget.style.color = "#60a5fa"}
                        onMouseLeave={(e) => e.currentTarget.style.color = "#3b82f6"}
                      >
                        Edit
                      </button>
                      <button
                        onClick={() => deleteProject(project.id)}
                        style={{ color: "#E74C3C", background: "none", border: "none", cursor: "pointer" }}
                        onMouseEnter={(e) => e.currentTarget.style.color = "#ff6b6b"}
                        onMouseLeave={(e) => e.currentTarget.style.color = "#E74C3C"}
                      >
                        Delete
                      </button>
                    </td>
                    <td style={{ padding: "16px 24px", whiteSpace: "nowrap", fontSize: "0.875rem", color: themeStyles.color }}>
                      {project.status === 'approved' && (
                        <button
                          onClick={() => openAssignModal(project)}
                          style={{ color: "#3b82f6", background: "none", border: "none", cursor: "pointer" }}
                          onMouseEnter={(e) => e.currentTarget.style.color = "#60a5fa"}
                          onMouseLeave={(e) => e.currentTarget.style.color = "#3b82f6"}
                        >
                          Assign Users
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {activeTab === "jobs" && (
        <div style={{ padding: "24px", flexGrow: 1, overflow: "auto" }}>
          <h2 style={{ fontSize: "1.25rem", fontWeight: 600, color: themeStyles.color, marginBottom: "16px" }}>Project Jobs</h2>
          {loadingJobs && (
            <div style={{ display: "flex", alignItems: "center", gap: "8px", color: themeStyles.color, marginBottom: "16px" }}>
              <div className="spinner" style={{ width: "20px", height: "20px", border: "2px solid #374151", borderTop: "2px solid #3b82f6", borderRadius: "50%", animation: "spin 1s linear infinite" }}></div>
              Loading jobs...
            </div>
          )}
          <table style={{ minWidth: "100%", borderCollapse: "collapse" }}>
            <thead style={{ background: themeStyles.inputBg }}>
              <tr>
                <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: 500, color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>ID</th>
                <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: 500, color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>Project</th>
                <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: 500, color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>Document</th>
                <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: 500, color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>Status</th>
                <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: 500, color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>Created At</th>
                <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: 500, color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>Status Details</th>
                <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: 500, color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>Actions</th>
              </tr>
            </thead>
            <tbody style={{ background: themeStyles.cardBg }}>
              {indexJobs.map((job) => (
                <tr key={job.id}>
                  <td style={{ padding: "12px 24px", borderBottom: "1px solid #374151", color: themeStyles.color }}>{job.id}</td>
                  <td style={{ padding: "12px 24px", borderBottom: "1px solid #374151", color: themeStyles.color }}>{job.project_name}</td>
                  <td style={{ padding: "12px 24px", borderBottom: "1px solid #374151", color: themeStyles.color }}>{job.file_name}</td>
                  <td style={{ padding: "12px 24px", borderBottom: "1px solid #374151", color: job.status === 'completed' ? "#10b981" : job.status === 'failed' ? "#ef4444" : "#f59e0b" }}>{job.status}</td>
                  <td style={{ padding: "12px 24px", borderBottom: "1px solid #374151", color: themeStyles.color }}>{new Date(job.created_at).toLocaleString()}</td>
                  <td style={{ padding: "12px 24px", borderBottom: "1px solid #374151", color: job.status === 'failed' ? "#ef4444" : job.status === 'embedded' ? "#10b981" : "#f59e0b" }}>{job.error_message || '-'}</td>
                  <td style={{ padding: "12px 24px", borderBottom: "1px solid #374151", color: themeStyles.color }}>
                    {job.status === 'failed' && (
                      <button
                        onClick={() => retryIndexJob(job.document_id)}
                        style={{
                          background: "#3b82f6",
                          color: "white",
                          border: "none",
                          borderRadius: "4px",
                          padding: "6px 12px",
                          fontSize: "0.75rem",
                          cursor: "pointer"
                        }}
                        onMouseEnter={(e) => e.currentTarget.style.background = "#2563eb"}
                        onMouseLeave={(e) => e.currentTarget.style.background = "#3b82f6"}
                      >
                        Retry
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showModal && (
        <div style={{
          position: "fixed",
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          background: "rgba(0,0,0,0.5)",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          zIndex: 1000
        }}>
          <div style={{
            background: themeStyles.cardBg,
            borderRadius: "8px",
            padding: "24px",
            maxWidth: "500px",
            width: "90%",
            maxHeight: "80vh",
            overflowY: "auto"
          }}>
            <h3 style={{ color: themeStyles.color, marginBottom: "16px" }}>Assign Users to {selectedProject?.name}</h3>
            <input
              type="text"
              placeholder="Search users..."
              value={userSearch}
              onChange={(e) => setUserSearch(e.target.value)}
              style={{
                width: "100%",
                padding: "8px 12px",
                borderRadius: "4px",
                border: "1px solid #374151",
                background: themeStyles.inputBg,
                color: themeStyles.color,
                marginBottom: "16px"
              }}
            />
            <div style={{ marginBottom: "16px" }}>
              <label style={{ color: themeStyles.color, display: "flex", alignItems: "center" }}>
                <input
                  type="checkbox"
                  checked={allUsers.filter(user => user.id !== selectedProject?.owner_id && user.role !== 'Admin').every(user => selectedUsers.includes(user.id))}
                  onChange={handleSelectAll}
                  style={{ marginRight: "8px" }}
                />
                Select All
              </label>
            </div>
            <div style={{ maxHeight: "300px", overflowY: "auto", marginBottom: "16px" }}>
              {[...new Set(allUsers.filter(user =>
                user.email.toLowerCase().includes(userSearch.toLowerCase()) ||
                user.id.toString().includes(userSearch) ||
                (user.role && user.role.toLowerCase().includes(userSearch.toLowerCase()))
              ).map(user => user.id))].map(id => {
                const user = allUsers.find(u => u.id === id);
                const isOwner = user.id === selectedProject?.owner_id;
                const isAdmin = user.role === 'Admin';
                const isDisabled = isOwner || isAdmin;
                return (
                  <div key={user.id} style={{ marginBottom: "8px" }}>
                    <label style={{ color: themeStyles.color, display: "flex", alignItems: "center" }}>
                      <input
                        type="checkbox"
                        checked={selectedUsers.includes(user.id)}
                        onChange={() => handleUserSelect(user.id)}
                        disabled={isDisabled}
                        style={{ marginRight: "8px" }}
                      />
                      {user.email} {isOwner ? "(Owner)" : isAdmin ? "(Admin)" : ""}
                    </label>
                  </div>
                );
              })}
            </div>
            <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px" }}>
              <button
                onClick={() => setShowModal(false)}
                style={{
                  background: "#374151",
                  color: "#fff",
                  border: "none",
                  borderRadius: "4px",
                  padding: "8px 16px",
                  cursor: "pointer"
                }}
              >
                Cancel
              </button>
              <button
                onClick={assignUsers}
                style={{
                  background: "#3b82f6",
                  color: "#fff",
                  border: "none",
                  borderRadius: "4px",
                  padding: "8px 16px",
                  cursor: "pointer"
                }}
              >
                Assign
              </button>
            </div>
          </div>
        </div>
      )}

      {activeTab === "jobs" && (
        <div style={{ padding: "24px", color: themeStyles.color }}>
          <h2>Project Jobs</h2>
          <p>Jobs functionality not implemented yet.</p>
        </div>
      )}

      {activeTab === "reports" && (
        <ReportsPage userRole="domain-expert" />
      )}

      {/* Create Project Modal */}
      {showCreateModal && (
        <div style={{
          position: "fixed",
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          background: "rgba(0, 0, 0, 0.5)",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          zIndex: 1000
        }}>
          <div style={{
            background: themeStyles.cardBg,
            padding: "24px",
            borderRadius: "8px",
            width: "90%",
            maxWidth: "1200px",
            maxHeight: "90vh",
            overflow: "auto"
          }}>
            <h3 style={{ color: themeStyles.color, marginBottom: "16px" }}>Create New Project</h3>
            <AddProjectForm
              onCreate={handleProjectCreated}
              onCancel={() => setShowCreateModal(false)}
            />
          </div>
        </div>
      )}

      {/* Edit Project Modal */}
      {showEditModal && editingProject && (
        <div style={{
          position: "fixed",
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          background: "rgba(0, 0, 0, 0.5)",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          zIndex: 1000
        }}>
          <div style={{
            background: themeStyles.cardBg,
            padding: "24px",
            borderRadius: "8px",
            width: "90%",
            maxWidth: "1200px",
            maxHeight: "90vh",
            overflow: "auto"
          }}>
            <h3 style={{ color: themeStyles.color, marginBottom: "16px" }}>Edit Project</h3>
            <AddProjectForm
              onCreate={handleProjectUpdated}
              onCancel={() => {
                setShowEditModal(false);
                setEditingProject(null);
              }}
              isEdit={true}
              projectData={editingProject}
            />
          </div>
        </div>
      )}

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

export default DomainExpertProjectsTab;
