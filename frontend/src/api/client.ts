/**
 * AutoMind API 客户端封装（支持标准 JSON 请求与真实 SSE 流式读取）。
 */

export interface ApiEnvelope<T = any> {
  code: number;
  msg: string;
  data: T;
}

async function request<T = any>(url: string, options: RequestInit = {}): Promise<T> {
  const resp = await fetch(url, options);
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const err = await resp.json();
      detail = err.detail || err.msg || detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  const json: ApiEnvelope<T> = await resp.json();
  return json.data;
}

export const api = {
  // 健康与知识库状态
  getHealth: () => request("/api/health"),
  getKbStatus: () => request("/api/knowledge/status"),

  // 模型与 API Key 运行时配置（仅返回脱敏状态）
  getModelConfig: () => request<any>("/api/config/model"),
  updateModelConfig: (payload: Record<string, any>) =>
    request<any>("/api/config/model", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  testModelConfig: (payload: Record<string, any>) =>
    request<any>("/api/config/test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  verifyAdminPasscode: (passcode: string) =>
    request<{ authorized: boolean; message: string }>("/api/config/admin/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ passcode }),
    }),

  // 对话历史
  getHistoryList: () => request<any[]>("/api/history"),
  getHistoryDetail: (sessionId: string) => request<any>(`/api/history/${encodeURIComponent(sessionId)}`),
  deleteHistory: (sessionId: string) =>
    request(`/api/history/${encodeURIComponent(sessionId)}`, { method: "DELETE" }),

  // SSE 流式对话
  async streamChat(
    question: string,
    sessionId: string | null,
    onEvent: (event: any) => void,
    signal?: AbortSignal,
    options?: { deepThinking?: boolean }
  ): Promise<void> {
    const resp = await fetch("/api/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        session_id: sessionId || undefined,
        deep_thinking: options?.deepThinking,
      }),
      signal,
    });
    if (!resp.ok || !resp.body) {
      throw new Error(`流式连接失败 (HTTP ${resp.status})`);
    }
    const reader = resp.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n\n");
      buffer = lines.pop() || "";
      for (const block of lines) {
        const trimmed = block.trim();
        if (!trimmed.startsWith("data:")) continue;
        const payload = trimmed.slice(5).trim();
        if (!payload) continue;
        try {
          onEvent(JSON.parse(payload));
        } catch {
          // ignore malformed partial chunk
        }
      }
    }
  },

  // 车型库
  getVehicles: (params: Record<string, any>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
    });
    return request<{ items: any[]; total: number; page: number; page_size: number }>(
      `/api/vehicles?${qs.toString()}`
    );
  },
  getVehicleFilters: () => request<any>("/api/vehicles/meta/filters"),
  getVehicleDetail: (id: string) => request<any>(`/api/vehicles/${encodeURIComponent(id)}`),

  // 收藏
  getFavorites: () => request<{ ids: string[]; items: any[] }>("/api/favorites"),
  addFavorite: (id: string) => request(`/api/favorites/${encodeURIComponent(id)}`, { method: "POST" }),
  removeFavorite: (id: string) =>
    request(`/api/favorites/${encodeURIComponent(id)}`, { method: "DELETE" }),

  // 对比与计算
  compareVehicles: (payload: any) =>
    request<any>("/api/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  compareAiAnalyze: (payload: any) =>
    request<{ analysis: string; vehicles: string[] }>("/api/compare/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  async streamCompareAiAnalyze(
    payload: any,
    onEvent: (event: any) => void,
    signal?: AbortSignal
  ): Promise<void> {
    const resp = await fetch("/api/compare/analyze/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal,
    });
    if (!resp.ok || !resp.body) {
      let detail = `AI 对比分析请求失败 (HTTP ${resp.status})`;
      try {
        const err = await resp.json();
        detail = err.detail || err.msg || detail;
      } catch {
        // ignore
      }
      throw new Error(detail);
    }
    const reader = resp.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() || "";
      for (const b of blocks) {
        const trimmed = b.trim();
        if (!trimmed.startsWith("data:")) continue;
        const raw = trimmed.slice(5).trim();
        if (!raw) continue;
        try {
          onEvent(JSON.parse(raw));
        } catch {
          // ignore
        }
      }
    }
  },
  calculateCost: (payload: any) =>
    request<any>("/api/cost", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  calculateBudget: (payload: any) =>
    request<any>("/api/budget", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  rankVehicles: (payload: any) =>
    request<any>("/api/rank", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  // 知识库管理
  getDocuments: () => request<any[]>("/api/knowledge/documents"),
  getDocumentPreview: (docId: string) =>
    request<any>(`/api/knowledge/documents/${encodeURIComponent(docId)}/preview`),
  chunkPreview: (docId: string, payload: any) =>
    request<any>(`/api/knowledge/documents/${encodeURIComponent(docId)}/chunk-preview`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  uploadDocument: (formData: FormData) =>
    request<any>("/api/knowledge/upload", { method: "POST", body: formData }),
  importVehiclesDb: (formData: FormData) =>
    request<any>("/api/knowledge/import-db", { method: "POST", body: formData }),
  triggerIndex: (docId?: string, sync = false) =>
    request<any>("/api/knowledge/index", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ doc_id: docId || null, sync }),
    }),
  retryDocument: (docId: string) =>
    request<any>(`/api/knowledge/documents/${encodeURIComponent(docId)}/retry`, { method: "POST" }),
  deleteDocument: (docId: string) =>
    request<any>(`/api/knowledge/documents/${encodeURIComponent(docId)}`, { method: "DELETE" }),

  // RAG 检索实验室
  ragLabSearch: (payload: any) =>
    request<any>("/api/rag/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  ragLabEvaluate: (payload: { top_k?: number; alpha?: number } = {}) =>
    request<any>("/api/rag/evaluate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
};
