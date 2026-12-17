<template>
  <div class="am-page">
    <div class="am-page-header">
      <div>
        <h1 class="am-page-title">RAG 检索实验室</h1>
        <p class="am-page-subtitle">
          全流程透明可视化：问题预处理 → Embedding 向量化 → 向量检索 + BM25 词法检索 → RRF 混合融合 → Rerank 重排对比 → 上下文组装 → 大模型回答
        </p>
      </div>
    </div>

    <el-tabs v-model="activeTab" class="lab-mode-tabs">
      <el-tab-pane label="单题全流程透视实验室" name="single">
    <!-- 参数与提问控制栏 -->
    <section class="am-card lab-controls">
      <div class="lc-query-row">
        <el-input
          v-model="params.query"
          size="large"
          placeholder="输入待调试的汽车技术问题，如：宋PLUS DM-i 75KM豪华型和112KM尊荣型在直流快充和L2智驾上有什么区别？"
          @keyup.enter="runLab"
        />
        <el-button type="primary" size="large" :loading="loading" @click="runLab">
          <FlaskConical :size="15" style="margin-right: 6px" /> 执行全流程检索
        </el-button>
      </div>

      <div class="lc-quick">
        <span>快捷对照示例：</span>
        <button v-for="q in presetQueries" :key="q" class="q-chip" @click="params.query = q; runLab()">
          {{ q }}
        </button>
      </div>

      <div class="lc-params-grid">
        <div>
          <label>初始召回 Top-K：{{ params.top_k }}</label>
          <el-slider v-model="params.top_k" :min="3" :max="18" :step="1" />
        </div>
        <div>
          <label>Rerank 精选 Top-N：{{ params.rerank_top_n }}</label>
          <el-slider v-model="params.rerank_top_n" :min="1" :max="8" :step="1" />
        </div>
        <div>
          <label>混合权重（向量 {{ Math.round(params.alpha * 100) }}% / BM25 {{ Math.round((1 - params.alpha) * 100) }}%）</label>
          <el-slider v-model="params.alpha" :min="0" :max="1" :step="0.1" />
        </div>
        <div class="lc-filters">
          <el-input v-model="params.brand" size="small" placeholder="品牌过滤（如 比亚迪）" clearable style="width: 140px" />
          <el-checkbox v-model="params.use_rerank">启用 Rerank 重排</el-checkbox>
          <el-checkbox v-model="params.generate_answer">生成大模型回答</el-checkbox>
        </div>
      </div>
    </section>

    <div v-if="res" v-loading="loading" class="lab-results">
      <!-- 阶段耗时流水线 -->
      <section class="am-card pipeline-bar">
        <div class="pb-step">
          <div class="pb-name">1. 预处理与分词</div>
          <div class="pb-val tabular-nums">{{ res.timings.preprocess_ms }} ms</div>
          <div class="pb-sub">{{ res.query_info.tokens.length }} 个词元</div>
        </div>
        <div class="pb-arrow">→</div>
        <div class="pb-step">
          <div class="pb-name">2. 问题向量化</div>
          <div class="pb-val tabular-nums">{{ res.timings.embedding_ms }} ms</div>
          <div class="pb-sub">{{ res.embedding_dim }} 维 ({{ res.embedding_model }})</div>
        </div>
        <div class="pb-arrow">→</div>
        <div class="pb-step">
          <div class="pb-name">3. 向量 + BM25 召回</div>
          <div class="pb-val tabular-nums">{{ (res.timings.vector_search_ms + res.timings.bm25_search_ms).toFixed(1) }} ms</div>
          <div class="pb-sub">向量 {{ res.vector_results.length }} / BM25 {{ res.bm25_results.length }}</div>
        </div>
        <div class="pb-arrow">→</div>
        <div class="pb-step">
          <div class="pb-name">4. Rerank 重排</div>
          <div class="pb-val tabular-nums">{{ res.timings.rerank_ms }} ms</div>
          <div class="pb-sub">{{ res.rerank_applied ? res.rerank_model : "未启用" }}</div>
        </div>
        <div class="pb-arrow">→</div>
        <div class="pb-step">
          <div class="pb-name">5. 组装与回答</div>
          <div class="pb-val tabular-nums">{{ ((res.timings.context_assembly_ms || 0) + (res.timings.llm_answer_ms || 0)).toFixed(1) }} ms</div>
          <div class="pb-sub">总计 {{ res.timings.total_ms }} ms</div>
        </div>
      </section>

      <!-- 预处理信息 + Rerank 得分柱状图 -->
      <section class="two-col">
        <div class="am-card box">
          <div class="box-title">问题预处理与实体识别</div>
          <div class="prep-grid">
            <div><strong>原始问题：</strong>{{ res.query_info.original_query }}</div>
            <div><strong>识别品牌：</strong>{{ res.query_info.detected_brands.join("、") || "未显式指定" }}</div>
            <div><strong>识别车型：</strong>{{ res.query_info.detected_models.join("、") || "未显式指定" }}</div>
            <div>
              <strong>BM25 词元：</strong>
              <span v-for="t in res.query_info.tokens" :key="t" class="tok-tag">{{ t }}</span>
            </div>
          </div>
        </div>

        <div class="am-card box">
          <div class="box-title">Rerank 重排得分对比（得分类型：rerank_relevance_score）</div>
          <EChartBox :option="rerankChartOption" height="220px" />
        </div>
      </section>

      <!-- 核心：Rerank 重排前后对比表 -->
      <section class="am-card box">
        <div class="box-title">Rerank 重排前后名次与多阶段得分对照</div>
        <el-table :data="res.rerank_results" stripe>
          <el-table-column label="重排后" width="82" align="center">
            <template #default="{ row }">
              <strong class="tabular-nums">#{{ row.rank_after_rerank }}</strong>
            </template>
          </el-table-column>
          <el-table-column label="重排前(混合)" width="110" align="center">
            <template #default="{ row }">
              <span class="tabular-nums">#{{ row.rank_before_rerank }}</span>
              <span v-if="row.rank_delta > 0" class="delta up tabular-nums"> ↑{{ row.rank_delta }}</span>
              <span v-else-if="row.rank_delta < 0" class="delta down tabular-nums"> ↓{{ Math.abs(row.rank_delta) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="Rerank 得分" width="120" align="right">
            <template #default="{ row }">
              <strong class="tabular-nums" style="color: var(--am-primary)">
                {{ row.rerank_score !== null && row.rerank_score !== undefined ? row.rerank_score.toFixed(4) : "—" }}
              </strong>
            </template>
          </el-table-column>
          <el-table-column label="向量 / BM25 / RRF 得分" width="225">
            <template #default="{ row }">
              <div class="tabular-nums" style="font-size: 12px">
                向量: {{ row.vector_score ?? "—" }} | BM25: {{ row.bm25_score ?? "—" }}<br />
                混合RRF: {{ row.hybrid_rrf_score }}
              </div>
            </template>
          </el-table-column>
          <el-table-column label="来源与页码" width="240">
            <template #default="{ row }">
              <div style="font-weight: 600; font-size: 12.5px">{{ row.metadata?.source }}</div>
              <div style="font-size: 11.5px; color: var(--am-ink-muted)">
                第 {{ row.metadata?.page }} 页 · {{ row.metadata?.brand || "通用" }} {{ row.metadata?.model || "" }}
              </div>
            </template>
          </el-table-column>
          <el-table-column label="最终选中文本片段" min-width="320">
            <template #default="{ row }">
              <div class="snippet">{{ row.content }}</div>
            </template>
          </el-table-column>
        </el-table>
      </section>

      <!-- 三路初始召回明细 Tabs -->
      <section class="am-card box">
        <el-tabs>
          <el-tab-pane :label="`向量语义召回 (${res.vector_results.length}) · cosine similarity`">
            <div v-for="item in res.vector_results" :key="item.chunk_id" class="hit-row">
              <div class="hit-head tabular-nums">
                <strong>#{{ item.rank }}</strong>
                <el-tag size="small">vector_score: {{ item.vector_score }}</el-tag>
                <span>{{ item.metadata?.source }} · 第 {{ item.metadata?.page }} 页</span>
              </div>
              <div class="hit-text">{{ item.content }}</div>
            </div>
          </el-tab-pane>
          <el-tab-pane :label="`BM25 关键词召回 (${res.bm25_results.length}) · bm25_okapi`">
            <div v-for="item in res.bm25_results" :key="item.chunk_id" class="hit-row">
              <div class="hit-head tabular-nums">
                <strong>#{{ item.rank }}</strong>
                <el-tag size="small" type="success">bm25_score: {{ item.bm25_score }}</el-tag>
                <span>{{ item.metadata?.source }} · 第 {{ item.metadata?.page }} 页</span>
              </div>
              <div class="hit-text">{{ item.content }}</div>
            </div>
          </el-tab-pane>
          <el-tab-pane :label="`混合融合结果 (${res.hybrid_results.length}) · hybrid_rrf`">
            <div v-for="item in res.hybrid_results" :key="item.chunk_id" class="hit-row">
              <div class="hit-head tabular-nums">
                <strong>#{{ item.rank_before_rerank }}</strong>
                <el-tag size="small" type="warning">hybrid_rrf: {{ item.hybrid_rrf_score }}</el-tag>
                <span>通道：{{ item.channels.join(" + ") }} · {{ item.metadata?.source }} 第{{ item.metadata?.page }}页</span>
              </div>
              <div class="hit-text">{{ item.content }}</div>
            </div>
          </el-tab-pane>
          <el-tab-pane label="最终组装上下文（防混淆锚头）">
            <pre class="ctx-pre">{{ res.assembled_context || "无组装上下文" }}</pre>
          </el-tab-pane>
        </el-tabs>
      </section>

      <!-- 大模型最终回答与引用 -->
      <section v-if="res.answer" class="am-card box answer-box">
        <div class="box-title">基于检索上下文的大模型回答</div>
        <MarkdownRenderer :content="res.answer" />
      </section>
    </div>
      </el-tab-pane>

      <!-- Tab 2: 检索策略消融评测（真实运行 10 题对比 4 种策略） -->
      <el-tab-pane label="检索策略消融评测（Vector vs BM25 vs Hybrid vs Rerank）" name="eval">
        <section class="am-card eval-controls">
          <div class="ec-left">
            <div class="ec-title">量化验证混合检索与 Rerank 重排增益（10 道标准汽车配置/保养/技术评测集）</div>
            <div class="ec-desc">
              严格基于当前持久化 ChromaDB 向量库、BM25 词法索引与 <code>BAAI/bge-reranker-v2-m3</code> 实时运行，对比 4 种策略的 Hit@1、Hit@K、MRR 与平均耗时。
            </div>
          </div>
          <div class="ec-right">
            <div class="ec-param">
              <span>评测 Top-K：</span>
              <el-input-number v-model="evalParams.top_k" :min="1" :max="10" size="small" style="width: 96px" />
            </div>
            <div class="ec-param">
              <span>向量权重 α：</span>
              <el-input-number v-model="evalParams.alpha" :min="0" :max="1" :step="0.1" :precision="1" size="small" style="width: 96px" />
            </div>
            <el-button type="primary" :loading="evalLoading" @click="runEval">
              <BarChart3 :size="15" style="margin-right: 6px" />
              {{ evalResult ? "重新运行消融评测" : "一键运行 10 题真实评测" }}
            </el-button>
          </div>
        </section>

        <div v-if="!evalResult && !evalLoading" class="am-card box" style="text-align: center; padding: 44px 20px">
          <el-empty description="点击右上角「一键运行 10 题真实评测」，实时对比纯向量、纯 BM25、混合 RRF 与混合+Rerank 四套策略的真实精度与耗时" />
        </div>

        <div v-else v-loading="evalLoading" class="eval-body">
          <template v-if="evalResult">
            <!-- 4 套策略汇总 KPI 卡片 -->
            <section class="eval-kpi-grid">
              <div
                v-for="s in evalResult.summary"
                :key="s.strategy"
                class="am-card eval-kpi"
                :class="{ highlight: s.strategy === 'hybrid_rerank' }"
              >
                <div class="ek-name">{{ s.label }}</div>
                <div class="ek-main tabular-nums">
                  <span class="ek-val">{{ s.hit_at_1_pct }}%</span>
                  <span class="ek-lbl">Hit@1 首位命中</span>
                </div>
                <div class="ek-sub tabular-nums">
                  <span>Hit@{{ evalResult.top_k }}：<strong>{{ s.hit_at_k_pct }}%</strong></span>
                  <span>MRR：<strong>{{ s.mrr.toFixed(3) }}</strong></span>
                  <span>均值：<strong>{{ s.avg_latency_ms }}ms</strong></span>
                </div>
              </div>
            </section>

            <!-- 双 ECharts 对比图 -->
            <section class="two-col">
              <div class="am-card box">
                <div class="box-title">4 种检索策略核心精度对比（Hit@1 / Hit@{{ evalResult.top_k }} / MRR×100）</div>
                <EChartBox :option="evalAccuracyChartOption" height="280px" />
              </div>
              <div class="am-card box">
                <div class="box-title">各策略单题平均检索耗时对比（ms）</div>
                <EChartBox :option="evalLatencyChartOption" height="280px" />
              </div>
            </section>

            <!-- 逐题消融明细表 -->
            <section class="am-card box">
              <div class="box-title">
                逐题排名对照明细（共 {{ evalResult.case_count }} 题，混合+Rerank 较纯向量提升名次 {{ evalResult.improved_over_vector_count }} 题）
              </div>
              <el-table :data="evalResult.cases" stripe style="width: 100%">
                <el-table-column prop="category" label="评测维度" width="130" />
                <el-table-column prop="query" label="评测问题" min-width="260" />
                <el-table-column label="纯向量" width="82" align="center">
                  <template #default="{ row }">
                    <el-tag :type="row.vector_rank === 1 ? 'success' : row.vector_rank ? 'info' : 'danger'" size="small" class="tabular-nums">
                      {{ row.vector_rank ? `#${row.vector_rank}` : "未命中" }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column label="纯BM25" width="82" align="center">
                  <template #default="{ row }">
                    <el-tag :type="row.bm25_rank === 1 ? 'success' : row.bm25_rank ? 'info' : 'danger'" size="small" class="tabular-nums">
                      {{ row.bm25_rank ? `#${row.bm25_rank}` : "未命中" }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column label="混合RRF" width="88" align="center">
                  <template #default="{ row }">
                    <el-tag :type="row.hybrid_rank === 1 ? 'success' : row.hybrid_rank ? 'warning' : 'danger'" size="small" class="tabular-nums">
                      {{ row.hybrid_rank ? `#${row.hybrid_rank}` : "未命中" }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column label="混合+Rerank" width="118" align="center">
                  <template #default="{ row }">
                    <el-tag :type="row.rerank_rank === 1 ? 'success' : row.rerank_rank ? 'warning' : 'danger'" size="small" class="tabular-nums">
                      {{ row.rerank_rank ? `#${row.rerank_rank}` : "未命中" }}
                    </el-tag>
                    <span v-if="row.improved_over_vector" class="delta up" style="margin-left: 4px">↑提升</span>
                  </template>
                </el-table-column>
                <el-table-column label="Top-1 命中来源与重排得分" min-width="220">
                  <template #default="{ row }">
                    <div style="font-size: 12px; font-weight: 600">{{ row.top_source || "—" }}</div>
                    <div class="tabular-nums" style="font-size: 11.5px; color: var(--am-ink-muted)">
                      第 {{ row.top_page || 1 }} 页 · Rerank: {{ row.top_rerank_score !== null && row.top_rerank_score !== undefined ? Number(row.top_rerank_score).toFixed(4) : "—" }}
                    </div>
                  </template>
                </el-table-column>
              </el-table>
            </section>
          </template>
        </div>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { ElMessage } from "element-plus";
import { BarChart3, FlaskConical } from "lucide-vue-next";
import { api } from "@/api/client";
import EChartBox from "@/components/EChartBox.vue";
import MarkdownRenderer from "@/components/MarkdownRenderer.vue";

const activeTab = ref<"single" | "eval">("single");
const loading = ref(false);
const res = ref<any>(null);

const evalLoading = ref(false);
const evalResult = ref<any>(null);
const evalParams = reactive({ top_k: 5, alpha: 0.6 });

const params = reactive({
  query: "比亚迪宋PLUS DM-i 2025款 75KM豪华型支持直流快充和L2辅助驾驶吗？",
  top_k: 8,
  rerank_top_n: 4,
  alpha: 0.6,
  brand: "",
  use_rerank: true,
  generate_answer: true,
});

const presetQueries = [
  "比亚迪宋PLUS DM-i 2025款 75KM豪华型支持直流快充和L2辅助驾驶吗？",
  "吉利银河E5 440km启航版和530km探索+版有哪些配置差异？",
  "小米SU7 标准版、Pro版和Max版在电压平台和续航上有什么区别？",
  "家里有7kW充电桩，纯电车和插混车的五年保养和净持有成本怎么算？",
];

async function runLab() {
  if (!params.query.trim()) return;
  loading.value = true;
  try {
    res.value = await api.ragLabSearch({
      query: params.query.trim(),
      top_k: params.top_k,
      rerank_top_n: params.rerank_top_n,
      alpha: params.alpha,
      brand: params.brand || undefined,
      use_rerank: params.use_rerank,
      generate_answer: params.generate_answer,
    });
  } catch (e: any) {
    ElMessage.error(e.message || "RAG 检索调试失败");
  } finally {
    loading.value = false;
  }
}

async function runEval() {
  evalLoading.value = true;
  try {
    evalResult.value = await api.ragLabEvaluate({
      top_k: evalParams.top_k,
      alpha: evalParams.alpha,
    });
  } catch (e: any) {
    ElMessage.error(e.message || "消融评测运行失败");
  } finally {
    evalLoading.value = false;
  }
}

const evalAccuracyChartOption = computed(() => {
  const rows = evalResult.value?.summary || [];
  if (!rows.length) return {};
  const k = evalResult.value?.top_k || 5;
  return {
    tooltip: { trigger: "axis" },
    legend: { top: 0 },
    grid: { left: 48, right: 20, top: 38, bottom: 38 },
    xAxis: {
      type: "category",
      data: ["纯向量", "纯BM25", "混合RRF", "混合+Rerank"],
      axisLabel: { fontSize: 12 },
    },
    yAxis: { type: "value", max: 100, name: "%" },
    series: [
      {
        name: "Hit@1 (%)",
        type: "bar",
        barMaxWidth: 24,
        itemStyle: { color: "#1d4ed8", borderRadius: [4, 4, 0, 0] },
        data: rows.map((r: any) => r.hit_at_1_pct),
      },
      {
        name: `Hit@${k} (%)`,
        type: "bar",
        barMaxWidth: 24,
        itemStyle: { color: "#059669", borderRadius: [4, 4, 0, 0] },
        data: rows.map((r: any) => r.hit_at_k_pct),
      },
      {
        name: "MRR×100",
        type: "bar",
        barMaxWidth: 24,
        itemStyle: { color: "#d97706", borderRadius: [4, 4, 0, 0] },
        data: rows.map((r: any) => Number((r.mrr * 100).toFixed(1))),
      },
    ],
  };
});

const evalLatencyChartOption = computed(() => {
  const rows = evalResult.value?.summary || [];
  if (!rows.length) return {};
  return {
    tooltip: { trigger: "axis" },
    grid: { left: 56, right: 20, top: 38, bottom: 38 },
    xAxis: {
      type: "category",
      data: ["纯向量", "纯BM25", "混合RRF", "混合+Rerank"],
      axisLabel: { fontSize: 12 },
    },
    yAxis: { type: "value", name: "ms" },
    series: [
      {
        type: "bar",
        barMaxWidth: 38,
        data: rows.map((r: any, idx: number) => ({
          value: r.avg_latency_ms,
          itemStyle: {
            color: ["#64748b", "#059669", "#0284c7", "#1d4ed8"][idx % 4],
            borderRadius: [6, 6, 0, 0],
          },
        })),
        label: { show: true, position: "top", formatter: "{c}ms" },
      },
    ],
  };
});

const rerankChartOption = computed(() => {
  const rows = res.value?.rerank_results || [];
  if (!rows.length) return {};
  return {
    tooltip: { trigger: "axis" },
    grid: { left: 150, right: 32, top: 10, bottom: 24 },
    xAxis: { type: "value", max: 1 },
    yAxis: {
      type: "category",
      inverse: true,
      data: rows.map((r: any) => `#${r.rank_after_rerank} ${(r.metadata?.source || "").slice(0, 12)} p.${r.metadata?.page}`),
      axisLabel: { fontSize: 11 },
    },
    series: [
      {
        type: "bar",
        barMaxWidth: 22,
        itemStyle: { color: "#1d4ed8", borderRadius: [0, 6, 6, 0] },
        label: { show: true, position: "right", formatter: (p: any) => Number(p.value).toFixed(4) },
        data: rows.map((r: any) => r.rerank_score ?? r.hybrid_rrf_score ?? 0),
      },
    ],
  };
});

onMounted(() => {
  // 默认先做一次纯检索展示（不消耗 LLM token，点按钮时可带回答）
  const prev = params.generate_answer;
  params.generate_answer = false;
  runLab().finally(() => {
    params.generate_answer = prev;
  });
});
</script>

<style scoped>
.lab-controls {
  padding: 18px 20px;
  margin-bottom: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.lc-query-row {
  display: flex;
  gap: 10px;
}
.lc-quick {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12.5px;
  color: var(--am-ink-muted);
}
.q-chip {
  border: 1px solid var(--am-border);
  background: var(--am-bg);
  color: var(--am-ink-secondary);
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 999px;
  cursor: pointer;
}
.q-chip:hover {
  border-color: var(--am-primary);
  color: var(--am-primary);
}
.lc-params-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr) 1.5fr;
  gap: 16px;
  align-items: center;
  font-size: 12.5px;
  color: var(--am-ink-secondary);
}
.lc-filters {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.lab-results {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.pipeline-bar {
  padding: 16px 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  overflow-x: auto;
}
.pb-step {
  flex: 1;
  min-width: 145px;
  background: var(--am-bg);
  border: 1px solid var(--am-border);
  border-radius: 10px;
  padding: 10px 12px;
}
.pb-name {
  font-size: 12px;
  font-weight: 650;
  color: var(--am-ink-secondary);
}
.pb-val {
  font-size: 18px;
  font-weight: 750;
  color: var(--am-primary);
  margin: 2px 0;
}
.pb-sub {
  font-size: 11px;
  color: var(--am-ink-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.pb-arrow {
  color: var(--am-ink-muted);
  font-weight: 700;
}
.two-col {
  display: grid;
  grid-template-columns: 1fr 1.2fr;
  gap: 16px;
}
.box {
  padding: 16px 18px;
}
.box-title {
  font-size: 14.5px;
  font-weight: 700;
  margin-bottom: 12px;
}
.prep-grid {
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-size: 13px;
  line-height: 1.6;
}
.tok-tag {
  display: inline-block;
  margin: 2px 4px 2px 0;
  padding: 1px 7px;
  background: var(--am-primary-soft);
  color: var(--am-primary);
  border-radius: 5px;
  font-size: 12px;
}
.delta {
  font-size: 11.5px;
  font-weight: 700;
}
.delta.up { color: var(--am-success); }
.delta.down { color: var(--am-danger); }
.snippet {
  font-size: 12.5px;
  line-height: 1.55;
  max-height: 92px;
  overflow-y: auto;
  white-space: pre-wrap;
}
.hit-row {
  padding: 10px 12px;
  border: 1px solid var(--am-border);
  border-radius: 8px;
  margin-bottom: 8px;
}
.hit-head {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
  margin-bottom: 6px;
}
.hit-text {
  font-size: 12.5px;
  color: var(--am-ink-secondary);
  white-space: pre-wrap;
  line-height: 1.55;
}
.ctx-pre {
  white-space: pre-wrap;
  background: #f8fafc;
  border: 1px solid var(--am-border);
  border-radius: 8px;
  padding: 14px;
  font-size: 12.5px;
  line-height: 1.65;
  max-height: 460px;
  overflow-y: auto;
}
.answer-box {
  border-color: #bfdbfe;
  background: #f8fbff;
}
.eval-controls {
  padding: 16px 20px;
  margin-bottom: 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}
.ec-title {
  font-size: 14.5px;
  font-weight: 700;
  color: var(--am-ink);
}
.ec-desc {
  font-size: 12.5px;
  color: var(--am-ink-muted);
  margin-top: 4px;
}
.ec-right {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.ec-param {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: var(--am-ink-secondary);
}
.eval-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.eval-kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}
.eval-kpi {
  padding: 14px 16px;
}
.eval-kpi.highlight {
  border-color: #93c5fd;
  background: #f8fbff;
}
.ek-name {
  font-size: 12.5px;
  font-weight: 650;
  color: var(--am-ink-secondary);
}
.ek-main {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin: 8px 0;
}
.ek-val {
  font-size: 26px;
  font-weight: 800;
  color: var(--am-primary);
}
.ek-lbl {
  font-size: 11.5px;
  color: var(--am-ink-muted);
}
.ek-sub {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 11.5px;
  color: var(--am-ink-secondary);
}
@media (max-width: 1080px) {
  .lc-params-grid { grid-template-columns: 1fr 1fr; }
  .two-col { grid-template-columns: 1fr; }
  .eval-kpi-grid { grid-template-columns: repeat(2, 1fr); }
}
</style>
