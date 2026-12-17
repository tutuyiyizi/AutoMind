<template>
  <div class="chat-layout">
    <!-- 左侧历史会话栏 -->
    <aside class="chat-history">
      <div class="ch-head">
        <span>历史会话</span>
        <el-button size="small" type="primary" plain @click="newSession">
          <Plus :size="14" /> 新建
        </el-button>
      </div>
      <div class="ch-list">
        <div
          v-for="s in store.historyList"
          :key="s.session_id"
          class="ch-item"
          :class="{ active: s.session_id === currentSessionId }"
          @click="loadSession(s.session_id)"
        >
          <div class="ch-title">{{ s.title }}</div>
          <div class="ch-sub">
            <span class="tabular-nums">{{ s.message_count }} 条</span>
            <button class="ch-del" @click.stop="removeSession(s.session_id)" title="删除会话">
              <Trash2 :size="13" />
            </button>
          </div>
        </div>
        <div v-if="!store.historyList.length" class="ch-empty">暂无历史记录</div>
      </div>
    </aside>

    <!-- 主对话区 -->
    <section class="chat-main">
      <!-- 未配置 API Key 友好引导条 -->
      <div
        v-if="store.modelConfig && !store.modelConfig.api_key_configured"
        class="apikey-banner"
      >
        <div class="ab-left">
          <KeyRound :size="15" />
          <span>
            当前尚未配置模型 API Key，AI 智能体对话与知识库向量化暂不可用（车型浏览、对比与成本计算可正常使用）。
          </span>
        </div>
        <el-button size="small" type="warning" @click="store.modelSettingsOpen = true">
          立即配置 API Key
        </el-button>
      </div>

      <!-- 动态购车需求画像 + 导出报告条 -->
      <div v-if="messages.length" class="profile-strip">
        <div class="ps-top">
          <div class="ps-title">
            <SlidersHorizontal :size="14" />
            <span>AI 动态购车需求画像</span>
            <span v-if="requirementProfile?.turn_count" class="ps-turn tabular-nums">
              第 {{ requirementProfile.turn_count }} 轮多轮记忆同步
            </span>
          </div>
          <div class="ps-right">
            <button
              v-if="requirementProfile?.has_profile"
              class="ps-quick-btn"
              :disabled="isStreaming"
              @click="sendMessage('如果预算再降低2万元，其他条件不变，重新帮我筛选推荐。')"
            >
              预算降2万再筛
            </button>
            <button
              v-if="requirementProfile?.has_profile"
              class="ps-quick-btn"
              :disabled="isStreaming"
              @click="sendMessage('仅保留支持直流快充和L2级辅助驾驶的版本，重新评估推荐。')"
            >
              仅看快充+L2
            </button>
            <el-dropdown trigger="click" :disabled="isStreaming" @command="handleExportChat">
              <el-button size="small" plain :disabled="isStreaming">
                <FileDown :size="13" style="margin-right: 4px" /> 导出购车报告
              </el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="print">打印 / 另存 PDF 决策报告</el-dropdown-item>
                  <el-dropdown-item command="md">下载 Markdown 决策报告</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
        </div>
        <div v-if="requirementProfile?.fields?.length" class="ps-tags">
          <div
            v-for="f in requirementProfile.fields"
            :key="f.key"
            class="ps-tag"
            :class="{ changed: f.changed }"
          >
            <span class="ps-k">{{ f.label }}</span>
            <strong class="ps-v tabular-nums">{{ f.value }}</strong>
            <span v-if="f.changed && f.previous" class="ps-prev">
              原 {{ f.previous }} · 已更新
            </span>
          </div>
        </div>
        <div v-else class="ps-empty-hint">
          随着对话深入，系统将自动提取并跨轮保留你的预算、通勤里程、充电条件与配置偏好。
        </div>
      </div>

      <div
        ref="scrollRef"
        class="chat-messages"
        @scroll.passive="handleMessagesScroll"
        @wheel.passive="handleWheelScroll"
      >
        <div v-if="!messages.length" class="chat-welcome">
          <div class="cw-eyebrow">
            <Sparkles :size="13" />
            <span>AutoMind AI 购车顾问 · 真实数据库 × 官方手册 RAG</span>
          </div>
          <h2>今天想怎么选车？</h2>
          <p>可以聊用车场景、比较方案、查手册或算费用。追问时只需说出变化的条件。</p>
          <div class="cw-scenario-grid">
            <button
              v-for="card in scenarioCards"
              :key="card.title"
              type="button"
              class="cw-card"
              @click="sendMessage(card.prompt)"
            >
              <div class="cw-card-icon" :class="card.tone">
                <component :is="card.icon" :size="17" />
              </div>
              <div class="cw-card-body">
                <div class="cw-card-title">{{ card.title }}</div>
                <div class="cw-card-desc">{{ card.desc }}</div>
              </div>
            </button>
          </div>
        </div>

        <div v-for="(msg, idx) in messages" :key="idx" class="msg-row" :class="msg.role">
          <div class="msg-avatar">
            <User v-if="msg.role === 'user'" :size="16" />
            <Bot v-else :size="16" />
          </div>

          <div class="msg-body">
            <!-- 真实大模型深度思考 + 检索与工具执行过程面板（可展开） -->
            <div
              v-if="
                msg.role === 'assistant' &&
                (msg.thinking || msg.thought_steps?.length || msg.tool_calls?.length || msg.rag_traces?.length || msg.streaming)
              "
              class="trace-panel am-card"
            >
              <button class="trace-toggle" @click="msg.traceOpen = !msg.traceOpen">
                <div class="trace-toggle-left">
                  <Loader2 v-if="msg.streaming" :size="15" class="spin" />
                  <Brain v-else-if="msg.thinking" :size="15" class="think-icon" />
                  <CheckCircle2 v-else :size="15" class="ok-icon" />
                  <span class="trace-summary">
                    {{
                      msg.streaming
                        ? `${msg.liveStatus || "正在深度思考与规划检索..."}${msg.elapsedSec ? ` · ${msg.elapsedSec}s` : ""}`
                        : `${msg.thinking ? "深度思考与核验完成" : "本轮已完成"} · 调用 ${msg.tool_calls?.length || 0} 次工具${msg.latency_ms ? ` · ${(msg.latency_ms / 1000).toFixed(1)}s` : ""}`
                    }}
                  </span>
                </div>
                <ChevronDown :size="15" :class="{ rotated: msg.traceOpen }" />
              </button>

              <div
                v-if="
                  msg.traceOpen &&
                  (msg.thinking || msg.thought_steps?.length || msg.tool_calls?.length || msg.rag_traces?.length)
                "
                class="trace-body"
              >
                <!-- 大模型原生深度思考流（100% 真实 reasoning_content） -->
                <div v-if="msg.thinking" class="thinking-box">
                  <div class="thinking-head">
                    <Brain :size="13" />
                    <span>大模型深度思考过程（原生推理流）</span>
                    <span v-if="msg.model_used" class="thinking-model">{{ msg.model_used.split('/').pop() }}</span>
                  </div>
                  <div class="thinking-text">
                    {{ msg.thinking }}<span v-if="msg.streaming && !msg.content" class="thinking-cursor"></span>
                  </div>
                </div>

                <!-- 真实后端规划与观察时间线 -->
                <div v-if="msg.thought_steps?.length" class="thought-timeline">
                  <div v-for="(st, sIdx) in msg.thought_steps" :key="sIdx" class="tl-item">
                    <span class="tl-dot" :class="st.stage"></span>
                    <div class="tl-main">
                      <div class="tl-row">
                        <span class="tl-title">{{ st.title }}</span>
                        <span v-if="st.elapsed_ms" class="tl-ms tabular-nums">{{ (st.elapsed_ms / 1000).toFixed(1) }}s</span>
                      </div>
                      <div v-if="st.detail" class="tl-detail">{{ st.detail }}</div>
                    </div>
                  </div>
                </div>

                <!-- 工具调用入参与返回摘要 -->
                <div v-for="(tc, tIdx) in msg.tool_calls || []" :key="tIdx" class="tool-step">
                  <div class="ts-head">
                    <span class="ts-badge" :class="tc.status">{{ tc.name }}</span>
                    <span class="ts-label">{{ tc.label }}</span>
                    <span v-if="tc.elapsed_ms" class="ts-time tabular-nums">{{ tc.elapsed_ms }}ms</span>
                  </div>
                  <div class="ts-args">入参：<code>{{ JSON.stringify(tc.args) }}</code></div>
                  <div v-if="tc.summary" class="ts-out">结果：{{ tc.summary }}</div>
                </div>

                <!-- RAG 检索与 Rerank 实况 -->
                <div v-if="msg.rag_traces?.length" class="rag-mini-box">
                  <div class="rag-mini-title">RAG 检索与 Rerank 实况</div>
                  <div v-for="(rt, rIdx) in msg.rag_traces" :key="rIdx" class="rag-mini-row">
                    查询「{{ rt.query }}」→ 向量召回 {{ rt.vector_hits }} 条 / BM25 召回 {{ rt.bm25_hits }} 条 /
                    Rerank {{ rt.rerank_applied ? "已启用" : "未启用" }}
                    <span v-if="rt.timings?.total_ms" class="tabular-nums">({{ rt.timings.total_ms }}ms)</span>
                  </div>
                </div>
              </div>
            </div>

            <!-- 回答正文（思考/检索阶段尚未产出正文时不渲染空白占位框） -->
            <div v-if="msg.verification && !msg.streaming" class="verified-result">
              <CheckCircle2 v-if="!['unchecked','limited'].includes(msg.verification.review)" :size="14" />
              <template v-if="msg.verification.kind === 'qa'">
                <strong>{{ reviewLabels[msg.verification.review] }}</strong>
                <span v-if="msg.verification.evidence">工具结果 {{ msg.verification.evidence }} 项</span>
                <span v-if="msg.verification.sources">资料片段 {{ msg.verification.sources }} 条</span>
              </template>
              <template v-else>
                <strong>{{ msg.verification.review === 'passed' ? '已核对车型库' : msg.verification.review === 'regenerated' ? '重新选车后已核对' : '已按车型库重新生成' }}</strong>
                <span>{{ msg.verification.matched }} 个版本 · {{ msg.verification.series }} 个车系</span>
              </template>
              <span v-if="msg.model_used">{{ msg.model_used.split('/').pop() }}</span>
            </div>
            <div v-if="msg.role === 'user' || displayContent(msg.content)" class="msg-bubble" :class="msg.role">
              <MarkdownRenderer v-if="msg.role === 'assistant'" :content="displayContent(msg.content)" />
              <div v-else class="user-text">{{ msg.content }}</div>
            </div>

            <!-- AI 追问快捷点选引导条（支持一键重新打开点选弹框） -->
            <div
              v-if="msg.role === 'assistant' && !msg.streaming && msg.clarify_questions?.length"
              class="clarify-banner"
            >
              <div class="clb-left">
                <ListChecks :size="15" />
                <span>AI 追问了 {{ msg.clarify_questions.length }} 项购车条件，直接点选即可回复，无需手动输入</span>
              </div>
              <el-button
                size="small"
                type="primary"
                plain
                :disabled="isStreaming"
                @click="openClarifyDialog(msg.clarify_questions)"
              >
                打开快捷点选弹框
              </el-button>
            </div>

            <!-- 推荐车型卡片 -->
            <div v-if="msg.recommended_vehicles?.length" class="rec-vehicles">
              <div class="rec-head">相关车型 · 可加入对比或收藏</div>
              <div class="rec-grid">
                <VehicleCard
                  v-for="v in msg.recommended_vehicles"
                  :key="v.vehicle_id"
                  :vehicle="v"
                  compact
                  @detail="router.push({ path: '/vehicles', query: { detail: v.vehicle_id } })"
                />
              </div>
            </div>

            <!-- 引用来源条 -->
            <div v-if="msg.citations?.length" class="cite-bar">
              <span class="cite-label"><BookOpen :size="13" /> 参考资料来源（点击查看原文）：</span>
              <button
                v-for="c in msg.citations"
                :key="c.chunk_id"
                class="cite-pill"
                @click="openCitation(c)"
              >
                [{{ c.ref_index }}] {{ c.source }} · 第{{ c.page }}页
                <span v-if="c.rerank_score !== null && c.rerank_score !== undefined" class="tabular-nums">
                  ({{ Number(c.rerank_score).toFixed(3) }})
                </span>
              </button>
            </div>

            <!-- 消息操作条 -->
            <div v-if="msg.role === 'assistant' && !msg.streaming && msg.content" class="msg-actions">
              <button class="act-btn" @click="copyText(msg.content)">
                <Copy :size="13" /> 复制回答
              </button>
              <button
                v-if="idx === messages.length - 1"
                class="act-btn"
                @click="regenerateLast()"
              >
                <RefreshCw :size="13" /> 重新生成
              </button>
            </div>
          </div>
        </div>
      </div>

      <!-- 上翻历史消息后显示的浮动回到底部按钮 -->
      <button
        v-if="showScrollDownBtn && messages.length"
        type="button"
        class="scroll-bottom-btn"
        @click="jumpToBottom"
      >
        <ArrowDown :size="14" /> 回到底部
      </button>

      <!-- 底部输入区 -->
      <div class="chat-input-bar">
        <div class="input-box am-card">
          <el-input
            v-model="inputText"
            type="textarea"
            :autosize="{ minRows: 1, maxRows: 4 }"
            placeholder="输入你的购车需求，或在当前会话中追问（如“如果预算降低到12万呢？”）..."
            :disabled="isStreaming"
            @keydown.enter.exact.prevent="sendMessage()"
          />
          <el-dropdown trigger="click" placement="top" :disabled="isStreaming" @command="setMode">
            <button
              type="button"
              class="think-toggle-pill"
              :class="{ active: mode !== 'fast' }"
              :disabled="isStreaming"
              title="自动模式按任务复杂度选择模型，手动选择优先"
            >
              <Brain :size="14" />
              <span>{{ modes[mode] }}</span>
              <ArrowDown :size="12" />
            </button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item v-for="(label,key) in modes" :key="key" :command="key">
                  {{ mode === key ? '✓ ' : '' }}{{ label }}
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
          <el-button
            v-if="isStreaming"
            type="danger"
            plain
            @click="stopGeneration"
          >
            <Square :size="14" style="margin-right: 4px" /> 停止生成
          </el-button>
          <el-button
            v-else
            type="primary"
            :disabled="!inputText.trim()"
            @click="sendMessage()"
          >
            <Send :size="15" style="margin-right: 4px" /> 发送
          </el-button>
        </div>
      </div>
    </section>

    <!-- 原文溯源抽屉 -->
    <el-drawer v-model="citationDrawer" title="知识库原文溯源" size="460px">
      <div v-if="activeCitation" class="cite-drawer-body">
        <div class="cd-meta">
          <div><strong>文档来源：</strong>{{ activeCitation.source }}</div>
          <div><strong>原始页码：</strong>第 {{ activeCitation.page }} 页</div>
          <div><strong>关联车型：</strong>{{ activeCitation.brand || "通用" }} {{ activeCitation.model || "" }} {{ activeCitation.trim || "" }}</div>
          <div class="tabular-nums">
            <strong>检索得分：</strong>
            Rerank {{ activeCitation.rerank_score ?? "—" }} ·
            向量 {{ activeCitation.vector_score ?? "—" }} ·
            BM25 {{ activeCitation.bm25_score ?? "—" }}
          </div>
        </div>
        <div class="cd-content">{{ activeCitation.full_content || activeCitation.excerpt }}</div>
      </div>
    </el-drawer>

    <!-- AI 追问条件快捷点选弹框 -->
    <ClarifyOptionsDialog
      v-model="clarifyDialogOpen"
      :questions="activeClarifyQuestions"
      @submit="handleClarifySubmit"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import {
  ArrowDown,
  BookOpen,
  Bot,
  Brain,
  Calculator,
  CarFront,
  CheckCircle2,
  ChevronDown,
  Copy,
  FileDown,
  KeyRound,
  ListChecks,
  Loader2,
  Plus,
  RefreshCw,
  Scale,
  Send,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Square,
  Trash2,
  User,
} from "lucide-vue-next";
import { api } from "@/api/client";
import { useAppStore } from "@/stores/appStore";
import MarkdownRenderer from "@/components/MarkdownRenderer.vue";
import VehicleCard from "@/components/VehicleCard.vue";
import ClarifyOptionsDialog from "@/components/ClarifyOptionsDialog.vue";
import { exportChatDecisionReport } from "@/utils/reportExporter";
import { parseClarifyContent, stripClarifyJsonBlock, type ClarifyQuestion } from "@/utils/clarifyParser";

