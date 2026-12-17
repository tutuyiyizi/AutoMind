<template>
  <div class="am-page">
    <div class="am-page-header">
      <div>
        <h1 class="am-page-title">用车成本与购车预算计算器</h1>
        <p class="am-page-subtitle">全部数值由后端 Python 真实工具实时计算，覆盖 3/5 年净持有成本与购车贷款落地预算评估</p>
      </div>
      <el-select
        v-model="presetVehicleId"
        filterable
        clearable
        placeholder="一键导入库内真实车型官方参数..."
        style="width: 360px"
        @change="applyPreset"
      >
        <el-option
          v-for="v in allVehicles"
          :key="v.vehicle_id"
          :label="`${v.brand} ${v.series} ${v.trim} (${v.msrp_wan}万 · ${v.powertrain_type})`"
          :value="v.vehicle_id"
        />
      </el-select>
    </div>

    <el-tabs v-model="activeTab" class="calc-tabs">
      <!-- ==================== Tab 1: 用车成本计算器 ==================== -->
      <el-tab-pane label="3年 / 5年用车成本计算" name="cost">
        <div class="calc-layout">
          <section class="am-card form-panel">
            <div class="fp-title">用车参数配置（所有参数均可自定义）</div>

            <el-form label-position="top" size="small">
              <div class="form-2col">
                <el-form-item label="购车价格（万元）">
                  <el-input-number v-model="form.purchase_price_wan" :min="0" :max="200" :step="0.5" :precision="2" style="width: 100%" />
                </el-form-item>
                <el-form-item label="动力类型">
                  <el-select v-model="form.powertrain_type" style="width: 100%">
                    <el-option label="纯电" value="纯电" />
                    <el-option label="插电混动" value="插电混动" />
                    <el-option label="增程" value="增程" />
                    <el-option label="油电混动" value="油电混动" />
                    <el-option label="燃油" value="燃油" />
                  </el-select>
                </el-form-item>
              </div>

              <div class="form-2col">
                <el-form-item label="日均行驶距离（km）">
                  <el-input-number v-model="form.daily_km" :min="0" :max="500" :step="5" style="width: 100%" />
                </el-form-item>
                <el-form-item label="年行驶天数（天）">
                  <el-input-number v-model="form.driving_days_per_year" :min="1" :max="366" style="width: 100%" />
                </el-form-item>
              </div>

              <div class="form-2col" v-if="form.powertrain_type !== '纯电'">
                <el-form-item label="百公里油耗（L/100km）">
                  <el-input-number v-model="form.fuel_consumption_l_100km" :min="0" :max="30" :step="0.1" :precision="2" style="width: 100%" />
                </el-form-item>
                <el-form-item label="油价（元/升）">
                  <el-input-number v-model="form.fuel_price_per_l" :min="0" :max="20" :step="0.2" :precision="2" style="width: 100%" />
                </el-form-item>
              </div>

              <div class="form-2col" v-if="['纯电', '插电混动', '增程'].includes(form.powertrain_type)">
                <el-form-item label="百公里电耗（kWh/100km）">
                  <el-input-number v-model="form.electric_consumption_kwh_100km" :min="0" :max="40" :step="0.1" :precision="1" style="width: 100%" />
                </el-form-item>
                <el-form-item label="电价（元/度，家充默认0.6）">
                  <el-input-number v-model="form.electricity_price_per_kwh" :min="0" :max="5" :step="0.1" :precision="2" style="width: 100%" />
                </el-form-item>
              </div>

              <el-form-item
                v-if="['插电混动', '增程'].includes(form.powertrain_type)"
                :label="`插混/增程纯电行驶占比：${Math.round(form.ev_drive_ratio * 100)}%（其余为燃油）`"
              >
                <el-slider v-model="form.ev_drive_ratio" :min="0" :max="1" :step="0.05" />
              </el-form-item>

              <div class="form-3col">
                <el-form-item label="年保险费（元）">
                  <el-input-number v-model="form.annual_insurance" :min="0" :step="200" style="width: 100%" />
                </el-form-item>
                <el-form-item label="年保养费（元）">
                  <el-input-number v-model="form.annual_maintenance" :min="0" :step="100" style="width: 100%" />
                </el-form-item>
                <el-form-item label="年停车费（元）">
                  <el-input-number v-model="form.annual_parking" :min="0" :step="300" style="width: 100%" />
                </el-form-item>
              </div>

              <div class="form-2col">
                <el-form-item :label="`使用年限：${form.years} 年`">
                  <el-slider v-model="form.years" :min="1" :max="10" :step="1" />
                </el-form-item>
                <el-form-item :label="`预计残值率：${Math.round(form.residual_value_rate * 100)}%`">
                  <el-slider v-model="form.residual_value_rate" :min="0.1" :max="0.85" :step="0.02" />
                </el-form-item>
              </div>
            </el-form>
          </section>

          <section class="result-panel" v-if="result">
            <div class="kpi-grid tabular-nums">
              <div class="kpi-card am-card">
                <div class="kpi-lbl">年度使用总花费（不含折旧）</div>
                <div class="kpi-val primary">¥ {{ fmt(result.annual_breakdown_yuan.total_operating_cost) }}</div>
                <div class="kpi-sub">
                  油费 ¥{{ fmt(result.annual_breakdown_yuan.fuel_cost) }} · 电费 ¥{{ fmt(result.annual_breakdown_yuan.charging_cost) }}
                </div>
              </div>
              <div class="kpi-card am-card">
                <div class="kpi-lbl">{{ form.years }} 年实际净持有成本（折旧+使用费）</div>
                <div class="kpi-val">¥ {{ fmt(result.multi_year_summary_yuan.target_net_holding_cost) }}</div>
                <div class="kpi-sub">
                  含折旧 ¥{{ fmt(result.multi_year_summary_yuan.target_depreciation) }} · 总现金支出 ¥{{ fmt(result.multi_year_summary_yuan.target_total_cash_outflow) }}
                </div>
              </div>
              <div class="kpi-card am-card">
                <div class="kpi-lbl">月均持有花费（折旧+使用）</div>
                <div class="kpi-val">¥ {{ fmt(result.multi_year_summary_yuan.target_monthly_net_holding) }}</div>
                <div class="kpi-sub">月均纯使用费 ¥{{ fmt(result.annual_breakdown_yuan.monthly_operating_cost) }}</div>
              </div>
              <div class="kpi-card am-card">
                <div class="kpi-lbl">平均每公里成本（纯使用 / 净持有）</div>
                <div class="kpi-val success">¥ {{ result.per_km_yuan.operating_per_km.toFixed(2) }} / km</div>
                <div class="kpi-sub">含折旧净持有 ¥{{ result.per_km_yuan.net_holding_per_km.toFixed(2) }} / km</div>
              </div>
            </div>

            <div class="charts-2col">
              <div class="am-card chart-box">
                <div class="chart-title">{{ form.years }} 年成本构成环形图（净持有口径）</div>
                <EChartBox :option="donutOption" height="310px" />
              </div>
              <div class="am-card chart-box">
                <div class="chart-title">各年度累计持有成本折线图</div>
                <EChartBox :option="lineOption" height="310px" />
              </div>
            </div>

            <div class="am-card notes-card">
              <div class="notes-title">计算口径与假设说明</div>
              <p class="formula-note">{{ result.formula_note }}</p>
              <ul>
                <li v-for="(a, i) in result.assumptions" :key="i">{{ a }}</li>
              </ul>
            </div>
          </section>
        </div>
      </el-tab-pane>

      <!-- ==================== Tab 2: 购车贷款与落地预算 ==================== -->
      <el-tab-pane label="购车贷款与落地预算（Tool 6）" name="budget">
        <div class="calc-layout">
          <section class="am-card form-panel">
            <div class="fp-title">购车预算与金融方案配置</div>

            <el-form label-position="top" size="small">
              <div class="form-2col">
                <el-form-item label="购车总预算（万元）">
                  <el-input-number v-model="budgetForm.total_budget_wan" :min="1" :max="200" :step="0.5" :precision="2" style="width: 100%" />
                </el-form-item>
                <el-form-item label="裸车价格（万元）">
                  <el-input-number v-model="budgetForm.bare_car_price_wan" :min="1" :max="200" :step="0.5" :precision="2" style="width: 100%" />
                </el-form-item>
              </div>

              <el-form-item :label="`首付比例：${Math.round(budgetForm.down_payment_ratio * 100)}%（全款可拉至 100% 或贷期选 0）`">
                <el-slider v-model="budgetForm.down_payment_ratio" :min="0" :max="1" :step="0.05" />
              </el-form-item>

              <div class="form-2col">
                <el-form-item label="贷款期限（月）">
                  <el-select v-model="budgetForm.loan_term_months" style="width: 100%">
                    <el-option label="全款购车（0 期）" :value="0" />
                    <el-option label="12 期（1 年）" :value="12" />
                    <el-option label="24 期（2 年）" :value="24" />
                    <el-option label="36 期（3 年）" :value="36" />
                    <el-option label="48 期（4 年）" :value="48" />
                    <el-option label="60 期（5 年）" :value="60" />
                  </el-select>
                </el-form-item>
                <el-form-item label="贷款年化利率（%）">
                  <el-input-number v-model="budgetForm.annual_interest_pct" :min="0" :max="20" :step="0.1" :precision="2" style="width: 100%" />
                </el-form-item>
              </div>

              <div class="form-2col">
                <el-form-item label="首年保险估算（元）">
                  <el-input-number v-model="budgetForm.insurance_yuan" :min="0" :step="200" style="width: 100%" />
                </el-form-item>
                <el-form-item label="上牌/杂费（元）">
                  <el-input-number v-model="budgetForm.other_fees_yuan" :min="0" :step="200" style="width: 100%" />
                </el-form-item>
              </div>

              <el-form-item label="购置税政策配置（可自定义，默认按估算规则）">
                <div style="display: flex; flex-direction: column; gap: 8px; width: 100%">
                  <el-checkbox v-model="budgetForm.is_nev_tax_exempt">按新能源汽车购置税减免政策估算</el-checkbox>
                  <div v-if="budgetForm.is_nev_tax_exempt" class="form-2col">
                    <el-input-number v-model="budgetForm.nev_tax_exempt_cap_yuan" :min="0" :step="5000" style="width: 100%" />
                    <span style="font-size: 12px; color: var(--am-ink-muted); align-self: center">减免上限（元）</span>
                  </div>
                </div>
              </el-form-item>
            </el-form>
          </section>

          <section class="result-panel" v-if="budgetResult">
            <!-- 预算状态提示横幅 -->
            <div class="budget-banner am-card" :class="budgetResult.is_over_budget_cash ? 'over' : 'ok'">
              <div>
                <div class="bb-title">
                  {{
                    budgetResult.is_over_budget_cash
                      ? `全款落地已超出预算 ¥${fmt(Math.abs(budgetResult.budget_diff_cash_yuan))}`
                      : `全款落地在预算内，尚余 ¥${fmt(budgetResult.budget_diff_cash_yuan)}`
                  }}
                </div>
                <div class="bb-sub tabular-nums">
                  总预算 {{ budgetResult.total_budget_wan.toFixed(2) }} 万 · 全款预计落地
                  {{ budgetResult.estimated_landing_price_wan.toFixed(2) }} 万 · 分期总支出
                  {{ budgetResult.financed_total_cost_wan.toFixed(2) }} 万（{{ budgetResult.is_over_budget_financed ? "含息超预算" : "含息不超预算" }}）
                </div>
              </div>
              <el-tag :type="budgetResult.is_over_budget_cash ? 'danger' : 'success'" size="large" effect="dark">
                {{ budgetResult.is_over_budget_cash ? "超出预算" : "预算可控" }}
              </el-tag>
            </div>

            <div class="kpi-grid tabular-nums">
              <div class="kpi-card am-card">
                <div class="kpi-lbl">提车初始资金（首付+税+险+杂费）</div>
                <div class="kpi-val primary">¥ {{ fmt(budgetResult.initial_cash_needed_yuan) }}</div>
                <div class="kpi-sub">裸车首付 ¥{{ fmt(budgetResult.down_payment_yuan) }}</div>
              </div>
              <div class="kpi-card am-card">
                <div class="kpi-lbl">等额本息月供（{{ budgetResult.loan_term_months }} 期）</div>
                <div class="kpi-val">¥ {{ fmt(budgetResult.monthly_payment_yuan) }} / 月</div>
                <div class="kpi-sub">贷款本金 ¥{{ fmt(budgetResult.loan_amount_yuan) }}</div>
              </div>
              <div class="kpi-card am-card">
                <div class="kpi-lbl">贷款总利息</div>
                <div class="kpi-val" style="color: var(--am-warning)">¥ {{ fmt(budgetResult.total_interest_yuan) }}</div>
                <div class="kpi-sub">年化利率 {{ (budgetResult.annual_interest_rate * 100).toFixed(2) }}%</div>
              </div>
              <div class="kpi-card am-card">
                <div class="kpi-lbl">购置税 + 首年保险 + 杂费</div>
                <div class="kpi-val success">
                  ¥ {{ fmt(budgetResult.purchase_tax_yuan + budgetResult.insurance_yuan + budgetResult.other_fees_yuan) }}
                </div>
                <div class="kpi-sub">
                  税 ¥{{ fmt(budgetResult.purchase_tax_yuan) }} · 险 ¥{{ fmt(budgetResult.insurance_yuan) }} · 杂 ¥{{ fmt(budgetResult.other_fees_yuan) }}
                </div>
              </div>
            </div>

            <div class="charts-2col">
              <div class="am-card chart-box">
                <div class="chart-title">分期购车总支出构成</div>
                <EChartBox :option="budgetPieOption" height="300px" />
              </div>
              <div class="am-card chart-box">
                <div class="chart-title">总预算 vs 全款落地 vs 分期总支出（元）</div>
                <EChartBox :option="budgetBarOption" height="300px" />
              </div>
            </div>

            <div class="am-card notes-card">
              <div class="notes-title">税费与政策参数口径说明</div>
              <ul>
                <li v-for="(a, i) in budgetResult.assumptions" :key="i">{{ a }}</li>
              </ul>
            </div>
          </section>
        </div>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { api } from "@/api/client";
