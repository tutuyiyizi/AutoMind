import * as T from 'three'
import { GLTFLoader, type GLTF } from 'three/addons/loaders/GLTFLoader.js'
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import type { Part, PartID, Vehicle } from './parts'

type Point = [number, number, number]

export interface Target {
  anchor: T.Vector3
  center: T.Vector3
  direction: T.Vector3
  span: number
}

export interface PaintPreset {
  id: string
  name: string
  hex: string
  accent: string
  caliper: string
}

export const PAINT_PRESETS: PaintPreset[] = [
  { id: 'bay-blue', name: '海湾蓝', hex: '#2888bd', accent: '#121b26', caliper: '#e11d48' },
  { id: 'stellar-silver', name: '星际银', hex: '#9aa8b8', accent: '#171f2a', caliper: '#ef4444' },
  { id: 'pearl-white', name: '珍珠白', hex: '#dce3ec', accent: '#161d27', caliper: '#dc2626' },
  { id: 'obsidian', name: '曜石黑', hex: '#1e2634', accent: '#0e131b', caliper: '#f59e0b' },
  { id: 'crimson', name: '熔岩红', hex: '#b81f30', accent: '#141923', caliper: '#facc15' },
  { id: 'emerald', name: '翡翠青', hex: '#1d6b66', accent: '#111a22', caliper: '#f97316' },
]

export function defaultPaintFor(v: Vehicle): PaintPreset {
  const brand = String(v.brand || '')
  const series = String(v.series || '')
  if (brand.includes('小米') || series.includes('SU7')) return PAINT_PRESETS[0]
  if (brand.includes('理想') || brand.includes('丰田') || brand.includes('本田') || brand.includes('日产')) {
    return PAINT_PRESETS[2]
  }
  if (brand.includes('宝马') || brand.includes('奔驰') || brand.includes('奥迪') || brand.includes('大众')) {
    return PAINT_PRESETS[3]
  }
  if (brand.includes('特斯拉') || brand.includes('小鹏') || brand.includes('蔚来')) {
    return PAINT_PRESETS[1]
  }
  if (brand.includes('比亚迪')) {
    return v.body_type === 'SUV' ? PAINT_PRESETS[0] : PAINT_PRESETS[1]
  }
  if (brand.includes('长城')) return PAINT_PRESETS[4]
  return PAINT_PRESETS[5]
}

export interface BuiltCar {
  root: T.Group
  targets: Map<PartID, Target>
  partMeshes: Map<PartID, T.Mesh[]>
  paintMaterials: T.MeshPhysicalMaterial[]
  accentMaterials: T.MeshStandardMaterial[]
  caliperMaterials: T.MeshStandardMaterial[]
  assistOverlays: T.Object3D[]
  bounds: T.Box3
  applyPaint: (preset: PaintPreset) => void
}

const V = (a: Point) => new T.Vector3(...a)
const clamp = T.MathUtils.clamp
const PI = Math.PI

let cachedGltfPromise: Promise<GLTF> | null = null

function loadConceptCarGltf(onProgress?: (ratio: number) => void): Promise<GLTF> {
  if (cachedGltfPromise) {
    onProgress?.(1)
    return cachedGltfPromise
  }
  const loader = new GLTFLoader()
  const draco = new DRACOLoader()
  draco.setDecoderPath('/draco/')
  loader.setDRACOLoader(draco)

  cachedGltfPromise = new Promise<GLTF>((resolve, reject) => {
    loader.load(
      '/models/car_concept.glb',
      (gltf) => {
        onProgress?.(1)
        draco.dispose()
        resolve(gltf)
      },
      (evt) => {
        if (evt.lengthComputable && evt.total > 0) {
          onProgress?.(clamp(evt.loaded / evt.total, 0.05, 0.96))
        }
      },
      (err) => {
        cachedGltfPromise = null
        draco.dispose()
        reject(err)
      },
    )
  })
  return cachedGltfPromise
}

function getAncestorNames(obj: T.Object3D): string[] {
  const names: string[] = []
  let cur: T.Object3D | null = obj
  while (cur) {
    if (cur.name) names.push(cur.name)
    cur = cur.parent
  }
  return names
}

