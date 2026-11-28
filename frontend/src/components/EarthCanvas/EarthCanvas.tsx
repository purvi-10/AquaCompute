import { useEffect, useRef, useState, useCallback } from 'react'
import * as THREE from 'three'
import styles from './EarthCanvas.module.css'

export interface ComputeCluster {
  name: string
  lat: number
  lon: number
  val: string
}

export function latLonToVector3(lat: number, lon: number, radius: number): THREE.Vector3 {
  const phi = (90 - lat) * (Math.PI / 180)
  const theta = (lon + 180) * (Math.PI / 180)
  const x = -(radius * Math.sin(phi) * Math.cos(theta))
  const z = radius * Math.sin(phi) * Math.sin(theta)
  const y = radius * Math.cos(phi)
  return new THREE.Vector3(x, y, z)
}

export const COMPUTE_CLUSTERS: ComputeCluster[] = [
  { name: 'US-East (Virginia)', lat: 39.0, lon: -77.4, val: '64 Nodes · 1.22 PUE' },
  { name: 'US-West (Oregon)', lat: 44.1, lon: -121.2, val: '48 Nodes · 1.18 PUE' },
  { name: 'US-Central (Iowa)', lat: 41.5, lon: -93.6, val: '36 Nodes · 1.20 PUE' },
  { name: 'EU-West (Dublin)', lat: 53.3, lon: -6.2, val: '40 Nodes · 1.16 PUE' },
  { name: 'EU-Central (Frankfurt)', lat: 50.1, lon: 8.6, val: '52 Nodes · 1.21 PUE' },
  { name: 'EU-North (Stockholm)', lat: 59.3, lon: 18.0, val: '32 Nodes · 1.12 PUE' },
  { name: 'AP-Northeast (Tokyo)', lat: 35.6, lon: 139.6, val: '44 Nodes · 1.25 PUE' },
  { name: 'AP-South (Mumbai)', lat: 19.0, lon: 72.8, val: '56 Nodes · 1.34 PUE' },
  { name: 'AP-Southeast (Singapore)', lat: 1.3, lon: 103.8, val: '42 Nodes · 1.28 PUE' },
  { name: 'SA-East (São Paulo)', lat: -23.5, lon: -46.6, val: '28 Nodes · 1.24 PUE' },
  { name: 'AP-Southeast (Sydney)', lat: -33.8, lon: 151.2, val: '30 Nodes · 1.22 PUE' },
]

// Energy connections between data center regions
const NETWORK_CONNECTIONS: [number, number][] = [
  [0, 1], // Virginia <-> Oregon
  [0, 3], // Virginia <-> Dublin
  [0, 4], // Virginia <-> Frankfurt
  [3, 4], // Dublin <-> Frankfurt
  [4, 5], // Frankfurt <-> Stockholm
  [4, 7], // Frankfurt <-> Mumbai
  [7, 8], // Mumbai <-> Singapore
  [8, 6], // Singapore <-> Tokyo
  [1, 6], // Oregon <-> Tokyo
  [0, 9], // Virginia <-> São Paulo
  [8, 10], // Singapore <-> Sydney
]

export interface EarthCanvasProps {
  selectedCluster?: string
  onSelectCluster?: (clusterName: string) => void
  compact?: boolean
  showControls?: boolean
}

