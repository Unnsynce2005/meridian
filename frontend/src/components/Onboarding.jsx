import { useState } from 'react'
import { api } from '../lib/api'

export default function Onboarding({ onComplete }) {
  const [items, setItems] = useState(['', '', ''])
  const [loading, setLoading] = useState(false)

  const updateItem = (i, val) => {
    const next = [...items]
    next[i] = val
    setItems(next)
  }

  const addItem = () => {
    if (items.length < 8) setItems([...items, ''])
  }

  const submit = async () => {
    const filled = items.filter((s) => s.trim())
    if (filled.length < 2) return
    setLoading(true)
    try {
      const results = await api.tasteProfile(filled)
      onComplete(results)
    } catch (err) {
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={styles.overlay}>
      <div style={styles.card}>
        <div style={styles.label}>MERIDIAN</div>
        <h1 style={styles.heading}>
          What have you been<br />thinking about lately?
        </h1>
        <p style={styles.sub}>
          Films, albums, books, artists — anything.<br />
          We'll find what connects them.
        </p>

        <div style={styles.inputs}>
          {items.map((val, i) => (
            <input
              key={i}
              value={val}
              onChange={(e) => updateItem(i, e.target.value)}
              placeholder={placeholders[i] || 'something else…'}
              style={styles.input}
            />
          ))}
        </div>

        <div style={styles.actions}>
          {items.length < 8 && (
            <button onClick={addItem} style={styles.addBtn}>+ add another</button>
          )}
          <button
            onClick={submit}
            disabled={loading || items.filter((s) => s.trim()).length < 2}
            style={{
              ...styles.goBtn,
              opacity: loading || items.filter((s) => s.trim()).length < 2 ? 0.3 : 1,
            }}
          >
            {loading ? 'mapping…' : 'find connections →'}
          </button>
        </div>
      </div>
    </div>
  )
}

const placeholders = [
  'e.g. Stalker by Tarkovsky',
  'e.g. Kid A by Radiohead',
  'e.g. Ficciones by Borges',
  'e.g. Wong Kar-wai',
  'e.g. Music for Airports',
]

const styles = {
  overlay: {
    position: 'fixed',
    inset: 0,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    background: '#0a0a0a',
    zIndex: 100,
  },
  card: {
    maxWidth: 480,
    width: '100%',
    padding: '0 24px',
  },
  label: {
    fontSize: '10px',
    fontFamily: "'IBM Plex Mono', monospace",
    fontWeight: 500,
    letterSpacing: '0.2em',
    color: '#444',
    marginBottom: 24,
  },
  heading: {
    fontSize: '28px',
    fontFamily: "'Newsreader', serif",
    fontWeight: 400,
    color: '#ddd',
    lineHeight: 1.3,
    margin: '0 0 12px 0',
  },
  sub: {
    fontSize: '13px',
    fontFamily: "'IBM Plex Mono', monospace",
    color: '#555',
    lineHeight: 1.6,
    margin: '0 0 32px 0',
  },
  inputs: {
    display: 'flex',
    flexDirection: 'column',
    gap: 0,
  },
  input: {
    background: 'transparent',
    border: 'none',
    borderBottom: '1px solid #222',
    color: '#ccc',
    padding: '14px 0',
    fontSize: '14px',
    fontFamily: "'Newsreader', serif",
    outline: 'none',
    transition: 'border-color 0.2s',
  },
  actions: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginTop: 24,
  },
  addBtn: {
    background: 'transparent',
    border: 'none',
    color: '#555',
    fontSize: '12px',
    fontFamily: "'IBM Plex Mono', monospace",
    cursor: 'pointer',
    padding: 0,
  },
  goBtn: {
    background: 'transparent',
    border: '1px solid #444',
    color: '#ccc',
    padding: '10px 20px',
    fontSize: '12px',
    fontFamily: "'IBM Plex Mono', monospace",
    fontWeight: 500,
    letterSpacing: '0.02em',
    cursor: 'pointer',
    borderRadius: 2,
    transition: 'all 0.15s',
  },
}