function classifyGltfMesh(mesh: T.Mesh): PartID {
  const names = getAncestorNames(mesh)
  const joined = names.join(' ')
  const matName = Array.isArray(mesh.material)
    ? mesh.material.map((m) => m.name).join(' ')
    : (mesh.material?.name || '')

  if (
    /WheelFront|WheelRear|Axles/i.test(joined) ||
    /\b(Tireside|Tiretread|Rim1|Rim2|Brake|Disc)\b/i.test(matName)
  ) {
    return 'drive'
  }
  if (/\bEngine\b/i.test(joined)) {
    return 'engine'
  }
  if (/Interior/i.test(joined) || /\b(Interior|Floormat|Dashboard)\b/i.test(matName)) {
    return 'cabin'
  }
  return 'body'
}

function cloneMaterialClean(src: T.Material): T.Material {
  const name = src.name || ''
  // Upgrade exterior primary paint to automotive metallic clearcoat physical material
  if (/Paint 1/i.test(name)) {
    const p = new T.MeshPhysicalMaterial({
      name,
      color: new T.Color('#2888bd'),
      metalness: 0.62,
      roughness: 0.22,
      clearcoat: 1.0,
      clearcoatRoughness: 0.055,
      reflectivity: 0.95,
      envMapIntensity: 1.45,
    })
    return p
  }
  if (/Paint 2/i.test(name)) {
    const p = new T.MeshPhysicalMaterial({
      name,
      color: new T.Color('#141c27'),
      metalness: 0.48,
      roughness: 0.28,
      clearcoat: 0.85,
      clearcoatRoughness: 0.09,
      envMapIntensity: 1.25,
    })
    return p
  }
  if (/^Glass$/i.test(name)) {
    return new T.MeshPhysicalMaterial({
      name,
      color: new T.Color('#172c3f'),
      metalness: 0.1,
      roughness: 0.06,
      transmission: 0.56,
      transparent: true,
      opacity: 0.68,
      ior: 1.5,
      thickness: 0.08,
      reflectivity: 0.95,
      envMapIntensity: 1.5,
      depthWrite: false,
    })
  }
  const cloned = src.clone() as T.MeshStandardMaterial
  if (/Headlight/i.test(name)) {
    cloned.color.set('#e6fbff')
    cloned.emissive = new T.Color('#8eeeff')
    cloned.emissiveIntensity = 1.9
    cloned.roughness = 0.12
  } else if (/Brakelight/i.test(name)) {
    cloned.color.set('#ff3547')
    cloned.emissive = new T.Color('#e11d48')
    cloned.emissiveIntensity = 1.6
    cloned.roughness = 0.16
  } else if (/Signallight/i.test(name)) {
    cloned.color.set('#ffaa33')
    cloned.emissive = new T.Color('#f59e0b')
    cloned.emissiveIntensity = 1.2
  } else if (/Dashboard/i.test(name)) {
    cloned.emissive = new T.Color('#22d3ee')
    cloned.emissiveIntensity = 0.85
  } else if (/Rim1|Rim2|Disc|Hardware/i.test(name)) {
    cloned.metalness = Math.max(cloned.metalness ?? 0.8, 0.82)
    cloned.roughness = Math.min(cloned.roughness ?? 0.25, 0.24)
    cloned.envMapIntensity = 1.35
  } else if (/Brake/i.test(name)) {
    cloned.color.set('#e11d48')
    cloned.metalness = 0.35
    cloned.roughness = 0.28
  } else if (/Tireside|Tiretread/i.test(name)) {
    cloned.color.set('#141920')
    cloned.roughness = 0.78
    cloned.metalness = 0.04
  } else if (/Mechanical/i.test(name)) {
    cloned.color.set('#4c5c70')
    cloned.metalness = 0.72
    cloned.roughness = 0.34
  }
  return cloned
}

function makeMat(
  color: number,
  metalness = 0.55,
  roughness = 0.32,
  emissive = 0x000000,
  emissiveIntensity = 1,
) {
  return new T.MeshStandardMaterial({
    color,
    metalness,
    roughness,
    emissive,
    emissiveIntensity,
  })
}

