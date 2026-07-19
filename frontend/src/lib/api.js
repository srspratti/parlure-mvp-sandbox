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
  const base = BACKEND_URL.replace(/^http/, 'ws');
  const params = new URLSearchParams({ peer_id: peerId, name: name || '' });
  return `${base}/api/ws/signal/${roomId}?${params.toString()}`;
}

/**
 * WebRTC ICE servers built from env:
 *  - REACT_APP_TURN_URLS  (comma-separated, e.g. "turn:turn.example.com:3478,turns:turn.example.com:5349")
 *  - REACT_APP_TURN_USERNAME
 *  - REACT_APP_TURN_CREDENTIAL
 * Falls back to public STUN.
 */
export function getIceServers() {
  const servers = [
    { urls: 'stun:stun.l.google.com:19302' },
    { urls: 'stun:stun1.l.google.com:19302' },
  ];
  const turnUrls = process.env.REACT_APP_TURN_URLS;
  const username = process.env.REACT_APP_TURN_USERNAME;
  const credential = process.env.REACT_APP_TURN_CREDENTIAL;
  if (turnUrls && username && credential) {
    servers.push({
      urls: turnUrls.split(',').map(u => u.trim()).filter(Boolean),
      username,
      credential,
    });
  }
  return servers;
}
