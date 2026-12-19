import { beforeEach, describe, expect, it, vi } from "vitest";
import { persistableChats, readChats, saveChats } from "./chat-storage.js";

const store = new Map();
vi.stubGlobal("localStorage", {
  getItem: (key) => store.get(key) ?? null,
  setItem: (key, value) => store.set(key, String(value)),
  clear: () => store.clear(),
});

beforeEach(() => localStorage.clear());

describe("browser chat storage", () => {
  it("stores chats without expiring PDF download links", () => {
    const chats = [{ id: "1", messages: [{ role: "assistant", content: "Notes", pdf: { download_url: "temporary" } }] }];
    saveChats("user-1", chats);
    expect(readChats("user-1")[0].messages[0]).toEqual({ role: "assistant", content: "Notes" });
  });

  it("ignores malformed or non-array history", () => {
    localStorage.setItem("madad-chats-user-1", "{}");
    expect(readChats("user-1")).toEqual([]);
    localStorage.setItem("madad-chats-user-1", "broken");
    expect(readChats("user-1")).toEqual([]);
  });

  it("caps the number of conversations persisted", () => {
    expect(persistableChats(Array.from({ length: 35 }, (_, id) => ({ id, messages: [] })))).toHaveLength(30);
  });
});
