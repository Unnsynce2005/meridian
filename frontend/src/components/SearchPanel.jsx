import { useState } from 'react'
import { api } from '../lib/api'

export default function SearchPanel({ onSelect, onResults }) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(false)

  const search = async (e) => {
    e.preventDefault()
    if (!query.trim()) return
    setLoading(true)
    try {
      const data = await api.searchArtifacts(query.trim())
      setResults(data)
      if (onResults) onResults(data)
    } catch (err) {
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  const kindLabel = {
    film: 'FILM',
    album: 'ALBUM',
    track: 'TRACK',
    book: 'BOOK',
    artist: 'ARTIST',
  }

  return (
    <div style={styles.container}>
      <form onSubmit={search} style={styles.form}>
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="search the graph…"
          style={styles.input}
        />
        <button type="submit" disabled={loading} style={styles.button}>
          {loading ? '…' : '→'}
        </button>
      </form>

      {results.length > 0 && (
        <div style={styles.results}>
          {results.map(({ artifact, score }) => (
            <div
              key={artifact.id}
              onClick={() => onSelect(artifact.id)}
              style={styles.resultItem}
              onMouseEnter={(e) => {
                e.currentTarget.style.background = '#1a1a1a'
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.background = 'transparent'
              }}
            >
              <div style={styles.resultHeader}>
                <span style={{
                  ...styles.kindBadge,
                  color: kindColors[artifact.kind] || '#888',
                  borderColor: kindColors[artifact.kind] || '#888',
                }}>
                  {kindLabel[artifact.kind] || artifact.kind}
                </span>
                <span style={styles.score}>{(score * 100).toFixed(0)}</span>
              </div>
              <div style={styles.title}>{artifact.title}</div>
              {artifact.creator && (
                <div style={styles.creator}>{artifact.creator}</div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

const kindColors = {
  film: '#c45d3e',
  album: '#3e7ac4',
  track: '#6b5ec4',
  book: '#3ea67c',
  artist: '#b89a3e',
}

const styles = {
  container: {
    display: 'flex',
    flexDirection: 'column',
    gap: 0,
  },
  form: {
    display: 'flex',
    borderBottom: '1px solid #333',
  },
  input: {
    flex: 1,
    background: 'transparent',
    border: 'none',
    color: '#ccc',
    padding: '12px 16px',
    fontSize: '13px',
    fontFamily: "'IBM Plex Mono', monospace",
    outline: 'none',
  },
  button: {
    background: 'transparent',
    border: 'none',
    color: '#666',
    padding: '12px 16px',
    fontSize: '16px',
    cursor: 'pointer',
    fontFamily: "'IBM Plex Mono', monospace",
  },
  results: {
    maxHeight: '60vh',
    overflowY: 'auto',
  },
  resultItem: {
    padding: '10px 16px',
    borderBottom: '1px solid #1a1a1a',
    cursor: 'pointer',
    transition: 'background 0.1s',
  },
  resultHeader: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 4,
  },
  kindBadge: {
    fontSize: '9px',
    fontFamily: "'IBM Plex Mono', monospace",
    fontWeight: 500,
    letterSpacing: '0.08em',
    border: '1px solid',
    borderRadius: 2,
    padding: '1px 5px',
  },
  score: {
    fontSize: '10px',
    fontFamily: "'IBM Plex Mono', monospace",
    color: '#555',
  },
  title: {
    fontSize: '13px',
    fontFamily: "'Newsreader', serif",
    color: '#ddd',
    lineHeight: 1.3,
  },
  creator: {
    fontSize: '11px',
    fontFamily: "'IBM Plex Mono', monospace",
    color: '#666',
    marginTop: 2,
  },
}
