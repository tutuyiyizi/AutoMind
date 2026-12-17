<template>
  <div class="lab" ref="lab" @keydown.esc="reset" tabindex="-1">
    <header>
      <button class="exit" @click="goBack"><ArrowLeft :size="18" /> 返回</button>
      <span class="rule"></span>
      <div class="wordmark"><Boxes :size="22" />AutoMind</div>
      <span class="section">3D 车型概念探索</span>

      <div class="car-jump" v-if="allVehicles.length">
        <select
          class="car-select"
          :value="vehicle?.vehicle_id || ''"
          aria-label="快速切换探索车型"
          @change="switchVehicle(($event.target as HTMLSelectElement).value)"
        >
          <option v-for="item in allVehicles" :key="item.vehicle_id" :value="item.vehicle_id">
            {{ item.brand }} {{ item.series }} · {{ item.year }}款 {{ cleanTrim(item) }} ({{ Number(item.msrp_wan).toFixed(2) }}万)
          </option>
        </select>
      </div>

      <button class="full" @click="fullscreen" :title="isFull ? '退出全屏' : '全屏浏览'" v-if="canFull">
        <component :is="isFull ? Minimize : Maximize" :size="18" />
      </button>
    </header>

    <div class="error" v-if="!vehicle">
      <p>{{ error || '正在读取车型数据…' }}</p>
      <button v-if="error" @click="router.replace('/vehicles')">返回车型库</button>
    </div>

    <div class="workspace" v-else>
      <main>
        <div class="heading">
          <div class="vehicle">
            <h1>{{ vehicle.brand }} {{ vehicle.series }}</h1>
            <div class="version">
              {{ vehicle.year }} 款 <span>·</span> {{ cleanTrim(vehicle) }}
              <span v-if="vehicle.msrp_wan">·</span>
              <strong v-if="vehicle.msrp_wan" class="price-tag">{{ Number(vehicle.msrp_wan).toFixed(2) }} 万</strong>
            </div>
          </div>

          <div class="modes" v-if="!error">
            <div class="swatches" role="group" aria-label="车身漆面">
              <button
                v-for="p in PAINT_PRESETS"
                :key="p.id"
                class="swatch"
                :class="{ active: paint.id === p.id }"
                :style="{ '--swatch': p.hex }"
                :title="`漆面：${p.name}`"
                @click="choosePaint(p)"
              ></button>
            </div>
            <button
              @click="toggleAutoRotate"
              :class="{ on: autoRotate }"
              :aria-pressed="autoRotate"
              :disabled="!!selected"
              title="展台自动旋转"
            >
              <RefreshCw :size="15" /> 旋转
            </button>
            <button
              @click="toggleXray"
              :class="{ on: xray }"
              :aria-pressed="xray"
              :title="selected ? '回到整车并切换透视' : '透视外壳查看内部结构'"
            >
              <Layers :size="15" /> 透视
            </button>
            <button
              @click="togglePins"
              :class="{ on: labels }"
              :aria-pressed="labels"
              :disabled="!!selected"
              title="显示或隐藏整车部件标签"
            >
              <Tags :size="15" /> 标签
            </button>
          </div>
        </div>

        <div class="viewport">
          <div class="stage" ref="stage" aria-label="拖动旋转，滚轮或双指缩放"></div>

          <div class="loading-overlay" v-if="modelLoading && !error">
            <div class="loading-card">
              <div class="loading-label">正在加载高精度 3D 车模与机械剖面… {{ Math.round(loadProgress * 100) }}%</div>
              <div class="loading-track">
                <div class="loading-fill" :style="{ width: `${Math.max(8, Math.round(loadProgress * 100))}%` }"></div>
              </div>
            </div>
          </div>

          <div class="error" v-if="error">{{ error }}</div>

          <svg class="leaders" v-if="pins.length && !modelLoading" aria-hidden="true">
            <g v-for="p in pins" :key="p.id">
              <path :d="'M' + p.left + ' ' + p.top + ' V' + (p.top + (p.y - p.top) * 0.36) + ' L' + p.x + ' ' + p.y" />
              <circle :cx="p.x" :cy="p.y" r="8" fill="#0b253cbb" stroke="#63e6ff" />
              <circle :cx="p.x" :cy="p.y" r="3.5" fill="#a2f9ff" />
            </g>
          </svg>

          <button
            v-for="p in !modelLoading ? pins : []"
            :key="p.id"
            class="pin"
            :style="{ left: p.left + 'px', top: p.top + 'px' }"
            @click="focus(p.id)"
          >
            {{ p.name }} <Plus :size="13" />
          </button>

          <button v-if="selected && !error" class="all" @click="reset">
            <ChevronLeft :size="16" />返回整车视图
          </button>
        </div>

        <div class="controls" v-if="!error">
          <div class="switcher">
            <button
              v-for="item in views"
              :key="item.key"
              :class="{ current: angle === item.key && !selected }"
              @click="changeAngle(item.key)"
            >
              {{ item.name }}
            </button>
          </div>
          <div class="zoom">
            <button title="缩小" @click="scene?.zoom(1.2)"><Minus :size="17" /></button>
            <button title="放大" @click="scene?.zoom(1 / 1.2)"><Plus :size="17" /></button>
            <button title="重置视角" @click="reset"><RotateCcw :size="16" /></button>
          </div>
        </div>
        <div class="hint" v-if="!error">
          <Move3D :size="15" />拖动旋转 · 滚轮缩放 · 点击标签或车内部件点亮拉近视角
        </div>
      </main>

      <aside>
        <div class="spec" aria-live="polite" :key="selected?.id || 'overview'">
          <div class="eyebrow"><i></i>{{ selected ? '部件真实参数' : '整车概览' }}</div>
          <template v-if="selected">
            <h2>
              <component :is="selected.icon" :size="24" />{{ selected.name }}
              <button @click="reset" title="关闭部件"><X :size="18" /></button>
            </h2>
            <p>{{ selected.text }}</p>
            <dl>
              <div v-for="[label, val] in selected.rows" :key="label" :class="{ long: val.length > 17 }">
                <dt>{{ label }}</dt>
                <dd>{{ val }}</dd>
              </div>
            </dl>
          </template>
          <template v-else>
            <div class="overview">
              <strong>{{ vehicle.powertrain_type }}</strong>
              <span>{{ vehicle.drive_type || '驱动形式未收录' }}</span>
            </div>
            <div class="metrics">
              <div v-for="m in metrics" :key="m.label">
                <small>{{ m.label }}</small>
                <div>{{ m.value ?? '—' }} <em v-if="m.value != null">{{ m.unit }}</em></div>
              </div>
            </div>
          </template>
        </div>

        <section>
          <div class="parts-title">
            探索核心部件 <span>{{ String(parts.length).padStart(2, '0') }}</span>
          </div>
          <button
            v-for="part in parts"
            :key="part.id"
            @click="focus(part.id)"
            :class="{ chosen: selected === part }"
            :aria-pressed="selected === part"
          >
            <component :is="part.icon" :size="18" /> {{ part.name }} <ChevronRight :size="15" />
          </button>
        </section>

        <footer>
          <a v-if="source" :href="source" target="_blank" rel="noopener noreferrer">
            车型官方参数来源 <ArrowUpRight :size="13" />
          </a>
          <span v-else>AutoMind 真实车型库</span>
          <p>
            右侧参数严格取自当前年款与配置版本的数据库记录；3D 展车基于 Khronos CarConcept (CC-BY 4.0) 高精概念外壳与三电/动力剖面示意。
          </p>
        </footer>
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, shallowRef, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import {
  ArrowLeft,
  ArrowUpRight,
  Boxes,
  ChevronLeft,
  ChevronRight,
  Layers,
  Maximize,
  Minimize,
  Minus,
  Move3D,
  Plus,
  RefreshCw,
  RotateCcw,
  Tags,
  X,
} from 'lucide-vue-next'
import { api } from '@/api/client'
import { partsFor, type Part, type PartID, type Vehicle } from '@/vehicle3d/parts'
import { PAINT_PRESETS, defaultPaintFor, type PaintPreset } from '@/vehicle3d/model'
import { mountScene, type Pin, type Angle, type SceneController } from '@/vehicle3d/scene'

