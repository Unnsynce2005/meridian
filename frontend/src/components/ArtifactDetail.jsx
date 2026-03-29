const kindColors = {
  film: '#c45d3e',
  album: '#3e7ac4',
  track: '#6b5ec4',
  book: '#3ea67c',
  artist: '#b89a3e',
}

export default function ArtifactDetail({ artifact, connections, onSelect, onClose }) {
  if (!artifact) return null

  return (
    <div style={styles.container}>
      <button onClick={onClose} style={styles.close}>×</button>

      <div style={{
        ...styles.kindLine,
        color: kindColors[artifact.kind] || '#888'
      }}>
        {artifact.kind?.toUpperCase()} · {artifact.source}
      </div>

      <h2 style={styles.title}>{artifact.title}</h2>

      {artifact.creator && (
        <div style={styles.creator}>{artifact.creator}</div>
      )}
      {artifact.year && (
        <div style={styles.year}>{artifact.year}</div>
      )}

      {artifact.image_url && (
        <img
          src={artifact.image_url}
          alt=""
          style={styles.image}
          onError={(e) => { e.target.style.display = 'none' }}
        />
      )}

      {connections.length > 0 && (
        <div style={styles.connectionsSection}>
          <div style={styles.sectionLabel}>CONNECTED TO</div>
          {connections.map(({ artifact: conn, score }) => (
            <div
              key={conn.id}
              onClick={() => onSelect(conn.id)}
              style={styles.connectionItem}
              onMouseEnter={(e) => {
                e.currentTarget.style.borderLeftColor = kindColors[conn.kind] || '#888'
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.borderLeftColor = '#333'
              }}
            >
              <div style={styles.connHeader}>
                <span style={{
                  fontSize: '9px',
                  fontFamily: "'IBM Plex Mono', monospace",
                  color: kindColors[conn.kind] || '#888',
                  letterSpacing: '0.05em',
                }}>
                  {conn.kind?.toUpperCase()}
                </span>
                <span style={styles.connScore}>
                  {(score * 100).toFixed(0)}%
                </span>
              </div>
              <div style={styles.connTitle}>{conn.title}</div>
              {conn.creator && (
                <div style={styles.connCreator}>{conn.creator}</div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

const styles = {
  container: {
    padding: '24px 20px',
    position: 'relative',
  },
  close: {
    position: 'absolute',
    top: 16,
    right: 16,
    background: 'transparent',
    border: 'none',
    color: '#666',
    fontSize: '20px',
    cursor: 'pointer',
    fontFamily: "'IBM Plex Mono', monospace",
  },
  kindLine: {
    fontSize: '10px',
    fontFamily: "'IBM Plex Mono', monospace",
    fontWeight: 500,
    letterSpacing: '0.1em',
    marginBottom: 8,
  },
  title: {
    fontSize: '20px',
    fontFamily: "'Newsreader', serif",
    fontWeight: 500,
    color: '#eee',
    lineHeight: 1.25,
    margin: '0 0 6px 0',
  },
  creator: {
    fontSize: '13px',
    fontFamily: "'Newsreader', serif",
    fontStyle: 'italic',
    color: '#999',
  },
  year: {
    fontSize: '11px',
    fontFamily: "'IBM Plex Mono', monospace",
    color: '#555',
    marginTop: 4,
  },
  image: {
    width: '100%',
    maxHeight: 200,
    objectFit: 'cover',
    borderRadius: 2,
    marginTop: 16,
    filter: 'grayscale(0.15)',
  },
  connectionsSection: {
    marginTop: 24,
  },
  sectionLabel: {
    fontSize: '9px',
    fontFamily: "'IBM Plex Mono', monospace",
    fontWeight: 500,
    letterSpacing: '0.12em',
    color: '#555',
    marginBottom: 12,
    paddingBottom: 6,
    borderBottom: '1px solid #222',
  },
  connectionItem: {
    padding: '8px 0 8px 12px',
    borderLeft: '2px solid #333',
    marginBottom: 8,
    cursor: 'pointer',
    transition: 'border-color 0.15s',
  },
  connHeader: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 2,
  },
  connScore: {
    fontSize: '10px',
    fontFamily: "'IBM Plex Mono', monospace",
    color: '#444',
  },
  connTitle: {
    fontSize: '13px',
    fontFamily: "'Newsreader', serif",
    color: '#ccc',
    lineHeight: 1.3,
  },
  connCreator: {
    fontSize: '11px',
    fontFamily: "'IBM Plex Mono', monospace",
    color: '#555',
    marginTop: 1,
  },
}