import EChartBox from "@/components/EChartBox.vue";

const route = useRoute();
const activeTab = ref("cost");
const allVehicles = ref<any[]>([]);
const presetVehicleId = ref<string>("");
const result = ref<any>(null);
const budgetResult = ref<any>(null);

const form = reactive({
  purchase_price_wan: 13.58,
  powertrain_type: "纯电",
  daily_km: 60,
  driving_days_per_year: 300,
  fuel_consumption_l_100km: 4.95,
  electric_consumption_kwh_100km: 12.1,
  fuel_price_per_l: 8.0,
  electricity_price_per_kwh: 0.6,
  ev_drive_ratio: 0.8,
  annual_insurance: 4500,
  annual_maintenance: 700,
  annual_parking: 3600,
  years: 5,
  residual_value_rate: 0.46,
});

const budgetForm = reactive({
  total_budget_wan: 15.0,
  bare_car_price_wan: 13.58,
  down_payment_ratio: 0.3,
  loan_term_months: 36,
  annual_interest_pct: 3.5,
  insurance_yuan: 4800,
  is_nev_tax_exempt: true,
  nev_tax_exempt_cap_yuan: 30000,
  other_fees_yuan: 1500,
});

function fmt(n: number) {
  return Math.round(Number(n || 0)).toLocaleString("zh-CN");
}