export async function buildCar(
  v: Vehicle,
  parts: Part[],
  onProgress?: (ratio: number) => void,
): Promise<BuiltCar> {
  const gltf = await loadConceptCarGltf(onProgress)

  const root = new T.Group()
  const targets = new Map<PartID, Target>()
  const partMeshes = new Map<PartID, T.Mesh[]>()
  for (const { id } of parts) {
    partMeshes.set(id, [])
  }
  const hasPart = (id: PartID) => partMeshes.has(id)

  const paintMaterials: T.MeshPhysicalMaterial[] = []
  const accentMaterials: T.MeshStandardMaterial[] = []
  const caliperMaterials: T.MeshStandardMaterial[] = []
  const assistOverlays: T.Object3D[] = []

  // Clone GLB scene and align nose to -X, up to +Y, left/right to +/-Z
  const glbClone = gltf.scene.clone(true)
  const modelWrap = new T.Group()
  modelWrap.rotation.y = -PI / 2
  modelWrap.add(glbClone)
  root.add(modelWrap)

  // Measure raw aligned bounds and center X/Z, sit tires flush on Y=0
  root.updateMatrixWorld(true)
  const rawBox = new T.Box3().setFromObject(modelWrap)
  const cx = (rawBox.min.x + rawBox.max.x) / 2
  const cz = (rawBox.min.z + rawBox.max.z) / 2
  modelWrap.position.set(-cx, -rawBox.min.y, -cz)
  root.updateMatrixWorld(true)

  // Measure actual wheel & key node centers in aligned canonical space
  const wheelBox = (name: string) => {
    const node = glbClone.getObjectByName(name)
    if (!node) return null
    const b = new T.Box3().setFromObject(node)
    return b.isEmpty() ? null : b
  }
  const flBox = wheelBox('WheelFrontL')
  const rlBox = wheelBox('WheelRearL')
  const frontAxleX = flBox ? (flBox.min.x + flBox.max.x) / 2 : -1.25
  const rearAxleX = rlBox ? (rlBox.min.x + rlBox.max.x) / 2 : 1.55
  const wheelY = flBox ? (flBox.min.y + flBox.max.y) / 2 : 0.39
  const wheelOuterZ = flBox ? flBox.max.z : 1.12

  const bodyBox = new T.Box3().setFromObject(modelWrap)
  const windNode = glbClone.getObjectByName('BodyWindshield')
  const windBox = windNode ? new T.Box3().setFromObject(windNode) : null
  const roofNode = glbClone.getObjectByName('BodyRoofPanel')
  const roofBox = roofNode ? new T.Box3().setFromObject(roofNode) : null
  const engineNode = glbClone.getObjectByName('Engine')
  const engineBox = engineNode ? new T.Box3().setFromObject(engineNode) : null

  const hasEngine = hasPart('engine')
  const hasMotor = hasPart('motor')
  const hasBattery = hasPart('battery')

  // Classify every GLB mesh and attach clean independent materials
  glbClone.traverse((obj) => {
    if (!(obj instanceof T.Mesh)) return
    obj.userData.sharedGeometry = true
    const partId = classifyGltfMesh(obj)

    if (partId === 'engine' && !hasEngine) {
      obj.visible = false
      return
    }

    const srcMat = obj.material
    if (Array.isArray(srcMat)) {
      const clonedList = srcMat.map((m) => cloneMaterialClean(m))
      obj.material = clonedList
      obj.userData.base = clonedList
      clonedList.forEach((m) => registerMaterial(m))
    } else if (srcMat) {
      const cloned = cloneMaterialClean(srcMat)
      obj.material = cloned
      obj.userData.base = cloned
      registerMaterial(cloned)
    }

    obj.userData.partId = partId
    obj.castShadow = false
    obj.receiveShadow = false
    const bucket = partMeshes.get(partId) || partMeshes.get('body')!
    bucket.push(obj)
  })

  function registerMaterial(m: T.Material) {
    const name = m.name || ''
    if (/Paint 1/i.test(name) && m instanceof T.MeshPhysicalMaterial) {
      paintMaterials.push(m)
    } else if (/Paint 2/i.test(name) && m instanceof T.MeshStandardMaterial) {
      accentMaterials.push(m)
    } else if (/^Brake$/i.test(name) && m instanceof T.MeshStandardMaterial) {
      caliperMaterials.push(m)
    }
  }

  // Helper to attach precision internal cutaway parts in canonical root space
  const internalGroup = new T.Group()
  root.add(internalGroup)

  const matAlum = makeMat(0xcbd5e1, 0.85, 0.24)
  const matSteel = makeMat(0x7e93ad, 0.78, 0.3)
  const matDark = makeMat(0x1b2636, 0.42, 0.42)
  const matCarbon = makeMat(0x283649, 0.52, 0.36)
  const matCopper = makeMat(0xea7c38, 0.78, 0.26, 0x3b1704, 0.35)
  matCopper.userData.highlightEmissive = 0xf97316
  const matHV = makeMat(0xf97316, 0.35, 0.36, 0x451a03, 0.25)
  matHV.userData.highlightEmissive = 0xfb923c
  const matCell = makeMat(0x0ea5a8, 0.58, 0.28, 0x064e54, 0.35)
  const matLidarGlow = makeMat(0x67e8f9, 0.15, 0.12, 0x22d3ee, 1.8)

  function addPartMesh(
    partId: PartID,
    geo: T.BufferGeometry,
    mat: T.Material,
    pos: Point,
    rot: Point = [0, 0, 0],
  ) {
    const mesh = new T.Mesh(geo, mat)
    mesh.position.set(...pos)
    mesh.rotation.set(...rot)
    mesh.userData.partId = partId
    mesh.userData.base = mat
    mesh.userData.sharedGeometry = false
    internalGroup.add(mesh)
    partMeshes.get(partId)?.push(mesh)
    return mesh
  }

  function addBox(
    partId: PartID,
    mat: T.Material,
    pos: Point,
    size: Point,
    radius = 0,
    rot: Point = [0, 0, 0],
  ) {
    const geo = radius > 0 ? new RoundedBoxGeometry(...size, 2, radius) : new T.BoxGeometry(...size)
    return addPartMesh(partId, geo, mat, pos, rot)
  }

  function addCyl(
    partId: PartID,
    mat: T.Material,
    pos: Point,
    r: number,
    h: number,
    axis: 'x' | 'y' | 'z' = 'z',
  ) {
    const rot: Point = axis === 'z' ? [PI / 2, 0, 0] : axis === 'x' ? [0, 0, PI / 2] : [0, 0, 0]
    return addPartMesh(partId, new T.CylinderGeometry(r, r, h, 32), mat, pos, rot)
  }

  function addTube(partId: PartID, mat: T.Material, pts: Point[], radius = 0.014) {
    const curve = new T.CatmullRomCurve3(pts.map(V), false, 'catmullrom', 0.4)
    const geo = new T.TubeGeometry(curve, Math.max(10, pts.length * 6), radius, 10, false)
    return addPartMesh(partId, geo, mat, [0, 0, 0])
  }

  // 1. Precision Engine / Range-Extender Mechanical Detail (ICE / PHEV / EREV / HEV)
  const driveStr = String(v.drive_type || '')
  const isRearDrive = /后驱/.test(driveStr)
  const isAwd = /四驱/.test(driveStr)

  if (hasEngine) {
    const ex = engineBox ? (engineBox.min.x + engineBox.max.x) / 2 + 0.08 : frontAxleX - 0.12
    const ey = engineBox ? engineBox.min.y + 0.24 : 0.42
    const ez = hasMotor && !isRearDrive ? -0.14 : 0

    // Valve cover + DOHC head + 4 ignition coils
    addBox('engine', matAlum, [ex, ey + 0.23, ez], [0.42, 0.09, 0.44], 0.02)
    addBox('engine', matDark, [ex - 0.02, ey + 0.285, ez], [0.32, 0.045, 0.4], 0.015)
    for (let i = 0; i < 4; i++) {
      const dz = ez - 0.14 + i * 0.093
      addCyl('engine', matCarbon, [ex + 0.06, ey + 0.31, dz], 0.026, 0.032, 'y')
      addTube(
        'engine',
        matAlum,
        [
          [ex + 0.16, ey + 0.23, dz],
          [ex + 0.27, ey + 0.2, dz],
          [ex + 0.31, ey + 0.08, dz * 0.72],
        ],
        0.022,
      )
    }
    // Turbocharger volute + intercooler hose
    addCyl('engine', matSteel, [ex + 0.27, ey + 0.09, ez], 0.075, 0.09, 'z')
    addTube(
      'engine',
      matDark,
      [
        [ex - 0.12, ey + 0.24, ez + 0.14],
        [ex - 0.26, ey + 0.2, ez + 0.18],
        [bodyBox.min.x + 0.26, ey + 0.1, ez + 0.18],
      ],
      0.026,
    )
    // Front twin-fan radiator module
    const radX = bodyBox.min.x + 0.22
    addBox('engine', matDark, [radX, ey + 0.04, 0], [0.055, 0.28, 0.76], 0.015)
    for (const s of [-1, 1]) {
      addCyl('engine', matSteel, [radX + 0.032, ey + 0.04, s * 0.19], 0.11, 0.018, 'x')
    }
  }

  // 2. Underfloor High-Voltage Traction Battery Pack (BEV / PHEV / EREV / HEV)
  let batCenterX = (frontAxleX + rearAxleX) / 2
  if (hasBattery) {
    const isHev = v.powertrain_type === '油电混动'
    const batLen = isHev ? 0.56 : hasEngine ? 1.28 : 1.72
    batCenterX = isHev ? rearAxleX - 0.55 : (frontAxleX + rearAxleX) / 2 + 0.04
    const batY = Math.max(bodyBox.min.y + 0.2, 0.2)
    const batW = 1.18

    // Anodized structural armor frame
    addBox('battery', matDark, [batCenterX, batY, 0], [batLen, 0.095, batW], 0.022)
    // Protective aluminum side crash rails
    for (const s of [-1, 1]) {
      addBox('battery', matAlum, [batCenterX, batY + 0.015, s * (batW / 2 + 0.02)], [batLen + 0.04, 0.072, 0.038], 0.01)
    }
    // Cell module array (Blade / Prismatic layout)
    const cols = Math.max(4, Math.round(batLen / 0.155))
    for (let i = 0; i < cols; i++) {
      const x = batCenterX + batLen * ((i + 0.5) / cols - 0.5)
      for (const s of [-1, 1]) {
        addBox('battery', matCell, [x, batY + 0.052, s * (batW * 0.24)], [batLen / cols - 0.018, 0.048, batW * 0.42], 0.008)
        addBox('battery', matAlum, [x, batY + 0.078, s * (batW * 0.42)], [0.052, 0.008, 0.024])
      }
    }
    // Central copper collector busbar + front BMS unit
    addBox('battery', matCopper, [batCenterX, batY + 0.068, 0], [batLen - 0.06, 0.018, 0.036])
    addBox('battery', matSteel, [batCenterX - batLen / 2 + 0.12, batY + 0.078, 0], [0.2, 0.045, 0.34], 0.01)
  }

  // 3. Permanent-Magnet E-Drive Motor(s) + SiC Inverter + HV Harness
  let primaryMotorX = isRearDrive ? rearAxleX : frontAxleX
  if (hasMotor) {
    const motorAxles = isAwd ? [frontAxleX, rearAxleX] : [primaryMotorX]
    primaryMotorX = isRearDrive ? rearAxleX : isAwd ? rearAxleX : frontAxleX

    for (const ax of motorAxles) {
      const mz = ax < 0 && hasEngine ? 0.18 : 0
      const my = wheelY + 0.02

      // Ribbed motor housing + copper end-windings + reduction gearbox
      addCyl('motor', matSteel, [ax, my, mz], 0.148, 0.34, 'z')
      for (let i = -4; i <= 4; i++) {
        addPartMesh('motor', new T.TorusGeometry(0.148, 0.009, 10, 36), matCarbon, [ax, my, mz + i * 0.03])
      }
      for (const s of [-1, 1]) {
        addCyl('motor', matCopper, [ax, my, mz + s * 0.185], 0.128, 0.046, 'z')
        addCyl('motor', matAlum, [ax, my, mz + s * 0.22], 0.106, 0.036, 'z')
      }
      // SiC Inverter power module + heatsink fins on top
      addBox('motor', matAlum, [ax, my + 0.175, mz], [0.27, 0.078, 0.3], 0.018)
      for (let i = 0; i < 5; i++) {
        addBox('motor', matDark, [ax - 0.09 + i * 0.045, my + 0.218, mz], [0.016, 0.014, 0.25])
      }
      // Twin orange high-voltage bus cables connecting motor inverter to battery pack
      const dirToBat = Math.sign(batCenterX - ax) || 1
      for (const s of [-1, 1]) {
        addTube(
          'motor',
          matHV,
          [
            [ax + dirToBat * 0.11, my + 0.17, mz + s * 0.08],
            [ax + dirToBat * 0.28, my + 0.12, mz + s * 0.09],
            [ax + dirToBat * 0.44, 0.27, s * 0.11],
            [batCenterX - dirToBat * 0.15, 0.26, s * 0.09],
          ],
          0.013,
        )
      }
    }
  }

  // 4. ADAS Sensor Suite (Roof LiDAR/Camera Pod + Front Millimeter-Wave Radar + Focus Hologram)
  if (hasPart('assist')) {
    const adasText = (v.adas_features || []).join(' ')
    const hasLidar = /激光雷达|LiDAR/i.test(adasText)
    const podX = windBox ? windBox.max.x - 0.16 : -0.18
    const podY = roofBox ? roofBox.max.y + 0.025 : bodyBox.max.y + 0.02

    // Roof sensor dome/camera housing
    addBox('assist', matDark, [podX, podY, 0], [hasLidar ? 0.22 : 0.15, hasLidar ? 0.068 : 0.048, hasLidar ? 0.28 : 0.21], 0.022)
    addBox('assist', matLidarGlow, [podX - (hasLidar ? 0.105 : 0.072), podY - 0.004, 0], [0.018, 0.026, hasLidar ? 0.19 : 0.13], 0.006)
    // Front bumper mmWave radar sensor
    const radarX = bodyBox.min.x + 0.05
    const radarY = wheelY + 0.02
    addBox('assist', matDark, [radarX, radarY, 0], [0.045, 0.095, 0.16], 0.014)
    addBox('assist', matLidarGlow, [radarX - 0.022, radarY, 0], [0.008, 0.055, 0.11], 0.003)

    // Holographic perception cone + range arcs (shown ONLY when assist is focused)
    const holoGroup = new T.Group()
    holoGroup.visible = false
    const coneMat = new T.MeshBasicMaterial({
      color: 0x38bdf8,
      transparent: true,
      opacity: 0.14,
      side: T.DoubleSide,
      depthWrite: false,
      blending: T.AdditiveBlending,
    })
    const sectorGeo = new T.RingGeometry(0.18, 2.35, 36, 1, PI * 0.82, PI * 0.36)
    const sector = new T.Mesh(sectorGeo, coneMat)
    sector.rotation.x = -PI / 2
    sector.position.set(radarX, 0.12, 0)
    holoGroup.add(sector)

    const lidSectorGeo = new T.RingGeometry(0.12, 1.85, 32, 1, PI * 0.86, PI * 0.28)
    const lidSector = new T.Mesh(lidSectorGeo, coneMat)
    lidSector.rotation.x = -PI / 2
    lidSector.rotation.y = 0.18
    lidSector.position.set(podX - 0.1, podY - 0.02, 0)
    holoGroup.add(lidSector)

    const arcMat = new T.LineBasicMaterial({
      color: 0x7dd3fc,
      transparent: true,
      opacity: 0.55,
      depthWrite: false,
    })
    for (const r of [0.85, 1.55, 2.3]) {
      const arcPts: T.Vector3[] = []
      for (let i = 0; i <= 28; i++) {
        const a = PI * 0.82 + (PI * 0.36 * i) / 28
        arcPts.push(new T.Vector3(radarX + Math.cos(a) * r, 0.13, Math.sin(a) * r))
      }
      holoGroup.add(new T.Line(new T.BufferGeometry().setFromPoints(arcPts), arcMat))
    }
    root.add(holoGroup)
    assistOverlays.push(holoGroup)
  }

  // Uniform proportional scale matching actual vehicle length while keeping tires 100% circular
  const lengthScale = clamp((v.length_mm || 4700) / 4650, 0.93, 1.1)
  root.scale.setScalar(lengthScale)
  root.updateMatrixWorld(true)

  const bounds = new T.Box3().setFromObject(modelWrap)

  // Compute exact world-space targets and pin anchors directly from real mesh geometry!
  function measurePart(id: PartID): T.Box3 {
    const b = new T.Box3()
    for (const m of partMeshes.get(id) || []) {
      if (m.visible) b.expandByObject(m)
    }
    return b
  }

  const wholeCenter = bounds.getCenter(new T.Vector3())
  const wholeSize = bounds.getSize(new T.Vector3())

  // Body overview target
  targets.set('body', {
    anchor: new T.Vector3(
      bounds.max.x - wholeSize.x * 0.2,
      bounds.min.y + wholeSize.y * 0.62,
      bounds.max.z * 0.72,
    ),
    center: new T.Vector3(wholeCenter.x, wholeCenter.y + 0.02, wholeCenter.z),
    direction: V([-0.74, 0.35, 1.0]).normalize(),
    span: wholeSize.x * 1.18,
  })

  if (hasEngine) {
    const eb = measurePart('engine')
    const ec = eb.getCenter(new T.Vector3())
    const es = eb.getSize(new T.Vector3())
    targets.set('engine', {
      anchor: new T.Vector3(ec.x, eb.max.y - 0.03, ec.z),
      center: new T.Vector3(ec.x, ec.y, ec.z),
      direction: V([-0.82, 0.68, 0.88]).normalize(),
      span: Math.max(es.length() * 1.38, 1.65),
    })
  }

  if (hasBattery) {
    const bb = measurePart('battery')
    const bc = bb.getCenter(new T.Vector3())
    const bs = bb.getSize(new T.Vector3())
    targets.set('battery', {
      anchor: new T.Vector3(bc.x, bb.max.y + 0.03, bb.max.z * 0.62),
      center: new T.Vector3(bc.x, bc.y, bc.z),
      direction: V([-0.26, 1.08, 0.86]).normalize(),
      span: Math.max(bs.x * 1.48, 2.35),
    })
  }

  if (hasMotor) {
    const mb = measurePart('motor')
    const mc = mb.getCenter(new T.Vector3())
    const focusX = primaryMotorX * lengthScale
    const focusY = (wheelY + 0.08) * lengthScale
    targets.set('motor', {
      anchor: new T.Vector3(focusX, focusY + 0.18 * lengthScale, 0),
      center: new T.Vector3(isAwd ? mc.x : focusX, focusY, 0),
      direction: V([isRearDrive ? 0.68 : -0.72, 0.62, 0.96]).normalize(),
      span: isAwd ? wholeSize.x * 0.85 : 1.55 * lengthScale,
    })
  }

  if (hasPart('cabin')) {
    const cb = measurePart('cabin')
    const cc = cb.getCenter(new T.Vector3())
    targets.set('cabin', {
      anchor: new T.Vector3(cc.x - 0.1 * lengthScale, cb.max.y - 0.12 * lengthScale, 0.35 * lengthScale),
      center: new T.Vector3(cc.x, cc.y + 0.04 * lengthScale, 0),
      direction: V([-0.46, 0.82, 1.0]).normalize(),
      span: 2.55 * lengthScale,
    })
  }

  if (hasPart('drive')) {
    const heroX = (isRearDrive ? rearAxleX : frontAxleX) * lengthScale
    const heroY = wheelY * lengthScale
    const heroZ = wheelOuterZ * lengthScale
    targets.set('drive', {
      anchor: new T.Vector3(heroX, heroY, heroZ * 0.94),
      center: new T.Vector3(heroX, heroY, heroZ * 0.64),
      direction: V([isRearDrive ? 0.52 : -0.58, 0.32, 1.0]).normalize(),
      span: 1.55 * lengthScale,
    })
  }

  if (hasPart('assist')) {
    const ab = measurePart('assist')
    const podX = (windBox ? windBox.max.x - 0.16 : -0.18) * lengthScale
    const podY = (roofBox ? roofBox.max.y + 0.03 : bounds.max.y) * lengthScale
    const ac = ab.getCenter(new T.Vector3())
    targets.set('assist', {
      anchor: new T.Vector3(podX, podY, 0),
      center: new T.Vector3(ac.x - 0.32 * lengthScale, podY * 0.65, 0),
      direction: V([-0.92, 0.44, 0.62]).normalize(),
      span: 2.55 * lengthScale,
    })
  }

  function applyPaint(preset: PaintPreset) {
    const bodyCol = new T.Color(preset.hex)
    const accentCol = new T.Color(preset.accent)
    const caliperCol = new T.Color(preset.caliper)
    for (const m of paintMaterials) {
      m.color.copy(bodyCol)
      m.needsUpdate = true
    }
    for (const m of accentMaterials) {
      m.color.copy(accentCol)
      m.needsUpdate = true
    }
    for (const m of caliperMaterials) {
      m.color.copy(caliperCol)
      m.needsUpdate = true
    }
  }

  // Apply brand-aware default paint immediately
  applyPaint(defaultPaintFor(v))

  return {
    root,
    targets,
    partMeshes,
    paintMaterials,
    accentMaterials,
    caliperMaterials,
    assistOverlays,
    bounds,
    applyPaint,
  }
}
