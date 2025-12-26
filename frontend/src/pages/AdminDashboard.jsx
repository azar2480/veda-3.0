
import React, { useEffect, useState } from "react";
import api from '../api/axios';
import { toast } from 'react-toastify';
import { useNavigate } from 'react-router-dom';
import ModernProjectsTab from "./ModernProjectsTab";
import ReportsPage from "./ReportsPage";
import { useTheme } from '../contexts/ThemeContext';
import { getUserId, getRoleId } from '../utils/storage';
import { FiUsers, FiFolder, FiBarChart } from 'react-icons/fi';

// Roles will be fetched from backend
export default function AdminDashboard({ isInline = false }) {
  const { theme, themeStyles } = useTheme();

  // Helper function to format date as dd-MMM-yyyy
  const formatDate = (dateString) => {
    const date = new Date(dateString);
    const day = date.getDate().toString().padStart(2, '0');
    const month = date.toLocaleString('en-US', { month: 'short' });
    const year = date.getFullYear();
    return `${day}-${month}-${year}`;
  };
  
  const [users, setUsers] = useState([]);
  const [roles, setRoles] = useState([]);
  const [activeTab, setActiveTab] = useState("users");
  const [userSearch, setUserSearch] = useState("");
  const [debouncedUserSearch, setDebouncedUserSearch] = useState("");
  const [selectedUsers, setSelectedUsers] = useState([]);
  const navigate = useNavigate();

  useEffect(() => {
    const roleId = getRoleId();
    if (roleId !== '2' && roleId !== '9') {
      navigate('/chat'); // or some error page
    }
  }, [navigate]);

  useEffect(() => {
    // Fetch users from backend
    api.get('/auth/users')
      .then(res => {
        console.log('Fetched users:', res.data);
        setUsers(res.data.users || res.data);
      })
      .catch((err) => {
        console.error('Error fetching users:', err);
        setUsers([]);
      });
    // Fetch roles from backend
    api.get('/auth/roles')
      .then(res => {
        console.log('Fetched roles:', res.data);
        setRoles(res.data.roles || res.data);
      })
      .catch((err) => {
        console.error('Error fetching roles:', err);
        setRoles([]);
      });
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedUserSearch(userSearch);
    }, 300);
    return () => clearTimeout(timer);
  }, [userSearch]);

  const handleRoleChange = (id, newRole) => {
    setUsers((prev) =>
      prev.map((user) =>
        user.id === id ? { ...user, role: newRole } : user
      )
    );
    // Get current admin user id from sessionStorage
    const assigned_by_id = sessionStorage.getItem('user_id');
    // Send role update to backend
    api.post(`/auth/update-role`, { id, role: newRole, assigned_by_id })
      .then(res => {
        if (res.data && res.data.success) {
          toast.success('Role assigned successfully!');
        } else {
          toast.error(res.data.error || 'Role assignment failed!');
        }
      })
      .catch(() => {
        toast.error('Role assignment failed!');
      });
  };

  const handleLogout = () => {
    sessionStorage.removeItem('token');
    navigate('/login');
  };

  return (
    <div style={{ background: isInline ? "transparent" : themeStyles.background, minHeight: isInline ? "auto" : "100vh", padding: isInline ? "0" : "1rem", fontFamily: "'Inter', 'Segoe UI', 'Arial', sans-serif", color: themeStyles.color, width: "100%" }}>
            <div style={{ display: "flex", gap: "0.5rem", marginBottom: "1rem", padding: "0.25rem", background: themeStyles.cardBg, border: `1px solid ${themeStyles.border}`, boxShadow: `0 2px 8px ${themeStyles.shadow}` }}>
        <button
          style={{
            background: activeTab === "users" ? themeStyles.inputBg : "transparent",
            color: themeStyles.color,
            border: "none",
            padding: "12px 24px",
            fontSize: "0.95rem",
            fontFamily: themeStyles.fontFamily || 'inherit',
            fontWeight: "400",
            cursor: "pointer",
            transition: "all 0.2s ease",
            boxShadow: activeTab === "users" ? `0 2px 8px ${themeStyles.shadow}` : "none",
            flex: 1,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "8px"
          }}
          onMouseEnter={(e) => {
            if (activeTab !== "users") {
              e.currentTarget.style.background = themeStyles.hoverBg;
              e.currentTarget.style.transform = "translateY(-1px)";
            }
          }}
          onMouseLeave={(e) => {
            if (activeTab !== "users") {
              e.currentTarget.style.background = "transparent";
              e.currentTarget.style.transform = "translateY(0)";
            }
          }}
          onClick={() => setActiveTab("users")}
        >
          <FiUsers size={18} color={themeStyles.color} />
          Users
        </button>
        <button
          style={{
            background: activeTab === "projects" ? themeStyles.inputBg : "transparent",
            color: themeStyles.color,
            border: "none",
            padding: "12px 24px",
            fontSize: "0.95rem",
            fontFamily: themeStyles.fontFamily || 'inherit',
            fontWeight: "400",
            cursor: "pointer",
            transition: "all 0.2s ease",
            boxShadow: activeTab === "projects" ? `0 2px 8px ${themeStyles.shadow}` : "none",
            flex: 1,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "8px"
          }}
          onMouseEnter={(e) => {
            if (activeTab !== "projects") {
              e.currentTarget.style.background = themeStyles.hoverBg;
              e.currentTarget.style.transform = "translateY(-1px)";
            }
          }}
          onMouseLeave={(e) => {
            if (activeTab !== "projects") {
              e.currentTarget.style.background = "transparent";
              e.currentTarget.style.transform = "translateY(0)";
            }
          }}
          onClick={() => setActiveTab("projects")}
        >
          <FiFolder size={18} color={themeStyles.color} />
          Projects
        </button>
        <button
          style={{
            background: activeTab === "reports" ? themeStyles.inputBg : "transparent",
            color: themeStyles.color,
            border: "none",
            padding: "12px 24px",
            fontSize: "0.95rem",
            fontFamily: themeStyles.fontFamily || 'inherit',
            fontWeight: "400",
            cursor: "pointer",
            transition: "all 0.2s ease",
            boxShadow: activeTab === "reports" ? `0 2px 8px ${themeStyles.shadow}` : "none",
            flex: 1,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "8px"
          }}
          onMouseEnter={(e) => {
            if (activeTab !== "reports") {
              e.currentTarget.style.background = themeStyles.hoverBg;
              e.currentTarget.style.transform = "translateY(-1px)";
            }
          }}
          onMouseLeave={(e) => {
            if (activeTab !== "reports") {
              e.currentTarget.style.background = "transparent";
              e.currentTarget.style.transform = "translateY(0)";
            }
          }}
          onClick={() => setActiveTab("reports")}
        >
          <FiBarChart size={18} color={themeStyles.color} />
          Reports
        </button>
      </div>
      {activeTab === "users" && (
        <div style={{ background: themeStyles.cardBg, boxShadow: "0 2px 8px rgba(0,0,0,0.15)", padding: "1rem", display: "flex", flexDirection: "column" }}>
          {!isInline && (
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
              <h2 style={{ color: themeStyles.color, margin: 0, fontFamily: themeStyles.fontFamily || 'inherit' }}>Users</h2>
              <input
                type="text"
                placeholder="Search users..."
                value={userSearch}
                onChange={(e) => setUserSearch(e.target.value)}
                style={{
                  padding: "0.5rem 1rem",
                  borderRadius: "0.5rem",
                  border: `1px solid ${themeStyles.border}`,
                  background: themeStyles.inputBg,
                  color: themeStyles.color,
                  fontSize: "1rem",
                  fontFamily: themeStyles.fontFamily || 'inherit',
                  width: "200px"
                }}
              />
            </div>
          )}
          <div style={{ flexGrow: 1, overflowY: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse", marginTop: "0.5rem", border: `1px solid ${themeStyles.border}`, background: themeStyles.cardBg, boxShadow: "0 2px 8px rgba(0,0,0,0.15)" }}>
              <thead>
                <tr>
                  <th style={{ padding: "0.5rem", textAlign: "left", border: `1px solid ${themeStyles.border}`, background: themeStyles.inputBg, color: themeStyles.color, fontWeight: 700, position: "sticky", top: 0, zIndex: 2, boxShadow: "0 2px 2px -2px rgba(0,0,0,0.1)" }}>EMAIL</th>
                  <th style={{ padding: "0.5rem", textAlign: "left", border: `1px solid ${themeStyles.border}`, background: themeStyles.inputBg, color: themeStyles.color, fontWeight: 700, position: "sticky", top: 0, zIndex: 2, boxShadow: "0 2px 2px -2px rgba(0,0,0,0.1)" }}>ROLE</th>
                  <th style={{ padding: "0.5rem", textAlign: "left", border: `1px solid ${themeStyles.border}`, background: themeStyles.inputBg, color: themeStyles.color, fontWeight: 700, position: "sticky", top: 0, zIndex: 2, boxShadow: "0 2px 2px -2px rgba(0,0,0,0.1)" }}>ACTIONS</th>
                </tr>
              </thead>
              <tbody>
                {(users && Array.isArray(users) ? users.filter(user =>
                  user.email.toLowerCase().includes(debouncedUserSearch.toLowerCase()) ||
                  (user.role && user.role.toLowerCase().includes(debouncedUserSearch.toLowerCase()))
                ) : []).map((user) => (
                  <tr key={user.id} style={{ background: selectedUsers.includes(user.id) ? themeStyles.hoverBg : themeStyles.cardBg, color: themeStyles.color, transition: "background 0.2s ease" }} onMouseEnter={() => setSelectedUsers([user.id])}>
                    <td style={{ padding: "0.5rem", textAlign: "left", border: `1px solid ${themeStyles.border}`, background: "transparent", color: themeStyles.color }}>
                      <span style={{ fontWeight: "normal" }}>{user.email}</span>
                    </td>
                    <td style={{ padding: "0.5rem", textAlign: "left", border: `1px solid ${themeStyles.border}`, background: "transparent", color: themeStyles.color }}>
                      <span style={{ fontWeight: "normal", color: selectedUsers.includes(user.id) ? themeStyles.color : (user.role === 'Admin' ? themeStyles.error : user.role === 'Domain Expert' ? themeStyles.warning : themeStyles.color) }}>
                        {user.role || 'User'}
                      </span>
                    </td>
                    <td style={{ padding: "0.5rem", textAlign: "left", border: `1px solid ${themeStyles.border}`, background: "transparent", color: themeStyles.color }}>
                      {user.role === 'Admin' ? (
                        <div style={{ display: "flex", alignItems: "center", gap: "8px", color: themeStyles.muted }}>
                          <span>🔒</span>
                          <span style={{ fontStyle: "italic" }}>System Admin</span>
                        </div>
                      ) : (
                        <select
                          value={user.role ? user.role : (roles.length > 0 ? roles[0].role_name : '')}
                          onChange={(e) =>
                            handleRoleChange(
                              user.id,
                              e.target.value
                            )
                          }
                          style={{
                            padding: "4px 8px",
                            borderRadius: "8px",
                            border: `1px solid ${themeStyles.border}`,
                            fontSize: "0.9rem",
                            fontFamily: themeStyles.fontFamily || 'inherit',
                            background: themeStyles.inputBg,
                            color: themeStyles.color,
                            cursor: "pointer",
                            minWidth: "140px",
                            transition: "border-color 0.2s ease"
                          }}
                          onFocus={(e) => e.target.style.borderColor = themeStyles.accent}
                          onBlur={(e) => e.target.style.borderColor = themeStyles.border}
                        >
                          {roles && roles.map((role) => (
                            <option key={role.id} value={role.role_name} style={{ background: themeStyles.inputBg, color: themeStyles.color }}>
                              {role.role_name}
                            </option>
                          ))}
                        </select>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
      {activeTab === "projects" && (
        <div style={{ background: themeStyles.cardBg, boxShadow: "0 2px 8px rgba(0,0,0,0.15)", padding: "1rem", display: "flex", flexDirection: "column" }}>
          <ModernProjectsTab />
        </div>
      )}
      {activeTab === "reports" && (
        <ReportsPage userRole="admin" />
      )}
    </div>
  );
}
