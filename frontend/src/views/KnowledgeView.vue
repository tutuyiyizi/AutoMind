<template>
  <div class="am-page">
    <div class="am-page-header">
      <div>
        <h1 class="am-page-title">汽车知识库管理中心</h1>
        <p class="am-page-subtitle">
          完整实现文档加载、清洗、表格感知切分参数配置、切分预览、手动向量化进度反馈与 ChromaDB 增量索引更新
        </p>
      </div>
      <div style="display: flex; gap: 8px">
        <el-button @click="refreshAll"><RefreshCw :size="14" style="margin-right: 5px" /> 刷新状态</el-button>
        <el-button type="primary" @click="triggerAllPending">
          <Play :size="14" style="margin-right: 5px" /> 增量更新索引
        </el-button>
      </div>
    </div>

    <div
      v-if="store.modelConfig && !store.modelConfig.api_key_configured"
      style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 14px;margin-bottom:14px;border-radius:10px;background:#fffbeb;border:1px solid #fde68a;color:#92400e;font-size:13px;"
    >
      <span>当前尚未配置模型 API Key，新建文档向量化需要有效的 Embedding 接口（已有 582 条本地向量仍可正常检索）。</span>
      <el-button size="small" type="warning" @click="store.modelSettingsOpen = true">立即配置 API Key</el-button>
    </div>

    <!-- 知识库统计概览 -->
    <section class="kb-stats" v-if="status">
      <div class="am-card kbs-card">
        <div class="kbs-lbl">已导入文档总数</div>
        <div class="kbs-val tabular-nums">{{ status.document_count }}</div>
        <div class="kbs-sub">已完成向量化 {{ status.indexed_document_count }} 份</div>
      </div>
      <div class="am-card kbs-card">
        <div class="kbs-lbl">已收录真实车型版本</div>
        <div class="kbs-val tabular-nums">{{ status.vehicle_count }}</div>
        <div class="kbs-sub">覆盖 {{ status.brand_count }} 个汽车品牌</div>
      </div>
      <div class="am-card kbs-card">
        <div class="kbs-lbl">ChromaDB 持久化向量数</div>
        <div class="kbs-val tabular-nums" style="color: var(--am-primary)">{{ status.vector_count }}</div>
        <div class="kbs-sub">SQLite 分块记录 {{ status.chunk_count }} 条</div>
      </div>
      <div class="am-card kbs-card">
        <div class="kbs-lbl">知识库运行状态</div>
        <div class="kbs-val">
          <el-tag :type="status.status === 'healthy' ? 'success' : 'warning'" size="large">
            {{ status.status === "healthy" ? "正常运行" : status.status }}
          </el-tag>
        </div>
        <div class="kbs-sub tabular-nums">更新：{{ status.last_updated }}</div>
      </div>
    </section>

    <!-- 上传与导入区 -->
    <section class="upload-grid">
      <div class="am-card upload-card">
        <div class="uc-title"><UploadCloud :size="16" /> 上传汽车技术文档（PDF / MD / TXT / CSV / Excel / SQLite）</div>
        <div class="uc-params">
          <el-input v-model="uploadMeta.brand" size="small" placeholder="品牌（可选自动识别）" />
          <el-input v-model="uploadMeta.model" size="small" placeholder="车型（可选自动识别）" />
          <el-select v-model="uploadMeta.split_strategy" size="small">
            <el-option label="表格感知切分 (table_aware)" value="table_aware" />
            <el-option label="递归字符切分 (recursive)" value="recursive" />
            <el-option label="Markdown标题切分" value="markdown_header" />
            <el-option label="按句切分 (sentence)" value="sentence" />
          </el-select>
          <el-input-number v-model="uploadMeta.chunk_size" size="small" :min="150" :max="1500" :step="50" />
          <el-input-number v-model="uploadMeta.chunk_overlap" size="small" :min="0" :max="300" :step="20" />
          <el-checkbox v-model="uploadMeta.auto_index">上传后自动向量化</el-checkbox>
        </div>
        <el-upload
          drag
          :show-file-list="false"
          :http-request="handleDocUpload"
          accept=".pdf,.md,.markdown,.txt,.csv,.xlsx,.xls,.db,.sqlite"
        >
          <div class="drop-inner">
            <UploadCloud :size="28" style="color: var(--am-primary)" />
            <div class="drop-text">将汽车说明书、配置表或手册拖拽至此，或 <em>点击选择文件</em></div>
            <div class="drop-hint">支持 SHA-256 重复文档自动检测、去页眉清洗、保留表格结构与页码元信息</div>
          </div>
        </el-upload>
      </div>

      <div class="am-card upload-card">
        <div class="uc-title"><Database :size="16" /> 外部结构化车型数据库导入（CSV / JSON / SQLite）</div>
        <p class="uc-desc">
          将外部整理的汽车结构化参数表批量导入 SQLite 车型库，可勾选「独立测试数据集」与真实数据库严格隔离。
        </p>
        <div style="margin-bottom: 12px">
          <el-checkbox v-model="importAsTest">标记为独立测试数据集（is_test_data=1）</el-checkbox>
        </div>
        <el-upload
          drag
          :show-file-list="false"
          :http-request="handleDbImport"
          accept=".csv,.json,.db,.sqlite"
        >
          <div class="drop-inner">
            <Database :size="28" style="color: var(--am-success)" />
            <div class="drop-text">拖拽车型 CSV / JSON / SQLite 文件至此导入结构化库</div>
            <div class="drop-hint">需包含 vehicle_id, brand, series, trim, year, msrp_wan 等字段</div>
          </div>
        </el-upload>
      </div>
    </section>

    <!-- 文档管理列表 -->
    <section class="am-card table-wrap">
      <div class="tw-head">
        <span>已导入文档列表（共 {{ documents.length }} 份）</span>
      </div>
      <el-table :data="documents" stripe v-loading="loading">
        <el-table-column prop="filename" label="文档名称与来源" min-width="260">
          <template #default="{ row }">
            <div class="doc-name">{{ row.filename }}</div>
            <div class="doc-meta">
              <el-tag size="small" type="info">{{ row.file_type.toUpperCase() }}</el-tag>
              <span>{{ row.category }}</span>
              <span v-if="row.brand">· {{ row.brand }}</span>
              <span v-if="row.year">· {{ row.year }}款</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="页数 / 片段" width="115">
          <template #default="{ row }">
            <span class="tabular-nums">{{ row.page_count }}页 / {{ row.chunk_count }}块</span>
          </template>
        </el-table-column>
        <el-table-column label="切分参数" width="175">
          <template #default="{ row }">
            <div class="tabular-nums" style="font-size: 12px">
              {{ row.split_strategy }}<br />
              Size {{ row.chunk_size }} / Overlap {{ row.chunk_overlap }}
            </div>
          </template>
        </el-table-column>
        <el-table-column label="向量化进度与状态" width="190">
          <template #default="{ row }">
            <div style="display: flex; flex-direction: column; gap: 4px">
              <el-progress
                :percentage="row.progress"
                :status="row.status === 'indexed' ? 'success' : row.status === 'failed' ? 'exception' : undefined"
                :stroke-width="8"
              />
              <span style="font-size: 11.5px; color: var(--am-ink-muted)">
                状态：{{ statusText(row.status) }}
              </span>
              <span v-if="row.error_message" style="font-size: 11px; color: var(--am-danger)">
                {{ row.error_message }}
              </span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="245" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openPreview(row)">原文/清洗</el-button>
            <el-button link type="primary" @click="openChunkConfig(row)">切分调参</el-button>
            <el-button link type="success" @click="indexOne(row)">
              {{ row.status === "failed" ? "重试" : "向量化" }}
            </el-button>
            <el-popconfirm title="确认同步删除该文档及其向量片段？" @confirm="removeDoc(row.doc_id)">
              <template #reference>
                <el-button link type="danger">删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </section>

    <!-- 原文与清洗对比抽屉 -->
    <el-drawer v-model="previewDrawer" title="文档原文与清洗结果预览" size="680px">
      <div v-if="previewData">
        <div class="clean-stats tabular-nums">
          <span>页数：{{ previewData.cleaning_stats?.page_count }}</span>
          <span>清洗前：{{ previewData.cleaning_stats?.raw_chars }} 字符</span>
          <span>清洗后：{{ previewData.cleaning_stats?.cleaned_chars }} 字符</span>
          <span>去页眉页脚：{{ previewData.cleaning_stats?.removed_header_footer_lines }} 行</span>
          <span>单位规范化：{{ previewData.cleaning_stats?.unit_normalizations }} 处</span>
        </div>
        <el-tabs>
          <el-tab-pane label="清洗后预览">
            <pre class="code-preview">{{ previewData.cleaned_preview }}</pre>
          </el-tab-pane>
          <el-tab-pane label="原始提取文本">
            <pre class="code-preview">{{ previewData.raw_preview }}</pre>
          </el-tab-pane>
          <el-tab-pane :label="`已存片段 (${previewData.chunks?.length || 0})`">
            <div v-for="c in previewData.chunks" :key="c.chunk_id" class="chunk-card">
              <div class="cc-head tabular-nums">
                <strong>#{{ c.chunk_index }}</strong> · 第 {{ c.page }} 页 · {{ c.char_count }} 字
                <span class="cc-meta">{{ c.metadata?.brand }} {{ c.metadata?.model }}</span>
              </div>
              <pre class="cc-body">{{ c.content }}</pre>
            </div>
          </el-tab-pane>
        </el-tabs>
      </div>
    </el-drawer>

    <!-- 切分参数配置与预览抽屉 -->
    <el-drawer v-model="chunkDrawer" title="文档切分参数配置与结果预览" size="680px">
      <div v-if="activeDoc">
        <div class="chunk-form">
          <div>
            <label>Chunk Size（片段长度）</label>
            <el-input-number v-model="chunkForm.chunk_size" :min="150" :max="1600" :step="50" />
          </div>
          <div>
            <label>Chunk Overlap（重叠长度）</label>
            <el-input-number v-model="chunkForm.chunk_overlap" :min="0" :max="400" :step="20" />
          </div>
          <div>
            <label>切分策略</label>
            <el-select v-model="chunkForm.split_strategy">
              <el-option label="表格感知切分 (table_aware)" value="table_aware" />
              <el-option label="递归字符切分 (recursive)" value="recursive" />
              <el-option label="Markdown标题切分" value="markdown_header" />
              <el-option label="按句切分 (sentence)" value="sentence" />
            </el-select>
          </div>
        </div>
        <div style="display: flex; gap: 10px; margin: 12px 0 16px">
          <el-button @click="runChunkPreview(false)" :loading="chunkLoading">预览切分结果</el-button>
          <el-button type="primary" @click="runChunkPreview(true)" :loading="chunkLoading">
            应用切分并重新向量化
          </el-button>
        </div>

        <div v-if="chunkPreviewRes">
          <div style="font-size: 13px; margin-bottom: 10px; color: var(--am-ink-secondary)">
            共生成 <strong class="tabular-nums">{{ chunkPreviewRes.total_chunks }}</strong> 个文本片段（展示前 80 条）：
          </div>
          <div v-for="c in chunkPreviewRes.chunks" :key="c.chunk_id" class="chunk-card">
            <div class="cc-head tabular-nums">
              <strong>#{{ c.chunk_index }}</strong> · 第 {{ c.page }} 页 · {{ c.char_count }} 字
            </div>
            <pre class="cc-body">{{ c.content }}</pre>
          </div>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { ElMessage } from "element-plus";
