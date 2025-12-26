import React, { useState, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import api from '../../api/axios';
import { getToken } from '../../utils/storage';

export default function EvidenceModal({ chunkIds, projectId, onClose }) {
  const [chunks, setChunks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [searchText, setSearchText] = useState('');
  const [activeTab, setActiveTab] = useState('evidence');
  const [projectChunks, setProjectChunks] = useState([]);
  const [loadingProject, setLoadingProject] = useState(false);
  const [projectError, setProjectError] = useState(null);
  const [projectPage, setProjectPage] = useState(1);
  const [projectHasMore, setProjectHasMore] = useState(true);
  const [loadingMoreProject, setLoadingMoreProject] = useState(false);

  useEffect(() => {
    if (chunkIds && chunkIds.length > 0) {
      console.log('Fetching chunks for IDs:', chunkIds);
      fetchChunks();
    } else {
      console.log('No chunkIds provided');
    }
  }, [chunkIds]);

  const fetchChunks = async () => {
    try {
      setLoading(true);
      setError(null);
      const token = getToken();
      console.log('Calling API with token:', !!token);
      console.log('Request data:', { chunk_ids: chunkIds });
      const response = await api.post(`/chunks/details`, {
        chunk_ids: chunkIds
      });
      console.log('API response status:', response.status);
      console.log('API response data:', response.data);
      setChunks(response.data.chunks || []);
      console.log('Set chunks:', response.data.chunks || []);
    } catch (err) {
      console.error('Error fetching chunks:', err);
      if (err.response) {
        console.error('Error response status:', err.response.status);
        console.error('Error response data:', err.response.data);
      }
      setError('Failed to load evidence. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const fetchProjectChunks = async (page = 1, append = false) => {
    try {
      if (!append) setLoadingProject(true);
      else setLoadingMoreProject(true);
      setProjectError(null);
      const token = getToken();
      const response = await api.get(`/chunks/project/${projectId}?page=${page}&limit=20`);
      const newChunks = response.data.chunks || [];
      if (append) {
        setProjectChunks(prev => [...prev, ...newChunks]);
      } else {
        setProjectChunks(newChunks);
      }
      setProjectHasMore(response.data.has_more || false);
    } catch (err) {
      console.error('Error fetching project chunks:', err);
      setProjectError('Failed to load project chunks. Please try again.');
    } finally {
      setLoadingProject(false);
      setLoadingMoreProject(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'project' && searchText && projectChunks.filter(chunk => chunk.content.toLowerCase().includes(searchText.toLowerCase())).length === 0 && projectHasMore && !loadingMoreProject) {
      loadMoreProject();
    }
  }, [searchText, projectChunks, projectHasMore, loadingMoreProject, activeTab]);

  const loadMoreProject = () => {
    const nextPage = projectPage + 1;
    setProjectPage(nextPage);
    fetchProjectChunks(nextPage, true);
  };

  return (
    <div className="fixed inset-0 bg-transparent flex items-center justify-center z-50">
      <div className="bg-white rounded-lg shadow-xl max-w-4xl w-full mx-4 max-h-[80vh] overflow-hidden">
        <div className="p-4 border-b">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-xl font-bold text-gray-900">Evidence Details</h2>
            <button
              onClick={onClose}
              className="text-gray-400 hover:text-gray-600 text-2xl font-bold"
            >
              ×
            </button>
          </div>
          <div className="flex border-b">
            <button className={`px-4 py-2 ${activeTab === 'evidence' ? 'border-b-2 border-blue-500 text-blue-600' : 'text-gray-500'}`} onClick={() => setActiveTab('evidence')}>Evidence Chunks</button>
            <button className={`px-4 py-2 ${activeTab === 'project' ? 'border-b-2 border-blue-500 text-blue-600' : 'text-gray-500'}`} onClick={() => setActiveTab('project')}>Project Chunks</button>
          </div>
        </div>
        <div className="p-4 overflow-y-auto max-h-[calc(80vh-120px)]">
          {activeTab === 'evidence' ? (
            <>
              <div className="mb-4">
                <input
                  type="text"
                  placeholder="Search evidence..."
                  value={searchText}
                  onChange={(e) => setSearchText(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              {loading ? (
                <div className="text-center py-8">
                  <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600 mx-auto"></div>
                  <p className="mt-2 text-gray-600">Loading evidence...</p>
                </div>
              ) : error ? (
                <div className="text-center py-8">
                  <p className="text-red-600">{error}</p>
                </div>
              ) : chunks.filter(chunk => chunk.content.toLowerCase().includes(searchText.toLowerCase())).length === 0 ? (
                <div className="text-center py-8">
                  <p className="text-gray-600">No evidence found.</p>
                </div>
              ) : (
                <div className="space-y-6">
                  {chunks.filter(chunk => chunk.content.toLowerCase().includes(searchText.toLowerCase())).map((chunk, index) => (
                    <div key={chunk.chunk_id} className="border border-gray-200 rounded-lg p-4">
                      <h3 className="text-lg font-semibold text-gray-800 mb-2">
                        Evidence {index + 1}: {chunk.original_file_name || chunk.file_name}
                      </h3>
                      <div className="prose prose-sm max-w-none whitespace-pre-wrap">
                        <ReactMarkdown
                          remarkPlugins={[remarkGfm]}
                          components={{
                            p: ({ children }) => <p className="mb-2">{children}</p>,
                            ul: ({ children }) => <ul className="list-disc list-inside mb-2 space-y-1">{children}</ul>,
                            ol: ({ children }) => <ol className="list-decimal list-inside mb-2 space-y-1">{children}</ol>,
                            li: ({ children }) => <li className="text-sm">{children}</li>,
                            code: ({ inline, children }) => inline ? (
                              <code className="bg-gray-100 px-1 py-0.5 rounded text-sm font-mono">{children}</code>
                            ) : (
                              <pre className="bg-gray-100 p-3 rounded text-sm font-mono overflow-x-auto mb-2">
                                <code>{children}</code>
                              </pre>
                            ),
                            blockquote: ({ children }) => (
                              <blockquote className="border-l-4 border-gray-300 pl-4 italic text-gray-600 mb-2">
                                {children}
                              </blockquote>
                            ),
                            h1: ({ children }) => <h1 className="text-xl font-bold mb-2">{children}</h1>,
                            h2: ({ children }) => <h2 className="text-lg font-bold mb-2">{children}</h2>,
                            h3: ({ children }) => <h3 className="text-base font-bold mb-2">{children}</h3>,
                          }}
                        >
                          {chunk.content}
                        </ReactMarkdown>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </>
          ) : (
            <>
              <div className="mb-4">
                <input
                  type="text"
                  placeholder="Search project chunks..."
                  value={searchText}
                  onChange={(e) => setSearchText(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              {loadingProject ? (
                <div className="text-center py-8">
                  <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600 mx-auto"></div>
                  <p className="mt-2 text-gray-600">Loading project chunks...</p>
                </div>
              ) : projectError ? (
                <div className="text-center py-8">
                  <p className="text-red-600">{projectError}</p>
                </div>
              ) : projectChunks.filter(chunk => chunk.content.toLowerCase().includes(searchText.toLowerCase())).length === 0 ? (
                <div className="text-center py-8">
                  <p className="text-gray-600">No project chunks found.</p>
                </div>
              ) : (
                <div className="space-y-6">
                  {projectChunks.filter(chunk => chunk.content.toLowerCase().includes(searchText.toLowerCase())).map((chunk, index) => (
                    <div key={chunk.chunk_id} className="border border-gray-200 rounded-lg p-4">
                      <h3 className="text-lg font-semibold text-gray-800 mb-2">
                        Chunk {index + 1}: {chunk.original_file_name || chunk.file_name}
                      </h3>
                      <div className="prose prose-sm max-w-none whitespace-pre-wrap">
                        <ReactMarkdown
                          remarkPlugins={[remarkGfm]}
                          components={{
                            p: ({ children }) => <p className="mb-2">{children}</p>,
                            ul: ({ children }) => <ul className="list-disc list-inside mb-2 space-y-1">{children}</ul>,
                            ol: ({ children }) => <ol className="list-decimal list-inside mb-2 space-y-1">{children}</ol>,
                            li: ({ children }) => <li className="text-sm">{children}</li>,
                            code: ({ inline, children }) => inline ? (
                              <code className="bg-gray-100 px-1 py-0.5 rounded text-sm font-mono">{children}</code>
                            ) : (
                              <pre className="bg-gray-100 p-3 rounded text-sm font-mono overflow-x-auto mb-2">
                                <code>{children}</code>
                              </pre>
                            ),
                            blockquote: ({ children }) => (
                              <blockquote className="border-l-4 border-gray-300 pl-4 italic text-gray-600 mb-2">
                                {children}
                              </blockquote>
                            ),
                            h1: ({ children }) => <h1 className="text-xl font-bold mb-2">{children}</h1>,
                            h2: ({ children }) => <h2 className="text-lg font-bold mb-2">{children}</h2>,
                            h3: ({ children }) => <h3 className="text-base font-bold mb-2">{children}</h3>,
                          }}
                        >
                          {chunk.content}
                        </ReactMarkdown>
                      </div>
                    </div>
                  ))}
                  {projectHasMore && !loadingMoreProject && (
                    <div className="text-center mt-4">
                      <button onClick={loadMoreProject} className="px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600">
                        Load More
                      </button>
                    </div>
                  )}
                  {loadingMoreProject && (
                    <div className="text-center mt-4">
                      <div className="animate-spin rounded-full h-6 w-6 border-b-2 border-blue-600 mx-auto"></div>
                    </div>
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
