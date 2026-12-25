import { useEffect, useRef } from 'react'

function rotX(x, y, z, a) {
  const c = Math.cos(a)
  const s = Math.sin(a)
  return [x, y * c - z * s, y * s + z * c]
}

function rotY(x, y, z, a) {
  const c = Math.cos(a)
  const s = Math.sin(a)
  return [x * c + z * s, y, -x * s + z * c]
}

function rotZ(x, y, z, a) {
  const c = Math.cos(a)
  const s = Math.sin(a)
  return [x * c - y * s, x * s + y * c, z]
}

function makeSlab(w, h, d, cx, cy, cz, rx = 0, ry = 0, rz = 0, kind = 'slab') {
  const hw = w / 2
  const hh = h / 2
  const hd = d / 2
  const local = [
    [-hw, -hh, -hd],
    [hw, -hh, -hd],
    [hw, hh, -hd],
    [-hw, hh, -hd],
    [-hw, -hh, hd],
    [hw, -hh, hd],
    [hw, hh, hd],
    [-hw, hh, hd],
  ]
  const verts = local.map(([x, y, z]) => {
    let p = rotX(x, y, z, rx)
    p = rotY(p[0], p[1], p[2], ry)
    p = rotZ(p[0], p[1], p[2], rz)
    return [p[0] + cx, p[1] + cy, p[2] + cz]
  })
  const faces = [
    [0, 1, 2, 3],
    [4, 5, 6, 7],
    [0, 4, 7, 3],
    [1, 5, 6, 2],
    [3, 2, 6, 7],
    [0, 1, 5, 4],
  ]
  return { verts, faces, kind }
}

function norm(v) {
  const l = Math.hypot(v[0], v[1], v[2]) || 1
  return [v[0] / l, v[1] / l, v[2] / l]
}