const route = useRoute();
const router = useRouter();
const store = useAppStore();

// 将当前活跃会话、消息列表与需求画像持久化在 Pinia 中，切换页面后返回自动保留原对话
const currentSessionId = computed<string | null>({
  get: () => store.activeChatSessionId,
  set: (v) => store.setActiveChatSessionId(v),
});
const messages = computed<any[]>({
  get: () => store.activeChatMessages,
  set: (v) => {
    store.activeChatMessages = v;
  },
});
const requirementProfile = computed<any>({
  get: () => store.activeChatProfile,
  set: (v) => {
    store.activeChatProfile = v;
  },
});

const clarifyDialogOpen = ref(false);
const activeClarifyQuestions = ref<ClarifyQuestion[]>([]);

function displayContent(raw: string): string {
  return stripClarifyJsonBlock(raw);
}

function openClarifyDialog(questions: ClarifyQuestion[]) {
  if (!questions?.length) return;
  activeClarifyQuestions.value = questions;
  clarifyDialogOpen.value = true;
}

function handleClarifySubmit(composedPrompt: string) {
  sendMessage(composedPrompt);
}
const inputText = ref("");
const reviewLabels: Record<string, string> = {
  reviewed: "回答已复核", regenerated: "已重新生成回答",
  limited: "仅列出可核实的信息", unchecked: "复核服务未返回有效结果"
};
const modes = { auto: "自动选模", fast: "快速模式", deep: "深度思考" } as const;
const mode = ref<keyof typeof modes>("auto");
function setMode(value: keyof typeof modes) {
  mode.value = value;
}
const deepThinking = computed(() => mode.value === "auto" ? undefined : mode.value === "deep");
const isStreaming = ref(false);
const scrollRef = ref<HTMLElement | null>(null);
const autoScrollEnabled = ref(true);
const showScrollDownBtn = ref(false);
let activeAbortController: AbortController | null = null;
let elapsedTimer: ReturnType<typeof setInterval> | null = null;