export default function EarthCanvas({
  selectedCluster,
  onSelectCluster,
  compact = false,
  showControls = true
}: EarthCanvasProps) {
  const mountRef = useRef<HTMLDivElement>(null)
  const [webGLSupported] = useState(() => {
    try {
      const canvasCheck = document.createElement('canvas')
      return !!(canvasCheck.getContext('webgl2') || canvasCheck.getContext('webgl'))
    } catch {
      return false
    }
  })
  const [isInteracting, setIsInteracting] = useState(false)
  const [activeCluster, setActiveCluster] = useState<string>('Global Mesh Active')

  const handlePointerDown = useCallback(() => setIsInteracting(true), [])
  const handlePointerUp = useCallback(() => setIsInteracting(false), [])

  // Ref to programmatically update rotation when selectedCluster prop changes
  const targetRotationRef = useRef<{ x: number; y: number }>({ x: 0.25, y: -0.5 })

  useEffect(() => {
    if (!selectedCluster) return
    const cluster = COMPUTE_CLUSTERS.find(c =>
      c.name.toLowerCase().includes(selectedCluster.toLowerCase()) ||
      selectedCluster.toLowerCase().includes(c.name.toLowerCase().split(' ')[0])
    )
    if (cluster) {
      const targetY = -((cluster.lon + 180) * (Math.PI / 180)) + Math.PI / 2
      const targetX = (cluster.lat * (Math.PI / 180)) * 0.4
      targetRotationRef.current = { x: targetX, y: targetY }
      const timer = setTimeout(() => {
        setActiveCluster(`${cluster.name} · ${cluster.val}`)
      }, 0)
      return () => clearTimeout(timer)
    }
  }, [selectedCluster])

  useEffect(() => {
    const container = mountRef.current
    if (!container || !webGLSupported) return

    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches

    // 2. Scene, Camera, Renderer
    const width = container.clientWidth || window.innerWidth
    const height = container.clientHeight || window.innerHeight

    const scene = new THREE.Scene()
    const cameraDist = compact ? 7.6 : 7.2
    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 1000)
    camera.position.set(0, 0, cameraDist)

    const renderer = new THREE.WebGLRenderer({
      antialias: true,
      alpha: true,
      powerPreference: 'high-performance'
    })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    renderer.setSize(width, height)
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    renderer.toneMappingExposure = 1.15
    container.appendChild(renderer.domElement)

    // Master Globe Group
    const globeGroup = new THREE.Group()
    scene.add(globeGroup)

    // 3. Photorealistic 2K NASA Satellite Globe + Swirling Cloud Sphere
    const globeRadius = compact ? 2.25 : 2.4
    const texLoader = new THREE.TextureLoader()
    const earthTexture = texLoader.load('/earth_atmos_2048.jpg')
    earthTexture.colorSpace = THREE.SRGBColorSpace
    const specularTexture = texLoader.load('/earth_specular_2048.jpg')
    const cloudsTexture = texLoader.load('/earth_clouds_1024.png')

    const globeGeo = new THREE.SphereGeometry(globeRadius, 64, 64)
    const globeMat = new THREE.MeshPhongMaterial({
      map: earthTexture,
      specularMap: specularTexture,
      specular: new THREE.Color('#38BDF8'),
      shininess: 24,
      emissive: new THREE.Color('#02182B'),
      emissiveIntensity: 0.18
    })
    const globeMesh = new THREE.Mesh(globeGeo, globeMat)
    globeGroup.add(globeMesh)

    // 4. Independent Swirling Cloud Layer
    const cloudGeo = new THREE.SphereGeometry(globeRadius * 1.014, 64, 64)
    const cloudMat = new THREE.MeshPhongMaterial({
      map: cloudsTexture,
      transparent: true,
      opacity: 0.85,
      depthWrite: false
    })
    const cloudMesh = new THREE.Mesh(cloudGeo, cloudMat)
    globeGroup.add(cloudMesh)

    // 4b. Concentric Orbital Satellite Rings
    const orbitGroup = new THREE.Group()
    globeGroup.add(orbitGroup)
    const orbitSpecs = [
      { radius: globeRadius * 1.32, tiltX: 0.42, tiltZ: 0.28, opacity: 0.28, color: '#00E5CC' },
      { radius: globeRadius * 1.48, tiltX: -0.35, tiltZ: -0.45, opacity: 0.18, color: '#00B4D8' },
    ]
    const orbitRings: THREE.LineLoop[] = []
    orbitSpecs.forEach(spec => {
      const segs = 96
      const pts: THREE.Vector3[] = []
      for (let s = 0; s < segs; s++) {
        const ang = (s / segs) * Math.PI * 2
        pts.push(new THREE.Vector3(Math.cos(ang) * spec.radius, 0, Math.sin(ang) * spec.radius))
      }
      const oGeo = new THREE.BufferGeometry().setFromPoints(pts)
      const oMat = new THREE.LineBasicMaterial({
        color: new THREE.Color(spec.color),
        transparent: true,
        opacity: spec.opacity,
        blending: THREE.AdditiveBlending,
      })
      const loop = new THREE.LineLoop(oGeo, oMat)
      loop.rotation.x = spec.tiltX
      loop.rotation.z = spec.tiltZ
      orbitGroup.add(loop)
      orbitRings.push(loop)
    })

    // 5. Custom Atmospheric Rim Glow (Fresnel Shader)
    const atmosphereVertexShader = `
      varying vec3 vNormal;
      varying vec3 vViewPosition;
      void main() {
        vNormal = normalize(normalMatrix * normal);
        vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
        vViewPosition = -mvPosition.xyz;
        gl_Position = projectionMatrix * mvPosition;
      }
    `

    // Inner subtle glow on globe surface
    const innerAtmoGeo = new THREE.SphereGeometry(globeRadius * 1.02, 64, 64)
    const innerAtmoMat = new THREE.ShaderMaterial({
      vertexShader: atmosphereVertexShader,
      fragmentShader: `
        varying vec3 vNormal;
        varying vec3 vViewPosition;
        void main() {
          vec3 normal = normalize(vNormal);
          vec3 viewDir = normalize(vViewPosition);
          float fresnel = 1.0 - max(dot(normal, viewDir), 0.0);
          float intensity = pow(fresnel, 4.0) * 0.9;
          gl_FragColor = vec4(0.0, 0.9, 0.83, intensity);
        }
      `,
      blending: THREE.AdditiveBlending,
      side: THREE.FrontSide,
      transparent: true,
      depthWrite: false
    })
    const innerAtmoMesh = new THREE.Mesh(innerAtmoGeo, innerAtmoMat)
    globeGroup.add(innerAtmoMesh)

    // 6. Data Center Beacon Points & Pulse Rings
    const beaconGroup = new THREE.Group()
    globeGroup.add(beaconGroup)
    const beaconHitObjects: THREE.Mesh[] = []

    const clusterPoints: THREE.Vector3[] = COMPUTE_CLUSTERS.map(c =>
      latLonToVector3(c.lat, c.lon, globeRadius + 0.02)
    )

    clusterPoints.forEach((pos, idx) => {
      // Core glowing dot
      const dotGeo = new THREE.SphereGeometry(0.05, 16, 16)
      const dotMat = new THREE.MeshBasicMaterial({
        color: '#00FFE0',
        transparent: true,
        opacity: 0.95
      })
      const dot = new THREE.Mesh(dotGeo, dotMat)
      dot.position.copy(pos)
      dot.userData = { clusterIndex: idx }
      beaconGroup.add(dot)
      beaconHitObjects.push(dot)

      // Outer ring
      const ringGeo = new THREE.RingGeometry(0.05, 0.08, 32)
      const ringMat = new THREE.MeshBasicMaterial({
        color: '#00D6A0',
        side: THREE.DoubleSide,
        transparent: true,
        opacity: 0.75,
        blending: THREE.AdditiveBlending
      })
      const ring = new THREE.Mesh(ringGeo, ringMat)
      ring.position.copy(pos)
      ring.lookAt(new THREE.Vector3(0, 0, 0))
      beaconGroup.add(ring)
    })

    // 7. 3D Environmental Energy Flow Arcs
    const arcCurves: THREE.CatmullRomCurve3[] = []
    const arcGroup = new THREE.Group()
    globeGroup.add(arcGroup)

    NETWORK_CONNECTIONS.forEach(([startIdx, endIdx]) => {
      const p1 = clusterPoints[startIdx]
      const p2 = clusterPoints[endIdx]
      if (!p1 || !p2) return

      // Compute mid-point elevated above the globe surface
      const mid = new THREE.Vector3().addVectors(p1, p2).multiplyScalar(0.5)
      const distance = p1.distanceTo(p2)
      const elevation = Math.min(distance * 0.45, 1.1)
      mid.normalize().multiplyScalar(globeRadius + elevation)

      const curve = new THREE.CatmullRomCurve3([p1, mid, p2])
      arcCurves.push(curve)

      // Base arc tube
      const points = curve.getPoints(50)
      const curveGeo = new THREE.BufferGeometry().setFromPoints(points)
      const curveMat = new THREE.LineBasicMaterial({
        color: new THREE.Color('#00E5D4'),
        transparent: true,
        opacity: 0.35,
        blending: THREE.AdditiveBlending
      })
      const arcLine = new THREE.Line(curveGeo, curveMat)
      arcGroup.add(arcLine)
    })

    // Dynamic energy pulse particles moving along the arcs
    const pulseCount = arcCurves.length * 2
    const pulseGeo = new THREE.SphereGeometry(0.032, 12, 12)
    const pulseMat = new THREE.MeshBasicMaterial({
      color: new THREE.Color('#7DF9E6'),
      blending: THREE.AdditiveBlending
    })
    const pulseMeshes: { mesh: THREE.Mesh; curveIndex: number; progress: number; speed: number }[] = []

    for (let i = 0; i < pulseCount; i++) {
      const mesh = new THREE.Mesh(pulseGeo, pulseMat)
      const curveIndex = i % arcCurves.length
      const progress = (i / pulseCount)
      const speed = 0.0022 + Math.random() * 0.0018
      arcGroup.add(mesh)
      pulseMeshes.push({ mesh, curveIndex, progress, speed })
    }

    // 8. Surrounding WebGL Particle Network (AI Compute Mesh)
    const particleCount = compact ? 90 : 140
    const particlePositions = new Float32Array(particleCount * 3)
    const particleVelocities: THREE.Vector3[] = []
    const particleOrbitRadii: number[] = []

    for (let i = 0; i < particleCount; i++) {
      const radius = (globeRadius * 1.35) + Math.random() * 1.5
      particleOrbitRadii.push(radius)

      const theta = Math.random() * Math.PI * 2
      const phi = Math.acos(2 * Math.random() - 1)

      particlePositions[i * 3] = radius * Math.sin(phi) * Math.cos(theta)
      particlePositions[i * 3 + 1] = radius * Math.sin(phi) * Math.sin(theta)
      particlePositions[i * 3 + 2] = radius * Math.cos(phi)

      particleVelocities.push(
        new THREE.Vector3(
          (Math.random() - 0.5) * 0.003,
          (Math.random() - 0.5) * 0.003,
          (Math.random() - 0.5) * 0.003
        )
      )
    }

    const particlesGeo = new THREE.BufferGeometry()
    particlesGeo.setAttribute('position', new THREE.BufferAttribute(particlePositions, 3))
    const particlesMat = new THREE.PointsMaterial({
      color: new THREE.Color('#00D6A0'),
      size: 0.034,
      transparent: true,
      opacity: 0.65,
      blending: THREE.AdditiveBlending
    })
    const particleCloud = new THREE.Points(particlesGeo, particlesMat)
    globeGroup.add(particleCloud)

    // Dynamic connecting network lines between close particles
    const maxLines = compact ? 100 : 160
    const linePositions = new Float32Array(maxLines * 6)
    const networkLinesGeo = new THREE.BufferGeometry()
    networkLinesGeo.setAttribute('position', new THREE.BufferAttribute(linePositions, 3))
    const networkLinesMat = new THREE.LineBasicMaterial({
      color: new THREE.Color('#00E5D4'),
      transparent: true,
      opacity: 0.16,
      blending: THREE.AdditiveBlending
    })
    const networkLinesMesh = new THREE.LineSegments(networkLinesGeo, networkLinesMat)
    globeGroup.add(networkLinesMesh)

    // 9. Scene Lighting (Bright orbital sunlight + soft cyan ambient)
    const ambientLight = new THREE.AmbientLight('#4DD0E1', 1.45)
    scene.add(ambientLight)

    const mainLight = new THREE.DirectionalLight('#FFFFFF', 2.4)
    mainLight.position.set(6, 4, 8)
    scene.add(mainLight)

    const secondaryLight = new THREE.DirectionalLight('#22D3EE', 1.2)
    secondaryLight.position.set(-6, -3, -4)
    scene.add(secondaryLight)

    // 10. Mouse Interaction & Inertia
    let isDragging = false
    let prevMouseX = 0
    let prevMouseY = 0
    let currentRotationX = targetRotationRef.current.x
    let currentRotationY = targetRotationRef.current.y

    // Parallax tracking
    let mouseParallaxX = 0
    let mouseParallaxY = 0
    let targetParallaxX = 0
    let targetParallaxY = 0

    const onPointerDown = (e: PointerEvent) => {
      isDragging = true
      prevMouseX = e.clientX
      prevMouseY = e.clientY
      handlePointerDown()
    }

    const onPointerMove = (e: PointerEvent) => {
      const normX = (e.clientX / window.innerWidth) * 2 - 1
      const normY = (e.clientY / window.innerHeight) * 2 - 1
      targetParallaxX = normX * 0.08
      targetParallaxY = -normY * 0.08

      if (!isDragging) return
      const deltaX = e.clientX - prevMouseX
      const deltaY = e.clientY - prevMouseY
      prevMouseX = e.clientX
      prevMouseY = e.clientY

      targetRotationRef.current.y += deltaX * 0.005
      targetRotationRef.current.x += deltaY * 0.005
      targetRotationRef.current.x = Math.max(-0.85, Math.min(0.85, targetRotationRef.current.x))
    }

    const onPointerUp = () => {
      isDragging = false
      handlePointerUp()
    }

    // Raycaster for beacon clicking
    const raycaster = new THREE.Raycaster()
    const mouseCoord = new THREE.Vector2()

    const onCanvasClick = (e: MouseEvent) => {
      const rect = renderer.domElement.getBoundingClientRect()
      mouseCoord.x = ((e.clientX - rect.left) / rect.width) * 2 - 1
      mouseCoord.y = -((e.clientY - rect.top) / rect.height) * 2 + 1
      raycaster.setFromCamera(mouseCoord, camera)

      const intersects = raycaster.intersectObjects(beaconHitObjects, false)
      if (intersects.length > 0) {
        const hit = intersects[0].object
        const idx = (hit.userData as { clusterIndex?: number }).clusterIndex
        if (idx !== undefined && COMPUTE_CLUSTERS[idx]) {
          const c = COMPUTE_CLUSTERS[idx]
          setActiveCluster(`${c.name} · ${c.val}`)
          if (onSelectCluster) {
            onSelectCluster(c.name)
          }
        }
      }
    }

    const dom = renderer.domElement
    dom.addEventListener('pointerdown', onPointerDown)
    dom.addEventListener('click', onCanvasClick)
    window.addEventListener('pointermove', onPointerMove)
    window.addEventListener('pointerup', onPointerUp)

    // Window resize handler
    const onResize = () => {
      if (!container) return
      const w = container.clientWidth || window.innerWidth
      const h = container.clientHeight || window.innerHeight
      camera.aspect = w / h
      camera.updateProjectionMatrix()
      renderer.setSize(w, h)
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    }
    window.addEventListener('resize', onResize)

    // 11. Animation Loop
    let animationFrameId: number
    const clock = new THREE.Clock()

    const animate = () => {
      animationFrameId = requestAnimationFrame(animate)

      if (document.hidden) return

      const elapsed = prefersReducedMotion ? 0 : clock.getElapsedTime()
      cloudMesh.rotation.y = elapsed * 0.005
      orbitRings.forEach((ring, idx) => {
        ring.rotation.y = elapsed * (idx === 0 ? 0.04 : -0.025)
      })

      // Continuous serene rotation when not dragging
      if (!isDragging && !prefersReducedMotion) {
        targetRotationRef.current.y += 0.00045
      }

      // Smooth inertia interpolation
      currentRotationX += (targetRotationRef.current.x - currentRotationX) * 0.05
      currentRotationY += (targetRotationRef.current.y - currentRotationY) * 0.05
      globeGroup.rotation.x = currentRotationX
      globeGroup.rotation.y = currentRotationY

      // Smooth camera parallax
      mouseParallaxX += (targetParallaxX - mouseParallaxX) * 0.04
      mouseParallaxY += (targetParallaxY - mouseParallaxY) * 0.04
      camera.position.x = mouseParallaxX
      camera.position.y = mouseParallaxY
      camera.lookAt(0, 0, 0)

      // Move energy pulses along arcs
      pulseMeshes.forEach(item => {
        item.progress = (item.progress + item.speed) % 1
        const curve = arcCurves[item.curveIndex]
        if (curve) {
          const pt = curve.getPointAt(item.progress)
          item.mesh.position.copy(pt)
          const scale = 0.8 + Math.sin(item.progress * Math.PI) * 0.5
          item.mesh.scale.setScalar(scale)
        }
      })

      // Update surrounding particles & connections
      const positions = particlesGeo.attributes.position.array as Float32Array
      let lineVertexIdx = 0
      const connectDistSq = 0.95 * 0.95

      for (let i = 0; i < particleCount; i++) {
        const idx = i * 3
        const vel = particleVelocities[i]
        positions[idx] += vel.x
        positions[idx + 1] += vel.y
        positions[idx + 2] += vel.z

        const pVec = new THREE.Vector3(positions[idx], positions[idx + 1], positions[idx + 2])
        const targetRadius = particleOrbitRadii[i]
        const currentLen = pVec.length()
        if (Math.abs(currentLen - targetRadius) > 0.4) {
          pVec.normalize().multiplyScalar(targetRadius)
          positions[idx] = pVec.x
          positions[idx + 1] = pVec.y
          positions[idx + 2] = pVec.z
        }

        if (lineVertexIdx < maxLines * 6) {
          for (let j = i + 1; j < particleCount; j++) {
            const jdx = j * 3
            const dx = positions[idx] - positions[jdx]
            const dy = positions[idx + 1] - positions[jdx + 1]
            const dz = positions[idx + 2] - positions[jdx + 2]
            const distSq = dx * dx + dy * dy + dz * dz

            if (distSq < connectDistSq && lineVertexIdx < maxLines * 6) {
              linePositions[lineVertexIdx++] = positions[idx]
              linePositions[lineVertexIdx++] = positions[idx + 1]
              linePositions[lineVertexIdx++] = positions[idx + 2]
              linePositions[lineVertexIdx++] = positions[jdx]
              linePositions[lineVertexIdx++] = positions[jdx + 1]
              linePositions[lineVertexIdx++] = positions[jdx + 2]
            }
          }
        }
      }

      particlesGeo.attributes.position.needsUpdate = true

      for (let k = lineVertexIdx; k < maxLines * 6; k++) {
        linePositions[k] = 0
      }
      networkLinesGeo.attributes.position.needsUpdate = true

      renderer.render(scene, camera)
    }

    animate()

    // 12. Cleanup
    return () => {
      cancelAnimationFrame(animationFrameId)
      window.removeEventListener('resize', onResize)
      dom.removeEventListener('pointerdown', onPointerDown)
      dom.removeEventListener('click', onCanvasClick)
      window.removeEventListener('pointermove', onPointerMove)
      window.removeEventListener('pointerup', onPointerUp)

      if (container.contains(dom)) {
        container.removeChild(dom)
      }

      globeGeo.dispose()
      globeMat.dispose()
      earthTexture.dispose()
      specularTexture.dispose()
      cloudGeo.dispose()
      cloudMat.dispose()
      cloudsTexture.dispose()
      innerAtmoGeo.dispose()
      innerAtmoMat.dispose()
      particlesGeo.dispose()
      particlesMat.dispose()
      networkLinesGeo.dispose()
      networkLinesMat.dispose()
      pulseGeo.dispose()
      pulseMat.dispose()
      renderer.dispose()
    }
  }, [handlePointerDown, handlePointerUp, webGLSupported, compact, onSelectCluster])

  if (!webGLSupported) {
    return (
      <div className={styles.fallbackContainer}>
        <div className={styles.fallbackGlow} />
        <div className={styles.fallbackNotice}>
          <span>3D Accelerated Viewport Fallback</span>
        </div>
      </div>
    )
  }

  return (
    <div className={`${styles.earthWrapper} ${compact ? styles.compactWrapper : ''}`}>
      <div
        ref={mountRef}
        className={`${styles.canvasContainer} ${isInteracting ? styles.grabbing : ''}`}
        title="Interactive 3D Earth: Drag to rotate globe · Click nodes to inspect"
      />

      {/* Futuristic Telemetry HUD Overlays */}
      {showControls && (
        <>
          <div className={styles.hudTopRight}>
            <div className={styles.hudBadge}>
              <span className={styles.hudLiveDot} />
              <span className={styles.hudLabel}>GLOBAL TELEMETRY</span>
            </div>
            <span className={styles.hudCluster}>{activeCluster}</span>
          </div>

          <div className={styles.hudBottomCenter}>
            <span className={styles.hudInstruction}>
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7" />
              </svg>
              DRAG GLOBE · SELECT NODES
            </span>
          </div>
        </>
      )}
    </div>
  )
}
