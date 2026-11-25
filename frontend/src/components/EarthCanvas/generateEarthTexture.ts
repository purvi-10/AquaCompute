import * as THREE from 'three'

/**
 * Procedurally generates a high-resolution Equirectangular Earth canvas texture.
 * Features:
 * - Deep dark ocean surface (#040911)
 * - Subtle coordinates grid (latitude & longitude)
 * - High-definition continent silhouettes
 * - Glowing turquoise & emerald coastlines and city/data-cluster nodes
 * - Generates landmass points for 3D holographic point-cloud layer
 */

// Normalized continent polygon coordinates [longitude (-180 to 180), latitude (-90 to 90)]
const CONTINENTS_DATA: [number, number][][] = [
  // North America
  [
    [-168, 65], [-160, 71], [-140, 70], [-125, 75], [-95, 76], [-80, 70], [-65, 62],
    [-55, 52], [-65, 44], [-75, 36], [-80, 26], [-82, 23], [-90, 21], [-97, 26],
    [-105, 20], [-105, 24], [-115, 30], [-124, 38], [-125, 49], [-135, 58], [-150, 60],
    [-165, 60], [-168, 65]
  ],
  // Greenland
  [
    [-45, 60], [-35, 65], [-20, 70], [-20, 78], [-30, 83], [-50, 82], [-55, 75],
    [-50, 65], [-45, 60]
  ],
  // South America
  [
    [-75, 11], [-60, 10], [-50, 0], [-35, -5], [-35, -12], [-40, -22], [-50, -32],
    [-55, -40], [-65, -54], [-70, -55], [-75, -45], [-72, -35], [-70, -20], [-80, -5],
    [-77, 8], [-75, 11]
  ],
  // Europe
  [
    [-10, 36], [0, 43], [15, 45], [25, 40], [30, 42], [30, 47], [40, 50], [45, 58],
    [30, 60], [25, 65], [15, 60], [10, 55], [0, 50], [-5, 48], [-10, 43], [-10, 36]
  ],
  // Scandinavia & UK
  [
    [5, 58], [15, 56], [20, 60], [28, 70], [20, 71], [12, 65], [5, 60], [5, 58]
  ],
  [
    [-5, 50], [1, 51], [0, 58], [-4, 58], [-5, 55], [-5, 50]
  ],
  // Africa
  [
    [-17, 32], [-5, 36], [10, 37], [25, 32], [33, 28], [40, 20], [50, 12], [42, 0],
    [40, -10], [35, -25], [28, -34], [18, -34], [12, -20], [10, -5], [0, 6], [-15, 12],
    [-17, 22], [-17, 32]
  ],
  // Asia
  [
    [30, 42], [45, 40], [55, 25], [60, 22], [70, 22], [75, 10], [80, 15], [90, 22],
    [100, 15], [105, 10], [110, 20], [120, 22], [122, 30], [125, 40], [130, 43],
    [140, 50], [145, 58], [170, 65], [180, 68], [170, 72], [140, 75], [100, 78],
    [75, 74], [60, 70], [55, 60], [45, 55], [35, 45], [30, 42]
  ],
  // India & SE Asia
  [
    [70, 22], [77, 8], [80, 13], [88, 22], [80, 25], [70, 22]
  ],
  [
    [100, 5], [105, 0], [115, -8], [120, -5], [115, 5], [105, 15], [100, 5]
  ],
  // Japan
  [
    [130, 32], [135, 34], [140, 38], [142, 44], [140, 45], [136, 38], [130, 32]
  ],
  // Australia
  [
    [114, -22], [125, -15], [135, -12], [142, -11], [148, -20], [152, -28], [150, -36],
    [140, -38], [130, -32], [116, -35], [114, -26], [114, -22]
  ],
  // Antarctica
  [
    [-180, -78], [-120, -75], [-60, -70], [0, -72], [60, -70], [120, -74], [180, -78],
    [180, -90], [-180, -90], [-180, -78]
  ]
]