function stopGeneration() {
  if (activeAbortController) {
    activeAbortController.abort();
    activeAbortController = null;
  }
}

const citationDrawer = ref(false);
const activeCitation = ref<any>(null);

const scenarioCards = [
  {
    title: "家用通勤全能推荐",
    desc: "15万预算 · 日均60km · 有家充 · 大空间 + 五年成本精算",
    icon: CarFront,
    tone: "blue",
    prompt:
      "我预算15万元，每天上下班通勤60公里，家里有充电桩，偶尔跑高速，希望空间大一点，帮我推荐三款车，并计算五年用车成本。",
  },
  {
    title: "配置版本逐项核验",
    desc: "严格检索官方手册，核查直流快充、L2智驾与座椅通风",
    icon: ShieldCheck,
    tone: "emerald",
    prompt:
      "预算14万以内想买大空间新能源SUV，必须支持直流快充、L2辅助驾驶和前排座椅通风，宋PLUS DM-i 75KM豪华型和银河E5 440km启航版能满足吗？如果不满足请推荐替代车。",
  },
  {
    title: "用车费用精确计算",
    desc: "调用真实 Python 工具核算油费、电费与净持有成本",
    icon: Calculator,
    tone: "amber",
    prompt: "每年行驶20000公里，百公里油耗7升，油价8元，每年燃油费用是多少？",
  },
  {
    title: "理性边界冲突诊断",
    desc: "绝不编造参数，无匹配车型时如实说明并给出调整方案",
    icon: Scale,
    tone: "indigo",
    prompt: "预算5万元，购买一辆全新七座纯电SUV，续航超过800公里。",
  },
];

