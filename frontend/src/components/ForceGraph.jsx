import { useEffect, useRef, useCallback } from 'react'
import * as d3 from 'd3'

const KIND_COLORS = {
  film: '#c45d3e',
  album: '#3e7ac4',
  track: '#6b5ec4',
  book: '#3ea67c',
  artist: '#b89a3e',
}

const KIND_SHAPES = {
  film: d3.symbolTriangle,
  album: d3.symbolCircle,
  track: d3.symbolDiamond,
  book: d3.symbolSquare,
  artist: d3.symbolStar,
}

export default function ForceGraph({ graph, selected, onSelect, width = 900, height = 640 }) {
  const svgRef = useRef()
  const simRef = useRef()

  useEffect(() => {
    if (!graph.nodes.length) return

    const svg = d3.select(svgRef.current)
    svg.selectAll('*').remove()

    const g = svg.append('g')

    // zoom
    const zoom = d3.zoom()
      .scaleExtent([0.3, 4])
      .on('zoom', (e) => g.attr('transform', e.transform))
    svg.call(zoom)

    // build lookup
    const nodeMap = new Map(graph.nodes.map((n) => [n.id, { ...n }]))
    const nodes = Array.from(nodeMap.values())
    const links = graph.edges
      .filter((e) => nodeMap.has(e.source) && nodeMap.has(e.target))
      .map((e) => ({ ...e, source: e.source, target: e.target }))

    // simulation
    const sim = d3.forceSimulation(nodes)
      .force('link', d3.forceLink(links).id((d) => d.id).distance(90).strength(0.4))
      .force('charge', d3.forceManyBody().strength(-280))
      .force('center', d3.forceCenter(width / 2, height / 2))
      .force('collision', d3.forceCollide().radius(20))

    simRef.current = sim

    // edges
    const link = g.append('g')
      .selectAll('line')
      .data(links)
      .join('line')
      .attr('stroke', '#444')
      .attr('stroke-width', (d) => 0.5 + d.score * 2)
      .attr('stroke-opacity', 0.3)

    // nodes
    const node = g.append('g')
      .selectAll('g')
      .data(nodes)
      .join('g')
      .attr('cursor', 'pointer')
      .call(drag(sim))

    // shape per kind
    node.append('path')
      .attr('d', (d) => {
        const sym = d3.symbol().type(KIND_SHAPES[d.kind] || d3.symbolCircle).size(180)
        return sym()
      })
      .attr('fill', (d) => KIND_COLORS[d.kind] || '#888')
      .attr('stroke', '#1a1a1a')
      .attr('stroke-width', 1.5)

    // label
    node.append('text')
      .text((d) => {
        const t = d.title || ''
        return t.length > 22 ? t.slice(0, 20) + '…' : t
      })
      .attr('x', 12)
      .attr('y', 4)
      .attr('fill', '#ccc')
      .attr('font-size', '10px')
      .attr('font-family', "'IBM Plex Mono', monospace")
      .attr('pointer-events', 'none')

    // interactions
    node.on('click', (e, d) => {
      e.stopPropagation()
      onSelect(d.id === selected ? null : d.id)
    })

    node.on('mouseenter', function (e, d) {
      d3.select(this).select('path')
        .transition().duration(120)
        .attr('d', d3.symbol().type(KIND_SHAPES[d.kind] || d3.symbolCircle).size(320)())
      // highlight connected edges
      link.attr('stroke-opacity', (l) =>
        l.source.id === d.id || l.target.id === d.id ? 0.8 : 0.08
      ).attr('stroke', (l) =>
        l.source.id === d.id || l.target.id === d.id ? '#999' : '#444'
      )
    })

    node.on('mouseleave', function (e, d) {
      d3.select(this).select('path')
        .transition().duration(120)
        .attr('d', d3.symbol().type(KIND_SHAPES[d.kind] || d3.symbolCircle).size(180)())
      link.attr('stroke-opacity', 0.3).attr('stroke', '#444')
    })

    svg.on('click', () => onSelect(null))

    // highlight selected
    if (selected) {
      node.select('path').attr('opacity', (d) => {
        const isConnected = links.some(
          (l) =>
            (l.source.id === selected && l.target.id === d.id) ||
            (l.target.id === selected && l.source.id === d.id) ||
            d.id === selected
        )
        return isConnected ? 1 : 0.2
      })
    }

    sim.on('tick', () => {
      link
        .attr('x1', (d) => d.source.x)
        .attr('y1', (d) => d.source.y)
        .attr('x2', (d) => d.target.x)
        .attr('y2', (d) => d.target.y)
      node.attr('transform', (d) => `translate(${d.x},${d.y})`)
    })

    return () => sim.stop()
  }, [graph, selected, width, height, onSelect])

  return (
    <svg
      ref={svgRef}
      width={width}
      height={height}
      style={{ background: '#111', borderRadius: 2 }}
      viewBox={`0 0 ${width} ${height}`}
    />
  )
}

function drag(simulation) {
  return d3.drag()
    .on('start', (event, d) => {
      if (!event.active) simulation.alphaTarget(0.3).restart()
      d.fx = d.x
      d.fy = d.y
    })
    .on('drag', (event, d) => {
      d.fx = event.x
      d.fy = event.y
    })
    .on('end', (event, d) => {
      if (!event.active) simulation.alphaTarget(0)
      d.fx = null
      d.fy = null
    })
}
