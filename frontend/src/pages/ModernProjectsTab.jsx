import React, { useState, useEffect } from "react";
import api from "../api/axios";
import { toast } from 'react-toastify';
import { useTheme } from '../contexts/ThemeContext';

function ModernProjectsTab() {
  const { themeStyles } = useTheme();
  const [projects, setProjects] = useState([]);
  const [users, setUsers] = useState([]);
  const [projectSearch, setProjectSearch] = useState("");
  const [debouncedProjectSearch, setDebouncedProjectSearch] = useState("");
  const [selectedProjects, setSelectedProjects] = useState([]);

  useEffect(() => {
    // Fetch users for owner name mapping
    api.get('/auth/users')
      .then(res => {
        setUsers(res.data.users || []);
      })
      .catch(() => {
        setUsers([]);
      });

    // Fetch projects
    api.get("/projects")
      .then((res) => {
        const data = res.data.projects || res.data || [];
        console.log('Fetched projects:', data);

        // Map visibility: 1 -> "public", 0 -> "private"
        // Map status from is_approved: 1 -> "approved", -1 -> "rejected", 0/other -> "pending"
        const mapped = (data && Array.isArray(data) ? data.map((project) => ({
          ...project,
          id: project.project_id,
          name: project.project_name,
          owner_id: project.owner_id,
          owner_name: project.owner_name,
          visibility: project.is_public === 1 ? "public" : "private",
          status:
            project.is_approved === 1
              ? "approved"
              : project.is_approved === -1
                ? "rejected"
                : "pending",
        })) : []);
        setProjects(mapped);
      })
      .catch((err) => {
        console.error("Failed to fetch projects", err);
      });
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedProjectSearch(projectSearch);
    }, 300);
    return () => clearTimeout(timer);
  }, [projectSearch]);

  const updateProjectStatus = async (projectId, newStatus) => {
    // Check if project has running jobs
    try {
      const res = await api.get(`/projects/${projectId}/has-running-jobs`);
      if (res.data.success && res.data.has_running_jobs) {
        toast.error('Cannot change project status: A job is currently running for this project.');
        return;
      }
    } catch (err) {
      console.error('Error checking running jobs:', err);
      toast.error('Error checking project status. Please try again.');
      return;
    }

    // Map dropdown value to backend status
    let statusValue = 0;
    if (newStatus === "approved") statusValue = 1;
    else if (newStatus === "rejected") statusValue = -1;
    else statusValue = 0;
    try {
      const res = await api.post(`/projects/${projectId}/approve`, null, {
        params: { status: statusValue }
      });
      if (res.data.success) {
        setProjects((prev) =>
          prev.map((project) =>
            project.id === projectId ? { ...project, status: newStatus } : project
          )
        );
        if (newStatus === "approved") {
          toast.success('Project Approved Successfully and Processed for Job!');
        } else {
          toast.success('Project approval updated');
        }
      } else {
        toast.error(res.data.error || 'Failed to update approval.');
      }
    } catch (err) {
      toast.error('Error updating approval.');
      console.error(err);
    }
  };

  const updateProjectVisibility = async (projectId, newVisibility) => {
    // Show confirmation dialog when making public
    if (newVisibility === "public") {
      const confirmed = window.confirm('Are you sure you want to make this project public? This will make all documents in the project accessible to all users.');
      if (!confirmed) return;
    }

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
    if (!window.confirm('Are you sure you want to delete this project?')) return;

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
        toast.success(`Project deleted: ${projectId}`);
      } else {
        toast.error(res.data.error || 'Failed to delete project.');
      }
    } catch (err) {
      toast.error('Error deleting project.');
      console.error(err);
    }
  };

  return (
    <div style={{ height: "100%", display: "flex", flexDirection: "column" }}>
      {/* Sticky Admin Dashboard Header */}
      <div style={{ position: "sticky", top: 0, zIndex: 10, background: themeStyles.cardBg, padding: "24px", borderBottom: "1px solid #374151", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h2 style={{ fontSize: "1.25rem", fontWeight: 600, color: themeStyles.color, margin: 0 }}>Projects</h2>
        </div>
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
      </div>
      {/* Scrollable Table Container */}
      <div style={{ height: "60vh", overflowY: "auto" }}>
        <table style={{ minWidth: "100%", borderCollapse: "collapse" }}>
          <thead style={{ background: themeStyles.inputBg, position: "sticky", top: 0, zIndex: 20 }}>
            <tr>
              <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: "normal", color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>Name</th>
              <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: "normal", color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>Owner</th>
              <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: "normal", color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>Visibility</th>
              <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: "normal", color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>Status</th>
              <th style={{ padding: "12px 24px", textAlign: "left", fontSize: "0.75rem", fontWeight: "normal", color: themeStyles.color, textTransform: "uppercase", letterSpacing: "0.05em", borderBottom: "1px solid #374151" }}>Actions</th>
            </tr>
          </thead>
          <tbody style={{ background: themeStyles.cardBg }}>
            {projects.filter(project =>
              project.name.toLowerCase().includes(debouncedProjectSearch.toLowerCase()) ||
              (project.owner_name || '').toLowerCase().includes(debouncedProjectSearch.toLowerCase()) ||
              project.visibility.toLowerCase().includes(debouncedProjectSearch.toLowerCase()) ||
              project.status.toLowerCase().includes(debouncedProjectSearch.toLowerCase())
            ).map((project) => (
              <tr key={project.id} style={{ background: selectedProjects.includes(project.id) ? themeStyles.hoverBg : themeStyles.cardBg, color: themeStyles.color, transition: "background 0.2s ease", borderBottom: "1px solid #374151" }} onMouseEnter={() => setSelectedProjects([project.id])}>
                <td style={{ padding: "16px 24px", whiteSpace: "nowrap", fontSize: "0.875rem", color: themeStyles.color, fontWeight: "normal" }}>{project.name}</td>
                <td style={{ padding: "16px 24px", whiteSpace: "nowrap", fontSize: "0.875rem", color: themeStyles.color, fontWeight: "normal" }}>{project.owner_name}</td>
                <td style={{ padding: "16px 24px", whiteSpace: "nowrap", fontSize: "0.875rem", color: themeStyles.color }}>
                  <select
                    value={project.visibility}
                    onChange={(e) => updateProjectVisibility(project.id, e.target.value)}
                    style={{
                      border: `1px solid ${themeStyles.border}`,
                      borderRadius: "8px",
                      padding: "6px 12px",
                      background: themeStyles.inputBg,
                      color: themeStyles.color,
                      fontSize: "0.875rem",
                      cursor: "pointer",
                      transition: "border-color 0.2s ease"
                    }}
                    onFocus={(e) => e.target.style.borderColor = themeStyles.accent}
                    onBlur={(e) => e.target.style.borderColor = themeStyles.border}
                  >
                    <option value="private">Private</option>
                    <option value="public">Public</option>
                  </select>
                </td>
                <td style={{ padding: "16px 24px", whiteSpace: "nowrap", fontSize: "0.875rem", color: themeStyles.color }}>
                  <select
                    value={project.status}
                    onChange={(e) => updateProjectStatus(project.id, e.target.value)}
                    disabled={project.status === "approved"}
                    style={{
                      border: `1px solid ${themeStyles.border}`,
                      borderRadius: "8px",
                      padding: "6px 12px",
                      background: themeStyles.inputBg,
                      color: themeStyles.color,
                      fontSize: "0.875rem",
                      cursor: project.status === "approved" ? "not-allowed" : "pointer",
                      opacity: project.status === "approved" ? 0.6 : 1,
                      transition: "border-color 0.2s ease"
                    }}
                    onFocus={(e) => e.target.style.borderColor = themeStyles.accent}
                    onBlur={(e) => e.target.style.borderColor = themeStyles.border}
                  >
                    <option value="pending">Pending</option>
                    <option value="approved">Approved</option>
                    <option value="rejected">Rejected</option>
                  </select>
                </td>
                <td style={{ padding: "16px 24px", whiteSpace: "nowrap", fontSize: "0.875rem", color: themeStyles.color }}>
                  <button
                    onClick={() => deleteProject(project.id)}
                    style={{
                      color: themeStyles.error,
                      background: "none",
                      border: "none",
                      cursor: "pointer",
                      fontSize: "0.875rem",
                      fontWeight: "500",
                      padding: "6px 12px",
                      borderRadius: "6px",
                      transition: "all 0.2s ease"
                    }}
                    onMouseEnter={(e) => {
                      e.currentTarget.style.background = themeStyles.hoverBg;
                      e.currentTarget.style.color = "#ff6b6b";
                    }}
                    onMouseLeave={(e) => {
                      e.currentTarget.style.background = "none";
                      e.currentTarget.style.color = themeStyles.error;
                    }}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default ModernProjectsTab;
