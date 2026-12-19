const MAX_CHATS = 30;

export function readChats(userId) {
  try {
    const chats = JSON.parse(localStorage.getItem(`madad-chats-${userId}`) || "[]");
    return Array.isArray(chats) ? chats.slice(0, MAX_CHATS) : [];
  } catch {
    return [];
  }
}

export function persistableChats(chats) {
  return chats.slice(0, MAX_CHATS).map((chat) => ({
    ...chat,
    messages: chat.messages.map(({ pdf, ...message }) => message),
  }));
}

export function saveChats(userId, chats) {
  if (userId) localStorage.setItem(`madad-chats-${userId}`, JSON.stringify(persistableChats(chats)));
}
