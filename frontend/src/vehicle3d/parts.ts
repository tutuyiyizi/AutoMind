import { BatteryCharging, CarFront, Cog, Armchair, ScanLine, Gauge, Zap } from 'lucide-vue-next'

export type PartID = 'body' | 'engine' | 'motor' | 'battery' | 'cabin' | 'drive' | 'assist'
export interface Part {
  id: PartID
  name: string
  icon: typeof Zap
  text: string
  rows: string[][]
}
export type Vehicle = Record<string, any>
const value = (val: any, unit = '') => val == null || val === '' ? '暂无资料' : String(val) + unit
const list = (items?: string[]) => items?.length ? items.join(' · ') : '暂无资料'
const withTest = (n: any, unit: string, test?: string) =>
  value(n, unit + (test ? ' (' + test + ')' : ''))

export function partsFor(v: Vehicle) {
  const kind = v.powertrain_type
  const extender = kind === '增程'
  const parts: Part[] = []
  if (kind !== '纯电' && (v.engine_spec || ['燃油', '增程', '油电混动', '插电混动'].includes(kind))) {
    parts.push({
      id: 'engine', name: extender ? '增程器' : '发动机', icon: Cog,
      text: extender ? '发动机带动发电机，为电驱系统提供电能。车轮由驱动电机带动。'
        : kind === '燃油' ? '燃料在气缸内燃烧，推动活塞并带动曲轴旋转。动力经传动系统传至车轮。'
        : '发动机与电驱系统协同工作。实际参与驱动或发电的时机取决于车速、负载和剩余电量。',
      rows: [['机型与参数', value(v.engine_spec)], ['动力类型', value(kind)],
        ['整车油耗', withTest(v.fuel_consumption_l_100km, ' L/100 km', v.fuel_consumption_standard)],
        ...(v.comprehensive_range_km ? [['综合续航', value(v.comprehensive_range_km,' km')]] : [])]
    })
  }
  if (kind !== '燃油' && (v.motor_power_kw || ['纯电','插电混动','油电混动','增程'].includes(kind))) {
    parts.push({ id: 'motor', name: '驱动电机', icon: Zap,
      text: '电机将电能转换为驱动车轮的扭矩。多电机车型显示车型库中的电机总参数，不拆分到单个车轴。',
      rows: [['电机功率',value(v.motor_power_kw,' kW')], ['电机扭矩',value(v.motor_torque_nm,' N·m')],
        ['驱动形式',value(v.drive_type)],['整车电耗',value(v.electric_consumption_kwh_100km,' kWh/100 km')]]
    })
    parts.push({ id: 'battery', name: '动力电池', icon: BatteryCharging,
      text: '动力电池储存电能并为电机供电。电池容量与整车能耗共同影响实际续航。',
      rows: [['电池容量',value(v.battery_kwh,' kWh')], ['电池类型',value(v.battery_type)],
        ...(kind === '油电混动' ? [] : [['纯电续航',withTest(v.range_km,' km',v.range_standard)],
          ['直流快充',value(v.fast_charge_spec ?? (v.fast_charge_supported === false ? '不支持' : null))],
          ['交流充电',value(v.slow_charge_spec)]])]
    })
  }
  parts.push(
    {id:'cabin',name:'座舱',icon:Armchair,text:'座椅、仪表与中控区域共同构成驾乘空间。这里列出该配置版本的座位和舒适功能。',
      rows:[['座位数',value(v.seats,' 座')],['舒适配置',list(v.comfort_features)]]},
    {id:'drive',name:'驱动系统',icon:Gauge,text:'驱动形式决定哪些车轮接收动力。系统功率和扭矩采用整车数据，不将各动力源的峰值相加。',
      rows:[['驱动形式',value(v.drive_type)],['系统功率',value(v.system_power_kw,' kW')],['系统扭矩',value(v.system_torque_nm,' N·m')],['0–100 km/h',value(v.zero_to_hundred_s,' s')]]},
    {id:'assist',name:'辅助驾驶',icon:ScanLine,text:'图中前风挡区域为功能标记。传感器数量、位置和使用条件以车辆手册为准。',
      rows:[['辅助与安全配置',list(v.adas_features)]]},
    {id:'body',name:'车身尺寸',icon:CarFront,text:'车长、车宽和车高描述车身外廓。轴距是前、后轮轴线之间的距离。',
      rows:[['车身形式',value(v.body_type)],['车长',value(v.length_mm,' mm')],['车宽',value(v.width_mm,' mm')],['车高',value(v.height_mm,' mm')],['轴距',value(v.wheelbase_mm,' mm')]]}
  )
  return parts
}