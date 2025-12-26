import React, { useState, useEffect } from 'react';
import { FiX, FiBox, FiLock, FiGlobe } from 'react-icons/fi';
import api from '../api/axios';
import { getToken } from '../utils/storage';
import { toast } from 'react-toastify';
import { useTheme } from '../contexts/ThemeContext';

export default function ProjectSelectionDialog({ isOpen, onClose, onProjectSelect }) {
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const { themeStyles } = useTheme();

  // Function to generate random vibrant colors
  const getRandomColor = (index) => {
    const colors = [
      '#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7',
      '#DDA0DD', '#98D8C8', '#F7DC6F', '#BB8FCE', '#85C1E9',
      '#F8C471', '#82E0AA', '#F1948A', '#85C1E9', '#D7BDE2'
    ];
    return colors[index % colors.length];
  };

  useEffect(() => {
    if (isOpen) {
      fetchProjects();
    }
  }, [isOpen]);

  const fetchProjects = async () => {
    setLoading(true);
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
      console.log('ProjectSelectionDialog API response:', res.data);
      setProjects(res.data.projects || res.data || []);
    } catch (error) {
      console.error('Error fetching projects:', error);
      setProjects([]);
    } finally {
      setLoading(false);
    }
  };

  const handleProjectSelect = (project) => {
    onProjectSelect(project);
    onClose();
  };

  const handleClose = () => {
    // If no project is selected and user closes, select default project
    if (projects.length > 0) {
      // Try to find a project with "HR" or "Human Resource" in the name
      const hrProject = projects.find(project =>
        project.project_name.toLowerCase().includes('hr') ||
        project.project_name.toLowerCase().includes('human resource')
      );
      const defaultProject = hrProject || projects[0];
      onProjectSelect(defaultProject);
      toast.success(`Selected default project: ${defaultProject.project_name}`);
    }
    onClose();
  };

  const filteredProjects = projects.filter(project =>
    project.project_name.toLowerCase().includes(searchTerm.toLowerCase())
  );

  const getProjectColor = (index) => {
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
    return colors[index % colors.length];
  };

  if (!isOpen) return null;

  return (
    <div style={{
      position: 'fixed',
      top: 0,
      left: 0,
      right: 0,
      bottom: 0,
      backgroundColor: themeStyles.overlay || 'rgba(0,0,0,0.5)',
      display: 'flex',
      justifyContent: 'center',
      alignItems: 'center',
      zIndex: 1000
    }}>
      <div style={{
        backgroundColor: themeStyles.cardBg,
        borderRadius: '16px',
        padding: '24px',
        width: '90%',
        maxWidth: '1200px',
        maxHeight: '80vh',
        overflow: 'hidden',
        boxShadow: themeStyles.shadow
      }}>
        {/* Header */}
        <div style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          marginBottom: '24px',
          borderBottom: `1px solid ${themeStyles.border}`,
          paddingBottom: '16px'
        }}>
          <h2 style={{
            margin: 0,
            fontSize: '1.5rem',
            fontWeight: 'bold',
            color: themeStyles.color
          }}>
            Select a Project
          </h2>
          <button
            onClick={handleClose}
            style={{
              background: 'none',
              border: 'none',
              cursor: 'pointer',
              padding: '8px',
              borderRadius: '6px',
              color: themeStyles.muted,
              transition: 'background-color 0.2s'
            }}
            onMouseEnter={(e) => e.target.style.backgroundColor = themeStyles.hoverBg}
            onMouseLeave={(e) => e.target.style.backgroundColor = 'transparent'}
          >
            <FiX size={20} />
          </button>
        </div>

        {/* Search Box */}
        <div style={{
          marginBottom: '24px'
        }}>
          <input
            type="text"
            placeholder="Search projects..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            style={{
              width: '100%',
              padding: '12px 16px',
              border: `1px solid ${themeStyles.border}`,
              borderRadius: '8px',
              fontSize: '1rem',
              backgroundColor: themeStyles.inputBg,
              color: themeStyles.color,
              outline: 'none',
              transition: 'border-color 0.2s'
            }}
            onFocus={(e) => e.target.style.borderColor = themeStyles.accent}
            onBlur={(e) => e.target.style.borderColor = themeStyles.border}
          />
        </div>

        {/* Projects Grid */}
        <div style={{
          maxHeight: '400px',
          overflowY: 'auto',
          paddingRight: '8px'
        }}>
          {loading ? (
            <div style={{
              display: 'flex',
              justifyContent: 'center',
              alignItems: 'center',
              padding: '48px'
            }}>
              <div className="w-8 h-8 border-4 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
              <span style={{ marginLeft: '12px', color: themeStyles.muted }}>Loading projects...</span>
            </div>
          ) : projects.length === 0 ? (
            <div style={{
              textAlign: 'center',
              padding: '48px',
              color: themeStyles.muted
            }}>
              No projects available
            </div>
          ) : (
            <div style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))',
              gap: '16px'
            }}>
              {filteredProjects.map((project, index) => (
                <div
                  key={project.project_id}
                  onClick={() => handleProjectSelect(project)}
                  style={{
                    backgroundColor: themeStyles.cardBg,
                    border: `1px solid ${themeStyles.border}`,
                    borderRadius: '12px',
                    padding: '20px',
                    cursor: 'pointer',
                    transition: 'all 0.2s',
                    boxShadow: themeStyles.shadow,
                    display: 'flex',
                    flexDirection: 'column',
                    alignItems: 'center',
                    textAlign: 'center'
                  }}
                  onMouseEnter={(e) => {
                    e.target.style.borderColor = themeStyles.accent;
                    e.target.style.boxShadow = themeStyles.shadow;
                    e.target.style.transform = 'translateY(-2px)';
                  }}
                  onMouseLeave={(e) => {
                    e.target.style.borderColor = themeStyles.border;
                    e.target.style.boxShadow = themeStyles.shadow;
                    e.target.style.transform = 'translateY(0)';
                  }}
                >
                  {/* Project Icon */}
                  <div style={{
                    width: '48px',
                    height: '48px',
                    borderRadius: '12px',
                    backgroundColor: getRandomColor(index),
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    marginBottom: '12px',
                    boxShadow: '0 4px 6px rgba(0,0,0,0.1)'
                  }}>
                    <FiBox style={{ color: 'white', fontSize: '1.5rem' }} />
                  </div>

                  {/* Project Name */}
                  <h3 style={{
                    margin: '0 0 8px 0',
                    fontSize: '1rem',
                    fontWeight: '600',
                    color: themeStyles.color,
                    lineHeight: '1.2'
                  }}>
                    {project.project_name}
                  </h3>

                  {/* Project Type Indicator */}
                  <div style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '4px',
                    fontSize: '0.75rem',
                    color: themeStyles.muted
                  }}>
                    {project.is_public ? (
                      <>
                        <FiGlobe size={12} />
                        <span>Public</span>
                      </>
                    ) : (
                      <>
                        <FiLock size={12} />
                        <span>Private</span>
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Footer */}
        <div style={{
          marginTop: '24px',
          paddingTop: '16px',
          borderTop: `1px solid ${themeStyles.border}`,
          textAlign: 'center'
        }}>
          <p style={{
            margin: 0,
            fontSize: '0.875rem',
            color: themeStyles.muted
          }}>
            Choose a project to start chatting, or close this dialog to select the first project automatically.
          </p>
        </div>
      </div>
    </div>
  );
}