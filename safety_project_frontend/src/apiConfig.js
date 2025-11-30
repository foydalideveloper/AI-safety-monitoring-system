// safety_project_frontend/src/apiConfig.js

// Use the environment variable if it exists, otherwise fallback to localhost
// This handles both Docker and Local environments correctly. 'http://localhost:8000/api/v1'
const API_URL = process.env.REACT_APP_API_URL || 'http://172.30.1.75:8000/api/v1';

export const API_BASE_URL = API_URL;