const router = useRouter()
const route = useRoute()
const lab = ref<HTMLElement>()
const stage = ref<HTMLElement>()
const vehicle = shallowRef<Vehicle>()
const allVehicles = shallowRef<Vehicle[]>([])
const parts = shallowRef<Part[]>([])
const selected = shallowRef<Part | null>(null)
const pins = shallowRef<Pin[]>([])
const angle = ref<Angle>('front')
const xray = ref(false)
const labels = ref(true)
const autoRotate = ref(false)
const paint = ref<PaintPreset>(PAINT_PRESETS[0])
const modelLoading = ref(true)
const loadProgress = ref(0.1)
const error = ref('')
const canFull = document.fullscreenEnabled
const isFull = ref(false)

const views = [
  { key: 'front', name: '斜前' },
  { key: 'side', name: '侧面' },
  { key: 'rear', name: '斜后' },
  { key: 'top', name: '俯视' },
] as const

const source = computed(() =>
  /^https?:\/\//i.test(vehicle.value?.source_url) ? vehicle.value?.source_url : '',
)

const metrics = computed(() => {
  const v = vehicle.value!
  return [
    { label: '系统功率', value: v.system_power_kw, unit: 'kW' },
    { label: '系统扭矩', value: v.system_torque_nm, unit: 'N·m' },
    { label: '轴距', value: v.wheelbase_mm, unit: 'mm' },
    v.battery_kwh
      ? { label: '电池容量', value: v.battery_kwh, unit: 'kWh' }
      : { label: '座位数', value: v.seats, unit: '座' },
  ]
})

