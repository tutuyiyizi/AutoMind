import * as T from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { buildCar, type BuiltCar, type PaintPreset } from './model'
import type { Part, PartID, Vehicle } from './parts'

export interface Pin {
  id: PartID
  name: string
  x: number
  y: number
  left: number
  top: number
}

export type Angle = 'front' | 'side' | 'top' | 'rear'

const ANGLE_DIRS: Record<Angle, [number, number, number]> = {
  front: [-0.78, 0.34, 1.0],
  side: [0.0, 0.12, 1.0],
  rear: [0.78, 0.34, 1.0],
  top: [-0.04, 1.0, 0.14],
}

export interface SceneCallbacks {
  onPins: (pins: Pin[]) => void
  onSelect: (id: PartID) => void
  onProgress?: (ratio: number) => void
  onReady?: () => void
  onError?: (err: unknown) => void
}

export interface SceneController {
  focus: (id: PartID | null, view?: Angle) => void
  mode: (seeThrough: boolean, showPins: boolean) => void
  setPaint: (preset: PaintPreset) => void
  setAutoRotate: (enabled: boolean) => void
  zoom: (factor: number) => void
  destroy: () => void
}

function createStudioEnvironment(renderer: T.WebGLRenderer): T.WebGLRenderTarget {
  const pmrem = new T.PMREMGenerator(renderer)
  pmrem.compileEquirectangularShader()

  const studio = new T.Scene()
  studio.background = new T.Color(0x0b1522)

  // Overhead studio softbox strips for crisp clearcoat reflections across hood & fenders
  const stripMat = new T.MeshBasicMaterial({ color: 0xf4f9ff })
  const mainStrip = new T.Mesh(new T.PlaneGeometry(14, 2.2), stripMat)
  mainStrip.position.set(0, 7.2, 0)
  mainStrip.rotation.x = Math.PI / 2
  studio.add(mainStrip)

  const frontStrip = new T.Mesh(new T.PlaneGeometry(10, 1.3), new T.MeshBasicMaterial({ color: 0xe0f2fe }))
  frontStrip.position.set(-5.8, 5.2, 4.2)
  frontStrip.lookAt(0, 0.6, 0)
  studio.add(frontStrip)

  // Left & right sculpted side-reflection lightboxes
  const sideMatL = new T.MeshBasicMaterial({ color: 0xcbe8ff })
  const sideL = new T.Mesh(new T.PlaneGeometry(13, 2.4), sideMatL)
  sideL.position.set(0, 2.8, 8.2)
  sideL.lookAt(0, 0.9, 0)
  studio.add(sideL)

  const sideMatR = new T.MeshBasicMaterial({ color: 0x8cc8f5 })
  const sideR = new T.Mesh(new T.PlaneGeometry(13, 2.2), sideMatR)
  sideR.position.set(0, 2.6, -8.2)
  sideR.lookAt(0, 0.9, 0)
  studio.add(sideR)

  // Subtle cyan back-rim accent lightboard
  const rimPanel = new T.Mesh(new T.PlaneGeometry(9, 2.8), new T.MeshBasicMaterial({ color: 0x38bdf8 }))
  rimPanel.position.set(7.5, 2.5, -2.5)
  rimPanel.lookAt(0, 0.7, 0)
  studio.add(rimPanel)

  // Ground dark studio bounce disc
  const floor = new T.Mesh(new T.PlaneGeometry(24, 24), new T.MeshBasicMaterial({ color: 0x0d1a2a }))
  floor.rotation.x = -Math.PI / 2
  floor.position.y = -0.2
  studio.add(floor)

  const envRT = pmrem.fromScene(studio, 0.032)

  studio.traverse((o) => {
    if (o instanceof T.Mesh) {
      o.geometry.dispose()
      ;(o.material as T.Material).dispose()
    }
  })
  pmrem.dispose()
  return envRT
}