async function applyPreset(vid: string) {
  if (!vid) return;
  const v = allVehicles.value.find((x) => x.vehicle_id === vid) || (await api.getVehicleDetail(vid));
  if (!v) return;
  form.purchase_price_wan = Number(v.msrp_wan);
  form.powertrain_type = v.powertrain_type;
  form.fuel_consumption_l_100km = Number(v.fuel_consumption_l_100km || 5.0);
  form.electric_consumption_kwh_100km = Number(v.electric_consumption_kwh_100km || 14.0);
  form.annual_maintenance = v.powertrain_type === "纯电" ? 700 : v.powertrain_type === "燃油" ? 1800 : 1300;
  form.annual_insurance = v.msrp_wan <= 15 ? 4500 : v.msrp_wan <= 25 ? 6000 : 8000;

  budgetForm.bare_car_price_wan = Number(v.msrp_wan);
  budgetForm.total_budget_wan = Number((Number(v.msrp_wan) + 1.5).toFixed(2));
  budgetForm.insurance_yuan = form.annual_insurance;
  budgetForm.is_nev_tax_exempt = ["纯电", "插电混动", "增程"].includes(v.powertrain_type);

  recalculate();
  recalculateBudget();
}

let timer: any = null;
async function recalculate() {
  try {
    result.value = await api.calculateCost({
      purchase_price_wan: form.purchase_price_wan,
      powertrain_type: form.powertrain_type,
      daily_km: form.daily_km,
      driving_days_per_year: form.driving_days_per_year,
      fuel_consumption_l_100km: form.fuel_consumption_l_100km,
      electric_consumption_kwh_100km: form.electric_consumption_kwh_100km,
      fuel_price_per_l: form.fuel_price_per_l,
      electricity_price_per_kwh: form.electricity_price_per_kwh,
      ev_drive_ratio: form.ev_drive_ratio,
      annual_insurance: form.annual_insurance,
      annual_maintenance: form.annual_maintenance,
      annual_parking: form.annual_parking,
      years: form.years,
      residual_value_rate: form.residual_value_rate,
    });
  } catch {
    // ignore transient input error
  }
}

