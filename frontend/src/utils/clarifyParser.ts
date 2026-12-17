/**
 * 解析 AI 追问缺失购车条件时的结构化选项，供前端「快捷点选弹框」直接点选提交。
 * 支持两种模式：
 * 1) 优先解析模型输出的 ```clarify_options [...] ``` JSON 代码块，并自动从展示正文中剥离；
 * 2) 智能兜底解析中文编号追问列表（如 "1. 目标车型类型：纯电 / 插混 / 增程 / 燃油？"、"3. 是否需要快充？"）。
 */

export interface ClarifyQuestion {
  key: string;
  title: string;
  hint?: string;
  multi?: boolean;
  options: string[];
}

export interface ClarifyParseResult {
  displayContent: string;
  questions: ClarifyQuestion[];
}

function cleanText(s: string): string {
  return s
    .replace(/\*\*/g, "")
    .replace(/`/g, "")
    .replace(/^[-•*]\s*/, "")
    .trim();
}

function inferOptionsForQuestion(title: string, body: string): { options: string[]; multi: boolean; hint?: string } {
  const combined = `${title} ${body}`;
  let hint: string | undefined;

  // 提取括号里的说明文字作为辅助提示（例如 "（当前数据库主要覆盖2023-2025款新车）"）
  const parenNotes: string[] = [];
  const bodyNoTailNote = body
    .replace(/[（(]([^）)]{6,})[）)]\s*$/g, (_, inner) => {
      parenNotes.push(inner.trim());
      return "";
    })
    .trim();
  if (parenNotes.length) hint = parenNotes.join("；");

  // 1) 斜杠分隔的明确枚举选项：纯电 / 插混 / 增程 / 燃油
  const slashParts = bodyNoTailNote
    .replace(/[？?。！!]+$/g, "")
    .split(/\s*[/／｜|]\s*/)
    .map((p) => cleanText(p).replace(/[？?。！!]+$/g, "").trim())
    .filter((p) => p.length >= 1 && p.length <= 24);
  if (slashParts.length >= 2) {
    return { options: Array.from(new Set(slashParts)).slice(0, 6), multi: false, hint };
  }

  // 2) 多问句枚举：城市通勤（日均<50km）？家庭出行（需7座或大空间）？长途驾驶需求？
  const qParts = bodyNoTailNote
    .split(/[？?]+/)
    .map((p) => cleanText(p).replace(/^[、，,;；\s]+|[、，,;；\s]+$/g, ""))
    .filter((p) => p.length >= 2 && p.length <= 28);
  if (qParts.length >= 2) {
    return { options: Array.from(new Set(qParts)).slice(0, 6), multi: true, hint };
  }

  // 3) 顿号 / 逗号分隔的短选项（如 "轿车、SUV、MPV"）
  const listBase = bodyNoTailNote
    .replace(/^(例如|如|比如|可选|包括)[:：]?\s*/, "")
    .replace(/[？?。！!]+$/g, "");
  const pauseParts = listBase
    .split(/[、，,]\s*|\s+或\s+|还是/)
    .map((p) => cleanText(p).replace(/^(还是|或)/, "").trim())
    .filter((p) => p.length >= 2 && p.length <= 20);
  if (pauseParts.length >= 2 && pauseParts.length <= 6) {
    return { options: Array.from(new Set(pauseParts)), multi: false, hint };
  }

  // 4) 常见“是否/有无”是非题按业务语义给出精准选项
  if (/是否|有没有|有无|需不需要|能否|接受/.test(combined)) {
    if (/快充/.test(combined)) {
      return { options: ["需要直流快充", "不需要快充", "不限"], multi: false, hint };
    }
    if (/充电桩|家充/.test(combined)) {
      return { options: ["家里有充电桩", "无家用桩（靠公共充电）", "暂不确定"], multi: false, hint };
    }
    if (/二手车/.test(combined)) {
      return { options: ["仅看全新车", "可以接受二手车", "暂不限制"], multi: false, hint };
    }
    if (/智驾|辅助驾驶|L2/.test(combined)) {
      return { options: ["需要 L2/高阶智驾", "基础辅助即可", "不作要求"], multi: false, hint };
    }
    if (/高速|长途/.test(combined)) {
      return { options: ["经常跑高速/长途", "偶尔跑高速", "仅市区代步"], multi: false, hint };
    }
    return { options: ["是 / 需要", "否 / 不需要", "暂不限制"], multi: false, hint };
  }

  // 5) 常见汽车维度关键词兜底
  if (/预算|价位|价格/.test(title)) {
    return { options: ["10万以内", "10–15万", "15–20万", "20–30万", "30万以上"], multi: false, hint };
  }
  if (/动力|能源|类型/.test(title)) {
    return { options: ["纯电", "插电混动", "增程", "油电混动", "燃油"], multi: false, hint };
  }
  if (/车身|级别|车型/.test(title)) {
    return { options: ["轿车", "SUV", "MPV", "不限"], multi: false, hint };
  }
  if (/座|人数|空间/.test(title)) {
    return { options: ["5座（紧凑/常规）", "大空间5座", "6座 / 7座家用"], multi: false, hint };
  }
  if (/通勤|里程|公里|用途|场景/.test(title)) {
    return { options: ["日常城市通勤", "家庭周末出游", "经常长途高速", "商用/接待"], multi: true, hint };
  }
  if (/续航/.test(title)) {
    return { options: ["300–450km", "500–650km", "700km以上", "综合续航1000km+"], multi: false, hint };
  }

  return { options: [], multi: false, hint };
}

export function stripClarifyJsonBlock(rawContent: string): string {
  if (!rawContent) return "";
  let cleaned = rawContent
    .replace(/```(?:clarify_options|json)?\s*\n\s*\[\s*\{[\s\S]*?"options"\s*:\s*\[[\s\S]*?```/gi, "")
    .replace(/```clarify_options[\s\S]*$/gi, "")
    .replace(/```json\s*\n\s*\[\s*\{\s*"(?:key|title|question)"[\s\S]*$/gi, "");
  // 兜底剥离末尾未加代码块围栏的裸 JSON 数组（如模型直接输出 [{"key":...,"options":[...]}]）
  cleaned = cleaned.replace(
    /\n?\s*\[\s*\{\s*"(?:key|title|question)"[\s\S]*?"options"\s*:\s*\[[\s\S]*?\}\s*\]\s*$/gi,
    ""
  );
  return cleaned.trim();
}

function tryParseJsonQuestions(jsonText: string): ClarifyQuestion[] {
  try {
    const parsed = JSON.parse(jsonText.trim());
    const arr = Array.isArray(parsed) ? parsed : parsed?.questions;
    if (!Array.isArray(arr)) return [];
    return arr
      .map((item: any, idx: number) => ({
        key: String(item.key || `q_${idx + 1}`),
        title: cleanText(String(item.title || item.question || "")),
        hint: item.hint ? String(item.hint) : undefined,
        multi: Boolean(item.multi),
        options: Array.isArray(item.options)
          ? item.options.map((o: any) => String(o).trim()).filter(Boolean).slice(0, 6)
          : [],
      }))
      .filter((q) => q.title && q.options.length >= 2);
  } catch {
    return [];
  }
}

export function parseClarifyContent(rawContent: string): ClarifyParseResult {
  if (!rawContent || typeof rawContent !== "string") {
    return { displayContent: rawContent || "", questions: [] };
  }

  // 1) 优先提取结构化围栏块（支持 ```clarify_options / ```json / 无语言标注 ``` 中的 JSON 数组）
  const fenceRe = /```(?:clarify_options|json)?\s*\n([\s\S]*?)```/gi;
  for (const m of rawContent.matchAll(fenceRe)) {
    const candidate = (m[1] || "").trim();
    if (!candidate.includes('"options"')) continue;
    const questions = tryParseJsonQuestions(candidate);
    if (questions.length >= 1) {
      return { displayContent: stripClarifyJsonBlock(rawContent), questions };
    }
  }

  // 2) 兼容模型未写围栏、直接在回复末尾输出裸 JSON 数组的情况
  const bareJsonMatch = rawContent.match(
    /(\[\s*\{\s*"(?:key|title|question)"[\s\S]*?"options"\s*:\s*\[[\s\S]*?\}\s*\])\s*$/i
  );
  if (bareJsonMatch) {
    const questions = tryParseJsonQuestions(bareJsonMatch[1]);
    if (questions.length >= 1) {
      return { displayContent: stripClarifyJsonBlock(rawContent), questions };
    }
  }

  const displayContent = stripClarifyJsonBlock(rawContent);

  // 3) 若内容已经包含正式对比表格/推荐结论，不误判为追问弹框
  if (/\|\s*---/.test(displayContent) || displayContent.length > 900) {
    return { displayContent, questions: [] };
  }

  // 仅当正文存在明显追问意图时启用编号解析
  const hasClarifyIntent =
    /请确认|请补充|请告诉|方便.*推荐|以便.*推荐|更偏好|您可以告诉|选车需求|关键信息|进一步确认/.test(displayContent) ||
    (displayContent.match(/[？?]/g) || []).length >= 2;

  if (!hasClarifyIntent) {
    return { displayContent, questions: [] };
  }

  const lines = displayContent.split(/\r?\n/);
  const questions: ClarifyQuestion[] = [];
  const numberedRe = /^\s*(?:\d+[.、)）]|[-•*])\s+(.+)$/;

  for (const line of lines) {
    const m = line.match(numberedRe);
    if (!m) continue;
    const itemText = m[1].trim();
    if (!itemText) continue;

    // 拆分标题和选项正文
    let title = "";
    let body = "";
    const colonIdx = itemText.search(/[:：]/);
    if (colonIdx > 0 && colonIdx <= 36) {
      title = cleanText(itemText.slice(0, colonIdx)).replace(/[？?]+$/, "");
      body = itemText.slice(colonIdx + 1).trim();
    } else {
      // 如 "3. **是否需要快充**？（如需，建议优先考虑...）"
      const boldMatch = itemText.match(/^\*\*(.+?)\*\*\s*(.*)$/);
      if (boldMatch) {
        title = cleanText(boldMatch[1]).replace(/[？?]+$/, "");
        body = boldMatch[2].trim();
      } else {
        const qSplit = itemText.match(/^([^？?]{2,22}[？?])\s*(.*)$/);
        if (qSplit) {
          title = cleanText(qSplit[1]).replace(/[？?]+$/, "");
          body = qSplit[2].trim();
        } else {
          title = cleanText(itemText).slice(0, 22);
          body = itemText;
        }
      }
    }

    if (!title) continue;
    const inferred = inferOptionsForQuestion(title, body);
    if (inferred.options.length >= 2) {
      questions.push({
        key: `q_${questions.length + 1}`,
        title,
        hint: inferred.hint,
        multi: inferred.multi,
        options: inferred.options,
      });
    }
  }

  if (questions.length >= 2) {
    return { displayContent, questions: questions.slice(0, 6) };
  }
  return { displayContent, questions: [] };
}