let scene: SceneController | undefined
let disposed = false

function cleanTrim(v: Vehicle): string {
  const raw = String(v.trim || '')
  const yr = v.year ? String(v.year) : ''
  return yr ? raw.replace(new RegExp(`^${yr}\\s*款\\s*`), '').trim() || raw : raw
}

function focus(id: PartID) {
  selected.value = parts.value.find((p) => p.id === id) || null
  scene?.focus(id)
  if (stage.value && innerWidth <= 840) lab.value?.scrollTo({ top: 0 })
  lab.value?.querySelector('aside')?.scrollTo({ top: 0 })
}

function changeAngle(view: Angle) {
  angle.value = view
  selected.value = null
  scene?.focus(null, view)
}

function reset() {
  changeAngle('front')
}

function toggleXray() {
  xray.value = !xray.value
  if (selected.value) reset()
  scene?.mode(xray.value, labels.value)
}

function togglePins() {
  labels.value = !labels.value
  scene?.mode(xray.value, labels.value)
}

function toggleAutoRotate() {
  autoRotate.value = !autoRotate.value
  scene?.setAutoRotate(autoRotate.value)
}

function choosePaint(preset: PaintPreset) {
  paint.value = preset
  scene?.setPaint(preset)
}

function switchVehicle(vid: string) {
  if (!vid || vid === vehicle.value?.vehicle_id) return
  router.replace({ name: 'explore', params: { id: vid } })
}

function goBack() {
  if (history.state?.back) router.back()
  else router.replace('/vehicles')
}

function reflectFull() {
  isFull.value = !!document.fullscreenElement
}

async function fullscreen() {
  if (document.fullscreenElement) await document.exitFullscreen()
  else await lab.value?.requestFullscreen()
}

onMounted(async () => {
  document.addEventListener('fullscreenchange', reflectFull)

  // Fetch vehicle list in background for the header quick switcher
  api
    .getVehicles({ page: 1, page_size: 100 })
    .then((res) => {
      if (!disposed) allVehicles.value = res.items || []
    })
    .catch(() => {})

  try {
    const v = await api.getVehicleDetail(String(route.params.id))
    if (disposed) return
    if (!v?.vehicle_id) throw new Error()
    vehicle.value = v
    parts.value = partsFor(v)
    paint.value = defaultPaintFor(v)
  } catch {
    error.value = '无法读取车型，请确认车型 ID 和后端服务。'
    modelLoading.value = false
    return
  }

  await nextTick()
  if (disposed || !stage.value) return
  try {
    scene = mountScene(stage.value, vehicle.value!, parts.value, {
      onPins: (p) => {
        pins.value = p
      },
      onSelect: focus,
      onProgress: (r) => {
        loadProgress.value = r
      },
      onReady: () => {
        modelLoading.value = false
      },
      onError: () => {
        modelLoading.value = false
        error.value = '3D 模型加载失败，请刷新重试或检查 WebGL 2 硬件加速。仍可在右侧查看完整部件参数。'
      },
    })
  } catch (e) {
    console.error(e)
    modelLoading.value = false
    error.value = '3D 渲染初始化失败，请使用支持 WebGL 2 的浏览器并启用硬件加速。仍可在部件列表查看参数。'
  }
})

onBeforeUnmount(() => {
  disposed = true
  document.removeEventListener('fullscreenchange', reflectFull)
  scene?.destroy()
})
</script>

<style scoped src="../vehicle3d/explore.css"></style>