let budgetTimer: any = null;
async function recalculateBudget() {
  try {
    budgetResult.value = await api.calculateBudget({
      total_budget_wan: budgetForm.total_budget_wan,
      bare_car_price_wan: budgetForm.bare_car_price_wan,
      down_payment_ratio: budgetForm.down_payment_ratio,
      loan_term_months: budgetForm.loan_term_months,
      annual_interest_rate: Number((budgetForm.annual_interest_pct / 100).toFixed(4)),
      insurance_yuan: budgetForm.insurance_yuan,
      is_nev_tax_exempt: budgetForm.is_nev_tax_exempt,
      nev_tax_exempt_cap_yuan: budgetForm.nev_tax_exempt_cap_yuan,
      other_fees_yuan: budgetForm.other_fees_yuan,
    });
  } catch {
    // ignore transient input error
  }
}

watch(
  form,
  () => {
    clearTimeout(timer);
    timer = setTimeout(recalculate, 120);
  },
  { deep: true }
);

watch(
  budgetForm,
  () => {
    clearTimeout(budgetTimer);
    budgetTimer = setTimeout(recalculateBudget, 120);
  },
  { deep: true }
);

const donutOption = computed(() => {
  if (!result.value) return {};
  const ann = result.value.annual_breakdown_yuan;
  const my = result.value.multi_year_summary_yuan;
  const y = form.years;
  const data = [
    { name: "预计车辆折旧", value: Math.round(my.target_depreciation) },
    { name: `${y}年燃油费`, value: Math.round(ann.fuel_cost * y) },
    { name: `${y}年充电费`, value: Math.round(ann.charging_cost * y) },
    { name: `${y}年保险费`, value: Math.round(ann.insurance * y) },
    { name: `${y}年保养费`, value: Math.round(ann.maintenance * y) },
    { name: `${y}年停车费`, value: Math.round(ann.parking * y) },
  ].filter((d) => d.value > 0);
  return {
    color: ["#0f172a", "#dc2626", "#1d4ed8", "#059669", "#d97706", "#94a3b8"],
    tooltip: { trigger: "item", formatter: "{b}: ¥{c} ({d}%)" },
    legend: { bottom: 0, textStyle: { fontSize: 11 } },
    series: [
      {
        type: "pie",
        radius: ["44%", "68%"],
        center: ["50%", "42%"],
        itemStyle: { borderRadius: 6, borderColor: "#fff", borderWidth: 2 },
        label: { show: false },
        data,
      },
    ],
  };
});

