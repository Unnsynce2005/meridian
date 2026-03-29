import { useState, useEffect, useCallback } from 'react'
import ForceGraph from './components/ForceGraph'
import SearchPanel from './components/SearchPanel'
import ArtifactDetail from './components/ArtifactDetail'
import Onboarding from './components/Onboarding'
import { useGraph } from './hooks/useGraph'
import { useSocket } from './hooks/useSocket'
import { api } from './lib/api'

export default function App() {
  const { graph, loading, selected, connections, error, loadFull, loadEgo, selectNode, setGraph } = useGraph()
  const { messages: wsMessages, connected: wsConnected } = useSocket('/ws/firehose')
  const [showOnboarding, setShowOnboarding] = useState(true)
  const [stats, setStats] = useState(null)
  const [selectedArtifact, setSelectedArtifact] = useState(null)

  // load stats on mount
  useEffect(() => {
    api.getStats().then(setStats).catch(() => {})
  }, [])

  // when a node is selected, fetch its full data
  useEffect(() => {
    if (!selected) {
      setSelectedArtifact(null)
      return
    }
    api.getArtifact(selected).then(setSelectedArtifact).catch(() => {})
  }, [selected])

  const handleOnboardingComplete = useCallback(async (tasteResults) => {
    setShowOnboarding(false)
    // load the full graph
    await loadFull(150)
  }, [loadFull])

  const handleSkip = useCallback(async () => {
    setShowOnboarding(false)
    await loadFull(150)
  }, [loadFull])

  const handleNodeSelect = useCallback((id) => {
    selectNode(id)
  }, [selectNode])

  return (
    <div style={styles.app}>
      {showOnboarding && (
        <Onboarding onComplete={handleOnboardingComplete} />
      )}

      {/* header */}
      <header style={styles.header}>
        <div style={styles.headerLeft}>
          <span style={styles.logo}>MERIDIAN</span>
          {stats && (
            <span style={styles.statLine}>
              {stats.total_artifacts} artifacts · {stats.connections} connections
            </span>
          )}
        </div>
        <div style={styles.headerRight}>
          {wsConnected && <span style={styles.liveDot} />}
          {loading && <span style={styles.loadingText}>loading…</span>}
        </div>
      </header>

      {/* main layout */}
      <div style={styles.main}>
        {/* left sidebar */}
        <aside style={styles.sidebar}>
          <SearchPanel
            onSelect={handleNodeSelect}
            onResults={() => {}}
          />

          {/* legend */}
          <div style={styles.legend}>
            <div style={styles.legendTitle}>TYPES</div>
            {Object.entries(legendItems).map(([kind, color]) => (
              <div key={kind} style={styles.legendItem}>
                <span style={{ ...styles.legendDot, background: color }} />
                <span style={styles.legendLabel}>{kind}</span>
              </div>
            ))}
          </div>

          {/* quick actions */}
          <div style={styles.actions}>
            <button onClick={() => loadFull(150)} style={styles.actionBtn}>
              reload graph
            </button>
            {selected && (
              <button onClick={() => loadEgo(selected)} style={styles.actionBtn}>
                focus neighborhood
              </button>
            )}
          </div>
        </aside>

        {/* graph */}
        <div style={styles.graphContainer}>
          {error && <div style={styles.error}>{error}</div>}
          {graph.nodes.length === 0 && !loading ? (
            <div style={styles.empty}>
              <div style={styles.emptyText}>no data yet</div>
              <div style={styles.emptyHint}>
                seed the database with the CLI, then reload
              </div>
            </div>
          ) : (
            <ForceGraph
              graph={graph}
              selected={selected}
              onSelect={handleNodeSelect}
              width={900}
              height={640}
            />
          )}
        </div>

        {/* right panel */}
        {selectedArtifact && (
          <aside style={styles.detailPanel}>
            <ArtifactDetail
              artifact={selectedArtifact}
              connections={connections}
              onSelect={handleNodeSelect}
              onClose={() => selectNode(null)}
            />
          </aside>
        )}
      </div>
    </div>
  )
}

const legendItems = {
  film: '#c45d3e',
  album: '#3e7ac4',
  track: '#6b5ec4',
  book: '#3ea67c',
  artist: '#b89a3e',
}

const styles = {
  app: {
    background: '#0a0a0a',
    color: '#ccc',
    minHeight: '100vh',
    fontFamily: "'IBM Plex Mono', monospace",
    margin: 0,
  },
  header: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: '14px 20px',
    borderBottom: '1px solid #1a1a1a',
  },
  headerLeft: {
    display: 'flex',
    alignItems: 'center',
    gap: 16,
  },
  logo: {
    fontSize: '11px',
    fontWeight: 500,
    letterSpacing: '0.18em',
    color: '#888',
  },
  statLine: {
    fontSize: '10px',
    color: '#444',
  },
  headerRight: {
    display: 'flex',
    alignItems: 'center',
    gap: 8,
  },
  liveDot: {
    width: 6,
    height: 6,
    borderRadius: '50%',
    background: '#3ea67c',
    display: 'inline-block',
  },
  loadingText: {
    fontSize: '10px',
    color: '#555',
  },
  main: {
    display: 'flex',
    height: 'calc(100vh - 49px)',
  },
  sidebar: {
    width: 280,
    borderRight: '1px solid #1a1a1a',
    display: 'flex',
    flexDirection: 'column',
    overflow: 'hidden',
  },
  legend: {
    padding: '16px',
    borderTop: '1px solid #1a1a1a',
    marginTop: 'auto',
  },
  legendTitle: {
    fontSize: '9px',
    fontWeight: 500,
    letterSpacing: '0.12em',
    color: '#444',
    marginBottom: 8,
  },
  legendItem: {
    display: 'flex',
    alignItems: 'center',
    gap: 8,
    marginBottom: 4,
  },
  legendDot: {
    width: 8,
    height: 8,
    borderRadius: 2,
    display: 'inline-block',
  },
  legendLabel: {
    fontSize: '10px',
    color: '#666',
    textTransform: 'uppercase',
    letterSpacing: '0.05em',
  },
  actions: {
    padding: '12px 16px',
    borderTop: '1px solid #1a1a1a',
    display: 'flex',
    flexDirection: 'column',
    gap: 6,
  },
  actionBtn: {
    background: 'transparent',
    border: '1px solid #222',
    color: '#666',
    padding: '7px 12px',
    fontSize: '10px',
    fontFamily: "'IBM Plex Mono', monospace",
    cursor: 'pointer',
    borderRadius: 2,
    textAlign: 'left',
    transition: 'color 0.1s, border-color 0.1s',
  },
  graphContainer: {
    flex: 1,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    position: 'relative',
    overflow: 'hidden',
  },
  detailPanel: {
    width: 300,
    borderLeft: '1px solid #1a1a1a',
    overflowY: 'auto',
  },
  error: {
    position: 'absolute',
    top: 16,
    left: '50%',
    transform: 'translateX(-50%)',
    background: '#2a1515',
    color: '#c45d3e',
    padding: '8px 16px',
    fontSize: '11px',
    borderRadius: 2,
  },
  empty: {
    textAlign: 'center',
  },
  emptyText: {
    fontSize: '14px',
    fontFamily: "'Newsreader', serif",
    color: '#555',
  },
  emptyHint: {
    fontSize: '11px',
    color: '#333',
    marginTop: 8,
  },
}
