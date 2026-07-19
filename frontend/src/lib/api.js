import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
export const API_BASE = `${BACKEND_URL}/api`;

export const api = axios.create({
  baseURL: API_BASE,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('bonjour_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

export function wsSignalUrl(roomId, peerId, name) {
  // Convert http(s) → ws(s)
  const base = BACKEND_URL.replace(/^http/, 'ws');
  const params = new URLSearchParams({ peer_id: peerId, name: name || '' });
  return `${base}/api/ws/signal/${roomId}?${params.toString()}`;
}
