import { useEffect, useRef } from 'react'
import * as THREE from 'three'
import styles from './DashboardBackground.module.css'

export default function DashboardBackground() {
  const mountRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const container = mountRef.current
    if (!container) return

    let renderer: THREE.WebGLRenderer | null = null
    let rafId = 0
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches

    try {
      const width = window.innerWidth
      const height = window.innerHeight

      const scene = new THREE.Scene()
      const camera = new THREE.PerspectiveCamera(48, width / height, 0.1, 1000)
      camera.position.z = 52

      renderer = new THREE.WebGLRenderer({
        alpha: true,
        antialias: true,
        powerPreference: 'high-performance',
      })
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
      renderer.setSize(width, height)
      renderer.toneMapping = THREE.ACESFilmicToneMapping
      renderer.toneMappingExposure = 1.2
      container.appendChild(renderer.domElement)

      // ── 1. Dense, Calm 6,500-Star Deep-Space Pinpoint Starfield ──
      const starCount = 6500
      const positions = new Float32Array(starCount * 3)
      const scales = new Float32Array(starCount)
      const phases = new Float32Array(starCount)
      const colors = new Float32Array(starCount * 3)

      const palette = [
        new THREE.Color('#FFFFFF'), // Crisp white star
        new THREE.Color('#E2E8F0'), // Cool starlight
        new THREE.Color('#BAE6FD'), // Pale ice blue
        new THREE.Color('#A5F3FC'), // Soft cyan
        new THREE.Color('#94A3B8'), // Faint distant star
      ]

      for (let i = 0; i < starCount; i++) {
        // Spread across the entire visible frustum behind the Earth
        positions[i * 3] = (Math.random() - 0.5) * 210
        positions[i * 3 + 1] = (Math.random() - 0.5) * 125
        positions[i * 3 + 2] = -65 + Math.random() * 55
        // Fine pinpoint sizes (smaller distant stars, occasional brighter ones)
        scales[i] = Math.random() > 0.92 ? 1.4 + Math.random() * 0.8 : 0.65 + Math.random() * 0.7
        phases[i] = Math.random() * Math.PI * 2

        const col = palette[Math.floor(Math.random() * palette.length)]
        colors[i * 3] = col.r
        colors[i * 3 + 1] = col.g
        colors[i * 3 + 2] = col.b
      }

      const starGeo = new THREE.BufferGeometry()
      starGeo.setAttribute('position', new THREE.BufferAttribute(positions, 3))
      starGeo.setAttribute('aScale', new THREE.BufferAttribute(scales, 1))
      starGeo.setAttribute('aPhase', new THREE.BufferAttribute(phases, 1))
      starGeo.setAttribute('aColor', new THREE.BufferAttribute(colors, 3))

      const starMat = new THREE.ShaderMaterial({
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        uniforms: {
          uTime: { value: 0 },
          uMouse: { value: new THREE.Vector2(0, 0) },
          uPixelRatio: { value: Math.min(window.devicePixelRatio || 1, 2) },
        },
        vertexShader: `
          attribute float aScale;
          attribute float aPhase;
          attribute vec3 aColor;
          uniform float uTime;
          uniform vec2 uMouse;
          uniform float uPixelRatio;
          varying vec3 vColor;
          varying float vAlpha;

          void main() {
            vColor = aColor;
            vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
            vec4 clipPos = projectionMatrix * mvPosition;
            vec2 ndc = clipPos.xy / clipPos.w;

            // Subtle, calm cursor-proximity starlight shimmer (no jarring movement)
            float dist = distance(ndc, uMouse);
            float proximity = smoothstep(0.24, 0.0, dist);

            gl_Position = clipPos;
            gl_PointSize = (aScale + proximity * 0.45) * uPixelRatio * (46.0 / -mvPosition.z);

            float twinkle = 0.72 + 0.28 * sin(uTime * 0.65 + aPhase * 6.0);
            vAlpha = clamp(twinkle * 0.75 + proximity * 0.25, 0.18, 0.98);
          }
        `,
        fragmentShader: `
          varying vec3 vColor;
          varying float vAlpha;

          void main() {
            vec2 uv = abs(gl_PointCoord - 0.5);
            float edge = max(uv.x, uv.y);
            if (edge > 0.48) discard;
            gl_FragColor = vec4(vColor, vAlpha);
          }
        `,
      })

      const starPoints = new THREE.Points(starGeo, starMat)
      scene.add(starPoints)

      // ── 2. Serene 2K NASA Satellite Earth + Slow Cloud Layer + Atmospheric Rim ──
      const earthGroup = new THREE.Group()
      earthGroup.position.set(22, 4, -8)
      scene.add(earthGroup)

      const loader = new THREE.TextureLoader()
      const earthMap = loader.load('/earth_atmos_2048.jpg')
      earthMap.colorSpace = THREE.SRGBColorSpace
      const specularMap = loader.load('/earth_specular_2048.jpg')
      const cloudsMap = loader.load('/earth_clouds_1024.png')

      const earthRadius = 15.5
      const earthGeo = new THREE.SphereGeometry(earthRadius, 64, 64)
      const earthMat = new THREE.MeshPhongMaterial({
        map: earthMap,
        specularMap,
        specular: new THREE.Color('#38BDF8'),
        shininess: 18,
        emissive: new THREE.Color('#02182B'),
        emissiveIntensity: 0.2,
      })
      const earthMesh = new THREE.Mesh(earthGeo, earthMat)
      earthGroup.add(earthMesh)

      const cloudGeo = new THREE.SphereGeometry(earthRadius * 1.014, 64, 64)
      const cloudMat = new THREE.MeshPhongMaterial({
        map: cloudsMap,
        transparent: true,
        opacity: 0.84,
        depthWrite: false,
      })
      const cloudMesh = new THREE.Mesh(cloudGeo, cloudMat)
      earthGroup.add(cloudMesh)

      const atmoGeo = new THREE.SphereGeometry(earthRadius * 1.055, 64, 64)
      const atmoMat = new THREE.ShaderMaterial({
        transparent: true,
        depthWrite: false,
        side: THREE.BackSide,
        blending: THREE.AdditiveBlending,
        vertexShader: `
          varying vec3 vNormal;
          varying vec3 vViewPos;
          void main() {
            vNormal = normalize(normalMatrix * normal);
            vec4 mv = modelViewMatrix * vec4(position, 1.0);
            vViewPos = -mv.xyz;
            gl_Position = projectionMatrix * mv;
          }
        `,
        fragmentShader: `
          varying vec3 vNormal;
          varying vec3 vViewPos;
          void main() {
            vec3 n = normalize(vNormal);
            vec3 v = normalize(vViewPos);
            float rim = pow(clamp(0.76 - dot(-n, v), 0.0, 1.0), 3.4);
            gl_FragColor = vec4(0.18, 0.78, 0.98, rim * 0.85);
          }
        `,
      })
      const atmoMesh = new THREE.Mesh(atmoGeo, atmoMat)
      earthGroup.add(atmoMesh)

      const ambient = new THREE.AmbientLight('#8CE8FF', 0.82)
      scene.add(ambient)
      const sunLight = new THREE.DirectionalLight('#FFFFFF', 2.35)
      sunLight.position.set(-28, 16, 34)
      scene.add(sunLight)

      // Gentle, restrained pointer parallax
      const targetMouse = new THREE.Vector2(0, 0)
      const currentMouse = new THREE.Vector2(0, 0)

      const onPointerMove = (e: PointerEvent) => {
        targetMouse.x = (e.clientX / window.innerWidth) * 2 - 1
        targetMouse.y = -((e.clientY / window.innerHeight) * 2 - 1)
      }
      window.addEventListener('pointermove', onPointerMove, { passive: true })

      const onResize = () => {
        if (!renderer) return
        const w = window.innerWidth
        const h = window.innerHeight
        camera.aspect = w / h
        camera.updateProjectionMatrix()
        renderer.setSize(w, h)
      }
      window.addEventListener('resize', onResize)

      const clock = new THREE.Clock()
      const animate = () => {
        rafId = requestAnimationFrame(animate)
        if (document.hidden) return

        const elapsed = prefersReducedMotion ? 0 : clock.getElapsedTime()
        starMat.uniforms.uTime.value = elapsed

        currentMouse.x += (targetMouse.x - currentMouse.x) * 0.035
        currentMouse.y += (targetMouse.y - currentMouse.y) * 0.035
        starMat.uniforms.uMouse.value.copy(currentMouse)

        // Subtle, calm parallax
        camera.position.x = currentMouse.x * 0.45
        camera.position.y = currentMouse.y * 0.3
        camera.lookAt(0, 0, 0)

        if (!prefersReducedMotion) {
          earthGroup.rotation.y = elapsed * 0.009 + currentMouse.x * 0.04
          earthGroup.rotation.x = 0.22 - currentMouse.y * 0.03
          cloudMesh.rotation.y = elapsed * 0.004
        }

        renderer!.render(scene, camera)
      }
      animate()

      return () => {
        cancelAnimationFrame(rafId)
        window.removeEventListener('pointermove', onPointerMove)
        window.removeEventListener('resize', onResize)
        starGeo.dispose()
        starMat.dispose()
        earthGeo.dispose()
        earthMat.dispose()
        earthMap.dispose()
        specularMap.dispose()
        cloudGeo.dispose()
        cloudMat.dispose()
        cloudsMap.dispose()
        atmoGeo.dispose()
        atmoMat.dispose()
        if (renderer) {
          if (container.contains(renderer.domElement)) {
            container.removeChild(renderer.domElement)
          }
          renderer.dispose()
        }
      }
    } catch {
      // Silent fallback to deep-navy CSS gradient
    }
  }, [])

  return (
    <div className={styles.bgContainer} aria-hidden="true">
      <div className={styles.subtleGrid} />
      <div ref={mountRef} className={styles.webglMount} />
      <div className={styles.readabilityVignette} />
    </div>
  )
}