function handleWheelScroll(e: WheelEvent) {
  if (e.deltaY < 0) {
    autoScrollEnabled.value = false;
  }
}

function handleMessagesScroll() {
  const el = scrollRef.value;
  if (!el) return;
  const distFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
  if (distFromBottom > 72) {
    autoScrollEnabled.value = false;
    showScrollDownBtn.value = true;
  } else if (distFromBottom <= 36) {
    autoScrollEnabled.value = true;
    showScrollDownBtn.value = false;
  }
}

function scrollToBottom(force = false) {
  if (!force && !autoScrollEnabled.value) return;
  nextTick(() => {
    const el = scrollRef.value;
    if (!el) return;
    el.scrollTop = el.scrollHeight;
    if (force) {
      autoScrollEnabled.value = true;
      showScrollDownBtn.value = false;
    }
  });
}

function jumpToBottom() {
  const el = scrollRef.value;
  if (!el) return;
  autoScrollEnabled.value = true;
  showScrollDownBtn.value = false;
  el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
}

function openCitation(c: any) {
  activeCitation.value = c;
  citationDrawer.value = true;
}

async function copyText(text: string) {
  try {
    await navigator.clipboard.writeText(text);
    ElMessage.success("已复制到剪贴板");
  } catch {
    ElMessage.warning("复制失败，请手动选择");
  }
}

async function loadSession(sid: string) {
  currentSessionId.value = sid;
  try {
    const data = await api.getHistoryDetail(sid);
    messages.value = (data.messages || []).map((m: any) => {
      const parsed = m.role === "assistant" ? parseClarifyContent(m.content || "") : null;
      return {
        ...m,
        content: parsed ? parsed.displayContent : m.content,
        clarify_questions: parsed ? parsed.questions : [],
        traceOpen: false,
        streaming: false,
      };
    });
    requirementProfile.value = data.profile || null;
    scrollToBottom(true);
  } catch (e: any) {
    ElMessage.error(e.message || "加载会话失败");
  }
}

