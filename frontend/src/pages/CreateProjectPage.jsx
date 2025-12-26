import React, { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import Sidebar from '../components/common/Sidebar';
import AddProjectForm from '../components/admin/AddProjectForm';
import { useTheme } from '../contexts/ThemeContext';
import api from '../api/axios';
import { toast } from 'react-toastify';
import { getUserId } from '../utils/storage';

export default function CreateProjectPage(props) {
  const { themeStyles } = useTheme();
  const { project_id } = useParams();
  console.log('CreateProjectPage project_id:', project_id);
  const [isEditMode, setIsEditMode] = useState(false);
  const [editingProject, setEditingProject] = useState(null);
  const [existingFiles, setExistingFiles] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (project_id) {
      setIsEditMode(true);
      setLoading(true);
      // Fetch project details
      api.get(`/projects/${project_id}`)
        .then(res => {
          console.log('Fetched project:', res.data);
          if (res.data.success) {
            setEditingProject(res.data.project);
          } else {
            toast.error('Failed to load project');
          }
        })
        .catch(err => {
          console.error('Error loading project:', err);
          toast.error('Error loading project');
        });

      // Fetch associated documents
      api.get(`/projects/${project_id}/documents`)
        .then(res => {
          console.log('Fetched documents:', res.data);
          if (res.data.success) {
            setExistingFiles(res.data.documents);
          } else {
            setExistingFiles([]);
          }
        })
        .catch(err => {
          console.error('Error loading documents:', err);
          setExistingFiles([]);
        })
        .finally(() => setLoading(false));
    }
  }, [project_id]);

  // Dummy props for Sidebar, replace with real data as needed
  const dummyProjects = [];
  const dummyConversations = [];
  const dummyDocuments = [];
  return (
    <div style={{ height: "100vh", background: themeStyles.background }}>
      <div style={{ width: "100%", height: "100%", display: "flex", alignItems: "center", justifyContent: "center", margin: "0 auto" }}>
        {loading ? (
          <div>Loading...</div>
        ) : (
          <AddProjectForm
            isEditMode={isEditMode}
            editingProject={editingProject}
            existingFiles={existingFiles}
            setExistingFiles={setExistingFiles}
          />
        )}
      </div>
    </div>
  );
}
