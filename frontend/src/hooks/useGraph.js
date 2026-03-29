import { useState, useCallback, useRef } from 'react'
import { api } from '../lib/api'

export function useGraph() {
  const [graph, setGraph] = useState({ nodes: [], edges: [] })
  const [loading, setLoading] = useState(false)
  const [selected, setSelected] = useState(null)
  const [connections, setConnections] = useState([])
  const [error, setError] = useState(null)

  const loadFull = useCallback(async (maxNodes = 150) => {
    setLoading(true)
    setError(null)
    try {
      const data = await api.getFullGraph(maxNodes)
      setGraph(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [])

  const loadEgo = useCallback(async (artifactId, hops = 2) => {
    setLoading(true)
    setError(null)
    try {
      const data = await api.getEgoGraph(artifactId, hops)
      setGraph(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [])

  const selectNode = useCallback(async (nodeId) => {
    if (!nodeId) {
      setSelected(null)
      setConnections([])
      return
    }
    setSelected(nodeId)
    try {
      const conns = await api.getConnections(nodeId, 12)
      setConnections(conns)
    } catch {
      setConnections([])
    }
  }, [])

  return {
    graph,
    loading,
    selected,
    connections,
    error,
    loadFull,
    loadEgo,
    selectNode,
    setGraph,
  }
}