// Global tech / AI compute clusters [lon, lat, intensity]
export const COMPUTE_CLUSTERS = [
  { name: 'US-East (Virginia)', lon: -77.4, lat: 39.0, val: '1.2 GW' },
  { name: 'US-West (Oregon)', lon: -121.2, lat: 44.1, val: '850 MW' },
  { name: 'US-Central (Iowa)', lon: -93.6, lat: 41.6, val: '620 MW' },
  { name: 'EU-West (Dublin)', lon: -6.3, lat: 53.3, val: '740 MW' },
  { name: 'EU-Central (Frankfurt)', lon: 8.7, lat: 50.1, val: '910 MW' },
  { name: 'EU-North (Stockholm)', lon: 18.1, lat: 59.3, val: '450 MW' },
  { name: 'AP-East (Tokyo)', lon: 139.7, lat: 35.7, val: '800 MW' },
  { name: 'AP-South (Mumbai)', lon: 72.9, lat: 19.1, val: '580 MW' },
  { name: 'AP-SE (Singapore)', lon: 103.8, lat: 1.35, val: '670 MW' },
  { name: 'SA-East (São Paulo)', lon: -46.6, lat: -23.5, val: '390 MW' },
  { name: 'AP-SE (Sydney)', lon: 151.2, lat: -33.8, val: '430 MW' }
]

export function generateEarthTexture(): { texture: THREE.CanvasTexture; canvas: HTMLCanvasElement } {
  const width = 2048
  const height = 1024
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const ctx = canvas.getContext('2d')!

  // 1. Deep space / dark ocean background
  const oceanGrad = ctx.createLinearGradient(0, 0, 0, height)
  oceanGrad.addColorStop(0, '#02050B')
  oceanGrad.addColorStop(0.5, '#040912')
  oceanGrad.addColorStop(1, '#02050B')
  ctx.fillStyle = oceanGrad
  ctx.fillRect(0, 0, width, height)

  // 2. Latitude and Longitude Grid
  ctx.strokeStyle = 'rgba(0, 229, 204, 0.05)'
  ctx.lineWidth = 1

  // Longitude meridians (every 30 degrees)
  for (let lon = -180; lon <= 180; lon += 30) {
    const x = ((lon + 180) / 360) * width
    ctx.beginPath()
    ctx.moveTo(x, 0)
    ctx.lineTo(x, height)
    ctx.stroke()
  }

  // Latitude parallels (every 30 degrees)
  for (let lat = -90; lat <= 90; lat += 30) {
    const y = ((90 - lat) / 180) * height
    ctx.beginPath()
    ctx.moveTo(0, y)
    ctx.lineTo(width, y)
    ctx.stroke()
  }

  // Equator line highlight
  ctx.strokeStyle = 'rgba(0, 229, 204, 0.12)'
  ctx.lineWidth = 1.5
  ctx.beginPath()
  ctx.moveTo(0, height / 2)
  ctx.lineTo(width, height / 2)
  ctx.stroke()

  // Helper function to map lon/lat to canvas XY
  const toX = (lon: number) => ((lon + 180) / 360) * width
  const toY = (lat: number) => ((90 - lat) / 180) * height

  // 3. Draw continent silhouettes
  ctx.shadowColor = 'rgba(0, 229, 204, 0.35)'
  ctx.shadowBlur = 12

  CONTINENTS_DATA.forEach(polygon => {
    ctx.beginPath()
    polygon.forEach(([lon, lat], i) => {
      const x = toX(lon)
      const y = toY(lat)
      if (i === 0) ctx.moveTo(x, y)
      else ctx.lineTo(x, y)
    })
    ctx.closePath()

    // Continent surface fill
    ctx.fillStyle = '#071518'
    ctx.fill()

    // Illuminated coastline outline
    ctx.strokeStyle = '#00E5D4'
    ctx.lineWidth = 1.6
    ctx.stroke()
  })

  // 4. Fill continents with glowing tech dot matrix
  ctx.shadowBlur = 0
  const cols = 280
  const rows = 140
  const stepX = width / cols
  const stepY = height / rows

  for (let c = 0; c < cols; c++) {
    for (let r = 0; r < rows; r++) {
      const px = c * stepX + stepX / 2
      const py = r * stepY + stepY / 2
      const lon = (px / width) * 360 - 180
      const lat = 90 - (py / height) * 180

      // Check if point inside any continent polygon
      if (isPointInContinents(lon, lat)) {
        const rand = Math.sin(c * 12.9898 + r * 78.233) * 43758.5453
        const frac = rand - Math.floor(rand)
        ctx.fillStyle = frac > 0.85
          ? 'rgba(0, 229, 204, 0.65)'
          : frac > 0.55
            ? 'rgba(0, 214, 160, 0.35)'
            : 'rgba(7, 35, 38, 0.6)'
        ctx.beginPath()
        ctx.arc(px, py, frac > 0.85 ? 1.4 : 0.9, 0, Math.PI * 2)
        ctx.fill()
      }
    }
  }

  // 5. Draw glowing compute cluster beacons
  COMPUTE_CLUSTERS.forEach(cluster => {
    const cx = toX(cluster.lon)
    const cy = toY(cluster.lat)

    // Outer glow ring
    ctx.beginPath()
    ctx.arc(cx, cy, 7, 0, Math.PI * 2)
    ctx.fillStyle = 'rgba(0, 229, 204, 0.15)'
    ctx.fill()
    ctx.strokeStyle = 'rgba(0, 229, 204, 0.7)'
    ctx.lineWidth = 1.2
    ctx.stroke()

    // Center bright core
    ctx.beginPath()
    ctx.arc(cx, cy, 2.5, 0, Math.PI * 2)
    ctx.fillStyle = '#00FFD5'
    ctx.fill()
  })

  const texture = new THREE.CanvasTexture(canvas)
  texture.wrapS = THREE.RepeatWrapping
  texture.wrapT = THREE.ClampToEdgeWrapping
  texture.generateMipmaps = true
  texture.minFilter = THREE.LinearMipmapLinearFilter

  return { texture, canvas }
}