const lineOption = computed(() => {
  const curve = result.value?.yearly_curve || [];
  return {
    color: ["#1d4ed8", "#059669", "#94a3b8"],
    tooltip: { trigger: "axis" },
    legend: { bottom: 0, textStyle: { fontSize: 11 } },
    grid: { left: 72, right: 20, top: 34, bottom: 72 },
    xAxis: { type: "category", data: curve.map((c: any) => `第${c.year}年`) },
    yAxis: { type: "value", name: "元" },
    series: [
      { name: "累计净持有成本", type: "line", smooth: true, data: curve.map((c: any) => Math.round(c.cumulative_net_holding_yuan)) },
      { name: "累计纯使用费", type: "line", smooth: true, data: curve.map((c: any) => Math.round(c.cumulative_operating_yuan)) },
      { name: "预计车辆残值", type: "line", smooth: true, lineStyle: { type: "dashed" }, data: curve.map((c: any) => Math.round(c.estimated_residual_yuan)) },
    ],
  };
});

const budgetPieOption = computed(() => {
  const b = budgetResult.value;
  if (!b) return {};
  const data = [
    { name: "裸车首付", value: Math.round(b.down_payment_yuan) },
    { name: "贷款本金", value: Math.round(b.loan_amount_yuan) },
    { name: "贷款总利息", value: Math.round(b.total_interest_yuan) },
    { name: "购置税", value: Math.round(b.purchase_tax_yuan) },
    { name: "首年保险", value: Math.round(b.insurance_yuan) },
    { name: "上牌杂费", value: Math.round(b.other_fees_yuan) },
  ].filter((d) => d.value > 0);
  return {
    color: ["#1d4ed8", "#0f172a", "#d97706", "#dc2626", "#059669", "#94a3b8"],
    tooltip: { trigger: "item", formatter: "{b}: ¥{c} ({d}%)" },
    legend: { bottom: 0, textStyle: { fontSize: 11 } },
    series: [
      {
        type: "pie",
        radius: ["44%", "68%"],
        center: ["50%", "42%"],
        itemStyle: { borderRadius: 6, borderColor: "#fff", borderWidth: 2 },
        label: { show: false },
        data,
      },
    ],
  };
});