function dot(a, b) {
  return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

function cross(a, b) {
  return [
    a[1] * b[2] - a[2] * b[1],
    a[2] * b[0] - a[0] * b[2],
    a[0] * b[1] - a[1] * b[0],
  ]
}

export default function KognitPrism() {
  const containerRef = useRef(null)
  const canvasRef = useRef(null)

  useEffect(() => {
    const canvas = canvasRef.current
    const container = containerRef.current
    if (!canvas || !container) return

    const ctx = canvas.getContext('2d')
    if (!ctx) return

    const reduceMotion =
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches

    let width = 0
    let height = 0
    let redrawOnResize = null
    const dpr = Math.min(window.devicePixelRatio || 1, 2)

    const resize = () => {
      const rect = container.getBoundingClientRect()
      width = rect.width
      height = rect.height
      canvas.width = Math.round(width * dpr)
      canvas.height = Math.round(height * dpr)
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      if (reduceMotion && redrawOnResize) redrawOnResize()
    }
    resize()
    window.addEventListener('resize', resize)

    const slabs = [
      makeSlab(1.15, 1.15, 1.15, 0, 0, 0, 0, 0, 0, 'core'),
      makeSlab(2.35, 0.14, 1.55, 0, -0.52, 0.08, 0.0, 0.25, 0.0, 'plane'),
      makeSlab(2.15, 0.11, 1.45, 0, 0.56, -0.06, 0.0, -0.35, 0.0, 'plane'),
      makeSlab(0.13, 2.25, 1.38, -0.68, 0.02, 0.05, 0.08, 0.0, 0.0, 'plane'),
      makeSlab(0.13, 2.05, 1.25, 0.72, -0.04, -0.08, -0.1, 0.0, 0.0, 'plane'),
      makeSlab(0.68, 0.52, 0.12, 0.92, -0.92, 0.75, 0.15, 0.4, 0.1, 'shard'),
      makeSlab(0.58, 0.42, 0.11, -0.98, 0.85, 0.62, -0.1, -0.3, 0.0, 'shard'),
      makeSlab(0.52, 0.38, 0.11, 0.22, 1.12, -0.88, 0.2, 0.2, -0.15, 'shard'),
    ]

    const nodes = []
    for (let i = 0; i < 24; i++) {
      const theta = (i / 24) * Math.PI * 2
      const phi = Math.acos(2 * ((i * 0.6180339887) % 1) - 1)
      const r = 1.65 + (i % 3) * 0.22
      nodes.push([
        r * Math.sin(phi) * Math.cos(theta),
        r * Math.cos(phi),
        r * Math.sin(phi) * Math.sin(theta),
      ])
    }

    const edges = []
    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        const dx = nodes[i][0] - nodes[j][0]
        const dy = nodes[i][1] - nodes[j][1]
        const dz = nodes[i][2] - nodes[j][2]
        if (Math.hypot(dx, dy, dz) < 1.38) edges.push([i, j])
      }
    }

    let autoAngleY = 0.62
    const autoAngleX = -0.38
    let targetTiltX = 0
    let targetTiltY = 0
    let currentTiltX = 0
    let currentTiltY = 0
    let rafId = 0

    const onMove = (e) => {
      const rect = container.getBoundingClientRect()
      const nx = (e.clientX - rect.left) / rect.width - 0.5
      const ny = (e.clientY - rect.top) / rect.height - 0.5
      targetTiltY = nx * 0.75
      targetTiltX = -ny * 0.55
    }
    const onLeave = () => {
      targetTiltX = 0
      targetTiltY = 0
    }

    container.addEventListener('pointermove', onMove)
    container.addEventListener('pointerleave', onLeave)

    const keyLight = norm([-0.55, -0.65, 0.72])
    const rimLight = norm([0.78, 0.35, -0.52])

    const transformPoint = (p, rx, ry) => {
      const q = rotY(p[0], p[1], p[2], ry)
      return rotX(q[0], q[1], q[2], rx)
    }

    const project = (p, scale, fov) => {
      const z = p[2] + fov
      const f = scale / z
      return { x: width / 2 + p[0] * f, y: height / 2 + p[1] * f, z: p[2] }
    }

    const draw = () => {
      ctx.clearRect(0, 0, width, height)

      if (!reduceMotion) autoAngleY += 0.0028
      currentTiltX += (targetTiltX - currentTiltX) * 0.06
      currentTiltY += (targetTiltY - currentTiltY) * 0.06

      const rx = autoAngleX + currentTiltX + Math.sin(autoAngleY * 0.65) * 0.08
      const ry = autoAngleY + currentTiltY
      const fov = 5.6
      const scale = Math.min(width, height) * 0.92

      const projNodes = nodes.map((n) => {
        const t = transformPoint(n, rx, ry)
        return { t, p: project(t, scale, fov) }
      })

      ctx.lineWidth = 0.7
      for (const [i, j] of edges) {
        const a = projNodes[i]
        const b = projNodes[j]
        const avgZ = (a.t[2] + b.t[2]) * 0.5
        const alpha = Math.max(0.03, Math.min(0.16, 0.1 - avgZ * 0.035))
        ctx.strokeStyle = `rgba(255,255,255,${alpha.toFixed(3)})`
        ctx.beginPath()
        ctx.moveTo(a.p.x, a.p.y)
        ctx.lineTo(b.p.x, b.p.y)
        ctx.stroke()
      }

      const faceList = []
      for (const slab of slabs) {
        const tVerts = slab.verts.map((v) => transformPoint(v, rx, ry))
        const pVerts = tVerts.map((v) => project(v, scale, fov))

        for (const face of slab.faces) {
          const v0 = tVerts[face[0]]
          const v1 = tVerts[face[1]]
          const v2 = tVerts[face[2]]
          const v3 = tVerts[face[3]]
          const e1 = [v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]]
          const e2 = [v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]]
          const n = norm(cross(e1, e2))

          const avgZ = (v0[2] + v1[2] + v2[2] + v3[2]) * 0.25
          const diffuse = Math.max(0, dot(n, keyLight))
          const rim = Math.pow(Math.max(0, dot(n, rimLight)), 2.2)
          const spec = Math.pow(Math.max(0, n[2] * 0.7 + diffuse * 0.5), 10)

          faceList.push({
            pts: face.map((idx) => pVerts[idx]),
            avgZ,
            diffuse,
            rim,
            spec,
            kind: slab.kind,
          })
        }
      }

      faceList.sort((a, b) => a.avgZ - b.avgZ)

      for (const f of faceList) {
        const base = f.kind === 'core' ? 14 : f.kind === 'shard' ? 20 : 12
        const lum = Math.min(
          230,
          Math.round(base + f.diffuse * 42 + f.rim * 58 + f.spec * 90),
        )
        const alpha = f.kind === 'plane' ? 0.86 : 0.96

        ctx.beginPath()
        ctx.moveTo(f.pts[0].x, f.pts[0].y)
        for (let k = 1; k < f.pts.length; k++) ctx.lineTo(f.pts[k].x, f.pts[k].y)
        ctx.closePath()

        const grad = ctx.createLinearGradient(
          f.pts[0].x,
          f.pts[0].y,
          f.pts[2].x,
          f.pts[2].y,
        )
        const hi = Math.min(255, lum + 22)
        const lo = Math.max(4, lum - 16)
        grad.addColorStop(0, `rgba(${hi},${hi},${hi},${alpha})`)
        grad.addColorStop(1, `rgba(${lo},${lo},${lo},${alpha})`)
        ctx.fillStyle = grad
        ctx.fill()

        const edgeAlpha = Math.min(0.42, 0.08 + f.rim * 0.25 + f.diffuse * 0.14)
        ctx.strokeStyle = `rgba(255,255,255,${edgeAlpha.toFixed(3)})`
        ctx.lineWidth = f.kind === 'core' ? 0.9 : 0.7
        ctx.stroke()
      }

      for (const n of projNodes) {
        if (n.t[2] > -0.8) {
          const radius = Math.max(1.0, 2.2 - (n.t[2] + 1) * 0.45)
          const alpha = Math.max(0.18, Math.min(0.75, 0.55 - n.t[2] * 0.18))
          ctx.fillStyle = `rgba(245,245,245,${alpha.toFixed(3)})`
          ctx.beginPath()
          ctx.arc(n.p.x, n.p.y, radius, 0, Math.PI * 2)
          ctx.fill()
        }
      }

      if (!reduceMotion) rafId = requestAnimationFrame(draw)
    }

    redrawOnResize = draw
    draw()

    return () => {
      cancelAnimationFrame(rafId)
      window.removeEventListener('resize', resize)
      container.removeEventListener('pointermove', onMove)
      container.removeEventListener('pointerleave', onLeave)
    }
  }, [])

  return (
    <div
      ref={containerRef}
      className="relative w-full aspect-square max-w-[520px] sm:max-w-[560px] mx-auto cursor-grab active:cursor-grabbing select-none"
      aria-label="Interactive 3D KOGNIT knowledge lattice"
    >
      <canvas ref={canvasRef} className="w-full h-full block" />
    </div>
  )
}