import { Database, Play, RefreshCw, UploadCloud } from "lucide-vue-next";
import { api } from "@/api/client";
import { useAppStore } from "@/stores/appStore";

const store = useAppStore();
const loading = ref(false);
const status = ref<any>(null);
const documents = ref<any[]>([]);

const uploadMeta = reactive({
  brand: "",
  model: "",
  split_strategy: "table_aware",
  chunk_size: 500,
  chunk_overlap: 80,
  auto_index: true,
});
const importAsTest = ref(false);

const previewDrawer = ref(false);
const previewData = ref<any>(null);

const chunkDrawer = ref(false);
const activeDoc = ref<any>(null);
const chunkLoading = ref(false);
const chunkPreviewRes = ref<any>(null);
const chunkForm = reactive({
  chunk_size: 500,
  chunk_overlap: 80,
  split_strategy: "table_aware",
});

let pollTimer: any = null;

function statusText(st: string) {
  const map: Record<string, string> = {
    uploaded: "已上传",
    cleaned: "已清洗",
    chunked: "待向量化",
    indexing: "向量化中...",
    indexed: "已完成索引",
    failed: "失败",
  };
  return map[st] || st;
}

async function refreshAll() {
  loading.value = true;
  try {
    const [st, docs] = await Promise.all([api.getKbStatus(), api.getDocuments()]);
    status.value = st;
    documents.value = docs || [];
    store.kbStatus = st;
    const hasRunning = documents.value.some((d) => d.status === "indexing");
    if (hasRunning && !pollTimer) {
      pollTimer = setInterval(refreshAll, 2000);
    } else if (!hasRunning && pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
  } finally {
    loading.value = false;
  }
}

async function handleDocUpload(opts: any) {
  const fd = new FormData();
  fd.append("file", opts.file);
  if (uploadMeta.brand) fd.append("brand", uploadMeta.brand);
  if (uploadMeta.model) fd.append("model", uploadMeta.model);
  fd.append("split_strategy", uploadMeta.split_strategy);
  fd.append("chunk_size", String(uploadMeta.chunk_size));
  fd.append("chunk_overlap", String(uploadMeta.chunk_overlap));
  fd.append("auto_index", String(uploadMeta.auto_index));
  try {
    const rec = await api.uploadDocument(fd);
    if (rec.duplicate) {
      ElMessage.warning("检测到重复文档（SHA-256 哈希一致），已跳过重复导入");
    } else {
      ElMessage.success(
        uploadMeta.auto_index ? "上传并清洗成功，已启动后台向量化..." : "上传并切分成功，可点击「切分调参」或「向量化」"
      );
    }
    await refreshAll();
  } catch (e: any) {
    ElMessage.error(e.message || "上传失败");
  }
}

async function handleDbImport(opts: any) {
  const fd = new FormData();
  fd.append("file", opts.file);
  fd.append("is_test_data", String(importAsTest.value));
  try {
    const res = await api.importVehiclesDb(fd);
    ElMessage.success(`成功导入 ${res.imported} 条车型记录（跳过 ${res.skipped} 条）`);
    await refreshAll();
  } catch (e: any) {
    ElMessage.error(e.message || "外部数据导入失败");
  }
}

async function openPreview(row: any) {
  previewData.value = await api.getDocumentPreview(row.doc_id);
  previewDrawer.value = true;
}

function openChunkConfig(row: any) {
  activeDoc.value = row;
  chunkForm.chunk_size = row.chunk_size || 500;
  chunkForm.chunk_overlap = row.chunk_overlap || 80;
  chunkForm.split_strategy = row.split_strategy || "table_aware";
  chunkPreviewRes.value = null;
  chunkDrawer.value = true;
  runChunkPreview(false);
}

async function runChunkPreview(apply: boolean) {
  if (!activeDoc.value) return;
  chunkLoading.value = true;
  try {
    chunkPreviewRes.value = await api.chunkPreview(activeDoc.value.doc_id, {
      ...chunkForm,
      apply_changes: apply,
    });
    if (apply) {
      await api.triggerIndex(activeDoc.value.doc_id, false);
      ElMessage.success("新切分参数已应用，后台向量化已启动");
      await refreshAll();
    }
  } catch (e: any) {
    ElMessage.error(e.message || "切分预览失败");
  } finally {
    chunkLoading.value = false;
  }
}

async function indexOne(row: any) {
  try {
    await api.triggerIndex(row.doc_id, false);
    ElMessage.success("已启动文档向量化");
    await refreshAll();
  } catch (e: any) {
    ElMessage.error(e.message || "向量化触发失败");
  }
}

async function triggerAllPending() {
  try {
    const res = await api.triggerIndex(undefined, false);
    ElMessage.success(`已触发 ${res.doc_ids?.length || 0} 份待索引文档更新`);
    await refreshAll();
  } catch (e: any) {
    ElMessage.error(e.message || "索引更新失败");
  }
}

async function removeDoc(docId: string) {
  try {
    await api.deleteDocument(docId);
    ElMessage.success("文档及对应向量已同步删除");
    await refreshAll();
  } catch (e: any) {
    ElMessage.error(e.message || "删除失败");
  }
}

onMounted(refreshAll);
onBeforeUnmount(() => {
  if (pollTimer) clearInterval(pollTimer);
});
</script>

<style scoped>
.kb-stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 18px;
}
.kbs-card {
  padding: 16px 18px;
}
.kbs-lbl {
  font-size: 12.5px;
  color: var(--am-ink-muted);
}
.kbs-val {
  font-size: 26px;
  font-weight: 750;
  margin: 6px 0 4px;
}
.kbs-sub {
  font-size: 12px;
  color: var(--am-ink-secondary);
}

