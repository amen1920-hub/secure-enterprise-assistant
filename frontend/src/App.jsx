import { useEffect, useMemo, useRef, useState } from "react";
import { mesDocuments, poserQuestion, seConnecter } from "./api.js";

const EXEMPLES = [
  { icon: "calendar", texte: "Combien de jours de congés payés par an ?", categorie: "Ressources humaines" },
  { icon: "shield", texte: "Quelle est la longueur minimale d'un mot de passe ?", categorie: "Sécurité informatique" },
  { icon: "home", texte: "Quelles sont les règles du télétravail ?", categorie: "Vie d'entreprise" },
];

const ETIQUETTES = {
  repondu: ["Réponse sourcée", "ok"],
  permissions: ["Vos accès", "info"],
  metadonnees: ["Informations du document", "info"],
  hors_sujet: ["Aucune information trouvée", "refus"],
  sans_source: ["Aucune source valide", "refus"],
  introuvable: ["Introuvable ou accès refusé", "refus"],
  precision_requise: ["Précision requise", "info"],
  role_invalide: ["Accès refusé", "refus"],
  erreur: ["Erreur de connexion", "refus"],
};

const ROLES = {
  employe: "Employé",
  manager: "Manager",
  rh: "Ressources humaines",
  finance: "Finance",
  admin: "Administrateur",
};

const DEPARTEMENTS = ["Tous", "RH", "IT", "Finance", "Juridique", "Direction", "Général", "Production / Projets"];