function newSession() {
  store.clearActiveChat();
  clarifyDialogOpen.value = false;
  activeClarifyQuestions.value = [];
  router.replace("/chat");
}

function handleExportChat(cmd: "print" | "md") {
  const firstUser = messages.value.find((m) => m.role === "user")?.content || "个人购车决策报告";
  try {
    exportChatDecisionReport({
      title: String(firstUser).slice(0, 36),
      profile: requirementProfile.value,
      messages: messages.value,
      format: cmd,
    });
    if (cmd === "md") ElMessage.success("购车决策 Markdown 报告已下载");
  } catch (e: any) {
    ElMessage.warning(e.message || "导出失败");
  }
}

async function removeSession(sid: string) {
  try {
    await api.deleteHistory(sid);
    await store.refreshHistory();
    if (currentSessionId.value === sid) newSession();
    ElMessage.success("会话已删除");
  } catch (e: any) {
    ElMessage.error(e.message || "删除失败");
  }
}

async function sendMessage(overrideText?: string) {
  const q = (overrideText ?? inputText.value).trim();
  if (!q || isStreaming.value) return;
  inputText.value = "";
  isStreaming.value = true;

  messages.value.push({ role: "user", content: q });
  const startAt = Date.now();
  const assistantMsg: any = reactive({
    role: "assistant",
    content: "",
    thinking: "",
    thought_steps: [],
    model_used: "",
    elapsedSec: "0.0",
    streaming: true,
    traceOpen: true,
    liveStatus: deepThinking.value ? "正在开启深度思考并解析购车需求..." : "正在识别购车需求...",
    tool_calls: [],
    rag_traces: [],
    citations: [],
    recommended_vehicles: [],
    latency_ms: 0,
  });
  messages.value.push(assistantMsg);
  scrollToBottom(true);

  if (elapsedTimer) clearInterval(elapsedTimer);
  elapsedTimer = setInterval(() => {
    assistantMsg.elapsedSec = ((Date.now() - startAt) / 1000).toFixed(1);
  }, 200);

  activeAbortController = new AbortController();
  try {
    await api.streamChat(
      q,
      currentSessionId.value,
      (ev) => {
        if (ev.type === "session") {
          currentSessionId.value = ev.session_id;
        } else if (ev.type === "profile") {
          requirementProfile.value = ev.profile;
        } else if (ev.type === "status") {
          assistantMsg.liveStatus = ev.message;
          if (ev.model) assistantMsg.model_used = ev.model;
        } else if (ev.type === "thinking") {
          assistantMsg.liveStatus = "正在深度思考与推理分析...";
          assistantMsg.thinking += ev.content || "";
          scrollToBottom();
        } else if (ev.type === "thought_step" && ev.step) {
          assistantMsg.thought_steps.push(ev.step);
          scrollToBottom();
        } else if (ev.type === "tool_start") {
          assistantMsg.liveStatus = ev.label || `正在调用 ${ev.name}`;
          assistantMsg.tool_calls.push({
            id: ev.id,
            name: ev.name,
            label: ev.label,
            args: ev.args,
            status: "running",
            summary: "",
            elapsed_ms: 0,
          });
          scrollToBottom();
        } else if (ev.type === "tool_end") {
          const target = assistantMsg.tool_calls.find((t: any) => t.id === ev.id);
          if (target) {
            target.status = "completed";
            target.summary = ev.summary;
            target.elapsed_ms = ev.elapsed_ms;
          }
          scrollToBottom();
        } else if (ev.type === "rag_trace") {
          assistantMsg.rag_traces.push(ev.trace);
          scrollToBottom();
        } else if (ev.type === "token") {
          assistantMsg.liveStatus = "正在生成推荐与分析结果...";
          assistantMsg.content += ev.content || "";
          scrollToBottom();
        } else if (ev.type === "done") {
          const rawAns = ev.answer || assistantMsg.content || "";
          const parsed = parseClarifyContent(rawAns);
          assistantMsg.verification = ev.verification;
          assistantMsg.content = parsed.displayContent;
          assistantMsg.clarify_questions = parsed.questions;
          if (ev.thinking) assistantMsg.thinking = ev.thinking;
          if (ev.thought_steps?.length) assistantMsg.thought_steps = ev.thought_steps;
          if (ev.model_used) assistantMsg.model_used = ev.model_used;
          assistantMsg.tool_calls = ev.tool_calls || assistantMsg.tool_calls;
          assistantMsg.rag_traces = ev.rag_traces || assistantMsg.rag_traces;
          assistantMsg.citations = ev.citations || [];
          assistantMsg.recommended_vehicles = ev.recommended_vehicles || [];
          assistantMsg.latency_ms = ev.latency_ms || 0;
          assistantMsg.streaming = false;
          if (ev.session_id) currentSessionId.value = ev.session_id;
          // 检测到 AI 追问多个购车条件时，自动弹出点选弹框供用户直接点击选择
          if (parsed.questions.length >= 2) {
            openClarifyDialog(parsed.questions);
          }
        } else if (ev.type === "error") {
          assistantMsg.content = ev.message || "发生未知错误";
          assistantMsg.streaming = false;
          ElMessage.error(ev.message || "对话请求失败");
          if (ev.code === "NO_API_KEY") {
            store.modelSettingsOpen = true;
          }
        }
      },
      activeAbortController.signal,
      { deepThinking: deepThinking.value }
    );
    await store.refreshHistory();
  } catch (e: any) {
    if (e?.name === "AbortError") {
      assistantMsg.content =
        (assistantMsg.content ? assistantMsg.content + "\n\n" : "") + "> 已手动停止生成。";
      assistantMsg.liveStatus = "已停止生成";
      ElMessage.info("已停止当前回答生成");
    } else {
      assistantMsg.content = `请求失败：${e.message || "请检查后端服务是否运行在 8000 端口"}`;
      ElMessage.error(e.message || "请求失败");
    }
    assistantMsg.streaming = false;
  } finally {
    if (elapsedTimer) {
      clearInterval(elapsedTimer);
      elapsedTimer = null;
    }
    activeAbortController = null;
    assistantMsg.streaming = false;
    isStreaming.value = false;
    scrollToBottom();
  }
}

