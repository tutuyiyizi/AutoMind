/**
 * AutoMind 《个人购车决策报告》导出工具：支持 Markdown 文件下载与 A4 可打印/另存 PDF 排版视图。
 */

function escapeHtml(text: string): string {
  return String(text || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function downloadTextFile(filename: string, content: string, mime = "text/markdown;charset=utf-8") {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function openPrintableHtml(title: string, bodyHtml: string) {
  const win = window.open("", "_blank", "width=960,height=780");
  if (!win) {
    throw new Error("浏览器拦截了打印弹窗，请允许弹窗或改用 Markdown 导出。");
  }
  const nowStr = new Date().toLocaleString("zh-CN");
  win.document.open();
  win.document.write(`<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<title>${escapeHtml(title)} - 智驾优选 AutoMind</title>
<style>
  * { box-sizing: border-box; }
  body {
    font-family: "Microsoft YaHei UI", "PingFang SC", Inter, sans-serif;
    color: #0f172a; background: #ffffff; margin: 0; padding: 28px 36px; line-height: 1.65;
  }
  .rpt-header {
    display: flex; justify-content: space-between; align-items: flex-end;
    border-bottom: 2px solid #0f172a; padding-bottom: 14px; margin-bottom: 20px;
  }
  .rpt-brand { font-size: 13px; font-weight: 700; color: #1d4ed8; letter-spacing: .04em; }
  .rpt-title { font-size: 22px; font-weight: 800; margin: 4px 0 0; }
  .rpt-meta { font-size: 12px; color: #475569; text-align: right; }
  h2 { font-size: 16px; border-left: 4px solid #1d4ed8; padding-left: 10px; margin: 22px 0 10px; }
  .pills { display: flex; flex-wrap: wrap; gap: 8px; margin: 8px 0 14px; }
  .pill { background: #eff6ff; border: 1px solid #bfdbfe; color: #1e3a8a; border-radius: 6px; padding: 4px 10px; font-size: 12.5px; }
  table { width: 100%; border-collapse: collapse; margin: 10px 0 16px; font-size: 12.5px; }
  th, td { border: 1px solid #cbd5e1; padding: 8px 10px; text-align: left; vertical-align: top; }
  th { background: #f1f5f9; font-weight: 700; }
  .best { background: #ecfdf5; color: #065f46; font-weight: 700; }
  .box { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px 14px; margin: 10px 0; white-space: pre-wrap; font-size: 13px; }
  .cite-list { font-size: 12px; color: #334155; padding-left: 18px; }
  .rpt-footer { margin-top: 26px; padding-top: 12px; border-top: 1px solid #cbd5e1; font-size: 11.5px; color: #64748b; }
  .print-actions { text-align: right; margin-bottom: 14px; }
  .print-btn { background: #1d4ed8; color: #fff; border: none; border-radius: 7px; padding: 8px 16px; font-size: 13px; cursor: pointer; font-weight: 600; }
  @media print {
    body { padding: 10px 14px; }
    .print-actions { display: none; }
  }
</style>
</head>
<body>
  <div class="print-actions">
    <button class="print-btn" onclick="window.print()">打印 / 另存为 PDF</button>
  </div>
  <div class="rpt-header">
    <div>
      <div class="rpt-brand">智驾优选 AutoMind · AI 汽车选购决策报告</div>
      <div class="rpt-title">${escapeHtml(title)}</div>
    </div>
    <div class="rpt-meta">生成时间：${escapeHtml(nowStr)}<br/>数据来源：AutoMind 核验车型库 & RAG 知识库</div>
  </div>
  ${bodyHtml}
  <div class="rpt-footer">
    声明：本报告中车辆价格均标注为官方指导价，不含各地经销商终端优惠或地方补贴；用车能耗与 5 年成本测算基于设定里程与油电价格假设，仅供参考。
  </div>
</body>
</html>`);
  win.document.close();
  setTimeout(() => win.print(), 350);
}

export function exportChatDecisionReport(opts: {
  title: string;
  profile: any;
  messages: any[];
  format: "print" | "md";
}) {
  const { title, profile, messages, format } = opts;
  const assistantMsgs = messages.filter((m) => m.role === "assistant" && m.content);
  const lastAssistant = assistantMsgs[assistantMsgs.length - 1];
  const recVehicles: any[] = [];
  const seenVid = new Set<string>();
  const allCitations: any[] = [];
  const seenCid = new Set<string>();
  const allTools: any[] = [];

  for (const m of assistantMsgs) {
    for (const v of m.recommended_vehicles || []) {
      if (!seenVid.has(v.vehicle_id)) {
        seenVid.add(v.vehicle_id);
        recVehicles.push(v);
      }
    }
    for (const c of m.citations || []) {
      const k = `${c.source}_${c.page}_${c.chunk_id}`;
      if (!seenCid.has(k)) {
        seenCid.add(k);
        allCitations.push(c);
      }
    }
    for (const tc of m.tool_calls || []) {
      allTools.push(tc);
    }
  }

  if (format === "md") {
    const lines: string[] = [
      `# AutoMind 个人购车决策报告：${title}`,
      "",
      `- 生成时间：${new Date().toLocaleString("zh-CN")}`,
      `- 对话轮次：${messages.filter((m) => m.role === "user").length} 轮`,
      "",
    ];
    if (profile?.fields?.length) {
      lines.push("## 一、识别到的购车需求画像", "");
      for (const f of profile.fields) {
        lines.push(`- **${f.label}**：${f.value}${f.previous ? `（由 ${f.previous} 更新）` : ""}`);
      }
      lines.push("");
    }
    if (recVehicles.length) {
      lines.push("## 二、工具核验关联候选车型", "");
      lines.push("| 车型与配置版本 | 官方指导价(万) | 动力类型 | 轴距(mm) | 纯电续航 | 直流快充 |");
      lines.push("| :--- | :---: | :---: | :---: | :---: | :---: |");
      for (const v of recVehicles) {
        const rng = v.range_km ? `${v.range_km}km (${v.range_standard || ""})` : "非插电";
        lines.push(
          `| ${v.brand} ${v.series} ${v.year}款 ${v.trim} | ${Number(v.msrp_wan).toFixed(2)} | ${v.powertrain_type} | ${v.wheelbase_mm || "暂无"} | ${rng} | ${v.fast_charge_supported ? "支持" : "不支持"} |`
        );
      }
      lines.push("");
    }
    if (lastAssistant?.content) {
      lines.push("## 三、AI 智能体最新推荐结论", "", lastAssistant.content, "");
    }
    if (allTools.length) {
      lines.push("## 四、智能体真实工具调用轨迹", "");
      allTools.forEach((tc, idx) => {
        lines.push(`${idx + 1}. \`${tc.name}\`（${tc.label || ""}，${tc.elapsed_ms || 0}ms）：${tc.summary || ""}`);
      });
      lines.push("");
    }
    if (allCitations.length) {
      lines.push("## 五、知识库引用来源", "");
      allCitations.forEach((c, idx) => {
        lines.push(`${idx + 1}. 《${c.source}》第 ${c.page} 页（Rerank 得分：${c.rerank_score ?? "—"}）`);
      });
      lines.push("");
    }
    downloadTextFile(`AutoMind_购车决策报告_${Date.now()}.md`, lines.join("\n"));
    return;
  }

  let html = "";
  if (profile?.fields?.length) {
    html += `<h2>一、识别到的购车需求画像</h2><div class="pills">${profile.fields
      .map(
        (f: any) =>
          `<span class="pill"><strong>${escapeHtml(f.label)}：</strong>${escapeHtml(f.value)}${
            f.previous ? `（由 ${escapeHtml(f.previous)} 更新）` : ""
          }</span>`
      )
      .join("")}</div>`;
  }
  if (recVehicles.length) {
    html += `<h2>二、工具核验关联候选车型</h2><table><thead><tr><th>车型与配置版本</th><th>官方指导价</th><th>动力</th><th>轴距</th><th>续航</th><th>直流快充</th></tr></thead><tbody>${recVehicles
      .map(
        (v) => `<tr>
          <td><strong>${escapeHtml(`${v.brand} ${v.series}`)}</strong><br/>${escapeHtml(`${v.year}款 ${v.trim}`)}</td>
          <td>${Number(v.msrp_wan).toFixed(2)} 万元</td>
          <td>${escapeHtml(v.powertrain_type)}</td>
          <td>${v.wheelbase_mm ? `${v.wheelbase_mm} mm` : "暂无"}</td>
          <td>${v.range_km ? `${v.range_km} km (${escapeHtml(v.range_standard || "")})` : "非插电"}</td>
          <td>${v.fast_charge_supported ? "支持" : "不支持"}</td>
        </tr>`
      )
      .join("")}</tbody></table>`;
  }
  if (lastAssistant?.content) {
    html += `<h2>三、AI 智能体最新综合推荐结论</h2><div class="box">${escapeHtml(lastAssistant.content)}</div>`;
  }
  if (allTools.length) {
    html += `<h2>四、真实工具调用记录（共 ${allTools.length} 次）</h2><ol class="cite-list">${allTools
      .map(
        (tc) =>
          `<li><code>${escapeHtml(tc.name)}</code>（${escapeHtml(tc.label || "")}，${tc.elapsed_ms || 0}ms）— ${escapeHtml(tc.summary || "")}</li>`
      )
      .join("")}</ol>`;
  }
  if (allCitations.length) {
    html += `<h2>五、知识库可追溯来源</h2><ol class="cite-list">${allCitations
      .map(
        (c) =>
          `<li>《${escapeHtml(c.source)}》第 ${c.page} 页 · ${escapeHtml(c.brand || "通用")} ${escapeHtml(c.model || "")}（Rerank: ${c.rerank_score ?? "—"}）</li>`
      )
      .join("")}</ol>`;
  }
  openPrintableHtml(title || "个人购车决策报告", html);
}

export function exportCompareDecisionReport(opts: {
  compareData: any;
  aiAnalysis?: string;
  dailyKm: number;
  format: "print" | "md";
}) {
  const { compareData, aiAnalysis, dailyKm, format } = opts;
  const vehicles = compareData?.vehicles || [];
  const dims = compareData?.dimensions || [];
  const title = vehicles.map((v: any) => `${v.brand}${v.series}`).join(" vs ") + " 横向对比报告";

  if (format === "md") {
    const lines: string[] = [
      `# AutoMind 多车型横向对比报告`,
      "",
      `- 生成时间：${new Date().toLocaleString("zh-CN")}`,
      `- 成本测算假设：日均 ${dailyKm} km × 300 天/年`,
      "",
      "## 一、核心参数对比表",
      "",
      `| 对比维度 | ${vehicles.map((v: any) => `${v.brand} ${v.series} (${v.msrp_wan}万)`).join(" | ")} |`,
      `| :--- | ${vehicles.map(() => ":---:").join(" | ")} |`,
    ];
    for (const d of dims) {
      const cells = d.values.map((val: any, i: number) =>
        d.best_indices.includes(i) ? `**${val} (优势)**` : String(val)
      );
      lines.push(`| ${d.label} | ${cells.join(" | ")} |`);
    }
    if (aiAnalysis) {
      lines.push("", "## 二、AI 综合对比点评", "", aiAnalysis);
    }
    downloadTextFile(`AutoMind_车型对比报告_${Date.now()}.md`, lines.join("\n"));
    return;
  }

  let html = `<h2>一、核心参数横向对比（假设日均 ${dailyKm} km）</h2><table><thead><tr><th>对比维度</th>${vehicles
    .map(
      (v: any) =>
        `<th>${escapeHtml(`${v.brand} ${v.series}`)}<br/><small>${escapeHtml(`${v.year}款 ${v.trim}`)} · ${Number(v.msrp_wan).toFixed(2)}万</small></th>`
    )
    .join("")}</tr></thead><tbody>${dims
    .map(
      (d: any) =>
        `<tr><td><strong>${escapeHtml(d.label)}</strong></td>${d.values
          .map((val: any, i: number) =>
            d.best_indices.includes(i)
              ? `<td class="best">${escapeHtml(String(val))} ★</td>`
              : `<td>${escapeHtml(String(val))}</td>`
          )
          .join("")}</tr>`
    )
    .join("")}</tbody></table>`;
  if (aiAnalysis) {
    html += `<h2>二、AI 综合对比点评</h2><div class="box">${escapeHtml(aiAnalysis)}</div>`;
  }
  openPrintableHtml(title, html);
}

export function exportFavoritesDecisionReport(opts: { vehicles: any[]; format: "print" | "md" }) {
  const { vehicles, format } = opts;
  const title = `我的意向收藏车型清单（共 ${vehicles.length} 款）`;
  if (format === "md") {
    const lines: string[] = [
      `# AutoMind ${title}`,
      "",
      `- 生成时间：${new Date().toLocaleString("zh-CN")}`,
      "",
      "| 车型与配置版本 | 官方指导价(万) | 动力类型 | 级别/座位 | 轴距(mm) | 纯电续航 | 直流快充 |",
      "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ];
    for (const v of vehicles) {
      const rng = v.range_km ? `${v.range_km}km (${v.range_standard || ""})` : "非插电";
      lines.push(
        `| ${v.brand} ${v.series} ${v.year}款 ${v.trim} | ${Number(v.msrp_wan).toFixed(2)} | ${v.powertrain_type} | ${v.segment}/${v.seats}座 | ${v.wheelbase_mm || "暂无"} | ${rng} | ${v.fast_charge_supported ? "支持" : "不支持"} |`
      );
    }
    downloadTextFile(`AutoMind_我的收藏车型清单_${Date.now()}.md`, lines.join("\n"));
    return;
  }

  const html = `<h2>意向收藏车型参数总览</h2><table><thead><tr><th>车型与配置版本</th><th>官方指导价</th><th>动力</th><th>级别/座位</th><th>轴距</th><th>纯电续航</th><th>官方来源</th></tr></thead><tbody>${vehicles
    .map(
      (v) => `<tr>
        <td><strong>${escapeHtml(`${v.brand} ${v.series}`)}</strong><br/>${escapeHtml(`${v.year}款 ${v.trim}`)}</td>
        <td>${Number(v.msrp_wan).toFixed(2)} 万元</td>
        <td>${escapeHtml(v.powertrain_type)}</td>
        <td>${escapeHtml(`${v.segment} · ${v.seats}座`)}</td>
        <td>${v.wheelbase_mm ? `${v.wheelbase_mm} mm` : "暂无"}</td>
        <td>${v.range_km ? `${v.range_km} km (${escapeHtml(v.range_standard || "")})` : "非插电"}</td>
        <td>${escapeHtml(v.source_url || "AutoMind 库")}</td>
      </tr>`
    )
    .join("")}</tbody></table>`;
  openPrintableHtml(title, html);
}
