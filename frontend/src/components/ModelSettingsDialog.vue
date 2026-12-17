<template>
  <el-dialog
    v-model="visible"
    title="模型与 API Key 配置"
    width="680px"
    top="5vh"
    :close-on-click-modal="false"
    @open="syncFormFromServer"
  >
    <div class="ms-wrap">
      <!-- 当前脱敏状态栏 -->
      <div class="ms-status-card" :class="cfg?.api_key_configured ? 'ok' : 'warn'">
        <div class="ms-status-left">
          <span class="ms-dot" :class="cfg?.api_key_configured ? 'ok' : 'warn'"></span>
          <div>
            <div class="ms-status-title">
              {{
                cfg?.api_key_configured
                  ? cfg?.is_local_provider
                    ? "已连接本地 Ollama（无需 API Key）"
                    : `API Key 已就绪（${cfg?.masked_key || "已脱敏"}）`
                  : "当前未配置 API Key · 请填写密钥或切换本地 Ollama"
              }}
            </div>
            <div class="ms-status-sub">
              配置来源：{{ cfg?.config_source || "—" }} · 后端绝不会向浏览器回传明文密钥
            </div>
          </div>
        </div>
      </div>

      <!-- 一键预设 -->
      <div class="ms-section">
        <div class="ms-sec-title">快速预设方案</div>
        <div class="ms-presets">
          <button
            v-for="p in presets"
            :key="p.id"
            type="button"
            class="ms-preset-btn"
            :class="{ active: isPresetActive(p) }"
            @click="applyPreset(p)"
          >
            <div class="ms-preset-name">{{ p.name }}</div>
            <div class="ms-preset-hint">{{ p.hint }}</div>
          </button>
        </div>
      </div>

      <!-- 表单配置 -->
      <el-form label-position="top" class="ms-form">
        <el-form-item label="API Key（留空表示保持后端当前已配置的密钥不变）">
          <el-input
            v-model="form.api_key"
            type="password"
            show-password
            clearable
            :placeholder="
              cfg?.api_key_configured && !cfg?.is_local_provider
                ? `已配置 ${cfg?.masked_key || ''}（如需更换请输入新密钥）`
                : '请输入 OpenAI 兼容 API Key（如 sk-...），本地 Ollama 可留空'
            "
          />
        </el-form-item>

        <el-form-item label="接口地址 Base URL">
          <el-input v-model="form.base_url" placeholder="https://api.siliconflow.cn/v1" />
        </el-form-item>

        <div class="ms-grid-2">
          <el-form-item label="常规快速模型（LLM_MODEL）">
            <el-input v-model="form.llm_model" placeholder="Qwen/Qwen3-30B-A3B-Instruct-2507" />
          </el-form-item>
          <el-form-item label="深度思考模型（THINKING_MODEL）">
            <el-input v-model="form.thinking_model" placeholder="Qwen/Qwen3-32B" />
          </el-form-item>
        </div>

        <div class="ms-grid-2">
          <el-form-item label="Embedding 向量模型">
            <el-input v-model="form.embedding_model" placeholder="BAAI/bge-m3" />
          </el-form-item>
          <el-form-item label="Rerank 重排模型（Ollama 可留空）">
            <el-input v-model="form.rerank_model" placeholder="BAAI/bge-reranker-v2-m3" />
          </el-form-item>
        </div>

        <div class="ms-switches">
          <el-checkbox v-model="form.deep_thinking_enabled">
            自动模式下，复杂问题使用推理模型
          </el-checkbox>
          <el-checkbox v-model="form.save_to_env">
            同时保存到 <code>AutoMind/.env</code>（下次重启自动生效）
          </el-checkbox>
        </div>
      </el-form>

      <!-- 连通性测试结果 -->
      <div v-if="testResult" class="ms-test-res" :class="testResult.ok ? 'ok' : 'fail'">
        <CheckCircle2 v-if="testResult.ok" :size="15" />
        <AlertCircle v-else :size="15" />
        <span>{{ testResult.message }}</span>
      </div>
    </div>

    <template #footer>
      <div class="ms-footer">
        <el-button :loading="testing" @click="runTest">
          <Wifi :size="14" style="margin-right: 5px" /> 测试连通性
        </el-button>
        <div class="ms-footer-right">
          <el-button @click="visible = false">取消</el-button>
          <el-button type="primary" :loading="saving" @click="saveConfig">
            <Check :size="14" style="margin-right: 4px" /> 应用配置
          </el-button>
        </div>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from "vue";
import { ElMessage } from "element-plus";
import { AlertCircle, Check, CheckCircle2, Wifi } from "lucide-vue-next";
import { api } from "@/api/client";
import { useAppStore } from "@/stores/appStore";

const store = useAppStore();

const visible = computed({
  get: () => store.modelSettingsOpen,
  set: (v: boolean) => {
    store.modelSettingsOpen = v;
  },
});

const cfg = computed(() => store.modelConfig);
const presets = computed(() => store.modelConfig?.presets || []);

const form = reactive({
  api_key: "",
  base_url: "https://api.siliconflow.cn/v1",
  llm_model: "Qwen/Qwen3-30B-A3B-Instruct-2507",
  thinking_model: "Qwen/Qwen3-32B",
  embedding_model: "BAAI/bge-m3",
  rerank_model: "BAAI/bge-reranker-v2-m3",
  deep_thinking_enabled: true,
  save_to_env: false,
});