.upload-grid {
  display: grid;
  grid-template-columns: 1.45fr 1fr;
  gap: 16px;
  margin-bottom: 18px;
}
.upload-card {
  padding: 18px;
}
.uc-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14.5px;
  font-weight: 700;
  margin-bottom: 12px;
}
.uc-desc {
  margin: 0 0 10px;
  font-size: 12.5px;
  color: var(--am-ink-secondary);
  line-height: 1.6;
}
.uc-params {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  margin-bottom: 12px;
  align-items: center;
}
.drop-inner {
  padding: 14px 8px;
}
.drop-text {
  margin-top: 8px;
  font-size: 13.5px;
  color: var(--am-ink);
}
.drop-text em {
  color: var(--am-primary);
  font-style: normal;
  font-weight: 600;
}
.drop-hint {
  margin-top: 4px;
  font-size: 12px;
  color: var(--am-ink-muted);
}

.table-wrap {
  padding: 16px;
}
.tw-head {
  font-size: 14.5px;
  font-weight: 700;
  margin-bottom: 12px;
}
.doc-name {
  font-weight: 650;
  color: var(--am-ink);
  word-break: break-all;
}
.doc-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--am-ink-muted);
  margin-top: 3px;
}
.clean-stats {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  background: var(--am-bg);
  padding: 10px 12px;
  border-radius: 8px;
  font-size: 12.5px;
  margin-bottom: 12px;
}
.code-preview {
  white-space: pre-wrap;
  background: #f8fafc;
  border: 1px solid var(--am-border);
  border-radius: 8px;
  padding: 12px;
  font-size: 12.5px;
  line-height: 1.65;
  max-height: 62vh;
  overflow-y: auto;
}
.chunk-form {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}
.chunk-form > div:last-child {
  grid-column: 1 / -1;
}
.chunk-form :deep(.el-select),
.chunk-form :deep(.el-input-number) {
  width: 100%;
}
.chunk-form label {
  display: block;
  font-size: 12px;
  color: var(--am-ink-muted);
  margin-bottom: 4px;
}
.chunk-card {
  border: 1px solid var(--am-border);
  border-radius: 8px;
  margin-bottom: 10px;
  overflow: hidden;
}
.cc-head {
  background: #f8fafc;
  padding: 6px 10px;
  font-size: 12px;
  border-bottom: 1px solid var(--am-border);
  display: flex;
  gap: 8px;
}
.cc-meta {
  margin-left: auto;
  color: var(--am-primary);
}
.cc-body {
  margin: 0;
  padding: 10px;
  white-space: pre-wrap;
  font-size: 12.5px;
  line-height: 1.6;
}
@media (max-width: 1080px) {
  .kb-stats { grid-template-columns: repeat(2, 1fr); }
  .upload-grid { grid-template-columns: 1fr; }
}
</style>