function regenerateLast() {
  const lastUser = [...messages.value].reverse().find((m) => m.role === "user");
  if (lastUser) sendMessage(lastUser.content);
}

watch(
  () => route.query.new,
  () => {
    if (store.pendingPrompt) {
      const p = store.pendingPrompt;
      store.pendingPrompt = "";
      store.clearActiveChat();
      sendMessage(p);
    } else if (route.query.new) {
      newSession();
    }
  }
);

onMounted(async () => {
  await Promise.all([store.refreshHistory(), store.refreshModelConfig()]);
  const paramSid = route.params.sessionId as string | undefined;
  if (store.pendingPrompt) {
    const p = store.pendingPrompt;
    store.pendingPrompt = "";
    store.clearActiveChat();
    sendMessage(p);
  } else if (route.query.new) {
    // 仅当用户主动点击「新建选车对话」时才开启新对话
    newSession();
  } else if (paramSid) {
    if (paramSid !== store.activeChatSessionId || !store.activeChatMessages.length) {
      await loadSession(paramSid);
    } else {
      scrollToBottom(true);
    }
  } else if (store.activeChatMessages.length) {
    // 从其他页面切换回来时，完整保留当前对话记录
    scrollToBottom(true);
  } else if (store.activeChatSessionId) {
    // 浏览器刷新后自动恢复上次对话
    const exists = store.historyList.some((h: any) => h.session_id === store.activeChatSessionId);
    if (exists) {
      await loadSession(store.activeChatSessionId);
    } else {
      store.clearActiveChat();
    }
  }
});
</script>

<style scoped>
.verified-result {
  display:flex;
  align-items:center;
  flex-wrap:wrap;
  gap:8px;
  color:var(--am-primary);
  width: fit-content;
  background: var(--am-surface);
  padding: 6px 10px;
  border-radius: 8px;
  margin:4px 0 9px;
  font-size:12px;
}
.msg-bubble :deep(.am-markdown table) { display: table; }
.msg-bubble :deep(.am-markdown td) { white-space: normal; }
.verified-result span { color:var(--am-ink-secondary); padding-left:6px; }

.chat-layout {
  display: flex;
  height: calc(100vh - 56px);
  overflow: hidden;
}
.apikey-banner {
  flex-shrink: 0;
  background: #fffbeb;
  border-bottom: 1px solid #fde68a;
  padding: 9px 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-size: 12.5px;
  color: #92400e;
}
.ab-left {
  display: flex;
  align-items: center;
  gap: 7px;
}
.profile-strip {
  flex-shrink: 0;
  background: var(--am-surface);
  border-bottom: 1px solid var(--am-border);
  padding: 10px 20px;
}
.ps-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}
.ps-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 700;
  color: var(--am-ink);
}
.ps-turn {
  font-size: 11px;
  font-weight: 600;
  color: var(--am-primary);
  background: var(--am-primary-soft);
  padding: 2px 8px;
  border-radius: 999px;
}
.ps-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.ps-quick-btn {
  border: 1px solid var(--am-border-strong);
  background: var(--am-surface-soft);
  color: var(--am-ink-secondary);
  font-size: 11.5px;
  padding: 4px 10px;
  border-radius: 7px;
  cursor: pointer;
}
.ps-quick-btn:hover:not(:disabled) {
  border-color: var(--am-primary);
  color: var(--am-primary);
  background: var(--am-primary-soft);
}
.ps-quick-btn:disabled {
  opacity: 0.45;
  cursor: default;
}
.ps-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: 8px;
}
.ps-tag {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  background: var(--am-surface-soft);
  border: 1px solid var(--am-border);
  border-radius: 7px;
  padding: 3px 9px;
}
.ps-tag.changed {
  background: var(--am-primary-soft);
  border-color: rgba(59, 130, 246, 0.5);
}
.ps-k {
  color: var(--am-ink-muted);
  font-size: 11.5px;
}
.ps-v {
  color: var(--am-ink);
  font-weight: 650;
}
.ps-prev {
  font-size: 10.5px;
  font-weight: 600;
  color: #1d4ed8;
  background: #dbeafe;
  padding: 1px 6px;
  border-radius: 4px;
}
.ps-empty-hint {
  margin-top: 5px;
  font-size: 12px;
  color: var(--am-ink-muted);
}
.chat-history {
  width: 248px;
  flex-shrink: 0;
  background: var(--am-surface);
  border-right: 1px solid var(--am-border);
  display: flex;
  flex-direction: column;
}
.ch-head {
  padding: 14px 14px 10px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13.5px;
  font-weight: 650;
  border-bottom: 1px solid var(--am-border);
}
.ch-list {
  flex: 1;
  overflow-y: auto;
  padding: 10px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.ch-item {
  padding: 9px 10px;
  border-radius: 9px;
  border: 1px solid transparent;
  cursor: pointer;
}
.ch-item:hover {
  background: var(--am-bg);
}
.ch-item.active {
  background: var(--am-primary-soft);
  border-color: #bfdbfe;
}
.ch-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--am-ink);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.ch-sub {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
  color: var(--am-ink-muted);
  margin-top: 4px;
}
.ch-del {
  border: none;
  background: transparent;
  color: var(--am-ink-muted);
  cursor: pointer;
  padding: 2px;
}
.ch-del:hover {
  color: var(--am-danger);
}
.ch-empty {
  text-align: center;
  font-size: 12.5px;
  color: var(--am-ink-muted);
  margin-top: 24px;
}

