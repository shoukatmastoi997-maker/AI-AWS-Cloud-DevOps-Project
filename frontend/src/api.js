const apiUrl = import.meta.env.VITE_API_URL?.trim();
const sessionIdKey = "madad-browser-session-v1";

export const apiConfigured = Boolean(apiUrl);

// Keep each browser's locally stored chat history in its own namespace.
export function getUserId() {
  let id = localStorage.getItem(sessionIdKey);
  if (!id) {
    id = crypto.randomUUID();
    localStorage.setItem(sessionIdKey, id);
  }
  return id;
}

export function apiEndpoint(path) {
  if (!apiUrl) throw new Error("VITE_API_URL is not configured.");
  if (path === "/ask") return apiUrl;
  return apiUrl.replace(/\/ask\/?$/, path);
}
