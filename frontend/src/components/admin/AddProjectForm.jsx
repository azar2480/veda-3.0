import { useState, useEffect } from 'react';
import { useTheme } from '../../contexts/ThemeContext';
import api from '../../api/axios';
import { toast } from 'react-toastify';
import { getUserId } from '../../utils/storage';

export default function AddProjectForm({ onCreate, onCancel, isEdit = false, projectData = null, existingFiles: propExistingFiles = [], setExistingFiles: propSetExistingFiles = null }) {
  const { themeStyles } = useTheme();
  const [projectName, setProjectName] = useState(projectData?.name || "");
  const [files, setFiles] = useState([]);
  const [existingFiles, setExistingFiles] = useState(propExistingFiles);
  const [isPublic, setIsPublic] = useState(projectData?.visibility === "public");
  const [dragActive, setDragActive] = useState(false);
  const [hasFetched, setHasFetched] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (propExistingFiles.length > 0) {
      console.log('Setting existing files:', propExistingFiles);
      setExistingFiles(propExistingFiles);
    } else if (isEdit && projectData?.id && !hasFetched) {
      console.log('Fetching documents for project:', projectData.id);
      setHasFetched(true);
      api.get(`/projects/${projectData.id}/documents`)
        .then((res) => {
          console.log('Documents response:', res.data);
          console.log('Documents array:', res.data.documents);
          if (res.data.success) {
            setExistingFiles(res.data.documents.map(doc => ({
              id: doc.id,
              name: doc.original_file_name || doc.file_name,
              extension: doc.file_extension
            })));
          }
        })
        .catch((err) => {
          console.error("Failed to fetch existing files", err);
        });
    }
  }, [propExistingFiles, isEdit, projectData?.id, hasFetched]);

  const handleFileChange = (e) => {
    const selectedFiles = Array.from(e.target.files);
    setFiles((prev) => {
      const existingNames = [...prev.map(f => f.name), ...existingFiles.map(f => f.name)];
      const newFiles = selectedFiles.filter(f => {
        if (existingNames.includes(f.name)) {
          toast.error(`File ${f.name} is already added or exists in the project.`);
          return false;
        }
        if (f.size > 10 * 1024 * 1024) {
          toast.error(`File ${f.name} is too large. Max size is 10MB.`);
          return false;
        }
        return true;
      });
      return [...prev, ...newFiles];
    });
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFileChange({ target: { files: e.dataTransfer.files } });
    }
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    setDragActive(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    setDragActive(false);
  };

  const handleRemoveFile = (name) => {
    setFiles((prev) => prev.filter((file) => file.name !== name));
  };

  const handleRemoveExistingFile = async (id) => {
    try {
      const res = await api.post(`/documents/${id}/request-delete`);
      if (res.data.success) {
        setExistingFiles((prev) => prev.filter((file) => file.id !== id));
        toast.success('Document marked for deletion');
      } else {
        toast.error('Failed to request deletion');
      }
    } catch (err) {
      console.error('Error requesting deletion:', err);
      toast.error('Error requesting deletion');
    }
  };

  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsSubmitting(true);
    const formData = new FormData();
    formData.append('project_name', projectName);
    const ownerId = getUserId();
    if (!ownerId || isNaN(ownerId)) {
      toast.error('Owner ID missing or invalid. Please log in again.');
      setIsSubmitting(false);
      return;
    }
    formData.append('owner_id', ownerId);
    formData.append('is_public', isPublic);

    if (isEdit && projectData) {
      // For edit, send existing files to keep and new files to add
      existingFiles.forEach(file => {
        formData.append('existing_files', JSON.stringify({ id: file.id, name: file.original_file_name }));
      });
      // If new files are added, set to pending approval
      if (files.length > 0) {
        formData.append('is_approved', 0);
      }
    }

    files.forEach(file => {
      formData.append('files', file);
    });

    try {
      const url = isEdit ? `/projects/${projectData.id}` : '/projects/create';
      const method = isEdit ? 'put' : 'post';
      const response = await api[method](url, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      if (response.data.success) {
        toast.success(isEdit ? 'Project updated!' : 'Project created! ID: ' + response.data.project_id);
        setProjectName("");
        setFiles([]);
        setExistingFiles([]);
        setIsPublic(false);
        setDragActive(false);
        if (onCreate) onCreate();
      } else {
        toast.error('Error: ' + response.data.error);
      }
    } catch (error) {
      if (error.response && error.response.data && error.response.data.error) {
        toast.error('Error: ' + error.response.data.error);
      } else {
        toast.error('Request failed: ' + error.message);
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <>
      <form style={{ maxWidth: "80rem", margin: "0 auto", background: themeStyles.cardBg, padding: "2.5rem", borderRadius: "1rem", boxShadow: "0 10px 15px -3px rgba(0,0,0,0.1)", border: "1px solid #374151" }} onSubmit={handleSubmit}>
        {error && <div style={{ marginBottom: "1rem", color: "#E74C3C", textAlign: "center", fontWeight: 600, fontSize: "1rem" }}>{error}</div>}
        <h2 style={{ fontSize: "1.875rem", fontWeight: 800, marginBottom: "2rem", textAlign: "center", color: themeStyles.color, letterSpacing: "-0.025em" }}>{isEdit ? 'Edit Project' : 'Create Project'}</h2>
        <div style={{ marginBottom: "2rem" }}>
          <label style={{ display: "block", fontSize: "1.125rem", fontWeight: 600, marginBottom: "0.75rem", color: themeStyles.color }}>Project Name</label>
          <input
            type="text"
            style={{ width: "100%", padding: "1rem", border: "2px solid #374151", borderRadius: "0.5rem", outline: "none", fontSize: "1.125rem", transition: "border-color 0.2s", background: themeStyles.inputBg, color: themeStyles.color }}
            value={projectName}
            onChange={(e) => setProjectName(e.target.value)}
            placeholder="eg. HR Project"
            required
            onFocus={(e) => e.target.style.borderColor = "#3b82f6"}
            onBlur={(e) => e.target.style.borderColor = "#374151"}
          />
        </div>
    {/* Owner ID is now taken from sessionStorage, not user input */}
        <div style={{ marginBottom: "2rem", border: "2px dashed", borderColor: dragActive ? "#3b82f6" : "#374151", borderRadius: "0.75rem", padding: "1.5rem", background: dragActive ? themeStyles.cardBg : themeStyles.inputBg, position: "relative" }}
          onDrop={handleDrop}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
        >
          <h3 style={{ fontSize: "1.25rem", fontWeight: 700, marginBottom: "0.5rem", color: themeStyles.color }}>Files</h3>
          <p style={{ fontSize: "0.875rem", color: themeStyles.color, marginBottom: "1rem" }}>Drag & drop files here, or click to select. You can upload multiple files at once.</p>
          <input
            id="add-project-file-input"
            type="file"
            multiple
            onChange={handleFileChange}
            style={{ display: "none" }}
          />
          <label htmlFor="add-project-file-input" style={{ cursor: "pointer", display: "flex", alignItems: "center", justifyContent: "center", padding: "0.75rem 1.5rem", background: "#3b82f6", color: "#fff", borderRadius: "0.5rem", fontWeight: 700, transition: "background 0.2s", marginBottom: "1rem" }}>
            Select Files
          </label>
          <div style={{ marginBottom: "0.5rem", fontSize: "0.875rem", fontWeight: 500, color: themeStyles.color }}>Number of files selected: {files.length + existingFiles.length}</div>
          <table style={{ width: "100%", marginTop: "1rem", borderCollapse: "collapse", borderRadius: "0.5rem", overflow: "hidden" }}>
            <thead>
              <tr style={{ background: themeStyles.inputBg }}>
                <th style={{ padding: "0.5rem 0.75rem", textAlign: "left", color: themeStyles.color }}>Source</th>
                <th style={{ padding: "0.5rem 0.75rem", textAlign: "left", color: themeStyles.color }}>Original File Name</th>
                <th style={{ padding: "0.5rem 0.75rem", textAlign: "left", color: themeStyles.color }}>File Size</th>
                <th style={{ padding: "0.5rem 0.75rem", textAlign: "left", color: themeStyles.color }}>File Type</th>
                <th style={{ padding: "0.5rem 0.75rem", textAlign: "left", color: themeStyles.color }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {files.length === 0 && existingFiles.length === 0 ? (
                <tr>
                  <td colSpan={5} style={{ textAlign: "center", padding: "1rem", color: themeStyles.color }}>No files selected</td>
                </tr>
              ) : (
                <>
                  {existingFiles.map((file) => (
                    <tr key={`existing-${file.id}`} style={{ transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.inputBg} onMouseLeave={(e) => e.currentTarget.style.background = "transparent"}>
                      <td style={{ padding: "0.5rem 0.75rem", color: themeStyles.color }}>Existing</td>
                      <td style={{ padding: "0.5rem 0.75rem", fontWeight: 600, color: themeStyles.color }}>{file.name}</td>
                      <td style={{ padding: "0.5rem 0.75rem", color: themeStyles.color }}>N/A</td>
                      <td style={{ padding: "0.5rem 0.75rem", color: themeStyles.color }}>{file.extension || 'Unknown'}</td>
                      <td style={{ padding: "0.5rem 0.75rem" }}>
                        <button
                          type="button"
                          style={{ color: "#E74C3C", background: "none", border: "none", fontWeight: 600, padding: "0.25rem 0.75rem", borderRadius: "0.25rem", cursor: "pointer" }}
                          onClick={() => handleRemoveExistingFile(file.id)}
                          onMouseEnter={(e) => e.currentTarget.style.color = "#ff6b6b"}
                          onMouseLeave={(e) => e.currentTarget.style.color = "#E74C3C"}
                        >
                          Remove
                        </button>
                      </td>
                    </tr>
                  ))}
                  {files.map((file) => (
                    <tr key={`new-${file.name}`} style={{ transition: "background 0.2s" }} onMouseEnter={(e) => e.currentTarget.style.background = themeStyles.inputBg} onMouseLeave={(e) => e.currentTarget.style.background = "transparent"}>
                      <td style={{ padding: "0.5rem 0.75rem", color: themeStyles.color }}>New</td>
                      <td style={{ padding: "0.5rem 0.75rem", fontWeight: 600, color: themeStyles.color }}>{file.name}</td>
                      <td style={{ padding: "0.5rem 0.75rem", color: themeStyles.color }}>{(file.size / 1024).toFixed(1)} KB</td>
                      <td style={{ padding: "0.5rem 0.75rem", color: themeStyles.color }}>{file.type || 'Unknown'}</td>
                      <td style={{ padding: "0.5rem 0.75rem" }}>
                        <button
                          type="button"
                          style={{ color: "#E74C3C", background: "none", border: "none", fontWeight: 600, padding: "0.25rem 0.75rem", borderRadius: "0.25rem", cursor: "pointer" }}
                          onClick={() => handleRemoveFile(file.name)}
                          onMouseEnter={(e) => e.currentTarget.style.color = "#ff6b6b"}
                          onMouseLeave={(e) => e.currentTarget.style.color = "#E74C3C"}
                        >
                          Remove
                        </button>
                      </td>
                    </tr>
                  ))}
                </>
              )}
            </tbody>
          </table>
        </div>
        <div style={{ marginBottom: "2rem", display: "none" }}>
          <label style={{ marginRight: "0.75rem", fontSize: "1.125rem", fontWeight: 600, color: themeStyles.color }}>Public</label>
          <input
            type="checkbox"
            checked={isPublic}
            onChange={(e) => setIsPublic(e.target.checked)}
            style={{ width: "1.25rem", height: "1.25rem", accentColor: "#3b82f6" }}
          />
        </div>
        <div style={{ display: "flex", justifyContent: "flex-end", gap: "1rem", marginTop: "2rem" }}>
          <button
            type="submit"
            disabled={isSubmitting}
            style={{ padding: "0.75rem 2rem", background: isSubmitting ? "#9ca3af" : "#3b82f6", color: "#fff", borderRadius: "0.5rem", fontWeight: 700, fontSize: "1.125rem", transition: "background 0.2s", boxShadow: "0 1px 3px rgba(0,0,0,0.1)", border: "none", cursor: isSubmitting ? "not-allowed" : "pointer" }}
            onMouseEnter={(e) => { if (!isSubmitting) e.currentTarget.style.background = "#2563eb"; }}
            onMouseLeave={(e) => { if (!isSubmitting) e.currentTarget.style.background = "#3b82f6"; }}
          >
            {isSubmitting ? 'Processing...' : (isEdit ? 'Update' : 'Create')}
          </button>
          <button
            type="button"
            style={{ padding: "0.75rem 2rem", background: "#374151", color: "#fff", borderRadius: "0.5rem", fontWeight: 700, fontSize: "1.125rem", transition: "background 0.2s", boxShadow: "0 1px 3px rgba(0,0,0,0.1)", border: "none", cursor: "pointer" }}
            onClick={onCancel}
            onMouseEnter={(e) => e.currentTarget.style.background = "#4b5563"}
            onMouseLeave={(e) => e.currentTarget.style.background = "#374151"}
          >
            Cancel
          </button>
        </div>
      </form>
    </>
  );
}