function Icon({ name, size = 18 }) {
  const common = { width: size, height: size, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": true };
  const paths = {
    chat: <><path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7a8.4 8.4 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8v.5Z" /></>,
    files: <><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" /><path d="M14 2v6h6M8 13h8M8 17h8" /></>,
    shield: <><path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z" /><path d="m9 12 2 2 4-4" /></>,
    plus: <><path d="M12 5v14M5 12h14" /></>,
    search: <><circle cx="11" cy="11" r="7" /><path d="m20 20-4-4" /></>,
    lock: <><rect x="4" y="10" width="16" height="11" rx="2" /><path d="M8 10V7a4 4 0 1 1 8 0v3" /></>,
    logout: <><path d="M10 17l5-5-5-5M15 12H3" /><path d="M12 3h6a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-6" /></>,
    send: <><path d="m22 2-7 20-4-9-9-4Z" /><path d="M22 2 11 13" /></>,
    calendar: <><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M16 3v4M8 3v4M3 11h18" /></>,
    home: <><path d="m3 10 9-7 9 7" /><path d="M5 9v12h14V9M9 21v-7h6v7" /></>,
    chevron: <><path d="m9 18 6-6-6-6" /></>,
    file: <><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" /><path d="M14 2v6h6" /></>,
    menu: <><path d="M4 6h16M4 12h16M4 18h16" /></>,
    check: <><path d="m5 12 4 4L19 6" /></>,
  };
  return <svg {...common}>{paths[name] || paths.file}</svg>;
}

function Connexion({ onConnecte, message }) {
  const [email, setEmail] = useState("");
  const [motDePasse, setMotDePasse] = useState("");
  const [erreur, setErreur] = useState(message || "");
  const [attente, setAttente] = useState(false);

  async function valider(e) {
    e.preventDefault();
    setErreur("");
    setAttente(true);
    try {
      const r = await seConnecter(email, motDePasse);
      onConnecte({ jeton: r.access_token, email: r.email, role: r.role });
    } catch (err) {
      setErreur(err.statut === 401 ? "Email ou mot de passe incorrect." : "Le serveur ne répond pas. Réessayez dans quelques instants.");
    } finally {
      setAttente(false);
    }
  }

  return (
    <div className="login-page">
      <div className="login-aside">
        <div className="brand brand-light"><span className="brand-mark"><Icon name="shield" size={20} /></span><span>SecureDocs<span className="brand-ai"> AI</span></span></div>
        <div className="login-message">
          <span className="eyebrow">NOVATECH SOLUTIONS · TUNIS</span>
          <h1>La connaissance de l’entreprise, en toute confiance.</h1>
          <p>Un assistant intelligent qui répond à partir des documents internes auxquels votre rôle vous autorise l’accès.</p>
          <div className="login-points"><span><Icon name="check" size={16} /> Accès sécurisé par rôle</span><span><Icon name="check" size={16} /> Réponses avec sources</span><span><Icon name="check" size={16} /> Versions à jour</span></div>
        </div>
        <div className="login-footer">Espace de travail sécurisé <span>·</span> © NovaTech Solutions</div>
      </div>
      <div className="login-main">
        <form className="login-card" onSubmit={valider}>
          <div className="login-mobile-brand brand"><span className="brand-mark"><Icon name="shield" size={20} /></span><span>SecureDocs<span className="brand-ai"> AI</span></span></div>
          <div className="login-heading"><span className="eyebrow">ESPACE COLLABORATEUR</span><h2>Bienvenue</h2><p>Connectez-vous pour accéder à votre assistant.</p></div>
          <label htmlFor="login-email">Adresse e-mail</label>
          <input id="login-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="nom@novatech.tn" autoComplete="username" required />
          <label htmlFor="login-password">Mot de passe</label>
          <input id="login-password" type="password" value={motDePasse} onChange={(e) => setMotDePasse(e.target.value)} placeholder="Votre mot de passe" autoComplete="current-password" required />
          {erreur && <p className="erreur" role="alert">{erreur}</p>}
          <button className="primary-button login-submit" type="submit" disabled={attente}>{attente ? "Connexion en cours…" : "Se connecter"}<Icon name="chevron" size={17} /></button>
          <div className="login-secure"><Icon name="lock" size={15} /> Votre rôle et vos autorisations sont vérifiés de façon sécurisée.</div>
        </form>
      </div>
    </div>
  );
}

function AppSidebar({ page, setPage, session, docs, onNewChat, onDeconnexion, mobileOpen, setMobileOpen }) {
  const roleName = ROLES[session.role] || session.role;
  const nav = [
    { id: "chat", label: "Assistant", icon: "chat" },
    { id: "documents", label: "Mes documents", icon: "files", count: docs?.length },
    { id: "acces", label: "Mes accès", icon: "shield" },
  ];
  return <>
    {mobileOpen && <button className="sidebar-scrim" onClick={() => setMobileOpen(false)} aria-label="Fermer le menu" />}
    <aside className={`sidebar ${mobileOpen ? "sidebar-open" : ""}`}>
      <div className="sidebar-brand"><div className="brand"><span className="brand-mark"><Icon name="shield" size={20} /></span><span>SecureDocs<span className="brand-ai"> AI</span></span></div><span className="brand-caption">KNOWLEDGE ASSISTANT</span></div>
      <button className="new-chat-button" onClick={() => { onNewChat(); setPage("chat"); setMobileOpen(false); }}><Icon name="plus" size={17} /> Nouvelle conversation</button>
      <div className="nav-label">ESPACE DE TRAVAIL</div>
      <nav className="side-nav" aria-label="Navigation principale">
        {nav.map((item) => <button key={item.id} className={`nav-item ${page === item.id ? "active" : ""}`} onClick={() => { setPage(item.id); setMobileOpen(false); }}><Icon name={item.icon} size={18} /><span>{item.label}</span>{item.count != null && <span className="nav-count">{item.count}</span>}</button>)}
      </nav>
      <div className="sidebar-spacer" />
      <div className="sidebar-security"><span className="security-icon"><Icon name="lock" size={16} /></span><div><strong>Environnement sécurisé</strong><span>Accès filtré selon votre rôle</span></div></div>
      <div className="sidebar-user"><div className="avatar">{(session.email || "U").charAt(0).toUpperCase()}</div><div className="user-meta"><strong>{session.email}</strong><span>{roleName}</span></div><button className="icon-button logout-button" title="Déconnexion" aria-label="Déconnexion" onClick={() => onDeconnexion("")}><Icon name="logout" size={17} /></button></div>
    </aside>
  </>;
}

function ChatView({ session, onDeconnexion, messages, setMessages }) {
  const [saisie, setSaisie] = useState("");
  const [attente, setAttente] = useState(false);
  const bas = useRef(null);

  useEffect(() => { bas.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, attente]);

  async function envoyer(texte) {
    const question = texte.trim();
    if (!question || attente) return;
    setMessages((m) => [...m, { auteur: "vous", texte: question }]);
    setSaisie("");
    setAttente(true);
    try {
      const r = await poserQuestion(question, session.jeton);
      setMessages((m) => [...m, { auteur: "assistant", texte: r.reponse, sources: r.sources || [], statut: r.statut }]);
    } catch (err) {
      if (err.statut === 401) { onDeconnexion("Session expirée : reconnectez-vous."); return; }
      setMessages((m) => [...m, { auteur: "assistant", texte: "Le serveur n'a pas pu répondre. Vérifiez la connexion puis réessayez.", sources: [], statut: "erreur" }]);
    } finally { setAttente(false); }
  }

  return <div className="chat-layout">
    <div className="content-heading chat-heading"><div><span className="eyebrow">VOTRE ESPACE SÉCURISÉ</span><h1>Assistant NovaTech</h1><p>Posez vos questions sur les informations de l’entreprise.</p></div><div className="heading-status"><span className="status-dot" />Assistant prêt</div></div>
    <main className={`chat-messages ${messages.length ? "has-messages" : ""}`} aria-live="polite">
      {messages.length === 0 ? <div className="welcome-block">
        <div className="welcome-icon"><Icon name="chat" size={25} /></div>
        <h2>Bonjour, comment puis-je vous aider ?</h2>
        <p>Interrogez les documents de NovaTech. Les réponses s’appuient sur les sources auxquelles votre rôle vous donne accès.</p>
        <div className="suggestion-grid">{EXEMPLES.map((ex) => <button key={ex.texte} className="suggestion-card" onClick={() => envoyer(ex.texte)}><span className="suggestion-icon"><Icon name={ex.icon} size={17} /></span><span className="suggestion-copy"><span>{ex.categorie}</span><strong>{ex.texte}</strong></span><Icon name="chevron" size={16} /></button>)}</div>
      </div> : <div className="conversation">{messages.map((m, i) => <div key={i} className={`message-row ${m.auteur}`}>
        {m.auteur === "assistant" && <div className="assistant-avatar"><Icon name="shield" size={16} /></div>}
        <div className="message-body">
          {m.auteur === "assistant" && m.statut && ETIQUETTES[m.statut] && <span className={`badge ${ETIQUETTES[m.statut][1]}`}>{m.statut === "repondu" && <span className="badge-dot" />}{ETIQUETTES[m.statut][0]}</span>}
          <div className={`message-bubble ${m.auteur === "vous" ? "user-bubble" : "assistant-bubble"}`}><p>{m.texte}</p></div>
          {m.sources?.length > 0 && <div className="source-section"><div className="source-heading"><Icon name="files" size={15} /><span>Sources utilisées</span><span className="source-count">{m.sources.length}</span></div><div className="source-cards">{m.sources.map((s) => <div key={`${i}-${s.n}`} className="source-card"><span className="source-number">[{s.n}]</span><div className="source-info"><strong>{s.titre}</strong><span>{s.doc_id} <span className="source-separator">·</span> {s.section}</span></div><span className="version-tag">v{s.version}</span></div>)}</div></div>}
        </div>
      </div>)}{attente && <div className="message-row assistant"><div className="assistant-avatar"><Icon name="shield" size={16} /></div><div className="message-body"><div className="message-bubble assistant-bubble thinking"><span className="typing-dots"><i /><i /><i /></span><span>Recherche dans vos documents autorisés…</span></div></div></div>}<div ref={bas} /></div>}
    </main>
    <form className="composer-wrap" onSubmit={(e) => { e.preventDefault(); envoyer(saisie); }}><div className="composer"><input value={saisie} onChange={(e) => setSaisie(e.target.value)} placeholder="Posez une question à SecureDocs AI…" maxLength={1000} disabled={attente} aria-label="Votre question" /><button className="send-button" type="submit" disabled={attente || !saisie.trim()} aria-label="Envoyer la question"><Icon name="send" size={18} /></button></div><div className="composer-foot"><span><Icon name="lock" size={13} /> Vos réponses respectent vos autorisations d’accès.</span><span>{saisie.length}/1000</span></div></form>
  </div>;
}

function DocumentsView({ docs, chargement, erreur }) {
  const [recherche, setRecherche] = useState("");
  const [departement, setDepartement] = useState("Tous");
  const visibles = useMemo(() => (docs || []).filter((d) => {
    const matchRecherche = `${d.titre || ""} ${d.doc_id || ""} ${d.departement || ""}`.toLocaleLowerCase("fr").includes(recherche.toLocaleLowerCase("fr"));
    return matchRecherche && (departement === "Tous" || d.departement === departement);
  }), [docs, recherche, departement]);
  const departementsExistants = useMemo(() => DEPARTEMENTS.filter((d) => d === "Tous" || docs?.some((doc) => doc.departement === d)), [docs]);

  return <div className="page-content">
    <div className="content-heading"><div><span className="eyebrow">BIBLIOTHÈQUE SÉCURISÉE</span><h1>Mes documents</h1><p>Parcourez les versions actuelles des documents accessibles avec votre rôle.</p></div><div className="document-total"><strong>{docs?.length ?? "—"}</strong><span>documents accessibles</span></div></div>
    <div className="library-toolbar"><label className="library-search"><Icon name="search" size={18} /><input value={recherche} onChange={(e) => setRecherche(e.target.value)} placeholder="Rechercher un document…" aria-label="Rechercher un document" /></label><label className="filter-wrap"><span>Département</span><select value={departement} onChange={(e) => setDepartement(e.target.value)} aria-label="Filtrer par département">{departementsExistants.map((d) => <option key={d} value={d}>{d === "Tous" ? "Tous les départements" : d}</option>)}</select></label></div>
    {chargement ? <div className="empty-state"><span className="loader" /><strong>Chargement de vos documents…</strong></div> : erreur ? <div className="empty-state error-state"><strong>Impossible de charger les documents</strong><p>{erreur}</p></div> : visibles.length === 0 ? <div className="empty-state"><span className="empty-icon"><Icon name="search" size={21} /></span><strong>Aucun document trouvé</strong><p>Essayez un autre terme ou choisissez un autre département.</p></div> : <div className="document-grid">{visibles.map((doc) => <article className="document-card" key={doc.doc_id}><div className="document-card-top"><span className={`department-icon dept-${(doc.departement || "general").toLowerCase().replace(/[^a-z0-9]/g, "")}`}><Icon name="file" size={19} /></span><span className={`confidentiality ${doc.confidentialite === "public" ? "public" : "restricted"}`}><Icon name={doc.confidentialite === "public" ? "check" : "lock"} size={12} />{doc.confidentialite || "interne"}</span></div><h3>{doc.titre}</h3><p className="document-id">{doc.doc_id}</p><div className="document-card-bottom"><span>{doc.departement}</span><span className="version-tag">Version {doc.version}</span></div></article>)}</div>}
  </div>;
}

function AccessView({ docs, chargement, erreur, role }) {
  const groups = useMemo(() => {
    const result = {};
    (docs || []).forEach((doc) => { const department = doc.departement || "Autre"; result[department] = (result[department] || 0) + 1; });
    return Object.entries(result).sort(([a], [b]) => a.localeCompare(b, "fr"));
  }, [docs]);
  return <div className="page-content access-page">
    <div className="content-heading"><div><span className="eyebrow">TRANSPARENCE & SÉCURITÉ</span><h1>Mes accès</h1><p>Voici les documents actuellement consultables avec votre profil.</p></div><div className="access-shield"><Icon name="shield" size={25} /></div></div>
    <section className="role-summary"><div className="role-summary-icon"><Icon name="lock" size={20} /></div><div><span>Votre profil d’accès</span><strong>{ROLES[role] || role}</strong><p>Les autorisations sont vérifiées par le serveur à chaque requête.</p></div><div className="role-doc-count"><strong>{chargement ? "—" : (docs?.length ?? 0)}</strong><span>documents accessibles</span></div></section>
    <section className="access-section"><div className="section-title"><div><h2>Répartition par département</h2><p>Seuls les documents auxquels votre rôle a accès sont affichés.</p></div></div>
      {chargement ? <div className="empty-state"><span className="loader" /><strong>Vérification des accès…</strong></div> : erreur ? <div className="empty-state error-state"><strong>Impossible de vérifier les accès</strong><p>{erreur}</p></div> : groups.length === 0 ? <div className="empty-state"><strong>Aucun document disponible</strong><p>Votre profil ne donne accès à aucun document pour le moment.</p></div> : <div className="access-list">{groups.map(([name, count]) => <div className="access-row" key={name}><span className="access-dept-icon"><Icon name="files" size={17} /></span><div className="access-row-copy"><strong>{name}</strong><span>Documents accessibles</span></div><span className="access-count">{count}</span><span className="access-allowed"><Icon name="check" size={14} /> Autorisé</span></div>)}</div>}
    </section>
    <div className="access-note"><Icon name="shield" size={17} /><p><strong>Vos données restent protégées.</strong> Les documents sont filtrés selon votre rôle avant la recherche. L’assistant ne reçoit pas le contenu des documents non autorisés.</p></div>
  </div>;
}

export default function App() {
  const [session, setSession] = useState(null);
  const [message, setMessage] = useState("");
  const [page, setPage] = useState("chat");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [docs, setDocs] = useState(null);
  const [chargementDocs, setChargementDocs] = useState(false);
  const [erreurDocs, setErreurDocs] = useState("");

  useEffect(() => {
    if (!session) return;
    let cancelled = false;
    setChargementDocs(true);
    setErreurDocs("");
    mesDocuments(session.jeton).then((r) => { if (!cancelled) setDocs(r.documents || []); })
      .catch((err) => {
        if (cancelled) return;
        if (err.statut === 401) { setMessage("Session expirée : reconnectez-vous."); setSession(null); return; }
        setErreurDocs("Le serveur n'a pas pu récupérer la liste des documents.");
      }).finally(() => { if (!cancelled) setChargementDocs(false); });
    return () => { cancelled = true; };
  }, [session]);

  function deconnecter(msg = "") { setSession(null); setDocs(null); setMessages([]); setPage("chat"); setMessage(msg); }
  function nouveauChat() { setMessages([]); }

  if (!session) return <Connexion message={message} onConnecte={(s) => { setMessage(""); setSession(s); }} />;

  const titles = { chat: "Assistant", documents: "Mes documents", acces: "Mes accès" };
  return <div className="app-shell">
    <AppSidebar page={page} setPage={setPage} session={session} docs={docs} onNewChat={nouveauChat} onDeconnexion={deconnecter} mobileOpen={mobileOpen} setMobileOpen={setMobileOpen} />
    <div className="app-main"><header className="topbar"><button className="mobile-menu-button icon-button" aria-label="Ouvrir le menu" onClick={() => setMobileOpen(true)}><Icon name="menu" size={20} /></button><div className="breadcrumb"><span>NovaTech</span><Icon name="chevron" size={14} /><strong>{titles[page]}</strong></div><div className="topbar-right"><span className="topbar-secure"><Icon name="lock" size={14} /> Session sécurisée</span><span className="topbar-avatar">{(session.email || "U").charAt(0).toUpperCase()}</span></div></header>
      {page === "chat" && <ChatView session={session} onDeconnexion={deconnecter} messages={messages} setMessages={setMessages} />}
      {page === "documents" && <DocumentsView docs={docs} chargement={chargementDocs} erreur={erreurDocs} />}
      {page === "acces" && <AccessView docs={docs} chargement={chargementDocs} erreur={erreurDocs} role={session.role} />}
    </div>
  </div>;
}