.chat-main {
  position: relative;
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  background: transparent;
}
.scroll-bottom-btn {
  position: absolute;
  left: 50%;
  bottom: 92px;
  transform: translateX(-50%);
  z-index: 20;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 6px 14px;
  border-radius: 999px;
  border: 1px solid var(--am-border-strong);
  background: var(--am-surface-solid);
  color: var(--am-ink);
  font-size: 12px;
  font-weight: 600;
  box-shadow: var(--am-shadow-md);
  cursor: pointer;
}
.scroll-bottom-btn:hover {
  border-color: var(--am-primary);
  color: var(--am-primary);
}
.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 24px 28px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}
.chat-welcome {
  max-width: 780px;
  margin: 44px auto 0;
  text-align: center;
}
.cw-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--am-primary);
  background: var(--am-primary-soft);
  border: 1px solid #bfdbfe;
  padding: 4px 12px;
  border-radius: 999px;
  margin-bottom: 14px;
}
.chat-welcome h2 {
  margin: 0 0 8px;
  font-size: 28px;
  font-weight: 800;
  letter-spacing: -0.025em;
  color: var(--am-ink);
}
.chat-welcome p {
  margin: 0 auto 26px;
  max-width: 560px;
  color: var(--am-ink-muted);
  font-size: 14px;
  line-height: 1.65;
}
.cw-scenario-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  text-align: left;
}
.cw-card {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 15px 16px;
  border-radius: 14px;
  border: 1px solid var(--am-border);
  background: var(--am-surface);
  box-shadow: var(--am-shadow-xs);
  cursor: pointer;
  animation: amRiseIn 0.4s cubic-bezier(0.22, 1, 0.36, 1) both;
  transition: transform 0.2s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.2s ease, box-shadow 0.2s ease;
}
.cw-card:nth-child(2) { animation-delay: 0.06s; }
.cw-card:nth-child(3) { animation-delay: 0.12s; }
.cw-card:nth-child(4) { animation-delay: 0.18s; }
.cw-card:hover {
  transform: translateY(-3px);
  border-color: var(--am-primary);
  box-shadow: var(--am-shadow-sm), 0 0 0 1px var(--am-accent-glow);
}
.cw-card-icon {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.cw-card-icon.blue { background: var(--am-primary-soft); color: var(--am-primary); }
.cw-card-icon.emerald { background: var(--am-success-soft); color: var(--am-success); }
.cw-card-icon.amber { background: var(--am-warning-soft); color: var(--am-warning); }
.cw-card-icon.indigo { background: rgba(99, 102, 241, 0.16); color: #818cf8; }
.cw-card-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--am-ink);
  margin-bottom: 3px;
}
.cw-card-desc {
  font-size: 12px;
  color: var(--am-ink-muted);
  line-height: 1.5;
}

.msg-row {
  display: flex;
  gap: 12px;
  max-width: 980px;
  width: 100%;
  margin: 0 auto;
}
.msg-row.user {
  flex-direction: row-reverse;
}
.msg-avatar {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #0f172a;
  color: #fff;
}
.msg-row.user .msg-avatar {
  background: var(--am-primary);
}
.msg-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.msg-row.user .msg-body {
  align-items: flex-end;
}

