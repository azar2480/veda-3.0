import React from 'react';
import { useNavigate } from 'react-router-dom';

export default function ProjectDropdown({
  projects,
  currentProject,
  showProjectDropdown,
  setShowProjectDropdown,
  setCurrentProject,
}) {
  const navigate = useNavigate();
  return (
    <div className="relative px-4 py-2">
      <button
        onClick={() => setShowProjectDropdown(!showProjectDropdown)}
        className="w-full flex items-center justify-center space-x-2 px-4 py-3 bg-black text-white text-base font-bold rounded-lg shadow hover:bg-gray-900"
      >
        <span>{currentProject ? currentProject.project_name : 'Select Project'}</span>
        <span>▼</span>
      </button>
      {showProjectDropdown && (
        <div className="absolute top-full left-0 mt-1 w-64 bg-[#FFFFFF] border border-[#E5E5E5] rounded-lg shadow-lg z-50">
          {projects.map((project) => (
            <button
              key={project.project_id + '-' + projects.indexOf(project)}
              onClick={() => { 
                setCurrentProject(project); 
                setShowProjectDropdown(false); 
                navigate(`/chat?project_id=${project.project_id}`);
              }}
              className={`w-full text-left px-4 py-2 text-sm hover:bg-[#EDEDED] ${project.project_id === currentProject?.project_id ? 'bg-[#F0F0F0] text-[#202123] font-medium' : 'text-[#6B6C7B]'}`}
            >
              <div className="flex items-center space-x-2">
                {project.is_public ? (
                  <span className="text-green-600 text-lg" title="Public Project">🌐</span>
                ) : (
                  <span className="text-orange-600 text-lg" title="Private Project">🔒</span>
                )}
                <div>
                  <div className="font-medium">{project.project_name}</div>
                  <div className="text-xs text-[#6B6C7B]">ID: {project.project_id}</div>
                </div>
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
