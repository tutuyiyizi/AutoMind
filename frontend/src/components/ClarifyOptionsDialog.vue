<template>
  <el-dialog
    v-model="visible"
    title="快速补充购车条件"
    width="600px"
    :close-on-click-modal="true"
  >
    <div class="cl-wrap">
      <div class="cl-intro">
        <SlidersHorizontal :size="15" />
        <span>直接点选以下选项，无需手动输入，点击确认后将自动发送给 AutoMind 智能体精准筛选。</span>
      </div>

      <div class="cl-list">
        <div v-for="(q, idx) in questions" :key="q.key" class="cl-card">
          <div class="cl-q-head">
            <span class="cl-num tabular-nums">{{ idx + 1 }}</span>
            <span class="cl-title">{{ q.title }}</span>
            <span class="cl-mode">{{ q.multi ? "可多选" : "单选" }}</span>
          </div>
          <div v-if="q.hint" class="cl-hint">{{ q.hint }}</div>
          <div class="cl-options">
            <button
              v-for="opt in q.options"
              :key="opt"
              type="button"
              class="cl-pill"
              :class="{ active: isSelected(q.key, opt) }"
              @click="toggleOption(q, opt)"
            >
              <Check v-if="isSelected(q.key, opt)" :size="13" />
              <span>{{ opt }}</span>
            </button>
          </div>
        </div>
      </div>

      <div class="cl-extra">
        <div class="cl-extra-lbl">补充其他个性化要求（选填，不填也可直接提交）：</div>
        <el-input
          v-model="extraNote"
          size="small"
          clearable
          placeholder="例如：希望优先看比亚迪或吉利、需要座椅通风等..."
          @keydown.enter.prevent="submit"
        />
      </div>
    </div>

    <template #footer>
      <div class="cl-footer">
        <span class="cl-count tabular-nums">已选择 {{ selectedCount }} / {{ questions.length }} 项</span>
        <div class="cl-btns">
          <el-button @click="visible = false">稍后再选</el-button>
          <el-button
            type="primary"
            :disabled="selectedCount === 0 && !extraNote.trim()"
            @click="submit"
          >
            <Send :size="14" style="margin-right: 5px" /> 确认并发送给 AI
          </el-button>
        </div>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { Check, Send, SlidersHorizontal } from "lucide-vue-next";
import type { ClarifyQuestion } from "@/utils/clarifyParser";

const props = defineProps<{
  modelValue: boolean;
  questions: ClarifyQuestion[];
}>();

const emit = defineEmits<{
  (e: "update:modelValue", v: boolean): void;
  (e: "submit", composedPrompt: string): void;
}>();

const visible = computed({
  get: () => props.modelValue,
  set: (v: boolean) => emit("update:modelValue", v),
});

const selections = reactive<Record<string, string[]>>({});
const extraNote = ref("");

watch(
  () => props.questions,
  () => {
    for (const k of Object.keys(selections)) delete selections[k];
    extraNote.value = "";
  },
  { deep: true }
);

function isSelected(key: string, opt: string): boolean {
  return (selections[key] || []).includes(opt);
}

function toggleOption(q: ClarifyQuestion, opt: string) {
  const cur = selections[q.key] || [];
  if (q.multi) {
    if (cur.includes(opt)) {
      selections[q.key] = cur.filter((x) => x !== opt);
    } else {
      selections[q.key] = [...cur, opt];
    }
  } else {
    selections[q.key] = cur.includes(opt) ? [] : [opt];
  }
}

const selectedCount = computed(() =>
  props.questions.filter((q) => (selections[q.key] || []).length > 0).length
);

function submit() {
  const parts: string[] = [];
  for (const q of props.questions) {
    const picked = selections[q.key] || [];
    if (picked.length) {
      parts.push(`${q.title}：${picked.join("、")}`);
    }
  }
  if (extraNote.value.trim()) {
    parts.push(`其他要求：${extraNote.value.trim()}`);
  }
  if (!parts.length) return;
  const prompt = `补充我的购车条件：${parts.join("；")}。请根据这些条件继续帮我筛选并推荐合适车型。`;
  visible.value = false;
  emit("submit", prompt);
}
</script>

<style scoped>
.cl-wrap {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.cl-intro {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 12px;
  border-radius: 9px;
  background: var(--am-primary-soft);
  border: 1px solid rgba(59, 130, 246, 0.35);
  color: var(--am-primary);
  font-size: 12.5px;
}
.cl-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 360px;
  overflow-y: auto;
  padding-right: 2px;
}
.cl-card {
  padding: 11px 13px;
  border-radius: 10px;
  background: var(--am-surface-soft);
  border: 1px solid var(--am-border);
}
.cl-q-head {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-bottom: 6px;
}
.cl-num {
  width: 20px;
  height: 20px;
  border-radius: 6px;
  background: var(--am-primary);
  color: #fff;
  font-size: 11.5px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.cl-title {
  font-size: 13.5px;
  font-weight: 650;
  color: var(--am-ink);
}
.cl-mode {
  margin-left: auto;
  font-size: 11px;
  color: var(--am-ink-muted);
  background: #ffffff;
  border: 1px solid var(--am-border);
  padding: 1px 7px;
  border-radius: 999px;
}
.cl-hint {
  font-size: 11.5px;
  color: var(--am-ink-muted);
  margin-bottom: 7px;
}
.cl-options {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}
.cl-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 6px 12px;
  border-radius: 8px;
  border: 1px solid var(--am-border-strong);
  background: var(--am-surface-solid);
  color: var(--am-ink);
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.15s;
}
.cl-pill:hover {
  border-color: var(--am-primary);
  color: var(--am-primary);
  background: var(--am-primary-soft);
}
.cl-pill.active {
  background: var(--am-primary);
  border-color: var(--am-primary);
  color: #ffffff;
  font-weight: 600;
}
.cl-extra-lbl {
  font-size: 12px;
  color: var(--am-ink-secondary);
  margin-bottom: 5px;
}
.cl-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
}
.cl-count {
  font-size: 12.5px;
  color: var(--am-ink-muted);
}
.cl-btns {
  display: flex;
  gap: 8px;
}
</style>
