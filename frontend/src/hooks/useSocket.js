import { useEffect, useRef, useState, useCallback } from 'react'

export function useSocket(url) {
  const ws = useRef(null)
  const [messages, setMessages] = useState([])
  const [connected, setConnected] = useState(false)

  useEffect(() => {
    if (!url) return

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const fullUrl = `${protocol}//${window.location.host}${url}`

    ws.current = new WebSocket(fullUrl)

    ws.current.onopen = () => setConnected(true)
    ws.current.onclose = () => setConnected(false)
    ws.current.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data)
        if (data.type === 'ping') return
        setMessages((prev) => [...prev.slice(-50), data])
      } catch {}
    }

    return () => {
      ws.current?.close()
    }
  }, [url])

  const send = useCallback((data) => {
    ws.current?.send(JSON.stringify(data))
  }, [])

  return { messages, connected, send }
}