const testing = ref(false);
const saving = ref(false);
const testResult = ref<any>(null);

async function syncFormFromServer() {
  testResult.value = null;
  await store.refreshModelConfig();
  const c = store.modelConfig;
  if (!c) return;
  form.api_key = "";
  form.base_url = c.base_url || "https://api.siliconflow.cn/v1";
  form.llm_model = c.llm_model || "Qwen/Qwen3-30B-A3B-Instruct-2507";
  form.thinking_model = c.thinking_model || "Qwen/Qwen3-32B";
  form.embedding_model = c.embedding_model || "BAAI/bge-m3";
  form.rerank_model = c.rerank_model ?? "BAAI/bge-reranker-v2-m3";
  form.deep_thinking_enabled = c.deep_thinking_enabled !== false;
  form.save_to_env = false;
}

function isPresetActive(p: any) {
  return form.base_url.trim() === p.base_url && form.thinking_model.trim() === p.thinking_model;
}

function applyPreset(p: any) {
  form.base_url = p.base_url;
  if (p.id === "glm_review") form.deep_thinking_enabled = true;
  form.llm_model = p.llm_model;
  form.thinking_model = p.thinking_model;
  form.embedding_model = p.embedding_model;
  form.rerank_model = p.rerank_model;
  testResult.value = null;
}

async function runTest() {
  testing.value = true;
  testResult.value = null;
  try {
    const modelToTest = form.deep_thinking_enabled ? form.thinking_model : form.llm_model;
    testResult.value = await api.testModelConfig({
      api_key: form.api_key || undefined,
      base_url: form.base_url,
      model: modelToTest,
    });
  } catch (e: any) {
    testResult.value = { ok: false, message: e.message || "测试请求失败" };
  } finally {
    testing.value = false;
  }
}

async function saveConfig() {
  saving.value = true;
  try {
    const updated = await api.updateModelConfig({
      api_key: form.api_key || undefined,
      base_url: form.base_url,
      llm_model: form.llm_model,
      thinking_model: form.thinking_model,
      embedding_model: form.embedding_model,
      rerank_model: form.rerank_model,
      deep_thinking_enabled: form.deep_thinking_enabled,
      save_to_env: form.save_to_env,
    });
    store.modelConfig = updated;
    ElMessage.success(
      form.save_to_env ? "模型配置已更新并写入 AutoMind/.env" : "临时模型配置已即时生效"
    );
    visible.value = false;
  } catch (e: any) {
    ElMessage.error(e.message || "保存配置失败");
  } finally {
    saving.value = false;
  }
}
</script>

<style scoped>
.ms-wrap {
  max-height: 72vh;
  overflow-y: auto;
  padding-right: 6px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.ms-status-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 14px;
  border-radius: 10px;
  border: 1px solid var(--am-border);
}
.ms-status-card.ok {
  background: var(--am-success-soft);
  border-color: rgba(16, 185, 129, 0.35);
}
.ms-status-card.warn {
  background: var(--am-warning-soft);
  border-color: rgba(245, 158, 11, 0.35);
}
.ms-status-left {
  display: flex;
  align-items: center;
  gap: 10px;
}
.ms-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  flex-shrink: 0;
}
.ms-dot.ok {
  background: #10b981;
}
.ms-dot.warn {
  background: #f59e0b;
}
.ms-status-title {
  font-size: 13px;
  font-weight: 650;
  color: var(--am-ink);
}
.ms-status-sub {
  font-size: 11.5px;
  color: var(--am-ink-muted);
  margin-top: 2px;
}
.ms-sec-title {
  font-size: 12.5px;
  font-weight: 650;
  color: var(--am-ink-secondary);
  margin-bottom: 7px;
}
.ms-presets {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}
.ms-preset-btn {
  text-align: left;
  padding: 9px 10px;
  border-radius: 9px;
  border: 1px solid var(--am-border);
  background: var(--am-surface-soft);
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}
.ms-preset-btn:hover {
  border-color: var(--am-primary);
  background: var(--am-primary-soft);
}
.ms-preset-btn.active {
  border-color: var(--am-primary);
  background: var(--am-primary-soft);
}
.ms-preset-name {
  font-size: 12px;
  font-weight: 650;
  color: var(--am-ink);
  line-height: 1.35;
}
.ms-preset-hint {
  font-size: 11px;
  color: var(--am-ink-muted);
  margin-top: 4px;
  line-height: 1.4;
}
.ms-form :deep(.el-form-item) {
  margin-bottom: 11px;
}
.ms-form :deep(.el-form-item__label) {
  font-size: 12.5px;
  font-weight: 600;
  padding-bottom: 3px;
  line-height: 1.3;
}
.ms-grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
.ms-switches {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-top: 4px;
}
.ms-test-res {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 9px 12px;
  border-radius: 8px;
  font-size: 12.5px;
  line-height: 1.45;
}
.ms-test-res.ok {
  background: #ecfdf5;
  color: #065f46;
  border: 1px solid #a7f3d0;
}
.ms-test-res.fail {
  background: #fef2f2;
  color: #991b1b;
  border: 1px solid #fecaca;
}
.ms-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
}
.ms-footer-right {
  display: flex;
  gap: 8px;
}
@media (max-width: 640px) {
  .ms-presets,
  .ms-grid-2 {
    grid-template-columns: 1fr;
  }
}
</style>