const budgetBarOption = computed(() => {
  const b = budgetResult.value;
  if (!b) return {};
  return {
    tooltip: { trigger: "axis" },
    grid: { left: 74, right: 20, top: 34, bottom: 36 },
    xAxis: { type: "category", data: ["购车总预算", "全款预计落地", "分期含息总支出"] },
    yAxis: { type: "value", name: "元" },
    series: [
      {
        type: "bar",
        barMaxWidth: 48,
        data: [
          { value: Math.round(b.total_budget_wan * 10000), itemStyle: { color: "#94a3b8", borderRadius: [6, 6, 0, 0] } },
          {
            value: Math.round(b.estimated_landing_price_yuan),
            itemStyle: { color: b.is_over_budget_cash ? "#dc2626" : "#059669", borderRadius: [6, 6, 0, 0] },
          },
          {
            value: Math.round(b.financed_total_cost_yuan),
            itemStyle: { color: b.is_over_budget_financed ? "#d97706" : "#1d4ed8", borderRadius: [6, 6, 0, 0] },
          },
        ],
        label: {
          show: true,
          position: "top",
          formatter: (p: any) => `${(p.value / 10000).toFixed(2)}万`,
        },
      },
    ],
  };
});

onMounted(async () => {
  const res = await api.getVehicles({ page: 1, page_size: 100 });
  allVehicles.value = res.items || [];
  const qVid = route.query.vehicle_id as string | undefined;
  if (qVid) {
    presetVehicleId.value = qVid;
    await applyPreset(qVid);
  } else {
    await Promise.all([recalculate(), recalculateBudget()]);
  }
});
</script>

<style scoped>
.calc-tabs :deep(.el-tabs__header) {
  margin-bottom: 16px;
}
.calc-layout {
  display: grid;
  grid-template-columns: 380px 1fr;
  gap: 18px;
  align-items: start;
}
.form-panel {
  padding: 18px 20px;
}
.fp-title {
  font-size: 15px;
  font-weight: 700;
  margin-bottom: 14px;
}
.form-2col {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}
.form-3col {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}
.result-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.budget-banner {
  padding: 14px 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.budget-banner.ok {
  border-color: #a7f3d0;
  background: #ecfdf5;
}
.budget-banner.over {
  border-color: #fecaca;
  background: #fef2f2;
}
.bb-title {
  font-size: 15.5px;
  font-weight: 700;
  color: var(--am-ink);
}
.bb-sub {
  font-size: 12.5px;
  color: var(--am-ink-secondary);
  margin-top: 3px;
}
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}
.kpi-card {
  padding: 16px 18px;
}
.kpi-lbl {
  font-size: 12.5px;
  color: var(--am-ink-muted);
}
.kpi-val {
  font-size: 24px;
  font-weight: 750;
  color: var(--am-ink);
  margin: 4px 0;
}
.kpi-val.primary { color: var(--am-primary); }
.kpi-val.success { color: var(--am-success); }
.kpi-sub {
  font-size: 12px;
  color: var(--am-ink-secondary);
}
.charts-2col {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}
.chart-box {
  padding: 16px 18px;
}
.chart-title {
  font-size: 14px;
  font-weight: 700;
  margin-bottom: 6px;
}
.notes-card {
  padding: 14px 18px;
  font-size: 12.5px;
  color: var(--am-ink-secondary);
}
.notes-title {
  font-weight: 700;
  color: var(--am-ink);
  margin-bottom: 6px;
}
.formula-note {
  margin: 0 0 8px;
  color: var(--am-primary);
  font-weight: 500;
}
.notes-card ul {
  margin: 0;
  padding-left: 18px;
  line-height: 1.7;
}
@media (max-width: 1080px) {
  .calc-layout { grid-template-columns: 1fr; }
  .charts-2col { grid-template-columns: 1fr; }
}
</style>
