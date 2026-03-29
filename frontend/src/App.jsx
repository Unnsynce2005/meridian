import { useState, useCallback, useEffect } from 'react'

const KIND_ACCENT = {
  film: '#8b4513', album: '#2e5a88', track: '#5b4a8a', book: '#2d6b4f',
  artist: '#8a7a2e', photography: '#6b5a3e', artwork: '#6b3a6b',
  director: '#8b4513', musician: '#2e5a88',
}
const KIND_BG = {
  film: '#fdf6f0', album: '#f0f4fa', track: '#f3f0fa', book: '#f0f7f3',
  artist: '#faf8f0', photography: '#f7f4f0', artwork: '#f7f0f7',
}
const KIND_LABEL = {
  film: 'Film', album: 'Album', track: 'Track', book: 'Book',
  artist: 'Artist', photography: 'Photography', artwork: 'Artwork',
}
const NEWS_ACCENT = {
  film: '#8b4513', music: '#2e5a88', literature: '#2d6b4f', art: '#6b3a6b',
}

export default function App() {
  const [query, setQuery] = useState('')
  const [searching, setSearching] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [collapsed, setCollapsed] = useState({})
  const [history, setHistory] = useState([])
  const [view, setView] = useState('search') // 'search' | 'picks' | 'news'

  const [quote, setQuote] = useState(null)
  const [homepage, setHomepage] = useState(null)
  const [loadingHome, setLoadingHome] = useState(false)

  useEffect(() => {
    fetch('/api/discover/quote').then(r => r.json()).then(setQuote).catch(() => {})
  }, [])

  const loadHomepage = useCallback(() => {
    if (homepage) return // already loaded
    setLoadingHome(true)
    fetch('/api/discover/homepage').then(r => r.json()).then(data => {
      setHomepage(data)
      setLoadingHome(false)
    }).catch(() => setLoadingHome(false))
  }, [homepage])

  const discover = useCallback(async (searchQuery, addToHistory = true) => {
    const q = searchQuery || query
    if (!q.trim()) return
    setSearching(true)
    setError(null)
    setView('search')
    try {
      const res = await fetch('/api/discover', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: q.trim() }),
      })
      if (!res.ok) throw new Error(await res.text())
      const data = await res.json()
      if (addToHistory && result?.subject) {
        setHistory(prev => [...prev, { title: result.subject.title, query: result.query }])
      }
      setResult(data)
      setQuery(q)
      setCollapsed({})
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch (err) {
      setError(err.message)
    } finally {
      setSearching(false)
    }
  }, [query, result])

  const handleSubmit = (e) => {
    e.preventDefault()
    if (result?.subject) setHistory(prev => [...prev, { title: result.subject.title, query: result.query }])
    discover(query, false)
  }

  const navigateTo = (title, creator) => {
    const q = creator ? `${title} — ${creator}` : title
    setQuery(q)
    discover(q)
  }

  const navigateBack = (idx) => {
    const target = history[idx]
    setHistory(prev => prev.slice(0, idx))
    setQuery(target.query)
    discover(target.query, false)
  }

  const goHome = () => {
    setResult(null); setQuery(''); setError(null); setHistory([]); setCollapsed({}); setView('search')
  }

  const showPicks = () => { setView('picks'); setResult(null); loadHomepage() }
  const showNews = () => { setView('news'); setResult(null); loadHomepage() }

  const toggleSection = (kind) => setCollapsed(prev => ({ ...prev, [kind]: !prev[kind] }))

  const groupOrder = []
  const grouped = {}
  if (result?.items) {
    result.items.forEach((item) => {
      const k = item.kind || 'other'
      if (!grouped[k]) { grouped[k] = []; groupOrder.push(k) }
      grouped[k].push(item)
    })
  }

  const isHome = !result && !searching && view === 'search'
  const placeholderText = quote ? `"${quote.text}" — ${quote.author}` : 'Search for anything…'

  return (
    <div style={s.app}>
      <header style={s.header}>
        <div style={s.headerInner}>
          <span style={s.logo} onClick={goHome}>Meridian</span>
          <nav style={s.nav}>
            <span
              style={view === 'picks' ? s.navActive : s.navLink}
              onClick={showPicks}
            >Today's Picks</span>
            <span
              style={view === 'news' ? s.navActive : s.navLink}
              onClick={showNews}
            >In the Culture</span>
          </nav>
        </div>
      </header>

      <main style={s.main}>
        {/* error */}
        {error && <div style={s.error}>{error}</div>}

        {/* ═══ HOME: centered search ═══ */}
        {isHome && (
          <div style={s.homeCenter}>
            <h1 style={s.heroTitle}>Meridian</h1>
            <p style={s.heroSub}>Trace the invisible threads between the things that move you.</p>
            <form onSubmit={handleSubmit} style={s.searchFormHome}>
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={placeholderText}
                style={s.searchInputHome}
              />
              <button type="submit" style={s.searchBtnHome}>Search</button>
            </form>
          </div>
        )}

        {/* ═══ SEARCHING ═══ */}
        {searching && (
          <div style={s.loadingWrap}>
            <p style={s.loadingText}>Discovering connections…</p>
          </div>
        )}

        {/* ═══ TODAY'S PICKS ═══ */}
        {view === 'picks' && (
          <div style={s.pageSection}>
            <div style={s.pageSectionHead}>
              <h2 style={s.pageSectionTitle}>Today's Picks</h2>
              <p style={s.pageSectionSub}>A hand-picked selection across media</p>
            </div>
            {loadingHome ? (
              <p style={s.loadingText}>Curating…</p>
            ) : homepage?.picks ? (
              <div style={s.picksGrid}>
                {homepage.picks.map((pick, i) => (
                  <div
                    key={i}
                    style={s.pickCard}
                    onClick={() => navigateTo(pick.title, pick.creator)}
                    onMouseEnter={(e) => {
                      e.currentTarget.style.borderColor = KIND_ACCENT[pick.kind] || '#ccc'
                    }}
                    onMouseLeave={(e) => {
                      e.currentTarget.style.borderColor = '#e0dfda'
                    }}
                  >
                    <span style={{
                      ...s.pickBadge,
                      color: KIND_ACCENT[pick.kind] || '#888',
                    }}>{KIND_LABEL[pick.kind] || pick.kind}{pick.year ? `, ${pick.year}` : ''}</span>
                    <h3 style={s.pickTitle}>{pick.title}</h3>
                    {pick.creator && <div style={s.pickCreator}>{pick.creator}</div>}
                    <p style={s.pickBlurb}>{pick.blurb}</p>
                    <span style={s.pickLink}>Explore →</span>
                  </div>
                ))}
              </div>
            ) : <p style={s.emptyText}>No picks available.</p>}
            {/* search bar at bottom of picks */}
            <form onSubmit={handleSubmit} style={s.searchFormInline}>
              <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Or search for something specific…" style={s.searchInputInline} />
              <button type="submit" style={s.searchBtnInline}>Search</button>
            </form>
          </div>
        )}

        {/* ═══ IN THE CULTURE ═══ */}
        {view === 'news' && (
          <div style={s.pageSection}>
            <div style={s.pageSectionHead}>
              <h2 style={s.pageSectionTitle}>In the Culture</h2>
              <p style={s.pageSectionSub}>Recent developments in arts & culture</p>
            </div>
            {loadingHome ? (
              <p style={s.loadingText}>Loading…</p>
            ) : homepage?.news ? (
              <div style={s.newsGrid}>
                {homepage.news.map((item, i) => (
                  <div key={i} style={s.newsCard}>
                    <span style={{ ...s.newsCat, color: NEWS_ACCENT[item.category] || '#888' }}>
                      {item.category}
                    </span>
                    <h3 style={s.newsHeadline}>{item.headline}</h3>
                    <p style={s.newsSummary}>{item.summary}</p>
                  </div>
                ))}
              </div>
            ) : <p style={s.emptyText}>No news available.</p>}
            <form onSubmit={handleSubmit} style={s.searchFormInline}>
              <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Or search for something specific…" style={s.searchInputInline} />
              <button type="submit" style={s.searchBtnInline}>Search</button>
            </form>
          </div>
        )}

        {/* ═══ RESULTS ═══ */}
        {result && !searching && (
          <div style={s.resultPage}>
            {/* inline search */}
            <form onSubmit={handleSubmit} style={s.searchFormResult}>
              <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search again…" style={s.searchInputResult} />
              <button type="submit" style={s.searchBtnResult}>→</button>
            </form>

            {/* breadcrumbs */}
            {history.length > 0 && (
              <div style={s.breadcrumbs}>
                <span style={s.bLink} onClick={goHome}>Home</span>
                {history.map((h, i) => (
                  <span key={i}>
                    <span style={s.bSep}> › </span>
                    <span style={s.bLink} onClick={() => navigateBack(i)}>{h.title}</span>
                  </span>
                ))}
                <span style={s.bSep}> › </span>
                <span style={s.bCurrent}>{result.subject?.title}</span>
              </div>
            )}

            {/* subject */}
            {result.subject && (
              <div style={s.subject}>
                <div style={s.subjectMeta}>
                  <span style={{
                    ...s.subjectBadge,
                    color: KIND_ACCENT[result.subject.kind] || '#666',
                  }}>
                    {KIND_LABEL[result.subject.kind] || result.subject.kind}
                    {result.subject.era ? ` · ${result.subject.era}` : ''}
                  </span>
                </div>
                <h1 style={s.subjectTitle}>{result.subject.title}</h1>
                <p style={s.subjectDesc}>{result.subject.description}</p>
                {result.subject.tags?.length > 0 && (
                  <div style={s.subjectTags}>
                    {result.subject.tags.map((t, i) => <span key={i} style={s.tag}>{t}</span>)}
                  </div>
                )}
              </div>
            )}

            {/* divider */}
            <div style={s.connSummary}>
              <div style={s.connLine} />
              <span style={s.connLabel}>
                {result.items?.length || 0} connections · {groupOrder.length} categories
              </span>
              <div style={s.connLine} />
            </div>

            {/* sections */}
            {groupOrder.map((kind) => {
              const items = grouped[kind]
              const isOpen = !collapsed[kind]
              const accent = KIND_ACCENT[kind] || '#666'

              return (
                <section key={kind} style={s.section}>
                  <div style={s.sectionHead} onClick={() => toggleSection(kind)}>
                    <div style={s.sectionLeft}>
                      <div style={{ ...s.dot, background: accent }} />
                      <h3 style={{ ...s.secTitle, color: accent }}>{KIND_LABEL[kind] || kind}</h3>
                      <span style={s.secCount}>{items.length}</span>
                    </div>
                    <span style={{ ...s.arrow, transform: isOpen ? 'rotate(0)' : 'rotate(-90deg)' }}>▾</span>
                  </div>
                  {isOpen && (
                    <div style={s.sectionBody}>
                      {items.map((item, i) => (
                        <div
                          key={i}
                          style={s.itemCard}
                          onClick={() => navigateTo(item.title, item.creator)}
                          onMouseEnter={(e) => {
                            e.currentTarget.style.background = KIND_BG[kind] || '#fafaf7'
                            e.currentTarget.style.borderLeftColor = accent
                          }}
                          onMouseLeave={(e) => {
                            e.currentTarget.style.background = '#fff'
                            e.currentTarget.style.borderLeftColor = 'transparent'
                          }}
                        >
                          <div style={s.itemRow}>
                            {/* image placeholder — uses gradient based on kind */}
                            <div style={{
                              ...s.itemThumb,
                              background: `linear-gradient(135deg, ${accent}22, ${accent}08)`,
                              borderColor: `${accent}22`,
                            }}>
                              <span style={{ ...s.itemThumbLabel, color: accent }}>
                                {(KIND_LABEL[kind] || kind).charAt(0)}
                              </span>
                            </div>
                            <div style={s.itemInfo}>
                              <div style={s.itemHead}>
                                <h4 style={s.itemTitle}>{item.title}</h4>
                                <span style={s.itemArrow}>→</span>
                              </div>
                              {item.creator && <div style={s.itemCreator}>{item.creator}</div>}
                              {item.year && <div style={s.itemYear}>{item.year}</div>}
                              <p style={s.itemDesc}>{item.description}</p>
                              <div style={s.itemWhy}>
                                <span style={{ ...s.whyDot, background: accent }} />
                                <span style={s.whyText}>{item.why}</span>
                              </div>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </section>
              )
            })}
          </div>
        )}
      </main>

      <footer style={s.footer}>Meridian — cross-media cultural discovery</footer>
    </div>
  )
}

// ── all serif, no monospace for content ──
const SERIF = "'Newsreader', 'Georgia', 'Times New Roman', serif"
const MONO = "'IBM Plex Mono', 'Menlo', monospace"

const s = {
  app: { background: '#f7f6f1', color: '#2a2a28', minHeight: '100vh', fontFamily: SERIF, margin: 0, display: 'flex', flexDirection: 'column' },

  // header
  header: { background: '#fff', borderBottom: '1px solid #ddd9d0', position: 'sticky', top: 0, zIndex: 50 },
  headerInner: { maxWidth: 920, margin: '0 auto', padding: '0 24px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', height: 52 },
  logo: { fontSize: '19px', fontWeight: 500, fontFamily: SERIF, color: '#1a1a18', cursor: 'pointer', letterSpacing: '-0.02em' },
  nav: { display: 'flex', gap: 24 },
  navLink: { fontSize: '14px', fontFamily: SERIF, color: '#888', cursor: 'pointer', paddingBottom: 2, borderBottom: '2px solid transparent', transition: 'all 0.15s' },
  navActive: { fontSize: '14px', fontFamily: SERIF, color: '#8b4513', cursor: 'pointer', paddingBottom: 2, borderBottom: '2px solid #8b4513', fontWeight: 500 },

  main: { maxWidth: 920, margin: '0 auto', padding: '0 24px', flex: 1, width: '100%', boxSizing: 'border-box' },

  // ── home centered ──
  homeCenter: { display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', minHeight: 'calc(100vh - 160px)', textAlign: 'center', maxWidth: 560, margin: '0 auto' },
  heroTitle: { fontSize: '42px', fontWeight: 400, fontFamily: SERIF, color: '#1a1a18', margin: '0 0 10px', letterSpacing: '-0.02em' },
  heroSub: { fontSize: '16px', fontFamily: SERIF, color: '#888', lineHeight: 1.6, margin: '0 0 32px', fontStyle: 'italic' },

  searchFormHome: { display: 'flex', width: '100%', background: '#fff', border: '1px solid #d0cec6', borderRadius: 6, overflow: 'hidden', boxShadow: '0 2px 8px rgba(0,0,0,0.04)' },
  searchInputHome: { flex: 1, border: 'none', background: 'transparent', padding: '14px 18px', fontSize: '14px', fontFamily: SERIF, color: '#2a2a28', outline: 'none' },
  searchBtnHome: { background: '#2a2a28', color: '#fff', border: 'none', padding: '14px 24px', fontSize: '14px', fontFamily: SERIF, fontWeight: 500, cursor: 'pointer', letterSpacing: '0.02em' },

  // ── inline search (picks/news pages) ──
  searchFormInline: { display: 'flex', marginTop: 32, background: '#fff', border: '1px solid #d0cec6', borderRadius: 6, overflow: 'hidden' },
  searchInputInline: { flex: 1, border: 'none', background: 'transparent', padding: '12px 16px', fontSize: '14px', fontFamily: SERIF, color: '#2a2a28', outline: 'none' },
  searchBtnInline: { background: '#2a2a28', color: '#fff', border: 'none', padding: '12px 20px', fontSize: '13px', fontFamily: SERIF, fontWeight: 500, cursor: 'pointer' },

  // ── result page search ──
  searchFormResult: { display: 'flex', marginTop: 20, marginBottom: 8, background: '#fff', border: '1px solid #d0cec6', borderRadius: 6, overflow: 'hidden' },
  searchInputResult: { flex: 1, border: 'none', background: 'transparent', padding: '10px 16px', fontSize: '14px', fontFamily: SERIF, color: '#2a2a28', outline: 'none' },
  searchBtnResult: { background: 'transparent', border: 'none', padding: '10px 16px', fontSize: '16px', color: '#888', cursor: 'pointer' },

  error: { marginTop: 20, padding: '12px 16px', background: '#fdf0f0', color: '#8b4513', fontSize: '14px', fontFamily: SERIF, borderRadius: 4, border: '1px solid #f0ddd0' },
  loadingWrap: { textAlign: 'center', padding: '80px 0' },
  loadingText: { fontSize: '15px', fontStyle: 'italic', color: '#999', fontFamily: SERIF, textAlign: 'center', padding: '40px 0' },
  emptyText: { fontSize: '14px', color: '#aaa', fontFamily: SERIF, fontStyle: 'italic', textAlign: 'center', padding: '40px 0' },

  // ── page sections (picks / news) ──
  pageSection: { paddingTop: 32, paddingBottom: 40 },
  pageSectionHead: { marginBottom: 20, paddingBottom: 14, borderBottom: '1px solid #ddd9d0' },
  pageSectionTitle: { fontSize: '26px', fontWeight: 400, fontFamily: SERIF, color: '#1a1a18', margin: '0 0 4px' },
  pageSectionSub: { fontSize: '14px', fontFamily: SERIF, color: '#999', fontStyle: 'italic', margin: 0 },

  picksGrid: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: 14 },
  pickCard: { background: '#fff', border: '1px solid #e0dfda', borderRadius: 5, padding: '18px', cursor: 'pointer', transition: 'border-color 0.15s', display: 'flex', flexDirection: 'column', gap: 6 },
  pickBadge: { fontSize: '12px', fontFamily: SERIF, fontStyle: 'italic' },
  pickTitle: { fontSize: '17px', fontWeight: 500, fontFamily: SERIF, color: '#1a1a18', lineHeight: 1.3, margin: 0 },
  pickCreator: { fontSize: '14px', fontFamily: SERIF, fontStyle: 'italic', color: '#888' },
  pickBlurb: { fontSize: '13px', fontFamily: SERIF, color: '#888', lineHeight: 1.55, margin: 0, flex: 1 },
  pickLink: { fontSize: '13px', fontFamily: SERIF, color: '#8b4513', marginTop: 4, fontStyle: 'italic' },

  newsGrid: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(380px, 1fr))', gap: 14 },
  newsCard: { background: '#fff', border: '1px solid #e0dfda', borderRadius: 5, padding: '20px' },
  newsCat: { fontSize: '12px', fontFamily: SERIF, fontStyle: 'italic', textTransform: 'capitalize' },
  newsHeadline: { fontSize: '18px', fontWeight: 500, fontFamily: SERIF, color: '#1a1a18', margin: '6px 0 8px', lineHeight: 1.3 },
  newsSummary: { fontSize: '14px', fontFamily: SERIF, color: '#777', lineHeight: 1.6, margin: 0 },

  // ── results ──
  resultPage: { paddingBottom: 60 },
  breadcrumbs: { padding: '14px 0', fontSize: '13px', fontFamily: SERIF, color: '#999' },
  bLink: { color: '#8b4513', cursor: 'pointer', textDecoration: 'underline', textDecorationColor: '#d4b896', textUnderlineOffset: '3px' },
  bSep: { color: '#ccc', margin: '0 3px' },
  bCurrent: { color: '#666' },

  subject: { padding: '28px 0 24px', borderBottom: '1px solid #ddd9d0' },
  subjectMeta: { marginBottom: 10 },
  subjectBadge: { fontSize: '13px', fontFamily: SERIF, fontStyle: 'italic' },
  subjectTitle: { fontSize: '34px', fontWeight: 400, fontFamily: SERIF, color: '#1a1a18', lineHeight: 1.2, margin: '0 0 10px', letterSpacing: '-0.01em' },
  subjectDesc: { fontSize: '16px', fontFamily: SERIF, color: '#666', lineHeight: 1.7, margin: 0, maxWidth: 640 },
  subjectTags: { display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 14 },
  tag: { fontSize: '13px', fontFamily: SERIF, fontStyle: 'italic', color: '#888', background: '#eeeee6', padding: '4px 12px', borderRadius: 3 },

  connSummary: { display: 'flex', alignItems: 'center', gap: 16, padding: '28px 0 20px' },
  connLine: { flex: 1, height: 1, background: '#ddd9d0' },
  connLabel: { fontSize: '13px', fontFamily: SERIF, fontStyle: 'italic', color: '#999', whiteSpace: 'nowrap' },

  section: { marginBottom: 10, background: '#fff', borderRadius: 5, border: '1px solid #e0dfda', overflow: 'hidden' },
  sectionHead: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '14px 20px', cursor: 'pointer', userSelect: 'none' },
  sectionLeft: { display: 'flex', alignItems: 'center', gap: 10 },
  dot: { width: 8, height: 8, borderRadius: '50%', flexShrink: 0 },
  secTitle: { fontSize: '16px', fontFamily: SERIF, fontWeight: 500, margin: 0 },
  secCount: { fontSize: '13px', fontFamily: SERIF, color: '#bbb' },
  arrow: { fontSize: '14px', color: '#bbb', transition: 'transform 0.2s' },
  sectionBody: { borderTop: '1px solid #eeede7' },

  itemCard: { padding: '18px 20px', borderBottom: '1px solid #f0efe9', cursor: 'pointer', transition: 'all 0.15s', borderLeft: '3px solid transparent', background: '#fff' },
  itemRow: { display: 'flex', gap: 16 },
  itemThumb: { width: 56, height: 56, borderRadius: 4, border: '1px solid', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 },
  itemThumbLabel: { fontSize: '20px', fontFamily: SERIF, fontWeight: 500, opacity: 0.5 },
  itemInfo: { flex: 1, minWidth: 0 },
  itemHead: { display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12 },
  itemTitle: { fontSize: '17px', fontWeight: 500, fontFamily: SERIF, color: '#1a1a18', lineHeight: 1.3, margin: 0 },
  itemArrow: { color: '#ccc', fontSize: '14px', flexShrink: 0, marginTop: 3, fontFamily: SERIF },
  itemCreator: { fontSize: '14px', fontFamily: SERIF, fontStyle: 'italic', color: '#888', marginTop: 2 },
  itemYear: { fontSize: '13px', fontFamily: SERIF, color: '#aaa', marginTop: 2 },
  itemDesc: { fontSize: '14px', fontFamily: SERIF, color: '#777', lineHeight: 1.6, margin: '8px 0 0' },
  itemWhy: { marginTop: 8, display: 'flex', gap: 8, alignItems: 'flex-start' },
  whyDot: { width: 6, height: 6, borderRadius: '50%', marginTop: 6, flexShrink: 0 },
  whyText: { fontSize: '13px', fontFamily: SERIF, color: '#999', lineHeight: 1.5, fontStyle: 'italic' },

  footer: { borderTop: '1px solid #ddd9d0', padding: '20px 24px', textAlign: 'center', fontSize: '13px', fontFamily: SERIF, color: '#bbb', fontStyle: 'italic', marginTop: 40 },
}
