import axios from 'axios';

const api = axios.create({
  baseURL: window.location.hostname === 'localhost' ? 'http://localhost:8004' : '',  // Backend API URL
  headers: {
    'Content-Type': 'application/json',
  },
  withCredentials: true,
});

// Add request interceptor to include Authorization header
// Interceptor: check both localStorage and sessionStorage for token
api.interceptors.request.use(
  (config) => {
    // Skip adding token for refresh requests
    if (config.url === '/auth/refresh') {
      return config;
    }
    const token = localStorage.getItem('token') || sessionStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Add response interceptor to handle 401 and refresh token
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (error.response?.status === 401 && !error.config.url.includes('/auth/')) {
      try {
        // Get refresh token
        const refreshToken = localStorage.getItem('refresh_token') || sessionStorage.getItem('refresh_token');
        if (!refreshToken) {
          throw new Error('No refresh token');
        }
        // Attempt to refresh token using refresh token
        const refreshResponse = await api.post('/auth/refresh', {}, {
          headers: {
            'Authorization': `Bearer ${refreshToken}`,
          },
        });
        const newToken = refreshResponse.data.access_token;
        const newRefreshToken = refreshResponse.data.refresh_token;
        // Update stored tokens
        const storage = localStorage.getItem('token') ? localStorage : sessionStorage;
        storage.setItem('token', newToken);
        if (newRefreshToken) {
          storage.setItem('refresh_token', newRefreshToken);
        }
        // Retry original request with new token
        error.config.headers.Authorization = `Bearer ${newToken}`;
        return api(error.config);
      } catch (refreshError) {
        // Refresh failed: Clear tokens and redirect
        const keys = ['token', 'refresh_token', 'user_id', 'role_id', 'user_email', 'user_name'];
        keys.forEach(key => {
          localStorage.removeItem(key);
          sessionStorage.removeItem(key);
        });
        window.location.href = '/login';
        return Promise.reject(refreshError);
      }
    }
    return Promise.reject(error);
  }
);

export default api;