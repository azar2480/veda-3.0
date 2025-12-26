export const getToken = () => {
  return localStorage.getItem('token') || sessionStorage.getItem('token');
};

export const getUserId = () => {
  return localStorage.getItem('user_id') || sessionStorage.getItem('user_id');
};

export const getRoleId = () => {
  return localStorage.getItem('role_id') || sessionStorage.getItem('role_id');
};

export const getUserEmail = () => {
  return localStorage.getItem('user_email') || sessionStorage.getItem('user_email');
};

export const getUserName = () => {
  return localStorage.getItem('user_name') || sessionStorage.getItem('user_name');
};

export const clearStorage = () => {
  sessionStorage.clear();
  localStorage.clear();
};