export function mountScene(
  host: HTMLElement,
  v: Vehicle,
  parts: Part[],
  cb: SceneCallbacks,
): SceneController {
  const renderer = new T.WebGLRenderer({
    antialias: true,
    alpha: true,
    powerPreference: 'high-performance',
  })
  renderer.toneMapping = T.ACESFilmicToneMapping
  renderer.toneMappingExposure = 1.12
  renderer.outputColorSpace = T.SRGBColorSpace
  const canvas = renderer.domElement
  host.appendChild(canvas)

  const scene = new T.Scene()
  const camera = new T.PerspectiveCamera(28, 1, 0.05, 80)

  const orbit = new OrbitControls(camera, canvas)
  orbit.enablePan = false
  orbit.enableDamping = true
  orbit.dampingFactor = 0.085
  orbit.minPolarAngle = 0.08
  orbit.maxPolarAngle = Math.PI * 0.495
  orbit.maxDistance = 18
  orbit.minDistance = 0.95
  orbit.zoomSpeed = 0.85
  orbit.rotateSpeed = 0.68
  orbit.autoRotate = false
  orbit.autoRotateSpeed = 0.65

  const envRT = createStudioEnvironment(renderer)
  scene.environment = envRT.texture
  scene.environmentIntensity = 1.15

  // Studio three-point + hemisphere lighting
  scene.add(new T.HemisphereLight(0xeef6ff, 0x1e3554, 0.92))
  const keyLight = new T.DirectionalLight(0xffffff, 2.2)
  keyLight.position.set(-4.5, 6.2, 5.2)
  scene.add(keyLight)

  const fillLight = new T.DirectionalLight(0x9bd7ff, 1.35)
  fillLight.position.set(4.5, 3.6, -4.8)
  scene.add(fillLight)

  const rimLight = new T.DirectionalLight(0x38bdf8, 1.15)
  rimLight.position.set(3.2, 2.2, 5.0)
  scene.add(rimLight)

  // Showroom turntable platform with etched degree marks and soft contact shadow
  const platform = new T.Group()
  scene.add(platform)

  const ringMeshes: T.Mesh[] = []
  for (const [r, alpha] of [
    [2.78, 0.34],
    [2.82, 0.12],
    [3.04, 0.16],
  ]) {
    const ring = new T.Mesh(
      new T.RingGeometry(r, r + 0.008, 180),
      new T.MeshBasicMaterial({
        color: 0x67d3f5,
        transparent: true,
        opacity: alpha,
        side: T.DoubleSide,
        depthWrite: false,
      }),
    )
    ring.rotation.x = -Math.PI / 2
    ring.position.y = 0.002
    platform.add(ring)
    ringMeshes.push(ring)
  }

  const ticks: T.Vector3[] = []
  for (let i = 0; i < 180; i++) {
    const a = (i * Math.PI) / 90
    const rOuter = i % 5 === 0 ? 2.97 : 2.89
    ticks.push(new T.Vector3(2.85 * Math.sin(a), 0.002, 2.85 * Math.cos(a)))
    ticks.push(new T.Vector3(rOuter * Math.sin(a), 0.002, rOuter * Math.cos(a)))
  }
  const tickLines = new T.LineSegments(
    new T.BufferGeometry().setFromPoints(ticks),
    new T.LineBasicMaterial({ color: 0x7dd3fc, transparent: true, opacity: 0.42 }),
  )
  platform.add(tickLines)

  // Subtle dark glossy turntable floor disc
  const floorDisc = new T.Mesh(
    new T.CircleGeometry(2.78, 96),
    new T.MeshStandardMaterial({
      color: 0x0b1625,
      metalness: 0.55,
      roughness: 0.34,
      transparent: true,
      opacity: 0.72,
      depthWrite: false,
    }),
  )
  floorDisc.rotation.x = -Math.PI / 2
  floorDisc.position.y = -0.003
  floorDisc.renderOrder = -3
  platform.add(floorDisc)

  // Contact shadow baked under car footprint
  const shadeCanvas = document.createElement('canvas')
  shadeCanvas.width = shadeCanvas.height = 128
  const ctx = shadeCanvas.getContext('2d')!
  const grad = ctx.createRadialGradient(64, 64, 8, 64, 64, 64)
  grad.addColorStop(0, '#00050de8')
  grad.addColorStop(0.62, '#00050db0')
  grad.addColorStop(1, '#00050d00')
  ctx.fillStyle = grad
  ctx.fillRect(0, 0, 128, 128)
  const shadowTex = new T.CanvasTexture(shadeCanvas)
  const shadowPlane = new T.Mesh(
    new T.PlaneGeometry(5.55, 2.85),
    new T.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false }),
  )
  shadowPlane.rotation.x = -Math.PI / 2
  shadowPlane.position.y = 0.001
  shadowPlane.renderOrder = -2
  platform.add(shadowPlane)

  // X-ray ghost shell & dim materials (clean transparency, zero Z-fighting)
  const ghostMat = new T.MeshPhysicalMaterial({
    color: 0x76b2dc,
    roughness: 0.18,
    metalness: 0.25,
    clearcoat: 0.5,
    transparent: true,
    opacity: 0.11,
    depthWrite: false,
    side: T.FrontSide,
  })
  const dimMat = new T.MeshStandardMaterial({
    color: 0x456684,
    roughness: 0.5,
    metalness: 0.2,
    transparent: true,
    opacity: 0.13,
    depthWrite: false,
    side: T.FrontSide,
  })

  const highlightCache = new Map<T.Material, T.MeshStandardMaterial>()
  const activeHighlights = new Set<T.MeshStandardMaterial>()

  function getHighlightMat(base: T.Material, subtle = false): T.Material {
    if (!(base instanceof T.MeshStandardMaterial)) return base
    const cached = highlightCache.get(base)
    if (cached) return cached
    const hot = base.clone()
    // Preserve authentic metallic/roughness contrast while adding crisp luminous cyan/amber highlight
    const customGlow = base.userData.highlightEmissive as number | undefined
    hot.emissive = new T.Color(customGlow ?? (subtle ? 0x0284c7 : 0x0ea5e9))
    hot.emissiveIntensity = subtle ? 0.16 : 0.42
    hot.envMapIntensity = 1.65
    hot.userData.subtleHighlight = subtle
    highlightCache.set(base, hot)
    return hot
  }

  let car: BuiltCar | null = null
  let active: PartID | null = null
  let xray = false
  let showPins = true
  let angle: Angle = 'front'
  let autoRotateDesired = false
  let width = 0
  let height = 0
  let rafId = 0
  let disposed = false
  let lastPinKey = ''
  const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)')

  function applyHighlightState() {
    if (!car) return
    activeHighlights.clear()

    for (const [id, meshes] of car.partMeshes) {
      const isTarget = active === id
      const isBodyGhost = id === 'body' && (xray || (active !== null && active !== 'body'))
      const isDimmed = active !== null && active !== 'body' && !isTarget && id !== 'body'

      for (const m of meshes) {
        if (!m.visible) continue
        const base = m.userData.base as T.Material | T.Material[]
        if (isTarget) {
          if (Array.isArray(base)) {
            const hl = base.map((b) => getHighlightMat(b, id === 'body'))
            m.material = hl
            hl.forEach((h) => {
              if (h instanceof T.MeshStandardMaterial) activeHighlights.add(h)
            })
          } else {
            const h = getHighlightMat(base, id === 'body')
            m.material = h
            if (h instanceof T.MeshStandardMaterial) activeHighlights.add(h)
          }
          m.renderOrder = 2
        } else if (isBodyGhost) {
          m.material = ghostMat
          m.renderOrder = 1
        } else if (isDimmed) {
          m.material = dimMat
          m.renderOrder = 0
        } else {
          m.material = base
          m.renderOrder = 0
        }
      }
    }

    // Show holographic ADAS scan cone ONLY when 'assist' is focused
    for (const ov of car.assistOverlays) {
      ov.visible = active === 'assist'
    }

    platform.visible = !active || active === 'body' || active === 'drive' || active === 'assist'
    orbit.autoRotate = autoRotateDesired && !active
  }

  function updatePins() {
    if (!car || !showPins || active || !width || !height) {
      if (lastPinKey !== '') {
        lastPinKey = ''
        cb.onPins([])
      }
      return
    }
    const projected: Pin[] = []
    for (const part of parts) {
      const target = car.targets.get(part.id)
      if (!target) continue
      const pt = target.anchor.clone().project(camera)
      if (Math.abs(pt.x) > 0.985 || Math.abs(pt.y) > 0.98 || Math.abs(pt.z) > 1) continue
      projected.push({
        id: part.id,
        name: part.name,
        x: Math.round(((pt.x + 1) * width) / 2),
        y: Math.round(((1 - pt.y) * height) / 2),
        left: 0,
        top: 0,
      })
    }
    projected.sort((a, b) => a.y - b.y)
    const cut = Math.ceil(projected.length / 2)
    const pad = width < 520 ? 52 : Math.min(width * 0.16, 185)
    for (const [row, list] of [projected.slice(0, cut), projected.slice(cut)].entries()) {
      list.sort((a, b) => a.x - b.x)
      list.forEach((pin, i) => {
        pin.left = Math.round(
          list.length === 1 ? width / 2 : pad + (i * (width - 2 * pad)) / (list.length - 1),
        )
        pin.top = Math.round(row ? height * 0.84 : height * 0.115)
      })
    }
    const key = projected.map((p) => `${p.id}:${p.x},${p.y},${p.left},${p.top}`).join('|')
    if (key !== lastPinKey) {
      lastPinKey = key
      cb.onPins(projected)
    }
  }

  let tween: {
    startMs: number
    fromTarget: T.Vector3
    toTarget: T.Vector3
    fromDir: T.Vector3
    turnQ: T.Quaternion
    fromDist: number
    toDist: number
  } | null = null

  function cancelTween() {
    tween = null
  }

  function frame(animate = true) {
    cancelTween()
    if (!car || !width || !height) return

    const wholeSize = car.bounds.getSize(new T.Vector3())
    const wholeCenter = car.bounds.getCenter(new T.Vector3())
    const target = active ? car.targets.get(active) : null

    const dir = target ? target.direction.clone() : new T.Vector3(...ANGLE_DIRS[angle]).normalize()
    const span =
      target?.span || (angle === 'side' ? wholeSize.x * 1.18 : wholeSize.x * 1.24)
    const minH = target
      ? span * (active === 'body' ? 0.45 : 0.72)
      : (angle === 'top' ? wholeSize.z * 1.75 : angle === 'side' ? wholeSize.y * 2.15 : wholeSize.y * 2.8)
    const distance =
      Math.max(minH, span / Math.max(camera.aspect, 0.5)) /
      (2 * Math.tan((camera.fov * Math.PI) / 360))

    // Slight downward target bias lifts the 3D subject cleanly above the bottom switcher bar!
    const to = target ? target.center.clone() : wholeCenter.clone()
    to.y -= distance * (target ? 0.048 : 0.025)

    orbit.maxDistance = Math.max(16, distance * 1.5)

    if (!animate || reduceMotion.matches) {
      orbit.target.copy(to)
      camera.position.copy(dir).multiplyScalar(distance).add(to)
      orbit.update()
      return
    }

    const prevOffset = camera.position.clone().sub(orbit.target)
    const fromDist = Math.max(prevOffset.length(), 0.5)
    const fromDir = prevOffset.normalize()
    tween = {
      startMs: performance.now(),
      fromTarget: orbit.target.clone(),
      toTarget: to,
      fromDir,
      turnQ: new T.Quaternion().setFromUnitVectors(fromDir, dir),
      fromDist,
      toDist: distance,
    }
  }

  function resize() {
    if (!host.clientWidth || !host.clientHeight || disposed) return
    width = host.clientWidth
    height = host.clientHeight
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
    renderer.setSize(width, height)
    camera.aspect = width / height
    camera.updateProjectionMatrix()
    frame(false)
  }

  function loop(now: number) {
    if (disposed) return
    rafId = requestAnimationFrame(loop)

    if (tween) {
      const t = tween
      const u = T.MathUtils.clamp((now - t.startMs) / 720, 0, 1)
      // Smooth cubic ease-out-in
      const k = u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2
      orbit.target.lerpVectors(t.fromTarget, t.toTarget, k)
      const q = new T.Quaternion().slerp(t.turnQ, k)
      const dist = T.MathUtils.lerp(t.fromDist, t.toDist, k)
      camera.position.copy(t.fromDir).applyQuaternion(q).multiplyScalar(dist).add(orbit.target)
      if (u >= 1) tween = null
    }

    // Subtle breathing pulse on highlighted component so it pops with alive mechanical presence
    if (active && activeHighlights.size > 0 && !reduceMotion.matches) {
      const pulse = 0.5 + 0.5 * Math.sin(now * 0.0042)
      for (const m of activeHighlights) {
        const subtle = !!m.userData.subtleHighlight
        m.emissiveIntensity = subtle ? 0.1 + pulse * 0.1 : 0.24 + pulse * 0.34
      }
    }

    orbit.update()
    renderer.render(scene, camera)
    updatePins()
  }

  orbit.addEventListener('start', () => {
    cancelTween()
    if (autoRotateDesired) {
      orbit.autoRotate = false
    }
  })

  const observer = new ResizeObserver(resize)
  observer.observe(host)

  // Raycast click-to-focus on 3D meshes
  const raycaster = new T.Raycaster()
  let downPos: T.Vector2 | null = null
  const onPointerDown = (e: PointerEvent) => {
    downPos = e.isPrimary ? new T.Vector2(e.clientX, e.clientY) : null
  }
  const onPointerUp = (e: PointerEvent) => {
    if (!car || !downPos || e.button !== 0) return
    const pt = new T.Vector2(e.clientX, e.clientY)
    const dist = downPos.distanceTo(pt)
    downPos = null
    if (dist > 5) return
    const rect = canvas.getBoundingClientRect()
    pt.set((2 * (pt.x - rect.left)) / width - 1, 1 - (2 * (pt.y - rect.top)) / height)
    raycaster.setFromCamera(pt, camera)
    const hits = raycaster.intersectObject(car.root, true)
    const hit = hits.find((h) => {
      if (!(h.object instanceof T.Mesh) || !h.object.visible) return false
      if (!h.object.userData.partId) return false
      const m = h.object.material
      if (Array.isArray(m)) return m.some((x) => !x.transparent)
      return !m.transparent
    })
    if (hit) {
      const pid = hit.object.userData.partId as PartID
      if (pid && pid !== active && parts.some((p) => p.id === pid)) {
        cb.onSelect(pid)
      }
    }
  }
  canvas.addEventListener('pointerdown', onPointerDown)
  canvas.addEventListener('pointerup', onPointerUp)

  resize()
  rafId = requestAnimationFrame(loop)

  // Load real sculpted GLB + precision internal engineering asynchronously
  buildCar(v, parts, cb.onProgress)
    .then((built) => {
      if (disposed) {
        disposeCar(built)
        return
      }
      car = built
      scene.add(car.root)
      const s = car.root.scale.x
      platform.scale.setScalar(s)
      applyHighlightState()
      frame(false)
      cb.onReady?.()
    })
    .catch((err) => {
      if (!disposed) {
        console.error('3D model load failed:', err)
        cb.onError?.(err)
      }
    })

  function disposeCar(built: BuiltCar) {
    const mats = new Set<T.Material>()
    built.root.traverse((obj) => {
      if (obj instanceof T.Mesh || obj instanceof T.Line || obj instanceof T.LineSegments) {
        if (!obj.userData.sharedGeometry) {
          obj.geometry.dispose()
        }
        const addM = (m: T.Material | T.Material[] | undefined) => {
          if (!m) return
          if (Array.isArray(m)) m.forEach((x) => mats.add(x))
          else mats.add(m)
        }
        addM(obj.material)
        addM(obj.userData.base)
      }
    })
    mats.forEach((m) => {
      if (m !== ghostMat && m !== dimMat) m.dispose()
    })
  }

  return {
    focus(id: PartID | null, view: Angle = 'front') {
      active = id
      angle = view
      applyHighlightState()
      frame(true)
    },
    mode(seeThrough: boolean, pinsVisible: boolean) {
      xray = seeThrough
      showPins = pinsVisible
      applyHighlightState()
      lastPinKey = ''
      updatePins()
    },
    setPaint(preset: PaintPreset) {
      if (!car) return
      car.applyPaint(preset)
      // Invalidate highlight cache for paint materials so body highlight reflects new paint
      for (const pm of car.paintMaterials) {
        const cached = highlightCache.get(pm)
        if (cached) {
          cached.dispose()
          highlightCache.delete(pm)
        }
      }
      applyHighlightState()
    },
    setAutoRotate(enabled: boolean) {
      autoRotateDesired = enabled
      orbit.autoRotate = enabled && !active
    },
    zoom(factor: number) {
      cancelTween()
      const d = camera.position.clone().sub(orbit.target)
      const len = T.MathUtils.clamp(d.length() * factor, orbit.minDistance, orbit.maxDistance)
      camera.position.copy(d.setLength(len)).add(orbit.target)
      orbit.update()
    },
    destroy() {
      disposed = true
      cancelTween()
      if (rafId) cancelAnimationFrame(rafId)
      observer.disconnect()
      orbit.dispose()
      canvas.removeEventListener('pointerdown', onPointerDown)
      canvas.removeEventListener('pointerup', onPointerUp)
      if (car) disposeCar(car)
      highlightCache.forEach((m) => m.dispose())
      ghostMat.dispose()
      dimMat.dispose()
      ringMeshes.forEach((r) => {
        r.geometry.dispose()
        ;(r.material as T.Material).dispose()
      })
      tickLines.geometry.dispose()
      ;(tickLines.material as T.Material).dispose()
      floorDisc.geometry.dispose()
      ;(floorDisc.material as T.Material).dispose()
      shadowPlane.geometry.dispose()
      ;(shadowPlane.material as T.Material).dispose()
      shadowTex.dispose()
      envRT.dispose()
      renderer.dispose()
      canvas.remove()
    },
  }
}
