export function parseApiBody(raw) {
  try { return JSON.parse(raw); } catch { return {}; }
}

export function readAnswer(payload) {
  if (typeof payload?.answer === "string") return payload.answer.trim();
  if (typeof payload?.body === "string") return readAnswer(parseApiBody(payload.body));
  return "";
}

export function readApiError(payload, status) {
  if (typeof payload?.error === "string") return payload.error;
  if (typeof payload?.message === "string") return payload.message;
  if (typeof payload?.body === "string") return readApiError(parseApiBody(payload.body), status);
  return `Request failed (${status}). Please try again.`;
}