.trace-panel {
  overflow: hidden;
}
.trace-toggle {
  width: 100%;
  border: none;
  background: var(--am-surface-soft);
  padding: 10px 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  cursor: pointer;
  font-size: 13px;
  font-weight: 600;
  color: var(--am-ink);
}
.trace-toggle-left {
  display: flex;
  align-items: center;
  gap: 8px;
}
.ok-icon {
  color: var(--am-success);
}
.think-icon {
  color: #4f46e5;
}
.spin {
  color: var(--am-primary);
  animation: spin 1s linear infinite;
}
@keyframes spin {
  to { transform: rotate(360deg); }
}
.rotated {
  transform: rotate(180deg);
}
.trace-body {
  padding: 12px 14px;
  border-top: 1px solid var(--am-border);
  display: flex;
  flex-direction: column;
  gap: 10px;
  background: var(--am-surface);
}
.thinking-box {
  background: var(--am-surface-soft);
  border: 1px solid var(--am-border);
  border-left: 3px solid #6366f1;
  border-radius: 8px;
  padding: 10px 12px;
}
.thinking-head {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 650;
  color: #6366f1;
  margin-bottom: 6px;
}
.thinking-model {
  margin-left: auto;
  font-size: 11px;
  font-weight: 500;
  color: var(--am-ink-secondary);
  background: rgba(99, 102, 241, 0.14);
  padding: 1px 7px;
  border-radius: 999px;
}
.thinking-text {
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--am-ink-secondary);
  white-space: pre-wrap;
  max-height: 220px;
  overflow-y: auto;
}
.thinking-cursor {
  display: inline-block;
  width: 6px;
  height: 13px;
  margin-left: 3px;
  vertical-align: -2px;
  background: #4f46e5;
  border-radius: 1px;
  animation: blink 0.9s steps(2, start) infinite;
}
@keyframes blink {
  to { opacity: 0; }
}
.thought-timeline {
  display: flex;
  flex-direction: column;
  gap: 7px;
  padding: 2px 4px;
}
.tl-item {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  font-size: 12px;
}
.tl-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  margin-top: 5px;
  flex-shrink: 0;
  background: #94a3b8;
}
.tl-dot.parse { background: #6366f1; }
.tl-dot.tool_plan { background: #2563eb; }
.tl-dot.tool_observe { background: #10b981; }
.tl-dot.synthesize { background: #0f172a; }
.tl-main {
  flex: 1;
  min-width: 0;
}
.tl-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.tl-title {
  font-weight: 600;
  color: var(--am-ink);
}
.tl-ms {
  font-size: 11px;
  color: var(--am-ink-muted);
}
.tl-detail {
  color: var(--am-ink-muted);
  margin-top: 1px;
  line-height: 1.45;
  word-break: break-word;
}
.think-toggle-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 6px 11px;
  border-radius: 8px;
  border: 1px solid var(--am-border-strong);
  background: var(--am-surface-soft);
  color: var(--am-ink-secondary);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
  transition: all 0.15s;
}
.think-toggle-pill:hover:not(:disabled) {
  border-color: #6366f1;
  color: #6366f1;
}
.think-toggle-pill.active {
  background: var(--am-primary-soft);
  border-color: var(--am-primary);
  color: var(--am-primary);
}
.think-toggle-pill:disabled {
  opacity: 0.5;
  cursor: default;
}
.tool-step {
  padding: 8px 10px;
  background: var(--am-bg);
  border-radius: 8px;
  border-left: 3px solid var(--am-primary);
  font-size: 12.5px;
}
.ts-head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.ts-badge {
  font-family: ui-monospace, monospace;
  font-size: 11.5px;
  font-weight: 600;
  padding: 2px 7px;
  border-radius: 5px;
  background: #dbeafe;
  color: #1e40af;
}
.ts-badge.running {
  background: #fef3c7;
  color: #92400e;
}
.ts-label {
  font-weight: 600;
  color: var(--am-ink);
}
.ts-time {
  margin-left: auto;
  font-size: 11.5px;
  color: var(--am-ink-muted);
}
.ts-args {
  margin-top: 4px;
  color: var(--am-ink-muted);
  word-break: break-all;
}
.ts-out {
  margin-top: 3px;
  color: var(--am-success);
  font-weight: 500;
}
.rag-mini-box {
  background: var(--am-success-soft);
  border: 1px solid rgba(16, 185, 129, 0.3);
  border-radius: 8px;
  padding: 8px 10px;
  font-size: 12px;
}
.rag-mini-title {
  font-weight: 650;
  color: var(--am-success);
  margin-bottom: 4px;
}

.msg-bubble {
  padding: 14px 18px;
  border-radius: 14px;
  background: var(--am-surface);
  border: 1px solid var(--am-border);
  box-shadow: var(--am-shadow-xs);
}
.msg-bubble.user {
  background: linear-gradient(135deg, #1e40af 0%, #2563eb 100%);
  color: #ffffff;
  border-color: transparent;
  box-shadow: 0 6px 18px rgba(29, 78, 216, 0.25);
  max-width: 78%;
}
.clarify-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 14px;
  border-radius: 10px;
  background: var(--am-primary-soft);
  border: 1px solid rgba(59, 130, 246, 0.35);
  font-size: 12.5px;
  color: var(--am-primary);
}
.clb-left {
  display: flex;
  align-items: center;
  gap: 7px;
  font-weight: 550;
}
.user-text {
  font-size: 14.5px;
  line-height: 1.6;
  white-space: pre-wrap;
}

.rec-vehicles {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.rec-head {
  font-size: 12.5px;
  font-weight: 650;
  color: var(--am-ink-secondary);
}
.rec-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
  gap: 12px;
}

.cite-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}
.cite-label {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--am-ink-muted);
}
.cite-pill {
  border: 1px solid var(--am-border-strong);
  background: var(--am-surface-solid);
  color: var(--am-primary);
  font-size: 12px;
  padding: 3px 9px;
  border-radius: 999px;
  cursor: pointer;
}
.cite-pill:hover {
  background: var(--am-primary-soft);
}

.msg-actions {
  display: flex;
  gap: 8px;
}
.act-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: none;
  background: transparent;
  color: var(--am-ink-muted);
  font-size: 12px;
  cursor: pointer;
  padding: 3px 6px;
  border-radius: 6px;
}
.act-btn:hover {
  background: var(--am-surface-muted);
  color: var(--am-ink);
}

.chat-input-bar {
  padding: 12px 28px 20px;
  background: transparent;
}
.input-box {
  max-width: 980px;
  margin: 0 auto;
  padding: 10px 14px;
  border-radius: 18px;
  border: 1px solid var(--am-border-strong);
  background: var(--am-surface-solid);
  box-shadow: var(--am-shadow-md);
  display: flex;
  align-items: flex-end;
  gap: 10px;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}
.input-box:focus-within {
  border-color: #60a5fa;
  box-shadow: 0 12px 32px rgba(29, 78, 216, 0.13), 0 0 0 3px rgba(59, 130, 246, 0.14);
}
.input-box :deep(.el-textarea__inner) {
  border: none;
  box-shadow: none;
  background: transparent;
  font-size: 14.5px;
}

.cd-meta {
  display: flex;
  flex-direction: column;
  gap: 6px;
  background: var(--am-bg);
  padding: 12px;
  border-radius: 10px;
  font-size: 13px;
  margin-bottom: 14px;
}
.cd-content {
  white-space: pre-wrap;
  line-height: 1.75;
  font-size: 13.5px;
  color: var(--am-ink);
}

@media (max-width: 960px) {
  .chat-history {
    display: none;
  }
}
</style>
