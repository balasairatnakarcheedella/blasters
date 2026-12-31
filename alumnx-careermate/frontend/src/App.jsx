import { useEffect, useRef, useState } from "react";
import { Bot, MessageCircle, FileUser, ChartNoAxesCombined, Send, Paperclip, CircleHelp, Plus, Upload, CheckCircle2, Briefcase, Search, ThumbsUp, ThumbsDown, ExternalLink, House, Clock3, Settings as SettingsIcon, LogIn, ShieldCheck, ArrowUpRight, Sparkles } from "lucide-react";
import { analyzeResume, checkHealth, clearAuth, getAnalytics, getConversations, getStoredAuth, loginAccount, registerAccount, searchJobs, searchJobsByResume, sendChatMessage, storeAuth, submitFeedback } from "./services/api";

function renderMessageText(text) {
  return text.split(/(https:\/\/alumnx\.com\/[^\s]+)/g).map((part, index) => (
    part.startsWith("https://alumnx.com/")
      ? <a key={index} href={part} target="_blank" rel="noopener noreferrer">{part}</a>
      : part
  ));
}

export default function App() {
  const [auth, setAuth] = useState(getStoredAuth);
  const [page, setPage] = useState(() => getStoredAuth() ? "Home" : "Auth");
  const [backend, setBackend] = useState("Checking...");
  const [knowledgeBaseReady, setKnowledgeBaseReady] = useState(false);
  const [messages, setMessages] = useState([
    { role: "assistant", text: "Hi! I'm Alumnx CareerMate. Ask about career support; Alumnx-specific answers use verified Knowledge Base content only." }
  ]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [conversationId, setConversationId] = useState(null);
  const [conversations, setConversations] = useState([]);
  const [resumeFile, setResumeFile] = useState(null);
  const [resumeResult, setResumeResult] = useState(null);
  const [resumeBusy, setResumeBusy] = useState(false);
  const [resumeError, setResumeError] = useState("");
  const [useGeminiForResume, setUseGeminiForResume] = useState(false);
  const [jobKeyword, setJobKeyword] = useState("");
  const [jobResult, setJobResult] = useState(null);
  const [jobBusy, setJobBusy] = useState(false);
  const [jobError, setJobError] = useState("");
  const [analytics, setAnalytics] = useState(null);
  const [feedbackSent, setFeedbackSent] = useState(false);
  const [historyQuery, setHistoryQuery] = useState("");
  const [authMode, setAuthMode] = useState("login");
  const [authNotice, setAuthNotice] = useState("");
  const [settings, setSettings] = useState({
    displayName: getStoredAuth()?.user.display_name || getStoredAuth()?.user.email || "Career seeker",
    emailUpdates: true,
    compactChat: false,
  });
  const messagesEndRef = useRef(null);

  useEffect(() => {
    checkHealth().then((health) => {
      setBackend("Connected");
      setKnowledgeBaseReady(health.knowledge_base_documents > 0);
    }).catch(() => setBackend("Offline"));
  }, []);

  useEffect(() => {
    if (!auth) {
      setConversations([]);
      return;
    }
    getConversations().then(setConversations).catch((error) => {
      if (error.status === 401) signOut();
      else setConversations([]);
    });
  }, [auth?.access_token]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  async function submitMessage(event) {
    event.preventDefault();
    const message = input.trim();
    if (!message || busy) return;
    setMessages((old) => [...old, { role: "user", text: message }]);
    setInput("");
    setBusy(true);
    try {
      const result = await sendChatMessage(message, conversationId);
      setConversationId(result.conversation_id);
      setMessages((old) => [...old, {
        role: "assistant",
        text: result.answer,
        meta: result.usage_source === "not_applicable"
          ? "Knowledge Base response · no Gemini usage"
          : `${result.input_tokens} input · ${result.output_tokens} output tokens (${result.usage_source})`
      }]);
      getConversations().then(setConversations).catch(() => {});
    } catch {
      setMessages((old) => [...old, {
        role: "assistant",
        text: "I couldn't reach the backend. Check that FastAPI is running on http://127.0.0.1:8000."
      }]);
    } finally {
      setBusy(false);
    }
  }

  function startNewChat() {
    setConversationId(null);
    setMessages([
      { role: "assistant", text: "Hi! I'm Alumnx CareerMate. Ask about career support; Alumnx-specific answers use verified Knowledge Base content only." }
    ]);
    setPage("Chat");
  }

  function signOut() {
    clearAuth();
    setAuth(null);
    setConversationId(null);
    setMessages([]);
    setConversations([]);
    setResumeFile(null);
    setResumeResult(null);
    setResumeError("");
    setUseGeminiForResume(false);
    setJobResult(null);
    setJobError("");
    setAnalytics(null);
    setFeedbackSent(false);
    setHistoryQuery("");
    setPage("Auth");
  }

  function openConversation(conversation) {
    setConversationId(conversation.id);
    setMessages(conversation.messages.map((message) => ({
      role: message.role,
      text: message.content,
    })));
    setPage("Chat");
  }

  async function submitResume(event) {
    event.preventDefault();
    if (!resumeFile || resumeBusy) return;
    setResumeBusy(true);
    setResumeError("");
    setResumeResult(null);
    try {
      const result = await analyzeResume(resumeFile, useGeminiForResume);
      setResumeResult(result);
    } catch (error) {
      setResumeError(error.message);
    } finally {
      setResumeBusy(false);
    }
  }

  async function runJobSearch(event) {
    event?.preventDefault();
    if (jobBusy) return;
    setJobBusy(true);
    setJobError("");
    setJobResult(null);
    try {
      const result = resumeResult
        ? await searchJobsByResume(resumeResult.analysis.skills, resumeResult.analysis.suitable_job_roles)
        : await searchJobs(jobKeyword);
      setJobResult(result);
    } catch (error) {
      setJobError(error.message);
    } finally {
      setJobBusy(false);
    }
  }

  function openAnalytics() {
    setPage("Analytics");
    getAnalytics().then(setAnalytics).catch(() => setAnalytics(null));
  }

  async function sendFeedback(rating) {
    try {
      await submitFeedback(conversationId, rating);
      setFeedbackSent(true);
    } catch {
      setFeedbackSent(false);
    }
  }

  async function submitAuth(event) {
    event.preventDefault();
    setAuthNotice("");
    const formData = new FormData(event.currentTarget);
    const payload = {
      email: formData.get("email"),
      password: formData.get("password"),
    };
    try {
      const result = authMode === "signup"
        ? await registerAccount({ ...payload, display_name: formData.get("display_name") })
        : await loginAccount(payload);
      storeAuth(result);
      setAuth(result);
      setSettings((current) => ({
        ...current,
        displayName: result.user.display_name || result.user.email,
      }));
      setPage("Home");
    } catch (error) {
      setAuthNotice(error.message);
    }
  }

  const nav = [
    { name: "Home Dashboard", id: "Home", icon: House },
    { name: "AI Career Chat", id: "Chat", icon: MessageCircle },
    { name: "Resume Analyzer", id: "Resume", icon: FileUser },
    { name: "Job Recommendations", id: "Jobs", icon: Briefcase },
    { name: "Analytics Dashboard", id: "Analytics", icon: ChartNoAxesCombined },
    { name: "Chat History", id: "History", icon: Clock3 },
    { name: "Settings", id: "Settings", icon: SettingsIcon },
  ];
  const pageTitles = {
    Home: "Home Dashboard",
    Chat: "AI Career Chat",
    Resume: "Resume Analyzer",
    Jobs: "Job Recommendations",
    Analytics: "Analytics Dashboard",
    History: "Chat History",
    Settings: "Settings",
    Auth: authMode === "login" ? "Welcome back" : "Create your account",
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-icon"><Bot size={22}/></div><div><strong>CareerMate</strong><small>ALUMNX AI LABS</small></div></div>
        <div className="workspace-switch"><span className="workspace-mark">A</span><span><strong>Career workspace</strong><small>Personal workspace</small></span><span className="workspace-chevron">⌄</span></div>
        {auth && <button className="new-chat-button" onClick={startNewChat}><Plus size={16}/> New conversation</button>}
        {auth && <div className="nav-label">RECENT CHATS</div>}
        {auth && <div className="conversation-list">
          {conversations.slice(0, 6).map((conversation) => (
            <button
              key={conversation.id}
              className={`conversation-item ${conversation.id === conversationId ? "active" : ""}`}
              onClick={() => openConversation(conversation)}
            >
              <MessageCircle size={15}/>
              <span>{conversation.title}</span>
            </button>
          ))}
        </div>}
        {auth && <div className="nav-label">WORKSPACE</div>}
        {auth && nav.filter(({ id }) => id !== "Analytics" || auth.user.role === "admin").map(({ name, id, icon: Icon }) => (
          <button key={id} className={`nav-item ${page === id ? "active" : ""}`} onClick={() => id === "Analytics" ? openAnalytics() : setPage(id)}>
            <Icon size={18}/>{name}
          </button>
        ))}
        {auth && <div className="sidebar-bottom"><span className={`status-dot ${backend === "Connected" ? "online" : ""}`}></span><span>Services {backend === "Connected" ? "operational" : backend.toLowerCase()}</span></div>}
        <button className="profile-card" onClick={() => { setPage(auth ? "Settings" : "Auth"); setAuthNotice(""); }}><div className="profile-avatar">U</div><div><strong>{auth ? "Your profile" : "Sign in"}</strong><small>{auth ? settings.displayName : "Login or create account"}</small></div><span className="profile-more">···</span></button>
      </aside>

      <main className="main">
        <header className="topbar"><div><span className="eyebrow">ALUMNX AI LABS <span className="crumb-slash">/</span> YOUR CAREER COPILOT</span><h1>{pageTitles[page]}</h1></div>{auth && <button className="topbar-profile" onClick={() => setPage("Settings")}><span className="profile-greeting">{auth.user.display_name || auth.user.email}</span><div className="avatar">U</div></button>}</header>
        {page === "Home" ? (
          <section className="home-workspace">
            <div className="home-welcome">
              <div><span className="eyebrow">YOUR CAREER JOURNEY</span><h2>Good to see you, {settings.displayName} <span>✦</span></h2><p>Your AI-powered career workspace is ready. Pick up where you left off or explore a new tool.</p></div>
              <div className="welcome-illustration"><Sparkles size={25}/><span>Career growth<br/>starts here</span></div>
            </div>
            <div className="home-stats">
              <article><span>Conversations</span><strong>{conversations.length}</strong><small>Saved to your history</small></article>
              <article><span>Resume status</span><strong>{resumeResult ? "Analyzed" : "Not uploaded"}</strong><small>{resumeResult ? "Ready for job matching" : "Upload to get personalized insights"}</small></article>
              <article><span>CareerMate</span><strong className="service-state"><i className={`status-dot ${backend === "Connected" ? "online" : ""}`}></i>{backend}</strong><small>AI career assistant</small></article>
            </div>
            <div className="home-section-heading"><div><span className="eyebrow">QUICK ACCESS</span><h3>Your career tools</h3></div></div>
            <div className="quick-access-grid">
              <button onClick={() => setPage("Chat")}><span className="quick-icon chat-color"><MessageCircle size={20}/></span><strong>AI Career Chat</strong><small>Ask career questions; Alumnx facts use verified sources</small><ArrowUpRight size={16}/></button>
              <button onClick={() => setPage("Resume")}><span className="quick-icon resume-color"><FileUser size={20}/></span><strong>Resume Analyzer</strong><small>Review your skills, strengths, and next steps</small><ArrowUpRight size={16}/></button>
              <button onClick={() => setPage("Jobs")}><span className="quick-icon jobs-color"><Briefcase size={20}/></span><strong>Job Recommendations</strong><small>Find real listings from Alumnx Jobs</small><ArrowUpRight size={16}/></button>
              {auth.user.role === "admin" && <button onClick={openAnalytics}><span className="quick-icon analytics-color"><ChartNoAxesCombined size={20}/></span><strong>Analytics Dashboard</strong><small>Explore usage and feedback insights</small><ArrowUpRight size={16}/></button>}
            </div>
            <div className="home-section-heading"><div><span className="eyebrow">PICK UP WHERE YOU LEFT OFF</span><h3>Recent conversations</h3></div><button onClick={() => setPage("History")}>View all <ArrowUpRight size={14}/></button></div>
            <div className="home-recent-list">
              {conversations.slice(0, 3).map((conversation) => <button key={conversation.id} onClick={() => openConversation(conversation)}><span className="recent-chat-icon"><MessageCircle size={16}/></span><span><strong>{conversation.title}</strong><small>{conversation.messages.length} messages · {conversation.updated_at}</small></span><ArrowUpRight size={15}/></button>)}
              {!conversations.length && <p>Your saved conversations will appear here.</p>}
            </div>
          </section>
        ) : page === "Chat" ? (
          <section className={`chat-panel ${settings.compactChat ? "compact-chat" : ""}`}>
            <div className="chat-intro"><div className="chat-presence"><span className="presence-dot"></span>CAREERMATE AI <span>•</span> READY TO HELP</div><div className="hero-icon"><Bot size={26}/></div><h2>How can I help you today?</h2><p>{knowledgeBaseReady ? "Alumnx answers are grounded in verified Knowledge Base content." : "Official Alumnx Knowledge Base content is not configured; company-specific questions will receive an explicit unavailable response."}</p></div>
            <div className="messages">
              {messages.map((m, i) => <div key={i} className={`message-row ${m.role}`}><div className="message-avatar">{m.role === "assistant" ? <Bot size={17}/> : "U"}</div><div className="bubble">{m.role === "assistant" ? renderMessageText(m.text) : m.text}{m.meta && <small>{m.meta}</small>} {m.role === "assistant" && i > 0 && <div className="feedback-actions"><button title="Helpful" onClick={() => sendFeedback("happy")}><ThumbsUp size={13}/></button><button title="Not helpful" onClick={() => sendFeedback("unhappy")}><ThumbsDown size={13}/></button>{feedbackSent && <span>Thanks</span>}</div>}</div></div>)}
              {busy && <div className="typing"><span className="typing-indicator"><i></i><i></i><i></i></span> CareerMate is thinking…</div>}
              <div ref={messagesEndRef} />
            </div>
            <form className="composer" onSubmit={submitMessage}>
              <button type="button" className="icon-button" title="Open resume analyzer" onClick={() => setPage("Resume")}><Paperclip size={19}/></button>
              <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="Ask CareerMate a question…" />
              <button className="send-button" disabled={busy || !input.trim()} aria-label="Send"><Send size={18}/></button>
            </form>
            <p className="disclaimer"><CircleHelp size={13}/> Responses are grounded in the Alumnx Knowledge Base when available.</p>
          </section>
        ) : page === "Resume" ? (
          <section className="resume-workspace">
            <div className="resume-upload-card">
              <div className="hero-icon"><FileUser size={26}/></div>
              <h2>AI Resume Analyzer</h2>
              <p>Upload a PDF or DOCX for local extraction and rule-based insights. Opt in to Gemini insights below.</p>
              <label className="resume-ai-consent">
                <input
                  type="checkbox"
                  checked={useGeminiForResume}
                  onChange={(event) => setUseGeminiForResume(event.target.checked)}
                />
                <span>Optional: send resume text to Gemini for AI insights. Detected name, email, and phone are redacted; requires a Gemini API key.</span>
              </label>
              <form onSubmit={submitResume} className="resume-form">
                <label className="file-picker">
                  <Upload size={18}/>
                  <span>{resumeFile ? resumeFile.name : "Choose PDF or DOCX"}</span>
                  <input
                    type="file"
                    accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                    onChange={(event) => setResumeFile(event.target.files?.[0] || null)}
                  />
                </label>
                <button className="analyze-button" disabled={!resumeFile || resumeBusy}>
                  {resumeBusy ? "Analyzing…" : "Analyze resume"}
                </button>
              </form>
              {resumeError && <div className="resume-error">{resumeError}</div>}
            </div>
            {resumeResult && (
              <div className="resume-results">
                <div className="result-header">
                    <div><span className="eyebrow">ANALYSIS COMPLETE</span><h2>{resumeResult.analysis.name || resumeResult.filename}</h2>
                      <small>{resumeResult.analysis_mode === "gemini"
                        ? `Gemini insights · ${resumeResult.token_usage.input_tokens} input / ${resumeResult.token_usage.output_tokens} output tokens (${resumeResult.token_usage.usage_source}) · estimated cost $${resumeResult.token_usage.estimated_cost_usd}`
                        : "Local rule-based insights · resume content was not sent to Gemini"}</small>
                    </div>
                  <CheckCircle2 size={24} className="success-icon"/>
                </div>
                <div className="result-grid">
                  <article><h3>Contact</h3><p>{resumeResult.analysis.email || "Email not detected"}</p><p>{resumeResult.analysis.phone || "Phone not detected"}</p></article>
                  <article><h3>Technical Skills</h3><div className="tag-list">{resumeResult.analysis.skills.length ? resumeResult.analysis.skills.map((skill) => <span key={skill}>{skill}</span>) : <p>No common technical skills detected</p>}</div></article>
                  <article><h3>Strengths</h3><ul>{resumeResult.analysis.strengths.map((item) => <li key={item}>{item}</li>)}</ul></article>
                  <article><h3>Missing Skills</h3><div className="tag-list muted">{resumeResult.analysis.missing_skills.map((skill) => <span key={skill}>{skill}</span>)}</div></article>
                  <article><h3><Briefcase size={16}/> Suitable Roles</h3><ul>{resumeResult.analysis.suitable_job_roles.map((role) => <li key={role}>{role}</li>)}</ul></article>
                  <article><h3>Career Suggestions</h3><ul>{resumeResult.analysis.career_suggestions.map((item) => <li key={item}>{item}</li>)}</ul></article>
                  <article className="wide"><h3>Education</h3>{resumeResult.analysis.education.length ? <ul>{resumeResult.analysis.education.map((item) => <li key={item}>{item}</li>)}</ul> : <p>No education section detected.</p>}</article>
                  <article className="wide"><h3>Projects</h3>{resumeResult.analysis.projects.length ? <ul>{resumeResult.analysis.projects.map((item) => <li key={item}>{item}</li>)}</ul> : <p>No projects section detected.</p>}</article>
                  <article className="wide"><h3>Work Experience</h3>{resumeResult.analysis.work_experience.length ? <ul>{resumeResult.analysis.work_experience.map((item) => <li key={item}>{item}</li>)}</ul> : <p>No work experience section detected.</p>}</article>
                  <article className="wide"><h3>Certifications</h3>{resumeResult.analysis.certifications.length ? <ul>{resumeResult.analysis.certifications.map((item) => <li key={item}>{item}</li>)}</ul> : <p>No certifications section detected.</p>}</article>
                </div>
              </div>
            )}
          </section>
        ) : page === "Jobs" ? (
          <section className="jobs-workspace">
            <div className="jobs-search-card">
              <div className="hero-icon"><Briefcase size={26}/></div>
              <h2>Discover Alumnx Jobs</h2>
              <p>{resumeResult ? "Results will be matched against your latest resume analysis." : "Search the Alumnx Jobs MCP by keyword."}</p>
              <form className="resume-form" onSubmit={runJobSearch}>
                <label className="job-search-input">
                  <Search size={17}/>
                  <input value={jobKeyword} onChange={(event) => setJobKeyword(event.target.value)} disabled={Boolean(resumeResult)} placeholder={resumeResult ? resumeResult.analysis.suitable_job_roles.join(", ") : "e.g. Python Developer"} />
                </label>
                <button className="analyze-button" disabled={jobBusy || (!resumeResult && !jobKeyword.trim())}>{jobBusy ? "Searching…" : resumeResult ? "Match my resume" : "Search jobs"}</button>
              </form>
              {jobError && <div className="resume-error">{jobError}</div>}
            </div>
            {jobResult && (
              <div className="job-results">
                {jobResult.jobs.length ? jobResult.jobs.map((job, index) => (
                  <article className="job-card" key={`${job.title}-${index}`}>
                    <div className="job-card-top"><div><h3>{job.title}</h3><p>{job.company}</p></div>{job.url && <a href={job.url} target="_blank" rel="noreferrer">View job <ExternalLink size={13}/></a>}</div>
                    {job.description && <p className="job-description">{job.description}</p>}
                    <div className="match-row"><strong>{job.match_score}% relevance</strong><span>{job.match_reason}</span></div>
                  </article>
                )) : <div className="resume-upload-card"><h3>No jobs returned</h3><p>The MCP did not return any matching listings.</p></div>}
              </div>
            )}
          </section>
        ) : page === "History" ? (
          <section className="history-workspace">
            <div className="history-heading"><div><span className="eyebrow">YOUR SAVED ACTIVITY</span><h2>All conversations</h2><p>Open a past chat to continue where you left off.</p></div><div className="history-count">{conversations.length} saved</div></div>
            <label className="history-search"><Search size={17}/><input value={historyQuery} onChange={(event) => setHistoryQuery(event.target.value)} placeholder="Search conversation titles…" /></label>
            <div className="history-list">
              {conversations.filter((item) => item.title.toLowerCase().includes(historyQuery.toLowerCase())).map((conversation) => (
                <button key={conversation.id} onClick={() => openConversation(conversation)}>
                  <span className="history-chat-icon"><MessageCircle size={18}/></span>
                  <span className="history-copy"><strong>{conversation.title}</strong><small>{conversation.messages.length} messages <i>·</i> Updated {conversation.updated_at}</small></span>
                  <ArrowUpRight size={16}/>
                </button>
              ))}
              {!conversations.length && <div className="history-empty"><Clock3 size={24}/><strong>No saved chats yet</strong><span>Your conversations will be kept here.</span></div>}
            </div>
          </section>
        ) : page === "Settings" ? (
          <section className="settings-workspace">
            <div className="settings-intro"><span className="eyebrow">PREFERENCES</span><h2>Make CareerMate yours</h2><p>Manage your profile and workspace preferences.</p></div>
            <article className="settings-card">
              <div className="settings-card-heading"><span className="settings-icon"><FileUser size={18}/></span><div><h3>Profile</h3><p>Your personal workspace details</p></div></div>
              <label className="setting-field">Display name<input value={settings.displayName} onChange={(event) => setSettings({ ...settings, displayName: event.target.value })} /></label>
              <label className="setting-field">Email address<input type="email" value={auth?.user.email || ""} readOnly /></label>
            </article>
            <article className="settings-card">
              <div className="settings-card-heading"><span className="settings-icon"><SettingsIcon size={18}/></span><div><h3>Workspace preferences</h3><p>Choose how CareerMate works for you</p></div></div>
              <label className="setting-toggle"><span><strong>Product updates</strong><small>Show helpful feature tips and updates</small></span><input type="checkbox" checked={settings.emailUpdates} onChange={(event) => setSettings({ ...settings, emailUpdates: event.target.checked })}/><i></i></label>
              <label className="setting-toggle"><span><strong>Compact chat layout</strong><small>Use tighter spacing in chat conversations</small></span><input type="checkbox" checked={settings.compactChat} onChange={(event) => setSettings({ ...settings, compactChat: event.target.checked })}/><i></i></label>
            </article>
            <article className="settings-card service-settings">
              <div className="settings-card-heading"><span className="settings-icon"><ShieldCheck size={18}/></span><div><h3>Connected services</h3><p>Current local application status</p></div></div>
              <div className="service-setting-row"><span>CareerMate API</span><strong><i className={`status-dot ${backend === "Connected" ? "online" : ""}`}></i>{backend}</strong></div>
              <div className="service-setting-row"><span>Alumnx Jobs</span><strong><i className="status-dot online"></i>Connected</strong></div>
              <small>Administrator privileges are granted by an operator from the backend command line.</small>
              <button className="signout-button" onClick={signOut}>Sign out</button>
            </article>
          </section>
        ) : page === "Auth" ? (
          <section className="auth-workspace">
            <div className="auth-card">
              <div className="hero-icon"><Bot size={26}/></div>
              <span className="eyebrow">ALUMNX AI LABS</span>
              <h2>{authMode === "login" ? "Welcome back" : "Create your account"}</h2>
              <p>{authMode === "login" ? "Sign in to your CareerMate workspace." : "Start building your next career move."}</p>
              <div className="auth-tabs"><button className={authMode === "login" ? "active" : ""} onClick={() => { setAuthMode("login"); setAuthNotice(""); }}>Sign in</button><button className={authMode === "signup" ? "active" : ""} onClick={() => { setAuthMode("signup"); setAuthNotice(""); }}>Create account</button></div>
              <form onSubmit={submitAuth} className="auth-form">
                {authMode === "signup" && <label>Full name<input name="display_name" required autoComplete="name" placeholder="Your name" /></label>}
                <label>Email address<input name="email" required type="email" autoComplete="email" placeholder="you@example.com" /></label>
                <label>Password<input name="password" required minLength={12} maxLength={128} type="password" autoComplete={authMode === "login" ? "current-password" : "new-password"} placeholder="At least 12 characters" /></label>
                <button className="analyze-button"><LogIn size={16}/>{authMode === "login" ? "Sign in" : "Create account"}</button>
              </form>
              {authNotice && <div className="auth-notice">{authNotice}</div>}
              <small className="auth-footnote"><ShieldCheck size={13}/> Passwords are securely hashed. Access tokens expire after one hour.</small>
            </div>
          </section>
        ) : (
          <section className="analytics-workspace">
            {!analytics ? <div className="resume-upload-card"><h2>Loading analytics…</h2></div> : (
              <>
                <div className="metric-grid">
                  <article><span>Conversations</span><strong>{analytics.total_conversations}</strong></article>
                  <article><span>Users</span><strong>{analytics.total_users}</strong></article>
                  <article><span>Satisfaction</span><strong>{analytics.human_feedback.satisfaction}%</strong></article>
                  <article><span>Input tokens</span><strong>{analytics.tokens.input}</strong></article>
                  <article><span>Output tokens</span><strong>{analytics.tokens.output}</strong></article>
                  <article><span>Total tokens</span><strong>{analytics.tokens.total}</strong></article>
                  <article><span>Estimated API cost</span><strong>${analytics.tokens.estimated_cost_usd}</strong><small>Estimated cost</small></article>
                </div>
                <div className="analytics-charts">
                  <article className="chart-card">
                    <div className="chart-heading"><div><span className="eyebrow">USAGE OVERVIEW</span><h3>Token consumption</h3></div><span className="chart-period">All time</span></div>
                    <div className="token-total"><strong>{analytics.tokens.total.toLocaleString()}</strong><span>total tokens</span></div>
                    <div className="token-bars">
                      <div><span>Input tokens</span><strong>{analytics.tokens.input.toLocaleString()}</strong><div className="bar-track"><i className="input-bar" style={{ width: `${analytics.tokens.total ? Math.max(analytics.tokens.input / analytics.tokens.total * 100, 2) : 0}%` }} /></div></div>
                      <div><span>Output tokens</span><strong>{analytics.tokens.output.toLocaleString()}</strong><div className="bar-track"><i className="output-bar" style={{ width: `${analytics.tokens.total ? Math.max(analytics.tokens.output / analytics.tokens.total * 100, 2) : 0}%` }} /></div></div>
                    </div>
                    <div className="chart-legend"><span><i className="legend-input"></i>Input</span><span><i className="legend-output"></i>Output</span><small>Estimated Gemini cost: ${analytics.tokens.estimated_cost_usd}</small></div>
                  </article>
                  <article className="chart-card sentiment-card">
                    <div className="chart-heading"><div><span className="eyebrow">FEEDBACK SIGNALS</span><h3>Sentiment snapshot</h3></div><span className="chart-icon"><ChartNoAxesCombined size={17}/></span></div>
                    <p className="chart-note">Human feedback and AI sentiment are reported separately.</p>
                    <div className="sentiment-row"><span><i className="sentiment-happy"></i>Happy</span><strong>{analytics.human_feedback.happy} <small>human</small></strong><strong>{analytics.ai_evaluated_sentiment.happy} <small>AI</small></strong></div>
                    <div className="sentiment-row"><span><i className="sentiment-neutral"></i>Neutral</span><strong>{analytics.human_feedback.neutral} <small>human</small></strong><strong>{analytics.ai_evaluated_sentiment.neutral} <small>AI</small></strong></div>
                    <div className="sentiment-row"><span><i className="sentiment-unhappy"></i>Unhappy</span><strong>{analytics.human_feedback.unhappy} <small>human</small></strong><strong>{analytics.ai_evaluated_sentiment.unhappy} <small>AI</small></strong></div>
                  </article>
                </div>
                <div className="analytics-grid">
                  <article><h3>Most common questions</h3><ol>{analytics.most_common_questions.map((item) => <li key={item.question}><span>{item.question}</span><strong>{item.count}</strong></li>)}</ol></article>
                  <article><h3>Human feedback</h3><p>Submitted by users</p><div className="feedback-counts"><span>Happy {analytics.human_feedback.happy}</span><span>Neutral {analytics.human_feedback.neutral}</span><span>Unhappy {analytics.human_feedback.unhappy}</span></div></article>
                  <article><h3>AI-evaluated sentiment</h3><p>Generated from comment language</p><div className="feedback-counts ai"><span>Happy {analytics.ai_evaluated_sentiment.happy}</span><span>Neutral {analytics.ai_evaluated_sentiment.neutral}</span><span>Unhappy {analytics.ai_evaluated_sentiment.unhappy}</span></div></article>
                  <article><h3>Human feedback details</h3>{analytics.human_feedback.items.length ? <ul>{analytics.human_feedback.items.map((item, index) => <li key={index}><strong>{item.rating}</strong>: {item.human_comment || "No comment"} <small>AI: {item.ai_sentiment}</small></li>)}</ul> : <p>No feedback submitted yet.</p>}</article>
                  <article className="wide"><h3>Conversation-level token usage</h3><div className="usage-table"><div><strong>Conversation</strong><strong>Input</strong><strong>Output</strong><strong>Cost</strong></div>{analytics.conversation_usage.map((row) => <div key={row.conversation_id}><span>{row.conversation_id.slice(0, 8)}</span><span>{row.input_tokens}</span><span>{row.output_tokens}</span><span>${row.estimated_cost_usd}</span></div>)}</div></article>
                  <article className="wide"><h3>Token usage per AI operation</h3><div className="usage-table operation-table"><div><strong>Operation</strong><strong>Input</strong><strong>Output</strong><strong>Usage / cost</strong></div>{analytics.operation_usage.length ? analytics.operation_usage.map((row, index) => <div key={`${row.operation_name}-${index}`}><span>{row.operation_name}{row.conversation_id ? ` · ${row.conversation_id.slice(0, 8)}` : ""}</span><span>{row.input_tokens}</span><span>{row.output_tokens}</span><span>{row.usage_source} / {row.cost_status}</span></div>) : <div><span>No AI operations recorded</span><span>0</span><span>0</span><span>Not applicable</span></div>}</div></article>
                </div>
              </>
            )}
          </section>
        )}
      </main>
    </div>
  );
}