function isPointInContinents(lon: number, lat: number): boolean {
  for (let i = 0; i < CONTINENTS_DATA.length; i++) {
    if (pointInPolygon(lon, lat, CONTINENTS_DATA[i])) {
      return true
    }
  }
  return false
}

function pointInPolygon(x: number, y: number, poly: [number, number][]): boolean {
  let inside = false
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const xi = poly[i][0]
    const yi = poly[i][1]
    const xj = poly[j][0]
    const yj = poly[j][1]

    const intersect = yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi
    if (intersect) inside = !inside
  }
  return inside
}

/**
 * Samples 3D points strictly on landmasses for a holographic point-cloud layer.
 */
export function generateLandPoints(count = 3500, radius = 2.405): Float32Array {
  const positions = new Float32Array(count * 3)
  let found = 0
  let attempts = 0
  const maxAttempts = count * 25

  while (found < count && attempts < maxAttempts) {
    attempts++
    // Uniform spherical distribution
    const u = Math.random()
    const v = Math.random()
    const theta = u * 2.0 * Math.PI - Math.PI // longitude (-PI to PI)
    const phi = Math.acos(2.0 * v - 1.0) - Math.PI / 2.0 // latitude (-PI/2 to PI/2)

    const lon = (theta * 180) / Math.PI
    const lat = (phi * 180) / Math.PI

    if (isPointInContinents(lon, lat)) {
      const radPhi = (90 - lat) * (Math.PI / 180)
      const radTheta = (lon + 180) * (Math.PI / 180)

      const x = -radius * Math.sin(radPhi) * Math.cos(radTheta)
      const y = radius * Math.cos(radPhi)
      const z = radius * Math.sin(radPhi) * Math.sin(radTheta)

      positions[found * 3] = x
      positions[found * 3 + 1] = y
      positions[found * 3 + 2] = z
      found++
    }
  }

  return positions.subarray(0, found * 3)
}

/**
 * Converts lat/lon on Earth to 3D Vector3
 */
export function latLonToVector3(lat: number, lon: number, radius = 2.42): THREE.Vector3 {
  const phi = (90 - lat) * (Math.PI / 180)
  const theta = (lon + 180) * (Math.PI / 180)
  return new THREE.Vector3(
    -radius * Math.sin(phi) * Math.cos(theta),
    radius * Math.cos(phi),
    radius * Math.sin(phi) * Math.sin(theta)
  )
}
