import { lazy, Suspense, useEffect, useMemo, useRef, useState } from "react";
import { apiConfigured, apiEndpoint, getUserId } from "./api.js";
import { parseApiBody, readAnswer, readApiError } from "./api-response.js";
import { readChats, saveChats } from "./chat-storage.js";

const suggestions = ["Explain how the internet works in simple terms", "Help me plan a weekly study schedule", "What are three ways to reduce plastic waste?"];
const MarkdownContent = lazy(() => import("./MarkdownContent.jsx"));
const selectedModelKey = "madad-selected-model-v1";

function Icon({ name, size = 18 }) {
  const p = { width: size, height: size, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": true };
  const paths = {
    spark: <><path d="m12 3 2 6 6 3-6 2-2 7-2-7-6-2 6-3 2-6Z"/><path d="m19 14 1 3 3 1-3 1-1 3-1-3-3-1 3-1 1-3Z"/></>,
    plus: <><path d="M12 5v14M5 12h14"/></>,
    trash: <><path d="M4 7h16M10 11v6M14 11v6"/><path d="m6 7 1 14h10l1-14M9 7V4h6v3"/></>,
    menu: <><path d="M4 7h16M4 12h16M4 17h16"/></>,
    send: <><path d="m22 2-7 20-4-9-9-4 20-7Z"/><path d="M22 2 11 13"/></>,
    globe: <><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/></>,
    file: <><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6M8 13h8M8 17h8"/></>,
    logout: <><path d="M10 17l5-5-5-5M15 12H3"/><path d="M12 3h6a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-6"/></>,
  };
  return <svg {...p}>{paths[name]}</svg>;
}

function Message({ item, onDownload }) {
  const isUser = item.role === "user";
  const isError = item.role === "error";
  return <article className={`message ${isUser ? "message-user" : ""}`}>
    {!isUser && <div className={`message-mark ${isError ? "message-mark-error" : ""}`}><Icon name="spark" size={16}/></div>}
    <div className="message-body"><div className="message-name">{isUser ? "You" : isError ? "Madad · Error" : "Madad"}</div>
      {isUser || isError ? <div className={`message-copy ${isError ? "error-copy" : ""}`}>{item.content}</div> : <div className="markdown"><Suspense fallback={<div className="message-copy">{item.content}</div>}><MarkdownContent content={item.content}/></Suspense></div>}
      {item.sources?.length > 0 && <div className="sources"><strong>Sources</strong>{item.sources.map((source, i) => <a key={`${source.url}-${i}`} href={source.url} target="_blank" rel="noreferrer">[{i + 1}] {source.title || source.url}{source.published_date ? ` · ${source.published_date}` : ""}</a>)}</div>}
      {item.pdf && <button className="download-link" onClick={() => onDownload(item)}><Icon name="file" size={16}/> Download PDF <span>one-time link · expires in {Math.round(item.pdf.expires_in / 60)} min</span></button>}
      {!isUser && !isError && !item.pdf && <button className="download-text" onClick={() => onDownload(item)}>Download this answer as PDF</button>}
    </div>
    {isUser && <div className="user-mark">M</div>}
  </article>;
}

export default function App() {
  const [chats, setChats] = useState(() => readChats(getUserId()));
  const [activeId, setActiveId] = useState(null);
  const [question, setQuestion] = useState("");
  const [liveSearch, setLiveSearch] = useState(false);
  const [models, setModels] = useState([]);
  const [modelId, setModelId] = useState(() => localStorage.getItem(selectedModelKey) || "");
  const [modelsLoading, setModelsLoading] = useState(true);
  const [includePdf, setIncludePdf] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [mobileNav, setMobileNav] = useState(false);
  const inputRef = useRef(null);
  const bottomRef = useRef(null);
  const userId = getUserId();
  const activeChat = useMemo(() => chats.find((chat) => chat.id === activeId), [chats, activeId]);

  useEffect(() => {
    saveChats(userId, chats);
  }, [chats, userId]);

  useEffect(() => {
    let cancelled = false;
    if (!apiConfigured) { setModelsLoading(false); return undefined; }
    fetch(apiEndpoint("/models"))
      .then(async (response) => {
        const payload = parseApiBody(await response.text());
        if (!response.ok) throw new Error(readApiError(payload, response.status));
        return payload;
      })
      .then((payload) => {
        if (cancelled) return;
        const catalog = Array.isArray(payload.models) ? payload.models : [];
        setModels(catalog);
        setModelId((current) => {
          const next = catalog.some((item) => item.id === current) ? current
            : catalog.some((item) => item.id === payload.default_model) ? payload.default_model
              : catalog[0]?.id || "";
          if (next) localStorage.setItem(selectedModelKey, next);
          return next;
        });
      })
      .catch((error) => { if (!cancelled) setNotice(`Could not load Bedrock models: ${error.message}`); })
      .finally(() => { if (!cancelled) setModelsLoading(false); });
    return () => { cancelled = true; };
  }, []);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [activeChat?.messages, busy]);

  function newConversation() {
    const id = crypto.randomUUID();
    setChats((current) => [{ id, title: "New conversation", messages: [], updated: Date.now() }, ...current].slice(0, 30));
    setActiveId(id);
    setMobileNav(false);
    inputRef.current?.focus();
  }

  function updateConversation(id, update) {
    setChats((current) => current.map((chat) => chat.id === id ? { ...chat, ...update, updated: Date.now() } : chat));
  }

  function deleteConversation(id) {
    setChats((current) => current.filter((chat) => chat.id !== id));
    if (activeId === id) setActiveId(null);
  }

  async function requestJson(path, body) {
    if (!apiConfigured) throw new Error("VITE_API_URL is not configured.");
    const response = await fetch(apiEndpoint(path), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const payload = parseApiBody(await response.text());
    if (!response.ok) throw new Error(readApiError(payload, response.status));
    return payload;
  }

  async function send(text = question) {
    const value = text.trim();
    if (!value || busy) return;
    let chatId = activeId;
    if (!chatId) {
      chatId = crypto.randomUUID();
      setActiveId(chatId);
      setChats((current) => [{ id: chatId, title: value.slice(0, 56), messages: [], updated: Date.now() }, ...current].slice(0, 30));
    }
    const currentChat = chats.find((chat) => chat.id === chatId);
    const prior = currentChat?.messages || [];
    const userMessage = { id: crypto.randomUUID(), role: "user", content: value };
    updateConversation(chatId, { title: currentChat?.title === "New conversation" || !currentChat ? value.slice(0, 56) : currentChat.title, messages: [...prior, userMessage] });
    setQuestion(""); setBusy(true); setNotice(""); setMobileNav(false);
    try {
      const response = await requestJson("/ask", { question: value, mode: liveSearch ? "research" : "general", research: liveSearch, ...(modelId ? { model_id: modelId } : {}),
        history: prior.slice(-10).map(({ role, content }) => ({ role, content })), generate_pdf: includePdf, pdf_title: value.slice(0, 80) });
      const answer = readAnswer(response);
      if (!answer) throw new Error("Madad returned an empty answer. Please retry.");
      if (response.pdf_error) setNotice(response.pdf_error);
      updateConversation(chatId, { messages: [...prior, userMessage, { id: crypto.randomUUID(), role: "assistant", content: answer, sources: response.sources || [], pdf: response.pdf || null }] });
    } catch (error) {
      updateConversation(chatId, { messages: [...prior, userMessage, { id: crypto.randomUUID(), role: "error", content: error.message }] });
    } finally { setBusy(false); setIncludePdf(false); inputRef.current?.focus(); }
  }

  async function downloadAnswer(item) {
    setBusy(true); setNotice("");
    try {
      if (item.pdf) {
        const response = await fetch(item.pdf.download_url);
        if (!response.ok) {
          const payload = parseApiBody(await response.text());
          if (response.status === 410) {
            updateConversation(activeId, { messages: activeChat.messages.map((entry) => {
              if (entry.id !== item.id) return entry;
              const { pdf, ...expired } = entry;
              return expired;
            }) });
          }
          throw new Error(readApiError(payload, response.status));
        }
        const blob = await response.blob();
        const blobUrl = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = blobUrl;
        anchor.download = item.pdf.filename || "madad-notes.pdf";
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
        updateConversation(activeId, { messages: activeChat.messages.map((entry) => {
          if (entry.id !== item.id) return entry;
          const { pdf, ...downloaded } = entry;
          return downloaded;
        }) });
        return;
      }
      const result = await requestJson("/pdf", { title: activeChat?.title || "Madad study notes", content: item.content, sources: item.sources || [] });
      const replacement = { ...item, pdf: result };
      updateConversation(activeId, { messages: activeChat.messages.map((entry) => entry.id === item.id ? replacement : entry) });
    } catch (error) { setNotice(error.message); }
    finally { setBusy(false); }
  }

  function keyDown(event) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); send(); }
  }

  return <div className="app-shell">
    {mobileNav && <button className="backdrop" aria-label="Close menu" onClick={() => setMobileNav(false)}/>}
    <aside className={`sidebar ${mobileNav ? "sidebar-open" : ""}`}>
      <a className="brand" href="#top"><span className="logo-mark"><Icon name="spark" size={18}/></span><strong>Madad</strong><span className="brand-caption">AI</span></a>
      <button className="new-chat" onClick={newConversation}><Icon name="plus" size={17}/> New conversation</button>
      <div className="side-label">YOUR LIBRARY</div>
      <div className="chat-list">{chats.map((chat) => <div key={chat.id} className="chat-row"><button className={`chat-link ${activeId === chat.id ? "chat-link-active" : ""}`} onClick={() => { setActiveId(chat.id); setMobileNav(false); }}><span>◦</span>{chat.title}</button><button className="chat-delete" onClick={() => deleteConversation(chat.id)} aria-label={`Delete conversation ${chat.title}`} title="Delete conversation"><Icon name="trash" size={15}/></button></div>)}</div>
      <div className="side-bottom">
        <div className="side-label profile-label">PROFILE</div>
        <div className="account-row"><span className="user-mark">S</span><span className="account-name">Shoukat Ali</span></div>
        <div className="profile-links">
          <a href="mailto:shoukatmastoi997@gmail.com">shoukatmastoi997@gmail.com</a>
          <a href="https://www.linkedin.com/in/shoukatali999/" target="_blank" rel="noreferrer">LinkedIn profile <span aria-hidden="true">↗</span></a>
        </div>
        <p>Chat history stays in this browser.</p>
      </div>
    </aside>
    <main className="main-panel" id="top">
      <header className="topbar"><div className="topbar-leading"><button className="mobile-menu" onClick={() => setMobileNav(true)} aria-label="Open navigation"><Icon name="menu"/></button><span>Madad</span><b>/</b><strong>{liveSearch ? "Live Search" : "General Assistant"}</strong></div></header>
      <section className="chat-shell">
        <div className="messages-area">
          {!activeChat?.messages?.length ? <div className="welcome"><div className="welcome-mark"><Icon name="spark" size={28}/></div><div className="welcome-kicker">CURIOUS ABOUT SOMETHING? ASK MADAD.</div><h1>Your next idea starts here.</h1><p>Ask about any topic, get help with writing or learning, or turn on Live search for current facts and headlines. Questions about current information can also trigger a web search automatically.</p><div className="suggestions">{suggestions.map((item) => <button key={item} onClick={() => send(item)}>{item}<span>↗</span></button>)}</div></div> : <div className="conversation">{activeChat.messages.map((item) => <Message key={item.id} item={item} onDownload={downloadAnswer}/>)}{busy && <div className="message"><div className="message-mark"><Icon name="spark" size={16}/></div><div><div className="message-name">Thinking…</div><div className="thinking-copy">Cool baby, your answer is on the way.</div><div className="dots"><i/><i/><i/></div></div></div>}<div ref={bottomRef}/></div>}
        </div>
        {notice && <div className="notice">{notice}<button onClick={() => setNotice("")}>Dismiss</button></div>}
        <div className="composer-wrap">
          <div className="mode-toolbar"><button className={liveSearch ? "mode-on" : ""} onClick={() => setLiveSearch(!liveSearch)} aria-pressed={liveSearch}><Icon name="globe" size={15}/> Live search</button><label className="pdf-toggle"><input type="checkbox" checked={includePdf} onChange={(event) => setIncludePdf(event.target.checked)}/> Answer as PDF</label><label className="model-picker"><span>Model</span><select value={modelId} disabled={modelsLoading || models.length === 0 || busy} onChange={(event) => { setModelId(event.target.value); localStorage.setItem(selectedModelKey, event.target.value); }} aria-label="Choose AI model">{modelsLoading && <option value="">Loading models…</option>}{!modelsLoading && models.length === 0 && <option value="">No models available</option>}{models.map((model) => <option key={model.id} value={model.id}>{model.name} · {model.provider}</option>)}</select></label></div>
          <div className="composer"><textarea ref={inputRef} value={question} onChange={(event) => setQuestion(event.target.value)} onKeyDown={keyDown} placeholder="Ask Madad anything..." aria-label="Your question" rows={1} disabled={busy}/><div className="composer-foot"><span>Enter to send · Shift+Enter for a new line</span><button onClick={() => send()} disabled={!question.trim() || busy} aria-label="Send question">{busy ? <span className="spinner"/> : <Icon name="send" size={17}/>}</button></div></div>
          <div className="disclaimer">Madad can make mistakes. Verify important claims with cited sources.</div>
          <footer className="app-footer">Shoukat Ali</footer>
        </div>
      </section>
    </main>
  </div>;
}
