import React from 'react';
import { useNavigate } from 'react-router-dom';
import { FiSettings, FiLogOut, FiFolder, FiMessageSquare } from 'react-icons/fi';
import ProjectDropdown from '../admin/ProjectDropdown';
import DocumentList from '../chat/DocumentList';
import { useTheme } from '../../contexts/ThemeContext';

export default function Sidebar({
  projects = [],
  conversations = [],
  documents = [],
  currentProject,
  showDocuments,
  setShowDocuments,
  showProjectDropdown,
  setShowProjectDropdown,
  setCurrentProject,
  setSidebarOpen,
}) {
  const [searchTerm, setSearchTerm] = React.useState('');
  const [showProjectsMenu, setShowProjectsMenu] = React.useState(false);
  const navigate = useNavigate();
  const { themeStyles } = useTheme();

  // Debug: avoid render errors when props are undefined and trace state
  React.useEffect(() => {
    console.log('Sidebar mounted or projects updated:', projects);
  }, [projects]);

  React.useEffect(() => {
    console.log('showProjectsMenu changed:', showProjectsMenu);
  }, [showProjectsMenu]);

  const handleLogout = () => {
    const keys = ['token', 'user_id', 'role_id', 'user_email'];
    keys.forEach(key => {
      localStorage.removeItem(key);
      sessionStorage.removeItem(key);
    });
    navigate('/login');
  };
  return (
  <div className="w-[260px] flex flex-col shadow-lg flex-shrink-0" style={{height: '100vh', overflowY: 'auto', backgroundColor: themeStyles.cardBg, borderRight: `1px solid ${themeStyles.border}`}}>
      <div className="p-4 border-b flex items-center justify-between" style={{borderColor: themeStyles.border}}>
        <h3 className="text-lg font-bold" style={{color: themeStyles.color}}>Veda</h3>
      </div>
      <div className="px-4 py-3 border-b" style={{borderColor: themeStyles.border, backgroundColor: themeStyles.cardBg}}>
         <ProjectDropdown
        projects={projects}
        currentProject={currentProject}
        showProjectDropdown={showProjectDropdown}
        setShowProjectDropdown={setShowProjectDropdown}
        setCurrentProject={setCurrentProject}
      />
  <button className="w-full px-4 py-3 bg-green-900 text-green-100 text-base font-bold rounded-lg shadow hover:bg-green-800 transition-all">New Chat</button>
      </div>
      {/* Menu Items */}
      <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
        {/* Admin menu */}
        {(sessionStorage.getItem('role_id') === '2' || sessionStorage.getItem('role_id') === '9') && (
          <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s", backgroundColor: "transparent" }} onMouseEnter={(e) => e.currentTarget.style.backgroundColor = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.backgroundColor = "transparent"} onClick={() => navigate('/admin')}>
            <FiSettings style={{ color: "#3b82f6", fontSize: "1.2rem" }} />
            Admin
          </li>
        )}
        {/* My Dislike Reports menu for any logged-in user */}
        {sessionStorage.getItem('user_id') && (
          <li style={{ display: "flex", alignItems: "center", gap: "12px", margin: "8px 0", padding: "12px 20px", borderRadius: "8px", color: themeStyles.color, cursor: "pointer", transition: "background 0.2s", backgroundColor: "transparent" }} onMouseEnter={(e) => e.currentTarget.style.backgroundColor = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.backgroundColor = "transparent"} onClick={() => navigate('/my-dislike-reports')}>
            <FiMessageSquare style={{ color: "#eab308", fontSize: "1.2rem" }} />
            My Dislike Reports
          </li>
        )}
        <li
          data-testid="sidebar-projects"
          style={{
            display: "flex",
            alignItems: "center",
            gap: "12px",
            margin: "8px 0",
            padding: "12px 20px",
            borderRadius: "8px",
            color: themeStyles.color,
            cursor: "pointer",
            transition: "background 0.2s",
            backgroundColor: "transparent"
          }}
          onMouseEnter={(e) => e.currentTarget.style.backgroundColor = themeStyles.hoverBg}
          onMouseLeave={(e) => e.currentTarget.style.backgroundColor = "transparent"}
          onClick={() => setShowProjectsMenu(prev => !prev)}
        >
          <FiFolder style={{fontSize: "1.2rem"}} />
          <span style={{flex: '1 1 auto'}}>{'Projects'}</span>
          <span style={{marginLeft: "auto"}}>{showProjectsMenu ? '▼' : '▶'}</span>
        </li>
      </ul>
      {showProjectsMenu && (
        <div className="px-4 py-3 space-y-2">
          <div className="space-y-1 max-h-48 overflow-y-auto">
            {projects.length > 0 ? projects.map((project) => (
              <button
                key={project.project_id}
                onClick={() => navigate(`/chat?project_id=${project.project_id}`)}
                className="w-full text-left px-3 py-2 text-sm rounded-lg"
                style={{
                  color: themeStyles.color,
                  backgroundColor: currentProject && currentProject.project_id === project.project_id ? themeStyles.selectedBg : "transparent",
                  border: "none"
                }}
                onMouseEnter={(e) => { if (!(currentProject && currentProject.project_id === project.project_id)) e.currentTarget.style.backgroundColor = themeStyles.hoverBg; }}
                onMouseLeave={(e) => { if (!(currentProject && currentProject.project_id === project.project_id)) e.currentTarget.style.backgroundColor = "transparent"; }}
              >
                <div className="flex items-center space-x-2">
                  {project.is_public ? (
                    <span className="text-green-600 text-lg">🌐</span>
                  ) : (
                    <span className="text-orange-600 text-lg">🔒</span>
                  )}
                  <span className="truncate">{project.project_name}</span>
                </div>
              </button>
            )) : (
              <div className="px-3 py-2 text-sm" style={{color: themeStyles.color}}>No projects available</div>
            )}
          </div>
        </div>
      )}
      <div className="px-4 py-3 space-y-2 flex-1">
        <h4 className="text-sm font-medium mb-2 flex items-center gap-2" style={{color: themeStyles.color}}>
          <FiMessageSquare style={{fontSize: "1rem"}} />
          Recent Conversations
        </h4>
        <input
          type="text"
          placeholder="Search conversations..."
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          className="w-full px-3 py-2 rounded-lg border focus:outline-none focus:ring-2 focus:ring-blue-500"
          style={{backgroundColor: themeStyles.inputBg, color: themeStyles.color, borderColor: themeStyles.border}}
        />
        <div className="max-h-96 overflow-y-auto space-y-1">
          {conversations.filter(conv => conv.title.toLowerCase().includes(searchTerm.toLowerCase())).map((conv) => (
            <div key={conv.id + '-' + conversations.indexOf(conv)} className="px-3 py-2 rounded-lg cursor-pointer" style={{color: themeStyles.color, backgroundColor: "transparent"}} onMouseEnter={(e) => e.currentTarget.style.backgroundColor = themeStyles.hoverBg} onMouseLeave={(e) => e.currentTarget.style.backgroundColor = "transparent"}>
              <span className="text-sm font-medium">{conv.title}</span>
            </div>
          ))}
        </div>
      </div>
  {showDocuments && <DocumentList documents={documents} />}
  <div style={{ padding: "0 0 24px 0", textAlign: "center" }}>
    <button
      type="button"
      style={{
        background: "none",
        border: "none",
        borderRadius: "8px",
        padding: "12px 20px",
        cursor: "pointer",
        width: "100%",
        fontWeight: 600,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        gap: "12px",
        pointerEvents: "auto",
        color: themeStyles.color
      }}
      onClick={handleLogout}
    >
      <FiLogOut style={{ color: "#3498db", fontSize: "1.2rem" }} />
      Log Out
    </button>
  </div>
  <button onClick={() => setShowDocuments(!showDocuments)} className="px-4 py-2 text-sm border-t" style={{color: themeStyles.color, borderColor: themeStyles.border}}>{showDocuments ? 'Hide Documents' : 'Show Documents'}</button>
    </div>
  );
}
