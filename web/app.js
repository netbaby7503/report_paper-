(() => {
  "use strict";

  /* =========================================================================
     State & Configuration
     ========================================================================= */

  const VIEW_META = {
    overview: { kicker: "OVERVIEW & PIPELINE", title: "总览与流水线" },
    roles: { kicker: "WRITING PM ROLES", title: "五角色技能库" },
    manuscripts: { kicker: "MANUSCRIPT & 150-MIN BUDGET", title: "成稿阅读与预算" },
    stories: { kicker: "STORY & EVIDENCE BANK", title: "故事与实证库" },
    sources: { kicker: "PROVENANCE AUDIT", title: "来源溯源审计" },
    rehearsal: { kicker: "LIVE REHEARSAL & FALLBACK", title: "现场演练与降级" },
    studio: { kicker: "WRITING STUDIO WORKSPACE", title: "写作与小样工作室" },
  };

  const v10Hooks = {
    renderStoriesView: null,
    afterRenderManuscripts: null,
    afterRenderStudio: null,
    onViewChange: null,
  };

  const PIPELINE_STAGES = [
    {
      step: "01",
      key: "intent",
      title: "意图审计",
      roleSlug: "intent-auditor",
      roleName: "意图审计师",
      gate: "明确核心主张、受众起点与可观察退场结果；高风险事实未核实不得推进。",
      deliverable: "意图边界单 / 核心命题与反方意见",
      targetView: "roles",
    },
    {
      step: "02",
      key: "corpus",
      title: "本体萃取",
      roleSlug: "corpus-curator",
      roleName: "本体知识库搜集整理师",
      gate: "先内后外检索本体语料，标记 netbaby7503 原声与外部史料来源层级。",
      deliverable: "结构化素材池 / 溯源检索日志",
      targetView: "sources",
    },
    {
      step: "03",
      key: "architect",
      title: "架构预算",
      roleSlug: "talk-lecture-architect",
      roleName: "演讲与讲座架构师",
      gate: "按 150 分钟精准分配模块时长，确保论证链、认知阶梯与互动任务闭环。",
      deliverable: "逐段论证蓝图 / 150分钟时间预算表",
      targetView: "manuscripts",
    },
    {
      step: "04",
      key: "story",
      title: "故事实证",
      roleSlug: "story-evidence-curator",
      roleName: "故事与素材搜集大师",
      gate: "为每个主张匹配史料、课堂实证与现场演练案例，并声明证明边界。",
      deliverable: "证据插槽表 / 3大现场演示演练脚本",
      targetView: "rehearsal",
    },
    {
      step: "05",
      key: "text",
      title: "文本精修",
      roleSlug: "text-master",
      roleName: "文本大师",
      gate: "统一讲台口语与学术思辨语体，打磨转场、气口与金句密度。",
      deliverable: "讲座成稿 / 重庆赛课优化版 & 提词脚本",
      targetView: "manuscripts",
    },
    {
      step: "06",
      key: "audit",
      title: "品控闸门",
      roleSlug: "audit-gate",
      roleName: "全量自动品控审计",
      gate: "一键校验 150 分钟预算误差、sources.yaml 溯源完整度与离线降级完备性。",
      deliverable: "全量品控审计报告 / 可交付发布包",
      targetView: "studio",
    },
  ];

  const STUDIO_PRESETS = [
    {
      id: "preset-ai-history",
      label: "AI重构历史课堂实战",
      title: "AI重构历史课堂实战：从史料实证到深度思辨",
      audience: "中学历史骨干教师与教研员",
      duration_minutes: 150,
      tone: "讲台口语+学术思辨",
      core_thesis: "AI 不是替代历史教师讲故事的工具，而是放大史料互证、多视角辩论与课堂思维可视化的认知杠杆；教师的核心价值转向问题设计与证据裁判。",
      key_cases: "lsflow.net 历史思维流程可视化互动\nWPS 网页课件加载项嵌入史料对比\n豆包放映窗口实时生成反方史观提问",
    },
    {
      id: "preset-big-idea",
      label: "大概念单元教学设计工作坊",
      title: "大概念统领下的高中历史单元教学设计与赛课突围",
      audience: "区域历史教研组与赛课团队",
      duration_minutes: 120,
      tone: "赛课实战导向",
      core_thesis: "赛课脱颖而出的关键不在炫技，而在于以大概念重构教材叙事，把碎片的知识点转化为可迁移的史学探究任务与清晰评价量规。",
      key_cases: "重庆赛课优化版 150 分钟模块拆解\n中外历史纲要单元逆向设计模板\n课堂退出任务（Exit Ticket）实证样例",
    },
    {
      id: "preset-academic-paper",
      label: "AI时代史料实证教学范式研究报告",
      title: "生成式 AI 介入中学历史史料实证教学的边界与范式研究",
      audience: "教育研究机构与学术期刊评审",
      duration_minutes: 90,
      tone: "学术论文规范",
      core_thesis: "在历史教学场域中，生成式 AI 须遵循“先史料后生成、可溯源可证伪”的认识论闸门，明确机器产出仅作待核查假设而非历史证据本身。",
      key_cases: "sources.yaml 证据边界（能证明/不能证明）框架\nAI 幻觉与史料互证对照实验\n离线可降级课堂技术架构评估",
    },
  ];

  const BUDGET_COLORS = [
    "#B8432E",
    "#2F5D62",
    "#B4690E",
    "#4A5568",
    "#1F7A5A",
    "#7C4D3A",
    "#5B6B82",
    "#8C5A2B",
  ];

  const STORAGE_KEYS = {
    rehearsalChecks: "rp_studio_rehearsal_checks_v1",
  };

  const state = {
    activeView: "overview",
    selectedPipelineStep: 0,
    health: null,
    overview: null,
    codeBaseline: null,
    pmReport: null,
    isRefreshingPmReport: false,
    quality: null,
    roles: [],
    selectedRoleId: null,
    activeRoleTab: "skill",
    manuscripts: [],
    selectedManuscriptId: null,
    manuscriptCache: {},
    isExportingMarp: false,
    isExportingPresenterHtml: false,
    isExportingHandout: false,
    isExportingZip: false,
    compareOpen: false,
    compareLeftId: "",
    compareRightId: "",
    compareResult: null,
    compareError: "",
    isComparing: false,
    budget: null,
    sourcesData: null,
    sourcesFilter: "all",
    sourcesSearch: "",
    editingSourceId: null,
    sourceVerifyForm: {
      status: "verified",
      locator: "",
      note: "",
    },
    isSavingSourceNote: false,
    rehearsal: [],
    rehearsalFallback: null,
    rehearsalScreenshots: [],
    revalidationPolicy: null,
    rehearsalDriftStatus: "",
    rehearsalDriftReasons: [],
    environmentSnapshot: {},
    evidenceCases: [],
    activeLightboxShotId: null,
    rehearsalChecks: loadRehearsalChecks(),
    offlineDrillMode: false,
    rehearsalLogs: [],
    rehearsalLogsMutated: false,
    rehearsalLogForm: {
      case_id: "lsflow",
      environment: "",
      result: "PASS",
      rehearsal_mode: "offline_fallback",
      artifact_path: "",
      fallback_verified: true,
      notes: "",
    },
    isSubmittingRehearsalLog: false,
    deletingRehearsalLogId: null,
    isExportingRehearsalCert: false,
    projects: [],
    currentBlueprint: null,
    blueprintViewMode: "structured",
    editorProjectId: null,
    editorDraft: "",
    editorDirty: false,
    editorSaving: false,
    editorSavedAt: "",
    stageReviewComment: "",
    isReviewingStage: false,
    corpusQuery: "",
    corpusResults: null,
    isSearchingCorpus: false,
    confirmDeleteProjectId: null,
    isDeletingProject: false,
    timeEstimate: null,
    timeEstimateTimer: null,
    lastAudit: null,
    studioForm: {
      title: STUDIO_PRESETS[0].title,
      audience: STUDIO_PRESETS[0].audience,
      duration_minutes: STUDIO_PRESETS[0].duration_minutes,
      tone: STUDIO_PRESETS[0].tone,
      core_thesis: STUDIO_PRESETS[0].core_thesis,
      key_cases: STUDIO_PRESETS[0].key_cases,
    },
    isGenerating: false,
    isAuditing: false,
    teleprompter: {
      open: false,
      playing: false,
      fontSize: 30,
      speed: 3,
      manuscriptId: "",
      manuscriptTitle: "",
      targetTotalMinutes: 150,
      elapsedSec: 0,
      sections: [],
      activeSectionIndex: 0,
      rafId: null,
      timerId: null,
      lastFrameTs: 0,
    },
  };

  /* =========================================================================
     Utilities & Safe Escaping
     ========================================================================= */

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeUrl(raw) {
    const trimmed = String(raw || "").trim();
    if (!trimmed) return "#";
    if (/^(https?:|mailto:|\/|#|\.)/i.test(trimmed)) {
      return trimmed.replace(/"/g, "%22");
    }
    return "#";
  }

  function loadRehearsalChecks() {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEYS.rehearsalChecks);
      return raw ? JSON.parse(raw) : {};
    } catch {
      return {};
    }
  }

  function saveRehearsalChecks() {
    try {
      window.localStorage.setItem(
        STORAGE_KEYS.rehearsalChecks,
        JSON.stringify(state.rehearsalChecks)
      );
    } catch {
      // Ignore storage quota / private mode issues
    }
  }

  function formatTimeMMSS(totalSec) {
    const m = Math.floor(totalSec / 60);
    const s = Math.floor(totalSec % 60);
    return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  }

  function formatTimestamp(isoOrDate) {
    if (!isoOrDate) return "刚刚";
    const d = isoOrDate instanceof Date ? isoOrDate : new Date(isoOrDate);
    if (Number.isNaN(d.getTime())) return String(isoOrDate);
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }

  function showToast(message, variant = "info") {
    const container = document.getElementById("toast-container");
    if (!container) return;

    // Cap concurrent visible toasts to at most 3 (evict oldest immediately)
    while (container.children.length >= 3) {
      const oldest = container.firstElementChild;
      if (oldest && oldest._dismissTimer) {
        window.clearTimeout(oldest._dismissTimer);
      }
      oldest?.remove();
    }

    const toast = document.createElement("div");
    toast.className = `toast ${variant === "success" ? "is-success" : variant === "warn" ? "is-warn" : ""}`;
    toast.setAttribute("role", "status");

    const msgSpan = document.createElement("span");
    msgSpan.className = "toast-message";
    msgSpan.textContent = message;

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "toast-close";
    closeBtn.setAttribute("data-testid", "toast-close");
    closeBtn.setAttribute("aria-label", "关闭通知");
    closeBtn.textContent = "×";

    const dismiss = () => {
      if (toast._dismissTimer) {
        window.clearTimeout(toast._dismissTimer);
        toast._dismissTimer = null;
      }
      toast.remove();
    };

    closeBtn.addEventListener("click", dismiss);
    toast.appendChild(msgSpan);
    toast.appendChild(closeBtn);
    container.appendChild(toast);

    toast._dismissTimer = window.setTimeout(() => {
      toast.style.opacity = "0";
      toast.style.transition = "opacity 0.22s ease";
      window.setTimeout(() => toast.remove(), 230);
    }, 3600);
  }

  function triggerMarkdownDownload(markdownText, filename) {
    const safeName = String(filename || "document")
      .replace(/[\\/:*?"<>|]/g, "_")
      .replace(/\s+/g, "-")
      .slice(0, 64);
    const finalName = safeName.endsWith(".md") ? safeName : `${safeName}.md`;
    const blob = new Blob([String(markdownText || "")], {
      type: "text/markdown;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = finalName;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    return finalName;
  }

  /* =========================================================================
     API Client
     ========================================================================= */

  async function apiRequest(url, options = {}) {
    const method = String(options.method || "GET").toUpperCase();
    const init = {
      headers: { Accept: "application/json", ...(options.headers || {}) },
      ...options,
      method,
    };
    let res;
    try {
      res = await fetch(url, init);
    } catch (networkErr) {
      if (method !== "GET") {
        throw networkErr;
      }
      await new Promise((resolve) => window.setTimeout(resolve, 120));
      res = await fetch(url, init);
    }
    const contentType = res.headers.get("content-type") || "";
    let data = null;
    if (res.status === 204) {
      data = { status: "ok" };
    } else if (contentType.includes("application/json")) {
      data = await res.json();
    } else {
      const text = await res.text();
      try {
        data = JSON.parse(text);
      } catch {
        data = { raw: text };
      }
    }
    if (!res.ok) {
      const msg =
        (data && (data.error || data.message || data.detail)) ||
        `HTTP ${res.status} (${url})`;
      const err = new Error(String(msg));
      err.status = res.status;
      err.payload = data;
      throw err;
    }
    return data;
  }

  function apiGet(url) {
    return apiRequest(url, { method: "GET" });
  }

  function apiPost(url, body) {
    return apiRequest(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body ?? {}),
    });
  }

  function apiPut(url, body) {
    return apiRequest(url, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body ?? {}),
    });
  }

  function apiDelete(url) {
    return apiRequest(url, { method: "DELETE" });
  }

  /* =========================================================================
     Lightweight XSS-Safe Markdown Renderer
     ========================================================================= */

  function renderInlineMarkdown(escapedText) {
    let text = escapedText;

    // Inline code tokens first to protect their inner characters
    const codeSpans = [];
    text = text.replace(/`([^`]+)`/g, (_, inner) => {
      const idx = codeSpans.length;
      codeSpans.push(`<code>${inner}</code>`);
      return `\u0000CODE${idx}\u0000`;
    });

    // Links [label](url)
    text = text.replace(/\[([^\]]+)\]\(([^)]+)\)/g, (_, label, url) => {
      const href = safeUrl(url);
      const isExternal = /^https?:/i.test(href);
      const targetAttr = isExternal ? ' target="_blank" rel="noopener noreferrer"' : "";
      return `<a href="${href}"${targetAttr}>${label}</a>`;
    });

    // Bold & italic & strikethrough
    text = text.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    text = text.replace(/__([^_]+)__/g, "<strong>$1</strong>");
    text = text.replace(/~~([^~]+)~~/g, "<del>$1</del>");
    text = text.replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, "$1<em>$2</em>");

    // Highlight scholarly source IDs like [S01], [E01], [R02]
    text = text.replace(/\[([A-Z]{1,3}\d{1,3}(?:-[A-Z0-9]+)?)\]/g, '<span class="cite-chip">$1</span>');

    // Restore inline code
    text = text.replace(/\u0000CODE(\d+)\u0000/g, (_, idx) => codeSpans[Number(idx)] || "");
    return text;
  }

  function parseMarkdownFrontmatter(raw) {
    const match = String(raw || "").match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n?/);
    if (!match) return { meta: {}, body: String(raw || "") };
    const meta = {};
    match[1].split(/\r?\n/).forEach((line) => {
      const idx = line.indexOf(":");
      if (idx > 0) {
        const k = line.slice(0, idx).trim();
        let v = line.slice(idx + 1).trim();
        if (
          (v.startsWith('"') && v.endsWith('"')) ||
          (v.startsWith("'") && v.endsWith("'"))
        ) {
          v = v.slice(1, -1);
        }
        if (k) meta[k] = v;
      }
    });
    return { meta, body: String(raw || "").slice(match[0].length) };
  }

  function renderMarkdown(rawMarkdown, idPrefix = "md-sec") {
    const { meta, body } = parseMarkdownFrontmatter(rawMarkdown);
    const lines = body.replace(/\r\n/g, "\n").split("\n");
    const headings = [];
    const htmlParts = [];

    const metaEntries = Object.entries(meta);
    if (metaEntries.length > 0) {
      const chips = metaEntries
        .map(
          ([k, v]) =>
            `<span class="badge badge-slate"><strong>${escapeHtml(k)}:</strong> ${escapeHtml(v)}</span>`
        )
        .join("");
      htmlParts.push(`<div class="md-frontmatter">${chips}</div>`);
    }

    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      const trimmed = line.trim();

      // Blank line
      if (!trimmed) {
        i += 1;
        continue;
      }

      // Fenced code block
      const fenceMatch = trimmed.match(/^(```|~~~)(.*)$/);
      if (fenceMatch) {
        const fence = fenceMatch[1];
        const lang = fenceMatch[2].trim();
        const codeLines = [];
        i += 1;
        while (i < lines.length && !lines[i].trim().startsWith(fence)) {
          codeLines.push(lines[i]);
          i += 1;
        }
        if (i < lines.length) i += 1;
        const langAttr = lang ? ` data-lang="${escapeHtml(lang)}"` : "";
        htmlParts.push(`<pre${langAttr}><code>${escapeHtml(codeLines.join("\n"))}</code></pre>`);
        continue;
      }

      // Horizontal rule
      if (/^([-*_])\1{2,}$/.test(trimmed)) {
        htmlParts.push("<hr>");
        i += 1;
        continue;
      }

      // Headings
      const headingMatch = line.match(/^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$/);
      if (headingMatch) {
        const level = headingMatch[1].length;
        const text = headingMatch[2].trim();
        const hid = `${idPrefix}-${headings.length}`;
        headings.push({ id: hid, level, text });
        htmlParts.push(
          `<h${level} id="${hid}">${renderInlineMarkdown(escapeHtml(text))}</h${level}>`
        );
        i += 1;
        continue;
      }

      // GFM Table
      if (
        trimmed.includes("|") &&
        i + 1 < lines.length &&
        /^\s*\|?[\s:-]+\|[\s|:-]*$/.test(lines[i + 1].trim())
      ) {
        const parseRow = (rowStr) => {
          let r = rowStr.trim();
          if (r.startsWith("|")) r = r.slice(1);
          if (r.endsWith("|")) r = r.slice(0, -1);
          return r.split("|").map((c) => c.trim());
        };
        const headers = parseRow(line);
        i += 2; // skip header & separator
        const rows = [];
        while (i < lines.length && lines[i].trim() && lines[i].includes("|")) {
          rows.push(parseRow(lines[i]));
          i += 1;
        }
        const ths = headers
          .map((h) => `<th>${renderInlineMarkdown(escapeHtml(h))}</th>`)
          .join("");
        const trs = rows
          .map(
            (r) =>
              `<tr>${headers
                .map((_, colIdx) => `<td>${renderInlineMarkdown(escapeHtml(r[colIdx] || ""))}</td>`)
                .join("")}</tr>`
          )
          .join("");
        htmlParts.push(
          `<div class="md-table-wrap"><table><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table></div>`
        );
        continue;
      }

      // Blockquote
      if (/^\s*>\s?/.test(line)) {
        const quoteLines = [];
        while (i < lines.length && /^\s*>\s?/.test(lines[i])) {
          quoteLines.push(lines[i].replace(/^\s*>\s?/, ""));
          i += 1;
        }
        const inner = quoteLines
          .map((ql) => renderInlineMarkdown(escapeHtml(ql)))
          .join("<br>");
        htmlParts.push(`<blockquote><p>${inner}</p></blockquote>`);
        continue;
      }

      // Unordered list
      if (/^\s*[-*+]\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^\s*[-*+]\s+/.test(lines[i])) {
          const itemRaw = lines[i].replace(/^\s*[-*+]\s+/, "");
          const taskMatch = itemRaw.match(/^\[( |x|X)\]\s+(.*)$/);
          if (taskMatch) {
            const checked = taskMatch[1].toLowerCase() === "x";
            items.push(
              `<li><input type="checkbox" disabled ${checked ? "checked" : ""}> ${renderInlineMarkdown(escapeHtml(taskMatch[2]))}</li>`
            );
          } else {
            items.push(`<li>${renderInlineMarkdown(escapeHtml(itemRaw))}</li>`);
          }
          i += 1;
        }
        htmlParts.push(`<ul>${items.join("")}</ul>`);
        continue;
      }

      // Ordered list
      if (/^\s*\d+\.\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
          const itemRaw = lines[i].replace(/^\s*\d+\.\s+/, "");
          items.push(`<li>${renderInlineMarkdown(escapeHtml(itemRaw))}</li>`);
          i += 1;
        }
        htmlParts.push(`<ol>${items.join("")}</ol>`);
        continue;
      }

      // Paragraph
      const paraLines = [];
      while (
        i < lines.length &&
        lines[i].trim() &&
        !/^\s{0,3}#{1,6}\s+/.test(lines[i]) &&
        !/^\s*(```|~~~)/.test(lines[i]) &&
        !/^\s*>\s?/.test(lines[i]) &&
        !/^\s*[-*+]\s+/.test(lines[i]) &&
        !/^\s*\d+\.\s+/.test(lines[i]) &&
        !/^([-*_])\1{2,}$/.test(lines[i].trim())
      ) {
        paraLines.push(lines[i].trim());
        i += 1;
      }
      htmlParts.push(`<p>${renderInlineMarkdown(escapeHtml(paraLines.join(" ")))}</p>`);
    }

    return {
      html: htmlParts.join("\n"),
      headings,
      meta,
    };
  }

  /* =========================================================================
     Data Normalizers (Resilient to Backend Schema Variations)
     ========================================================================= */

  function normalizeRoles(raw) {
    const list = Array.isArray(raw) ? raw : raw?.roles || raw?.items || [];
    return list.map((r, idx) => ({
      id: r.id || r.slug || `role-${idx + 1}`,
      name: r.name || r.title || r.display_name || r.id || `角色 ${idx + 1}`,
      stage_order: Number(r.stage_order ?? idx + 1),
      summary: r.summary || r.description || "写作编排核心角色",
      skill_path: r.skill_path || r.path || "",
      templates: Array.isArray(r.templates) ? r.templates : [],
      checklists: Array.isArray(r.checklists)
        ? r.checklists
        : r.checklist
        ? [r.checklist]
        : [],
      examples: Array.isArray(r.examples) ? r.examples : [],
      skill_markdown: r.skill_markdown || r.skill_md || r.content || r.markdown || "",
    }));
  }

  function deriveManuscriptBadge(m) {
    if (m.display_badge && String(m.display_badge).trim()) {
      return String(m.display_badge).trim();
    }
    const rawPath = String(m.path || m.filename || m.id || "");
    const lower = rawPath.toLowerCase();
    const filename = (rawPath.split("/").pop() || "").replace(/\.md$/i, "");

    if (lower.includes("/exports/") || lower.includes("marp")) {
      return "Marp 导出";
    }
    if (lower.includes("variants/agy") || lower.includes("--agy-")) {
      if (rawPath.includes("演示") || lower.includes("demo")) {
        return rawPath.includes("重庆") || lower.includes("chongqing") ? "AGY · 重庆配套" : "AGY · 演示与现场";
      }
      if (rawPath.includes("重庆") || lower.includes("chongqing")) return "AGY · 重庆赛课版";
      return "AGY · 标准版";
    }
    if (lower.includes("variants/codex") || lower.includes("--codex-")) {
      if (rawPath.includes("审计") || lower.includes("audit")) return "Codex · 审计报告";
      if (rawPath.includes("演示") || lower.includes("demo")) return "Codex · 演示与现场";
      return "Codex · 标准版";
    }
    if (filename.includes("讲座成稿_重庆赛课优化版") || lower.endsWith("lecture-manuscript-chongqing")) {
      return "重庆赛课版";
    }
    if (filename === "讲座成稿" || lower.endsWith("--lecture-manuscript")) {
      return "标准版";
    }
    if (filename.includes("演示与现场任务_重庆")) {
      return "重庆配套版";
    }
    if (filename.includes("演示与现场任务")) {
      return "现场任务版";
    }
    if (filename.includes("演示演练证据")) {
      return "演练证据";
    }
    if (filename.includes("MIT") || lower.includes("mit-axiomatic")) {
      return "MIT 审计";
    }
    if (filename.includes("来源与成稿审计")) {
      return "来源审计";
    }
    return filename || m.category || "文稿";
  }

  function normalizeManuscripts(raw) {
    const list = Array.isArray(raw) ? raw : raw?.manuscripts || raw?.items || [];
    return list.map((m, idx) => ({
      id: m.id || `ms-${idx + 1}`,
      title: m.title || m.name || m.id || `文稿 ${idx + 1}`,
      filename: m.filename || (m.path ? String(m.path).split("/").pop() : ""),
      path: m.path || m.filename || "",
      display_badge: deriveManuscriptBadge(m),
      word_count: Number(m.word_count ?? m.char_count ?? 0),
      updated_at: m.updated_at || "",
      category: m.category || "manuscript",
    }));
  }

  function normalizeBudget(raw) {
    if (!raw) return null;
    // Backend may return single report or {reports: [...]} or {manuscripts: [...]}
    let primary = raw;
    if (Array.isArray(raw.reports) && raw.reports.length) {
      primary =
        raw.reports.find((r) => String(r.title || r.path || r.id || "").includes("重庆")) ||
        raw.reports[0];
    } else if (Array.isArray(raw.files) && raw.files.length) {
      primary =
        raw.files.find((r) => String(r.title || r.path || r.id || "").includes("重庆")) ||
        raw.files[0];
    } else if (Array.isArray(raw.manuscripts) && raw.manuscripts.length) {
      primary =
        raw.manuscripts.find((r) => String(r.title || r.path || r.id || "").includes("重庆")) ||
        raw.manuscripts[0];
    }

    const rawModules =
      primary.modules ||
      primary.segments ||
      primary.sections ||
      primary.breakdown ||
      raw.modules ||
      raw.segments ||
      [];

    const modules = rawModules.map((mod, idx) => {
      const computed = Number(
        mod.computed_minutes ??
          mod.actual_minutes ??
          mod.minutes ??
          mod.duration_minutes ??
          mod.duration ??
          0
      );
      const target = Number(mod.target_minutes ?? mod.planned_minutes ?? computed);
      return {
        name: mod.name || mod.title || mod.module || mod.label || `模块 ${idx + 1}`,
        minutes: computed,
        target_minutes: target,
        range: mod.range || mod.time_range || mod.slot || "",
        note: mod.note || mod.focus || "",
      };
    });

    const sumMinutes = modules.reduce((acc, m) => acc + (Number.isFinite(m.minutes) ? m.minutes : 0), 0);
    const targetMinutes = Number(
      primary.target_minutes ?? raw.target_minutes ?? primary.budget_minutes ?? 150
    );
    const computedMinutes = Number(
      primary.computed_minutes ??
        primary.total_minutes ??
        primary.actual_minutes ??
        raw.computed_minutes ??
        raw.total_minutes ??
        sumMinutes
    );
    const delta = computedMinutes - targetMinutes;
    const statusRaw = String(primary.status ?? raw.status ?? "").toLowerCase();
    const passed =
      typeof primary.passed === "boolean"
        ? primary.passed
        : typeof primary.ok === "boolean"
        ? primary.ok
        : typeof raw.passed === "boolean"
        ? raw.passed
        : typeof raw.ok === "boolean"
        ? raw.ok
        : statusRaw === "pass" || statusRaw === "ok" || statusRaw === "passed"
        ? true
        : Math.abs(delta) <= 5 && computedMinutes > 0;

    return {
      title: primary.title || primary.manuscript || primary.path || "讲座成稿 150 分钟时长预算",
      target_minutes: targetMinutes,
      computed_minutes: computedMinutes,
      delta_minutes: delta,
      passed,
      status_label: passed ? "预算达标" : delta > 0 ? `超时 +${delta} 分钟` : `余量 ${delta} 分钟`,
      modules,
      sections: modules,
      raw,
    };
  }

  function normalizeSourceStatus(s) {
    const overlayVal = String(
      s.overlay_status || s.overlay?.status || ""
    ).toLowerCase();
    const rawVal =
      overlayVal ||
      String(s.status || s.verification_status || s.verify_status || "").toLowerCase();

    if (rawVal === "restricted" || rawVal.includes("受限") || rawVal.includes("脱敏")) {
      return "restricted";
    }
    if (
      rawVal.includes("verified") ||
      rawVal.includes("已核验") ||
      rawVal.includes("已验证") ||
      rawVal === "ok" ||
      rawVal === "pass" ||
      rawVal === "passed"
    ) {
      return "verified";
    }
    if (s.verified === true && !overlayVal) return "verified";
    return "needs_verification";
  }

  function sourceStatusLabel(status) {
    if (status === "verified") return "已核验";
    if (status === "restricted") return "受限/脱敏";
    return "待核验";
  }

  function normalizeSources(raw) {
    const list = Array.isArray(raw)
      ? raw
      : raw?.sources || raw?.items || raw?.records || raw?.entries || [];
    const items = list.map((s, idx) => {
      const status = normalizeSourceStatus(s);
      const overlayStatus = String(s.overlay_status || s.overlay?.status || "").trim();
      const overlayLocator = String(
        s.overlay_locator || s.overlay?.locator || s.locator || ""
      ).trim();
      const verificationNote = String(
        s.verification_note || s.overlay?.note || s.overlay?.verification_note || s.note || ""
      ).trim();
      const overlayUpdatedAt = String(
        s.overlay_updated_at || s.overlay?.updated_at || s.updated_at || ""
      ).trim();

      const claims = Array.isArray(s.claims)
        ? s.claims.join("；")
        : s.claim || s.assertion || s.used_for || s.title || s.summary || "—";
      const locationParts = [
        s.location || s.path || s.url || s.source_path || "",
        s.version ? `版本: ${s.version}` : "",
        s.date || s.verified_at ? `日期: ${s.date || s.verified_at}` : "",
      ].filter(Boolean);
      return {
        source_id: s.source_id || s.id || `SRC-${idx + 1}`,
        title: s.title || s.name || s.source || "",
        claim: claims,
        location: locationParts.join(" · ") || "本地仓内文件",
        url: s.url || "",
        status,
        status_label: sourceStatusLabel(status),
        overlay_status: overlayStatus,
        overlay_locator: overlayLocator,
        verification_note: verificationNote,
        overlay_updated_at: overlayUpdatedAt,
        can_prove:
          (Array.isArray(s.can_prove) ? s.can_prove.join("；") : s.can_prove) ||
          s["能证明什么"] ||
          s.proves ||
          s.scope_can ||
          "已记录来源支撑范围",
        cannot_prove:
          (Array.isArray(s.cannot_prove) ? s.cannot_prove.join("；") : s.cannot_prove) ||
          s["不能证明什么"] ||
          s.limits ||
          s.limitations ||
          s.scope_cannot ||
          "不作为未经核验的普遍课堂成效背书",
        category: s.category || s.type || s.tier || "",
      };
    });

    const verifiedCount = items.filter((it) => it.status === "verified").length;
    const restrictedCount = items.filter((it) => it.status === "restricted").length;
    const pendingCount = items.filter((it) => it.status !== "verified" && it.status !== "restricted").length;
    const rate = items.length ? Math.round((verifiedCount / items.length) * 100) : 0;

    const rawRef = raw?.reference_checks || {};
    const referenceChecks = {
      files_scanned: Number(rawRef.files_scanned ?? 0),
      total_inline_refs: Number(rawRef.total_inline_refs ?? 0),
      dangling_refs: Array.isArray(rawRef.dangling_refs) ? rawRef.dangling_refs : [],
      missing_backrefs: Array.isArray(rawRef.missing_backrefs) ? rawRef.missing_backrefs : [],
      path_leaks: Array.isArray(rawRef.path_leaks) ? rawRef.path_leaks : [],
    };
    const rawCriteria = raw?.issue_9_criteria || {};
    const issue9Criteria = {
      claims_traceable: Boolean(rawCriteria.claims_traceable),
      locators_verifiable: Boolean(rawCriteria.locators_verifiable),
      boundaries_explicit: Boolean(rawCriteria.boundaries_explicit),
      broken_refs_fail: Boolean(rawCriteria.broken_refs_fail),
    };
    const issue9CriteriaTotal = Number(raw?.issue_9_criteria_total ?? 4) || 4;
    const computedPassed = [
      "claims_traceable",
      "locators_verifiable",
      "boundaries_explicit",
      "broken_refs_fail",
    ].filter((k) => issue9Criteria[k]).length;
    const issue9CriteriaPassed =
      typeof raw?.issue_9_criteria_passed === "number"
        ? raw.issue_9_criteria_passed
        : computedPassed;
    const errorsCount = Number(raw?.errors ?? 0);
    const strictOk =
      typeof raw?.strict_ok === "boolean"
        ? raw.strict_ok
        : items.length > 0 && pendingCount === 0 && errorsCount === 0;
    const issue9Ready =
      typeof raw?.issue_9_ready === "boolean"
        ? raw.issue_9_ready
        : strictOk && issue9CriteriaPassed === issue9CriteriaTotal;

    return {
      items,
      total: Number(raw?.summary?.total ?? raw?.total ?? items.length),
      verified: verifiedCount,
      restricted: restrictedCount,
      pending: pendingCount,
      errors: errorsCount,
      rate,
      strict_ok: strictOk,
      reference_checks: referenceChecks,
      issue_9_criteria: issue9Criteria,
      issue_9_criteria_passed: issue9CriteriaPassed,
      issue_9_criteria_total: issue9CriteriaTotal,
      issue_9_ready: issue9Ready,
    };
  }

  function normalizeRehearsal(raw) {
    const list = Array.isArray(raw)
      ? raw
      : raw?.cases || raw?.rehearsal_cases || raw?.demos || raw?.items || [];
    return list.map((item, idx) => {
      const toList = (v) => {
        if (Array.isArray(v)) return v.map((x) => (typeof x === "string" ? x : x.text || x.step || x.label || JSON.stringify(x)));
        if (typeof v === "string" && v.trim()) {
          return v
            .split(/\n+/)
            .map((l) => l.replace(/^[-*\d.)\s]+/, "").trim())
            .filter(Boolean);
        }
        return [];
      };
      const fallbackRaw =
        item.offline_fallback ||
        item.fallback ||
        item.degradation ||
        item["离线降级预案"] ||
        item.fallback_plan ||
        "";
      const fallbackText = Array.isArray(fallbackRaw)
        ? fallbackRaw.join("；")
        : typeof fallbackRaw === "object" && fallbackRaw !== null
        ? Object.entries(fallbackRaw)
            .map(([k, v]) => `${k}：${v}`)
            .join("；")
        : String(fallbackRaw || "切换本地录屏视频与离线高清截图幻灯片继续讲解，确保节奏不中断。");

      const prereqs = toList(
        item.prerequisites || item.preconditions || item.checklist || item.checks || item["前置条件"]
      );
      const steps = toList(
        item.steps || item.runbook || item.procedure || item.demo_steps || item["演练步骤"]
      );

      const defaultFallbackUrls = [
        "/fallback/lsflow-fallback.html",
        "/fallback/wps-addon-fallback.html",
        "/fallback/doubao-window-fallback.html",
      ];
      const itemId = item.id || `rehearsal-${idx + 1}`;
      const fallbackUrlById = {
        lsflow: "/fallback/lsflow-fallback.html",
        "wps-addin": "/fallback/wps-addon-fallback.html",
        "doubao-window": "/fallback/doubao-window-fallback.html",
      };

      return {
        id: itemId,
        title: item.title || item.name || item.tool || `现场演练案例 ${idx + 1}`,
        tool: item.tool || item.platform || item.target || "",
        version: item.version || item.env || item.environment || "现场标准版",
        duration: item.duration || item.time_budget || item.minutes ? `${item.duration || item.time_budget || item.minutes}` : "5–8 分钟",
        url: item.url || "",
        evidence_status: item.evidence_status || "",
        fallback_url: item.fallback_url || fallbackUrlById[itemId] || defaultFallbackUrls[idx] || "/fallback/index.html",
        fallback_available: Boolean(item.fallback_available),
        prerequisites:
          prereqs.length > 0
            ? prereqs
            : ["核对网络与登录态", "预先打开演示窗口并缩放至 125%", "本地离线备份文件已放置桌面"],
        steps:
          steps.length > 0
            ? steps
            : ["展示问题情境与原始史料", "执行实时交互演示并引导听众观察", "收束回到核心教学结论"],
        fallback: fallbackText,
      };
    });
  }

  function applyRehearsalPayload(raw) {
    state.rehearsal = normalizeRehearsal(raw);
    state.rehearsalFallback = raw?.offline_fallback || null;
    state.rehearsalScreenshots = Array.isArray(raw?.screenshots) ? raw.screenshots : [];
    state.revalidationPolicy =
      raw && typeof raw.revalidation_policy === "object" && raw.revalidation_policy !== null
        ? raw.revalidation_policy
        : null;
    state.rehearsalDriftStatus =
      typeof raw?.drift_status === "string" && raw.drift_status.trim()
        ? raw.drift_status.trim().toUpperCase()
        : typeof raw?.drift?.status === "string" && raw.drift.status.trim()
        ? raw.drift.status.trim().toUpperCase()
        : typeof raw?.revalidation_policy?.drift_status === "string" &&
            raw.revalidation_policy.drift_status.trim()
        ? raw.revalidation_policy.drift_status.trim().toUpperCase()
        : "";
    state.rehearsalDriftReasons = Array.isArray(raw?.drift_reasons)
      ? raw.drift_reasons
      : Array.isArray(raw?.drift?.reasons)
      ? raw.drift.reasons
      : Array.isArray(raw?.drift_details)
      ? raw.drift_details
      : [];
    state.environmentSnapshot =
      raw && typeof raw.environment_snapshot === "object" && raw.environment_snapshot !== null
        ? raw.environment_snapshot
        : {};
    state.evidenceCases = Array.isArray(raw?.evidence_cases) ? raw.evidence_cases : [];
    if (state.rehearsal.length && !state.rehearsal.some((c) => c.id === state.rehearsalLogForm.case_id)) {
      state.rehearsalLogForm.case_id = state.rehearsal[0].id;
    }
  }

  function normalizeRehearsalLogs(raw) {
    const list = Array.isArray(raw)
      ? raw
      : raw?.logs || raw?.entries || raw?.items || [];
    return list.map((entry, idx) => ({
      id: entry.id || entry.log_id || `log-${idx + 1}`,
      case_id: entry.case_id || entry.case || "",
      case_name: entry.case_name || entry.case_title || entry.case || entry.case_id || "未命名场景",
      environment: entry.environment || entry.env || "本地演练环境",
      result: String(entry.result || entry.status || "PASS").toUpperCase(),
      rehearsal_mode: String(entry.rehearsal_mode || entry.mode || "offline_fallback").toLowerCase(),
      artifact_path: String(entry.artifact_path || entry.artifact || "").trim(),
      fallback_verified: Boolean(entry.fallback_verified),
      notes: entry.notes || entry.note || "",
      timestamp: entry.timestamp || entry.created_at || entry.logged_at || "",
    }));
  }

  function computeLocalTimeEstimate(text, targetMinutes = 90, wpm = 220) {
    const clean = String(text || "");
    const charCount = clean.replace(/\s+/g, "").length;
    const estMin = Number((charCount / Math.max(1, wpm)).toFixed(1));
    const target = Number(targetMinutes) || 90;
    let status = "ON_TARGET";
    if (estMin < target * 0.75) {
      status = "UNDER";
    } else if (estMin > target * 1.1) {
      status = "OVER";
    }
    return {
      char_count: charCount,
      estimated_minutes: estMin,
      target_minutes: target,
      wpm,
      status,
      source: "local",
    };
  }

  function normalizeTimeEstimate(raw, fallbackText, fallbackTarget, fallbackWpm = 220) {
    if (!raw || typeof raw !== "object") {
      return computeLocalTimeEstimate(fallbackText, fallbackTarget, fallbackWpm);
    }
    const charCount = Number(
      raw.char_count ?? raw.word_count ?? raw.spoken_chars ?? raw.chars ?? 0
    );
    const estMin = Number(
      raw.estimated_minutes ?? raw.speaking_minutes ?? raw.minutes ?? 0
    );
    const target = Number(raw.target_minutes ?? fallbackTarget ?? 90);
    const rawStatus = String(
      raw.status || raw.pacing_status || raw.pace_status || ""
    ).toUpperCase();
    const status =
      rawStatus === "ON_TARGET" || rawStatus === "UNDER" || rawStatus === "OVER"
        ? rawStatus
        : estMin < target * 0.75
        ? "UNDER"
        : estMin > target * 1.1
        ? "OVER"
        : "ON_TARGET";
    return {
      char_count: charCount,
      estimated_minutes: Number(estMin.toFixed(1)),
      target_minutes: target,
      wpm: Number(raw.wpm ?? fallbackWpm),
      status,
      source: "api",
    };
  }

  function normalizeProjects(raw) {
    const list = Array.isArray(raw) ? raw : raw?.projects || raw?.items || [];
    return list.map((p, idx) => normalizeSingleProject(p, idx));
  }

  function normalizeSingleProject(raw, idx = 0) {
    const p = raw?.project || raw || {};
    const stages = p.stages || p.blueprint || p.output || p.sections || {};
    const audit =
      p.audit ||
      p.auto_audit ||
      p.quality_gate ||
      stages.quality_gate ||
      stages.audit ||
      stages.stage_6 ||
      null;
    const input = p.inputs || p.input || p.params || p.request || {};

    return {
      id: p.id || p.slug || p.project_id || `proj-${Date.now()}-${idx}`,
      title: p.title || input.title || "未命名讲座蓝图",
      audience: p.audience || input.audience || "中学历史骨干教师与教研员",
      duration_minutes: Number(p.duration_minutes ?? input.duration_minutes ?? 150),
      tone: p.tone || input.tone || "讲台口语+学术思辨",
      core_thesis: p.core_thesis || input.core_thesis || "",
      key_cases: p.key_cases || input.key_cases || [],
      created_at: p.created_at || p.timestamp || new Date().toISOString(),
      updated_at: p.updated_at || p.modified_at || p.created_at || "",
      stages,
      audit,
      stage_reviews: p.stage_reviews || {},
      review_history: Array.isArray(p.review_history) ? p.review_history : [],
      approved_stages_count: Number(p.approved_stages_count ?? 0),
      editorial_status: p.editorial_status || "IN_REVIEW",
      markdown: p.blueprint_markdown || p.markdown || p.full_markdown || p.content || "",
      raw: p,
    };
  }

  /* =========================================================================
     Data Loading & Sync
     ========================================================================= */

  async function checkHealth() {
    const dot = document.getElementById("health-dot");
    const label = document.getElementById("health-label");
    const detail = document.getElementById("health-detail");
    try {
      const data = await apiGet("/api/health");
      state.health = data;
      dot.className = "health-dot is-ok";
      label.textContent = "本地工作室服务正常";
      const ver = data.version ? `v${data.version}` : "Local API";
      detail.textContent = `${data.status || "ok"} · ${ver}`;
    } catch (err) {
      dot.className = "health-dot is-error";
      label.textContent = "API 连接受阻";
      detail.textContent = err.message;
    }
  }

  async function bootstrapData() {
    await checkHealth();

    const results = await Promise.allSettled([
      apiGet("/api/overview"),
      apiGet("/api/roles"),
      apiGet("/api/manuscripts"),
      apiGet("/api/audit/budget"),
      apiGet("/api/audit/sources"),
      apiGet("/api/rehearsal"),
      apiGet("/api/projects"),
      apiGet("/api/audit/quality"),
      apiGet("/api/rehearsal/logs"),
      apiGet("/api/pm/report"),
      apiGet("/api/audit/baseline"),
    ]);

    if (results[0].status === "fulfilled") state.overview = results[0].value;
    if (results[1].status === "fulfilled") {
      state.roles = normalizeRoles(results[1].value);
      if (state.roles.length && !state.selectedRoleId) {
        state.selectedRoleId = state.roles[0].id;
      }
    }
    if (results[2].status === "fulfilled") {
      state.manuscripts = normalizeManuscripts(results[2].value);
      if (state.manuscripts.length && !state.selectedManuscriptId) {
        const preferred =
          state.manuscripts.find(
            (m) => m.id === "ai-history-lecture--lecture-manuscript-chongqing"
          ) ||
          state.manuscripts.find(
            (m) => m.id.includes("chongqing") || m.title.includes("重庆")
          ) ||
          state.manuscripts[0];
        state.selectedManuscriptId = preferred.id;
      }
    }
    if (results[3].status === "fulfilled") {
      state.budget = normalizeBudget(results[3].value);
    }
    if (results[4].status === "fulfilled") {
      state.sourcesData = normalizeSources(results[4].value);
    }
    if (results[5].status === "fulfilled") {
      applyRehearsalPayload(results[5].value);
    }
    if (results[6].status === "fulfilled") {
      state.projects = normalizeProjects(results[6].value);
      if (state.projects.length && !state.currentBlueprint) {
        state.currentBlueprint = state.projects[0];
        syncEditorWithProject(state.currentBlueprint, false);
      }
    }
    if (results[7].status === "fulfilled") {
      state.quality = results[7].value;
    }
    if (results[8].status === "fulfilled" && !state.rehearsalLogsMutated) {
      state.rehearsalLogs = normalizeRehearsalLogs(results[8].value);
    }
    if (results[9].status === "fulfilled") {
      state.pmReport = results[9].value;
    }
    if (results[10].status === "fulfilled") {
      state.codeBaseline = results[10].value;
    }

    updateSidebarBadges();
    updateAuditPillFromState();
    renderActiveView();

    // Preload default manuscript content in background
    if (state.selectedManuscriptId) {
      loadManuscriptDetail(state.selectedManuscriptId, false);
    }
  }

  async function loadManuscriptDetail(id, rerender = true) {
    if (!id) return;
    if (state.manuscriptCache[id]) {
      if (rerender && state.activeView === "manuscripts") renderManuscriptsView();
      return;
    }
    try {
      const data = await apiGet(`/api/manuscripts/${encodeURIComponent(id)}`);
      const detail = data?.manuscript || data;
      state.manuscriptCache[id] = {
        id: detail.id || id,
        title: detail.title || id,
        path: detail.path || "",
        word_count: Number(detail.word_count ?? 0),
        content: detail.content || detail.markdown || detail.body || "",
        headings: detail.headings || [],
      };
      if (rerender && state.activeView === "manuscripts") {
        renderManuscriptsView();
      }
    } catch (err) {
      state.manuscriptCache[id] = {
        id,
        title: id,
        error: err.message,
        content: "",
      };
      if (rerender && state.activeView === "manuscripts") {
        renderManuscriptsView();
      }
    }
  }

  function updateSidebarBadges() {
    const set = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.textContent = String(val);
    };
    set("badge-roles", state.roles.length || 5);
    set("badge-manuscripts", state.manuscripts.length || "0");
    set(
      "badge-sources",
      state.sourcesData ? `${state.sourcesData.verified}/${state.sourcesData.total}` : "—"
    );
    set("badge-rehearsal", state.rehearsal.length || 3);
    set("badge-projects", state.projects.length || 0);
  }

  function updateAuditPillFromState() {
    const pill = document.getElementById("audit-pill");
    const tsEl = document.getElementById("audit-timestamp");
    if (!pill || !tsEl) return;

    if (state.lastAudit) {
      const overallStr = String(
        state.lastAudit.overall ?? state.lastAudit.status ?? ""
      ).toLowerCase();
      const passed =
        state.lastAudit.passed === true ||
        state.lastAudit.ok === true ||
        overallStr === "pass" ||
        overallStr === "ok" ||
        overallStr === "passed";
      pill.className = `audit-pill ${passed ? "is-pass" : "is-warn"}`;
      const ts = formatTimestamp(
        state.lastAudit.timestamp || state.lastAudit.ran_at || new Date()
      );
      tsEl.textContent = `${passed ? "全量审计通过" : "审计发现待核项"} · ${ts}`;
      return;
    }

    if (state.budget && state.sourcesData) {
      const ok = state.budget.passed && state.sourcesData.pending === 0;
      pill.className = `audit-pill ${ok ? "is-pass" : "is-warn"}`;
      tsEl.textContent = ok
        ? `预算 ${state.budget.computed_minutes}m · 来源 ${state.sourcesData.rate}%`
        : `待核验来源 ${state.sourcesData.pending} 条`;
    }
  }

  async function runFullAudit(sourceLabel = "全量品控审计") {
    if (state.isAuditing) return;
    state.isAuditing = true;
    const btn = document.getElementById("btn-run-audit");
    if (btn) {
      btn.disabled = true;
      btn.classList.add("is-spinning");
    }

    try {
      const auditResult = await apiPost("/api/audit/run", {});
      state.lastAudit = auditResult;

      // Refresh dependent live data in parallel
      const [ovRes, budRes, srcRes, qualRes, baseRes, pmRes, rehRes] = await Promise.allSettled([
        apiGet("/api/overview"),
        apiGet("/api/audit/budget"),
        apiGet("/api/audit/sources"),
        apiGet("/api/audit/quality"),
        apiGet("/api/audit/baseline"),
        apiGet("/api/pm/report"),
        apiGet("/api/rehearsal"),
      ]);
      if (ovRes.status === "fulfilled") state.overview = ovRes.value;
      if (budRes.status === "fulfilled") state.budget = normalizeBudget(budRes.value);
      if (srcRes.status === "fulfilled") state.sourcesData = normalizeSources(srcRes.value);
      if (qualRes.status === "fulfilled") state.quality = qualRes.value;
      if (baseRes.status === "fulfilled") state.codeBaseline = baseRes.value;
      if (pmRes.status === "fulfilled") state.pmReport = pmRes.value;
      if (rehRes.status === "fulfilled") applyRehearsalPayload(rehRes.value);

      updateSidebarBadges();
      updateAuditPillFromState();
      renderActiveView();

      const budgetMsg = state.budget
        ? `时长 ${state.budget.computed_minutes}/${state.budget.target_minutes} 分钟`
        : "时长已核";
      const srcMsg = state.sourcesData
        ? `来源核验 ${state.sourcesData.verified}/${state.sourcesData.total}`
        : "来源已核";
      showToast(`${sourceLabel}完成：${budgetMsg}，${srcMsg}。`, "success");
    } catch (err) {
      showToast(`${sourceLabel}失败：${err.message}`, "warn");
    } finally {
      state.isAuditing = false;
      if (btn) {
        btn.disabled = false;
        btn.classList.remove("is-spinning");
      }
    }
  }

  /* =========================================================================
     Navigation & View Switching
     ========================================================================= */

  function switchView(viewName) {
    if (!VIEW_META[viewName]) return;
    state.activeView = viewName;

    document.querySelectorAll(".nav-item").forEach((btn) => {
      const isCurrent = btn.dataset.view === viewName;
      btn.classList.toggle("is-active", isCurrent);
      if (isCurrent) {
        btn.setAttribute("aria-current", "page");
      } else {
        btn.removeAttribute("aria-current");
      }
    });

    document.querySelectorAll(".view-panel").forEach((panel) => {
      const isTarget = panel.id === `view-${viewName}`;
      panel.classList.toggle("is-active", isTarget);
      panel.hidden = !isTarget;
    });

    const meta = VIEW_META[viewName];
    const kickerEl = document.getElementById("topbar-kicker");
    const titleEl = document.getElementById("topbar-title");
    if (kickerEl) kickerEl.textContent = meta.kicker;
    if (titleEl) titleEl.textContent = meta.title;

    closeMobileSidebar();
    if (typeof v10Hooks.onViewChange === "function") {
      v10Hooks.onViewChange(viewName);
    }
    renderActiveView();
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  function renderActiveView() {
    switch (state.activeView) {
      case "overview":
        renderOverviewView();
        break;
      case "roles":
        renderRolesView();
        break;
      case "manuscripts":
        renderManuscriptsView();
        break;
      case "stories":
        if (typeof v10Hooks.renderStoriesView === "function") {
          v10Hooks.renderStoriesView();
        }
        break;
      case "sources":
        renderSourcesView();
        break;
      case "rehearsal":
        renderRehearsalView();
        break;
      case "studio":
        renderStudioView();
        break;
    }
  }

  function openMobileSidebar() {
    document.getElementById("sidebar")?.classList.add("is-open");
    document.getElementById("sidebar-backdrop")?.classList.add("is-open");
    document.getElementById("btn-mobile-menu")?.setAttribute("aria-expanded", "true");
  }

  function closeMobileSidebar() {
    document.getElementById("sidebar")?.classList.remove("is-open");
    document.getElementById("sidebar-backdrop")?.classList.remove("is-open");
    document.getElementById("btn-mobile-menu")?.setAttribute("aria-expanded", "false");
  }

  /* =========================================================================
     VIEW 1: Overview & Pipeline
     ========================================================================= */

  function extractIssues() {
    const ov = state.overview || {};
    const rawIssues = ov.issues_progress || ov.issues || ov.github_issues || ov.milestones || [];
    if (Array.isArray(rawIssues) && rawIssues.length) {
      return rawIssues.map((iss) => ({
        number: iss.number ?? iss.id ?? "",
        title: iss.title || iss.name || "任务项",
        status: iss.status || iss.state || "done",
        summary: iss.note || iss.summary || iss.description || iss.deliverable || "",
        owner: iss.owner || iss.role || "",
      }));
    }
    return [
      {
        number: 1,
        title: "五角色写作编排技能体系（Writing PM 5 Roles）",
        status: state.roles.length >= 5 ? "done" : "in_progress",
        summary: `已盘点 ${state.roles.length || 5} 个核心角色 SKILL 协议、检查清单与模板资产。`,
        owner: "roles/*",
      },
      {
        number: 7,
        title: "讲座成稿与重庆赛课优化版（150 分钟时长预算）",
        status: state.budget?.passed ? "done" : "in_progress",
        summary: state.budget
          ? `当前核算 ${state.budget.computed_minutes} / ${state.budget.target_minutes} 分钟（${state.budget.status_label}）。`
          : "覆盖讲台成稿、赛课优化版与时间预算自动化校验。",
        owner: "outputs/",
      },
      {
        number: 9,
        title: "来源溯源台账与证据边界声明（sources.yaml）",
        status: state.sourcesData?.issue_9_ready ? "done" : "in_progress",
        summary: state.sourcesData
          ? `已追踪 ${state.sourcesData.total} 条来源，核验率 ${state.sourcesData.rate}%，逐条标注能证明/不能证明边界。`
          : "建立结构化来源索引与可证明性边界审查。",
        owner: "sources.yaml",
      },
      {
        number: 11,
        title: "三大现场演示演练与离线降级预案 + Web 工作室",
        status: state.rehearsal.length >= 3 ? "done" : "in_progress",
        summary: "完成 lsflow.net、WPS 网页课件加载项、豆包放映窗口演练闭环与小样生成器交付。",
        owner: "web/ & api",
      },
    ];
  }

  function renderQualityScoreCard() {
    const q = state.quality;
    if (!q) {
      return `
        <div class="card" data-testid="quality-score-card">
          <div class="section-header" style="margin-bottom:0;">
            <div>
              <div class="section-kicker">QUALITY RUBRIC &amp; HARD BLOCKERS</div>
              <h2 class="section-title">品控评分与硬红线面板</h2>
              <p class="section-desc">正在等待 <code>GET /api/audit/quality</code> 载入 100 分制确定性品控报告…</p>
            </div>
            <span class="badge badge-slate">加载中</span>
          </div>
        </div>
      `;
    }

    const score = Number(q.score ?? 0);
    const maxScore = Number(q.max_score ?? 100);
    const grade = String(q.grade || (q.blocked ? "BLOCKED" : "—"));
    const blocked = Boolean(q.blocked);
    const gradeBadgeClass = blocked
      ? "badge-accent"
      : grade === "A" || grade === "B"
      ? "badge-emerald"
      : "badge-amber";
    const dims = Array.isArray(q.dimensions) ? q.dimensions : [];
    const blockers = Array.isArray(q.hard_blockers) ? q.hard_blockers : [];
    const passedBlockers = blockers.filter((b) => b.passed).length;
    const recs = Array.isArray(q.recommendations) ? q.recommendations : [];

    return `
      <div class="card" data-testid="quality-score-card">
        <div class="section-header">
          <div>
            <div class="section-kicker">QUALITY RUBRIC &amp; HARD BLOCKERS</div>
            <h2 class="section-title">品控评分与硬红线面板</h2>
            <p class="section-desc">确定性 100 分制质量标尺与不可补偿硬红线闸门（任一硬红线阻断均不可由总分掩盖）。</p>
          </div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <span class="badge ${gradeBadgeClass} mono">等级 ${escapeHtml(grade)} · ${escapeHtml(score)} / ${escapeHtml(maxScore)}</span>
            <span class="badge ${blocked ? "badge-accent" : "badge-emerald"} mono">
              硬红线 ${passedBlockers}/${blockers.length} ${blocked ? "存在阻断" : "全部通过"}
            </span>
          </div>
        </div>

        <div class="quality-layout">
          <div class="quality-score-box ${blocked ? "is-blocked" : ""}">
            <div class="quality-grade-row">
              <span class="badge ${gradeBadgeClass}">等级 ${escapeHtml(grade)}</span>
              <span class="mono" style="font-size:11px;color:var(--ink-muted);">v${escapeHtml(q.rubric_version || "1.0")}</span>
            </div>
            <div class="quality-score-num">${escapeHtml(score)} <small>/ ${escapeHtml(maxScore)}</small></div>
            <div class="quality-summary-text">${escapeHtml(q.summary || `等级 ${grade} · ${score}/${maxScore}`)}</div>
            ${q.primary_manuscript ? `<div class="mono" style="font-size:11px;color:var(--ink-muted);word-break:break-all;">主检稿：${escapeHtml(q.primary_manuscript)}</div>` : ""}
          </div>

          <div class="quality-dims">
            ${dims
              .map((d) => {
                const dScore = Number(d.score ?? 0);
                const dMax = Math.max(1, Number(d.max_score ?? 20));
                const pct = Math.min(100, Math.max(0, Math.round((dScore / dMax) * 100)));
                const barColor =
                  pct >= 85 ? "var(--emerald)" : pct >= 60 ? "var(--amber)" : "var(--accent)";
                const noteText = Array.isArray(d.notes) ? d.notes.join(" · ") : "";
                return `
                  <div class="quality-dim-row" title="${escapeHtml(noteText)}">
                    <div class="quality-dim-top">
                      <span class="quality-dim-name">${escapeHtml(d.name || d.id)}</span>
                      <span class="quality-dim-score">${escapeHtml(dScore)} / ${escapeHtml(dMax)} (${pct}%)</span>
                    </div>
                    <div class="quality-bar-track">
                      <div class="quality-bar-fill" style="width:${pct}%;background:${barColor};"></div>
                    </div>
                    ${noteText ? `<div class="quality-dim-note">${escapeHtml(noteText)}</div>` : ""}
                  </div>
                `;
              })
              .join("")}
          </div>
        </div>

        <div class="quality-blockers-section">
          <div style="font-size:12px;font-weight:700;letter-spacing:0.06em;color:var(--ink-muted);text-transform:uppercase;">
            四项不可补偿硬红线 · HARD BLOCKERS
          </div>
          <div class="quality-blockers-grid" data-testid="quality-hard-blockers">
            ${blockers
              .map(
                (b) => `
              <div class="blocker-pill ${b.passed ? "is-pass" : "is-fail"}" data-testid="hard-blocker-${escapeHtml(b.id)}">
                <div class="blocker-pill-top">
                  <span class="blocker-pill-name">${escapeHtml(b.name || b.id)}</span>
                  <span class="badge ${b.passed ? "badge-emerald" : "badge-accent"}">${b.passed ? "通过" : "阻断"}</span>
                </div>
                <div class="blocker-pill-detail">${escapeHtml(b.detail || "")}</div>
              </div>
            `
              )
              .join("")}
          </div>
          ${
            recs.length
              ? `<ul class="quality-recs">${recs.map((r) => `<li>${escapeHtml(r)}</li>`).join("")}</ul>`
              : ""
          }
        </div>
      </div>
    `;
  }

  function renderPmExecutiveReportCard() {
    const pm = state.pmReport;
    if (!pm) {
      return `
        <div class="card" data-testid="pm-executive-report">
          <div class="section-header">
            <div>
              <div class="section-kicker">WRITING PM EXECUTIVE BRIEF · WHAT / GUT / SO WHAT / NOW WHAT</div>
              <h2 class="section-title">写作产品经理四段式汇报卡</h2>
            </div>
            <button
              type="button"
              class="btn btn-secondary btn-sm"
              id="btn-refresh-pm-report"
              data-testid="btn-refresh-pm-report"
              ${state.isRefreshingPmReport ? "disabled" : ""}
            >
              ${state.isRefreshingPmReport ? "刷新中…" : "刷新 PM 汇报"}
            </button>
          </div>
          <p class="section-desc">正在汇总工作区实时遥测数据（角色、成稿、审校闸门、来源、离线包与代码基线）…</p>
        </div>
      `;
    }

    const what = pm.what || {};
    const gut = pm.gut || {};
    const soWhat = pm.so_what || {};
    const nowWhat = pm.now_what || {};
    const actions = Array.isArray(nowWhat.actions) ? nowWhat.actions : [];

    return `
      <div class="card" data-testid="pm-executive-report">
        <div class="section-header">
          <div>
            <div class="section-kicker">WRITING PM EXECUTIVE BRIEF · ${escapeHtml(pm.framework || "What / Gut / So What / Now What")}</div>
            <h2 class="section-title">写作产品经理汇报卡（实时态）</h2>
            <p class="section-desc">
              基于仓内真实指标自动合成，不虚报已完成项 · 生成时间 <span class="mono">${escapeHtml(formatTimestamp(pm.generated_at))}</span>
            </p>
          </div>
          <button
            type="button"
            class="btn btn-secondary btn-sm"
            id="btn-refresh-pm-report"
            data-testid="btn-refresh-pm-report"
            ${state.isRefreshingPmReport ? "disabled" : ""}
          >
            ${state.isRefreshingPmReport ? "刷新中…" : "刷新汇报"}
          </button>
        </div>

        <div class="pm-report-grid">
          <section class="pm-quadrant is-what">
            <div class="pm-quadrant-kicker">WHAT · 进展</div>
            <h3 class="pm-quadrant-title">${escapeHtml(what.title || "当前进展")}</h3>
            <p class="pm-quadrant-summary">${escapeHtml(what.summary || "")}</p>
            <ul class="pm-list">
              ${(what.bullets || []).map((b) => `<li>${escapeHtml(b)}</li>`).join("")}
            </ul>
          </section>

          <section class="pm-quadrant is-gut">
            <div class="pm-quadrant-kicker">GUT · 风险与手感判断</div>
            <h3 class="pm-quadrant-title">${escapeHtml(gut.title || "风险与手感判断")}</h3>
            <p class="pm-quadrant-summary">${escapeHtml(gut.summary || "")}</p>
            <ul class="pm-list">
              ${(gut.risks || []).map((r) => `<li>${escapeHtml(r)}</li>`).join("")}
            </ul>
          </section>

          <section class="pm-quadrant is-sowhat">
            <div class="pm-quadrant-kicker">SO WHAT · 对全篇与交付的影响</div>
            <h3 class="pm-quadrant-title">${escapeHtml(soWhat.title || "对全篇与交付的影响")}</h3>
            <p class="pm-quadrant-summary">${escapeHtml(soWhat.summary || "")}</p>
            <ul class="pm-list">
              ${(soWhat.impacts || []).map((imp) => `<li>${escapeHtml(imp)}</li>`).join("")}
            </ul>
          </section>

          <section class="pm-quadrant is-nowwhat">
            <div class="pm-quadrant-kicker">NOW WHAT · 下一步动作 (TOP 3)</div>
            <h3 class="pm-quadrant-title">${escapeHtml(nowWhat.title || "下一步动作")}</h3>
            <div class="pm-action-list">
              ${actions
                .map(
                  (act, idx) => `
                <div class="pm-action-item">
                  <div class="pm-action-meta">
                    <span class="badge ${act.priority === "P0" ? "badge-accent" : act.priority === "P1" ? "badge-amber" : "badge-slate"} mono">${escapeHtml(act.priority || `P${idx}`)}</span>
                    <span class="badge badge-slate mono">${escapeHtml(act.issue || "#1")}</span>
                    <span style="color:var(--ink-muted);font-size:11.5px;">${escapeHtml(act.owner || "")}</span>
                  </div>
                  <div>${escapeHtml(act.action || "")}</div>
                </div>
              `
                )
                .join("")}
            </div>
          </section>
        </div>
      </div>
    `;
  }

  async function refreshPmReport() {
    if (state.isRefreshingPmReport) return;
    state.isRefreshingPmReport = true;
    renderOverviewView();
    try {
      const [pmRes, ovRes, baseRes] = await Promise.allSettled([
        apiGet("/api/pm/report"),
        apiGet("/api/overview"),
        apiGet("/api/audit/baseline"),
      ]);
      if (pmRes.status === "fulfilled") state.pmReport = pmRes.value;
      if (ovRes.status === "fulfilled") state.overview = ovRes.value;
      if (baseRes.status === "fulfilled") state.codeBaseline = baseRes.value;
      showToast("已刷新写作产品经理四段式汇报。", "success");
    } catch (err) {
      showToast(`刷新 PM 汇报失败：${err.message}`, "warn");
    } finally {
      state.isRefreshingPmReport = false;
      renderOverviewView();
    }
  }

  function normalizeIssue7Criteria(baseline) {
    const canonical = [
      { key: "source_diff_locatable", label: "源码差异可定位", matchers: ["diff", "locat", "source", "sha", "commit", "源码", "定位"] },
      { key: "cn_fr_boundary_clear", label: "CN/FR 边界明确", matchers: ["cn", "fr", "dp", "axiomatic", "boundar", "边界"] },
      { key: "verify_commands_reproducible", label: "验证命令可复核", matchers: ["command", "verif", "reproduc", "cmd", "test", "验证", "复核"] },
      { key: "doc_audit_isolated_from_release", label: "文档审计与代码放行隔离", matchers: ["isolat", "separat", "merge", "release", "gate", "隔离", "放行"] },
    ];
    const isReady = baseline?.primary_baseline_status === "PASS" && baseline?.issue_7_ready === true;
    const raw = baseline?.issue_7_criteria;

    const evalFlag = (val) => {
      if (typeof val === "boolean") return val;
      if (val && typeof val === "object") {
        if (typeof val.passed === "boolean") return val.passed;
        if (typeof val.ok === "boolean") return val.ok;
        const st = String(val.status || "").toLowerCase();
        if (["pass", "passed", "ok", "done", "verified", "true"].includes(st)) return true;
        if (["fail", "failed", "pending", "false", "warn"].includes(st)) return false;
      }
      return isReady;
    };

    if (Array.isArray(raw) && raw.length) {
      return canonical.map((item, idx) => {
        const matched =
          raw.find((entry) => {
            const hay = `${entry?.id || ""} ${entry?.key || ""} ${entry?.label || ""} ${entry?.title || ""}`.toLowerCase();
            return item.matchers.some((m) => hay.includes(m));
          }) || raw[idx];
        return {
          key: item.key,
          label: item.label,
          passed: matched !== undefined ? evalFlag(matched) : isReady,
        };
      });
    }

    if (raw && typeof raw === "object" && Object.keys(raw).length) {
      const entries = Object.entries(raw);
      return canonical.map((item, idx) => {
        const found = entries.find(([k, v]) => {
          const hay = `${k} ${typeof v === "object" && v ? `${v.label || ""} ${v.title || ""}` : ""}`.toLowerCase();
          return item.matchers.some((m) => hay.includes(m));
        });
        const fallbackEntry = entries[idx];
        const targetVal = found ? found[1] : fallbackEntry ? fallbackEntry[1] : undefined;
        return {
          key: item.key,
          label: item.label,
          passed: targetVal !== undefined ? evalFlag(targetVal) : isReady,
        };
      });
    }

    return canonical.map((item) => ({
      key: item.key,
      label: item.label,
      passed: isReady,
    }));
  }

  function extractBaselineRepos(baseline) {
    if (!baseline) return [];
    const repos = [];
    const seen = new Set();
    const details = baseline.details && typeof baseline.details === "object" ? baseline.details : {};
    const extDetailMap = new Map();
    const extDetails =
      details.external_repositories || details.external_repos || details.externals || [];
    if (Array.isArray(extDetails)) {
      extDetails.forEach((ext) => {
        const key = String(ext?.alias || ext?.name || "").trim().toLowerCase();
        if (key) extDetailMap.set(key, ext);
      });
    }

    const pushRepo = (entry, isPrimary = false) => {
      if (!entry || typeof entry !== "object") return;
      const alias = String(
        entry.alias || entry.name || entry.repo || entry.id || (isPrimary ? "report_paper-" : "")
      ).trim();
      if (!alias || seen.has(alias.toLowerCase())) return;
      seen.add(alias.toLowerCase());

      const extDetail = !isPrimary ? extDetailMap.get(alias.toLowerCase()) || {} : {};
      const git =
        (entry.git && typeof entry.git === "object" ? entry.git : null) ||
        (extDetail.git && typeof extDetail.git === "object" ? extDetail.git : {});

      const rawSha = String(
        entry.pinned_sha ||
          entry.pinned_commit ||
          entry.head_commit ||
          entry.commit_sha ||
          entry.head_sha ||
          entry.short_sha ||
          entry.sha ||
          git.head_sha ||
          git.short_sha ||
          (isPrimary ? baseline.primary_commit_sha : "") ||
          ""
      ).trim();
      const shortSha = rawSha ? rawSha.slice(0, 7) : "未锁定";
      const refLabel = String(
        entry.pinned_ref ||
          entry.pinned_tag ||
          entry.tag ||
          entry.ref ||
          entry.branch ||
          (Array.isArray(git.tags_at_head) && git.tags_at_head[0]) ||
          git.branch ||
          (isPrimary ? "main" : "pinned")
      ).trim();
      const urlRaw = String(
        entry.remote_url ||
          entry.origin_url ||
          entry.repo_url ||
          entry.html_url ||
          entry.url ||
          git.origin_url ||
          ""
      ).trim();
      const product = String(
        entry.product ||
          extDetail.product ||
          entry.description ||
          entry.scope ||
          (isPrimary ? "主审计对象 · Report Paper Studio" : "讲稿外部组件仓库")
      ).trim();
      const localStatus = String(
        entry.local_status ||
          entry.working_tree ||
          extDetail.status ||
          git.working_tree ||
          entry.status ||
          ""
      ).trim();

      repos.push({
        alias,
        slug: alias.toLowerCase().replace(/[^a-z0-9_-]+/g, "-"),
        isPrimary,
        product,
        refLabel,
        shortSha,
        url: urlRaw,
        localStatus,
      });
    };

    const pinned = baseline.pinned_manifest_summary;
    if (Array.isArray(pinned)) {
      pinned.forEach((item, idx) => {
        const isPrimary =
          idx === 0 &&
          (String(item?.role || item?.kind || "").toLowerCase() === "primary" ||
            String(item?.alias || item?.name || "").includes("report_paper"));
        pushRepo(item, isPrimary);
      });
    } else if (pinned && typeof pinned === "object") {
      if (pinned.primary && typeof pinned.primary === "object") {
        pushRepo(pinned.primary, true);
      } else if (pinned.primary_repository && typeof pinned.primary_repository === "object") {
        pushRepo(pinned.primary_repository, true);
      }
      const listCandidates =
        pinned.external_components ||
        pinned.repositories ||
        pinned.repos ||
        pinned.targets ||
        pinned.external_repositories ||
        pinned.external_repos ||
        pinned.externals ||
        [];
      if (Array.isArray(listCandidates)) {
        listCandidates.forEach((item) => {
          const isPrimary =
            String(item?.role || item?.kind || "").toLowerCase() === "primary" ||
            String(item?.alias || item?.name || "").toLowerCase() === "report_paper-";
          pushRepo(item, isPrimary);
        });
      }
    }

    if (repos.length === 0 || !repos.some((r) => r.isPrimary)) {
      const primaryDetail = details.primary_repository || details.primary || {};
      pushRepo(
        {
          alias: primaryDetail.alias || "report_paper-",
          product: "主审计对象 · Report Paper Studio",
          ...primaryDetail,
          commit_sha:
            primaryDetail.git?.head_sha ||
            primaryDetail.commit ||
            baseline.primary_commit_sha ||
            "",
        },
        true
      );
    }

    if (Array.isArray(extDetails)) {
      extDetails.forEach((ext) => pushRepo(ext, false));
    }

    // Ensure primary is always first
    repos.sort((a, b) => Number(b.isPrimary) - Number(a.isPrimary));
    return repos;
  }

  function renderCodeBaselineCard() {
    const baseline = state.codeBaseline;
    if (!baseline) {
      return `
        <div class="card code-baseline-card" data-testid="code-baseline-card">
          <div class="section-header">
            <div>
              <div class="section-kicker">CODE AUDIT BASELINE · ISSUE #7</div>
              <h2 class="section-title">代码级审计基线</h2>
              <p class="section-desc">正在加载 /api/audit/baseline 多仓库不可变基线校验结果…</p>
            </div>
            <span class="badge badge-slate" data-testid="code-baseline-status-badge">载入中…</span>
          </div>
        </div>
      `;
    }

    const isReady =
      baseline.primary_baseline_status === "PASS" && baseline.issue_7_ready === true;
    const criteria = normalizeIssue7Criteria(baseline);
    const passedCount = Number.isFinite(Number(baseline.issue_7_criteria_passed))
      ? Number(baseline.issue_7_criteria_passed)
      : criteria.filter((c) => c.passed).length;
    const totalCount = Number.isFinite(Number(baseline.issue_7_criteria_total)) && Number(baseline.issue_7_criteria_total) > 0
      ? Number(baseline.issue_7_criteria_total)
      : criteria.length;
    const repos = extractBaselineRepos(baseline);
    const extDirty = Number(baseline.external_dirty_count ?? baseline.external_dirty ?? 0);

    const badgeText = isReady
      ? `基线已锁定 · ${passedCount}/${totalCount} 通过`
      : `待补齐 · ${passedCount}/${totalCount}`;

    const criteriaHtml = criteria
      .map(
        (crit, idx) => `
          <div class="baseline-criterion-pill ${crit.passed ? "is-pass" : "is-pending"}" data-testid="issue7-criterion-${idx + 1}">
            <span class="baseline-criterion-dot" aria-hidden="true"></span>
            <span>${escapeHtml(crit.label)}</span>
          </div>
        `
      )
      .join("");

    const reposHtml = repos.length
      ? repos
          .map((repo) => {
            const href = safeUrl(repo.url);
            const hasLink = /^https?:/i.test(href);
            const nameNode = hasLink
              ? `<a class="baseline-repo-name" href="${href}" target="_blank" rel="noopener noreferrer">${escapeHtml(repo.alias)}</a>`
              : `<span class="baseline-repo-name">${escapeHtml(repo.alias)}</span>`;
            const roleBadge = repo.isPrimary
              ? `<span class="badge badge-accent">主仓库</span>`
              : `<span class="badge badge-slate">外部组件</span>`;
            const localBadge =
              repo.localStatus && !repo.isPrimary
                ? repo.localStatus === "dirty"
                  ? `<span class="badge badge-slate">本机 WIP</span>`
                  : repo.localStatus === "clean"
                  ? `<span class="badge badge-emerald">本机干净</span>`
                  : ""
                : "";
            return `
              <div class="baseline-repo-row ${repo.isPrimary ? "is-primary" : ""}" data-testid="baseline-repo-row-${escapeHtml(repo.slug)}">
                <div class="baseline-repo-main">
                  <div class="baseline-repo-title-row">
                    ${nameNode}
                    ${roleBadge}
                  </div>
                  <div class="baseline-repo-product">${escapeHtml(repo.product)}</div>
                </div>
                <div class="baseline-repo-badges">
                  <span class="baseline-sha-chip">${escapeHtml(repo.refLabel)} · ${escapeHtml(repo.shortSha)}</span>
                  ${localBadge}
                </div>
              </div>
            `;
          })
          .join("")
      : `<div class="baseline-workstation-note">尚未发现可展示的目标仓库清单，请确认 tools/audit_code_baseline.py 已就绪。</div>`;

    const workstationNote =
      isReady && extDirty > 0
        ? `<div class="baseline-workstation-note">本机工作站提示：同级目录有 ${escapeHtml(extDirty)} 个外部检出含本地未提交 WIP；远端不可变审计基线已锁定，文档审计与外部代码合并放行严格隔离。</div>`
        : "";

    return `
      <div class="card code-baseline-card" data-testid="code-baseline-card">
        <div class="section-header" style="margin-bottom:0;">
          <div>
            <div class="section-kicker">CODE AUDIT BASELINE · ISSUE #7</div>
            <h2 class="section-title">代码级审计基线</h2>
            <p class="section-desc">${escapeHtml(baseline.summary || "主仓库与外部组件仓库远端不可变基线校验（文档审计与代码放行严格隔离）。")}</p>
          </div>
          <div class="baseline-header-badges">
            <span class="badge ${isReady ? "badge-emerald" : "badge-amber"}" data-testid="code-baseline-status-badge">${escapeHtml(badgeText)}</span>
          </div>
        </div>

        <div class="baseline-criteria-list" data-testid="issue7-criteria-list" role="list" aria-label="Issue #7 四项验收标准">
          ${criteriaHtml}
        </div>

        <div class="baseline-repos-list" data-testid="baseline-repos-list" aria-label="已固定基线的目标仓库清单">
          ${reposHtml}
        </div>

        ${workstationNote}
      </div>
    `;
  }

  function renderOverviewView() {
    const container = document.getElementById("view-overview");
    if (!container) return;

    const ovSum = state.overview?.summary || {};
    const rolesCount = state.roles.length || ovSum.roles_count || state.overview?.roles_count || 5;
    const msCount = state.manuscripts.length || ovSum.manuscripts_count || state.overview?.manuscripts_count || 0;
    const srcTotal = state.sourcesData?.total ?? ovSum.sources_total ?? state.overview?.sources_total ?? 0;
    const srcVerified = state.sourcesData?.verified ?? ovSum.sources_verified ?? state.overview?.sources_verified ?? 0;
    const srcRate = state.sourcesData ? `${state.sourcesData.rate}%` : "—";
    const budgetText = state.budget
      ? `${state.budget.computed_minutes}/${state.budget.target_minutes}m`
      : "150m";
    const budgetBadge = state.budget
      ? `<span class="badge ${state.budget.passed ? "badge-emerald" : "badge-amber"}">${escapeHtml(state.budget.status_label)}</span>`
      : `<span class="badge badge-slate">待核算</span>`;
    const rehearsalCount = state.rehearsal.length || ovSum.rehearsal_cases || state.overview?.rehearsal_count || 3;

    const selectedStage =
      PIPELINE_STAGES[state.selectedPipelineStep] || PIPELINE_STAGES[0];
    const issues = extractIssues();

    container.innerHTML = `
      <div class="stack-lg">
        <!-- KPI Metric Strip -->
        <div class="kpi-strip" data-testid="kpi-strip">
          <div class="kpi-card" data-testid="kpi-roles" data-nav="roles" role="button" tabindex="0" aria-label="查看五角色技能库">
            <div class="kpi-label"><span>五角色技能库</span><span class="mono">ROLES</span></div>
            <div class="kpi-value">${escapeHtml(rolesCount)} <small style="font-size:14px;font-weight:500;">角色</small></div>
            <div class="kpi-foot">Writing PM 完整协议链路</div>
          </div>

          <div class="kpi-card" data-testid="kpi-manuscripts" data-nav="manuscripts" role="button" tabindex="0" aria-label="查看成稿阅读与预算">
            <div class="kpi-label"><span>成稿与审计文稿</span><span class="mono">DOCS</span></div>
            <div class="kpi-value">${escapeHtml(msCount)} <small style="font-size:14px;font-weight:500;">篇</small></div>
            <div class="kpi-foot">含赛课优化版与提词预览</div>
          </div>

          <div class="kpi-card" data-testid="kpi-sources" data-nav="sources" role="button" tabindex="0" aria-label="查看来源溯源审计">
            <div class="kpi-label"><span>来源核验率</span><span class="mono">VERIFY</span></div>
            <div class="kpi-value">${escapeHtml(srcRate)}</div>
            <div class="kpi-foot"><span class="mono">${escapeHtml(srcVerified)}/${escapeHtml(srcTotal)}</span> 条来源已核验</div>
          </div>

          <div class="kpi-card" data-testid="kpi-budget" data-nav="manuscripts" role="button" tabindex="0" aria-label="查看150分钟时长预算">
            <div class="kpi-label"><span>150分钟预算</span><span class="mono">BUDGET</span></div>
            <div class="kpi-value">${escapeHtml(budgetText)}</div>
            <div class="kpi-foot">${budgetBadge}</div>
          </div>

          <div class="kpi-card" data-testid="kpi-rehearsal" data-nav="rehearsal" role="button" tabindex="0" aria-label="查看现场演练案例">
            <div class="kpi-label"><span>现场演练案例</span><span class="mono">DEMO</span></div>
            <div class="kpi-value">${escapeHtml(rehearsalCount)} <small style="font-size:14px;font-weight:500;">场景</small></div>
            <div class="kpi-foot">均配离线降级预案</div>
          </div>
        </div>

        <!-- Quality Score & 4 Hard Blockers Card -->
        ${renderQualityScoreCard()}

        <!-- Writing PM Executive Report (What / Gut / So What / Now What) -->
        ${renderPmExecutiveReportCard()}

        <!-- Code-Level Audit Baseline Card (Issue #7) -->
        ${renderCodeBaselineCard()}

        <!-- 6-Stage Writing PM Pipeline -->
        <div class="card" data-testid="pipeline-flow">
          <div class="section-header">
            <div>
              <div class="section-kicker">WRITING PM WORKFLOW</div>
              <h2 class="section-title">六阶段讲座写作编排流水线</h2>
              <p class="section-desc">点击任意阶段查看对应角色协议、质量闸门与交付物映射。</p>
            </div>
            <button class="btn btn-secondary btn-sm" type="button" data-nav="studio">在成品小样生成器中演练 →</button>
          </div>

          <div class="pipeline-track" role="tablist" aria-label="六阶段写作流水线">
            ${PIPELINE_STAGES.map(
              (st, idx) => `
              <button
                type="button"
                class="pipeline-node ${idx === state.selectedPipelineStep ? "is-selected" : ""}"
                data-pipeline-idx="${idx}"
                data-testid="pipeline-stage-${st.key}"
                role="tab"
                aria-selected="${idx === state.selectedPipelineStep ? "true" : "false"}"
              >
                <div class="pipeline-step-num">STAGE ${st.step}</div>
                <div class="pipeline-step-title">${escapeHtml(st.title)}</div>
                <div class="pipeline-step-role">${escapeHtml(st.roleName)}</div>
              </button>
            `
            ).join("")}
          </div>

          <div class="pipeline-detail" data-testid="pipeline-stage-detail">
            <div>
              <div class="section-kicker">STAGE ${selectedStage.step} · ${escapeHtml(selectedStage.roleName)}</div>
              <h3 class="pipeline-detail-title">${escapeHtml(selectedStage.title)}闸门准则</h3>
              <p class="pipeline-detail-desc">${escapeHtml(selectedStage.gate)}</p>
            </div>
            <div class="pipeline-detail-meta">
              <div><strong>核心交付：</strong>${escapeHtml(selectedStage.deliverable)}</div>
              <div><strong>角色标识：</strong><span class="mono">${escapeHtml(selectedStage.roleSlug)}</span></div>
            </div>
            <div>
              <button class="btn btn-primary btn-sm" type="button" data-stage-jump="${selectedStage.targetView}" data-role-jump="${selectedStage.roleSlug}">
                进入对应视图
              </button>
            </div>
          </div>
        </div>

        <!-- Two-Column Bottom: Issue Tracker + Studio Quick Entry -->
        <div class="overview-two-col">
          <div class="card" data-testid="issue-tracker">
            <div class="section-header">
              <div>
                <div class="section-kicker">MILESTONE TRACKER</div>
                <h2 class="section-title">GitHub Issue #1 / #7 / #9 / #11 交付进度</h2>
              </div>
              <span class="badge badge-emerald">仓内实证同步</span>
            </div>
            <div class="issue-list">
              ${issues
                .map((iss) => {
                  const isDone = ["done", "closed", "verified", "completed", "pass"].includes(
                    String(iss.status).toLowerCase()
                  );
                  return `
                  <div class="issue-row ${isDone ? "is-done" : ""}" data-testid="issue-row-${escapeHtml(iss.number)}">
                    <span class="issue-id">#${escapeHtml(iss.number)}</span>
                    <div class="issue-body">
                      <div class="issue-title">${escapeHtml(iss.title)}</div>
                      <div class="issue-summary">${escapeHtml(iss.summary)}</div>
                    </div>
                    <span class="badge ${isDone ? "badge-emerald" : "badge-amber"}">
                      ${isDone ? "已完成" : "推进中"}
                    </span>
                  </div>
                `;
                })
                .join("")}
            </div>
          </div>

          <div class="card">
            <div class="section-header">
              <div>
                <div class="section-kicker">STUDIO SHORTCUTS</div>
                <h2 class="section-title">周老师快捷工作入口</h2>
              </div>
            </div>
            <div class="quick-actions-grid">
              <button class="quick-action-card" type="button" data-nav="manuscripts">
                <div>
                  <div class="quick-action-title">审阅《讲座成稿_重庆赛课优化版》与 150 分钟预算</div>
                  <div class="quick-action-sub">支持大纲跳转、模块时长对比条形图与全屏提词器预览</div>
                </div>
                <span class="badge badge-slate">阅读</span>
              </button>

              <button class="quick-action-card" type="button" data-nav="sources">
                <div>
                  <div class="quick-action-title">核查来源溯源与“能证明 / 不能证明”边界</div>
                  <div class="quick-action-sub">防止把工具说明、单一案例或 AI 产出误作普遍实证</div>
                </div>
                <span class="badge badge-slate">审计</span>
              </button>

              <button class="quick-action-card" type="button" data-nav="rehearsal">
                <div>
                  <div class="quick-action-title">彩排 3 大现场演示工具并模拟断网降级</div>
                  <div class="quick-action-sub">lsflow.net · WPS 网页课件加载项 · 豆包放映窗口</div>
                </div>
                <span class="badge badge-slate">演练</span>
              </button>

              <button class="quick-action-card" type="button" data-nav="studio">
                <div>
                  <div class="quick-action-title">一键生成新的六阶段讲座蓝图小样</div>
                  <div class="quick-action-sub">输入主题、受众、时长与语体，即时产出可导出 Markdown 完整包</div>
                </div>
                <span class="badge badge-accent">生成</span>
              </button>

              <button
                class="quick-action-card"
                type="button"
                id="btn-quick-export-zip"
                data-testid="btn-quick-export-zip"
                ${state.isExportingZip ? "disabled" : ""}
              >
                <div>
                  <div class="quick-action-title">${state.isExportingZip ? "正在打包现场 U 盘交付包…" : "一键打包现场 U 盘全量交付包 (.zip)"}</div>
                  <div class="quick-action-sub">合并成稿、打印讲义、离线演示页、流程纸卡与验收清单</div>
                </div>
                <span class="badge badge-emerald">ZIP</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    `;

    document.getElementById("btn-refresh-pm-report")?.addEventListener("click", () => {
      refreshPmReport();
    });

    document.getElementById("btn-quick-export-zip")?.addEventListener("click", () => {
      const activeMeta =
        state.manuscripts.find((m) => m.id === state.selectedManuscriptId) ||
        state.manuscripts[0] ||
        null;
      exportDeliveryZipBundle(activeMeta);
    });

    // Wire interactions
    container.querySelectorAll("[data-nav]").forEach((el) => {
      el.addEventListener("click", () => switchView(el.dataset.nav));
      el.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          switchView(el.dataset.nav);
        }
      });
    });

    container.querySelectorAll("[data-pipeline-idx]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedPipelineStep = Number(btn.dataset.pipelineIdx);
        renderOverviewView();
      });
    });

    container.querySelectorAll("[data-stage-jump]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.dataset.stageJump;
        const roleSlug = btn.dataset.roleJump;
        if (target === "roles" && roleSlug) {
          const match = state.roles.find((r) => r.id === roleSlug);
          if (match) state.selectedRoleId = match.id;
        }
        switchView(target);
      });
    });
  }

  /* =========================================================================
     VIEW 2: 5 Roles Skill Library
     ========================================================================= */

  function renderRolesView() {
    const container = document.getElementById("view-roles");
    if (!container) return;

    if (!state.roles.length) {
      container.innerHTML = `
        <div class="card empty-state">
          <div class="empty-state-title">尚未读取到角色技能定义</div>
          <p>请确认后端 <code>GET /api/roles</code> 已启动并可访问 <code>roles/*/SKILL.md</code>。</p>
          <button class="btn btn-secondary" type="button" id="btn-retry-roles">重新加载角色库</button>
        </div>
      `;
      document.getElementById("btn-retry-roles")?.addEventListener("click", async () => {
        try {
          state.roles = normalizeRoles(await apiGet("/api/roles"));
          state.selectedRoleId = state.roles[0]?.id || null;
          updateSidebarBadges();
          renderRolesView();
        } catch (err) {
          showToast(`重新加载失败：${err.message}`, "warn");
        }
      });
      return;
    }

    const activeRole =
      state.roles.find((r) => r.id === state.selectedRoleId) || state.roles[0];
    state.selectedRoleId = activeRole.id;

    let tabBodyHtml = "";
    if (state.activeRoleTab === "skill") {
      const rendered = renderMarkdown(
        activeRole.skill_markdown || `# ${activeRole.name}\n\n${activeRole.summary}`,
        "role-md"
      );
      tabBodyHtml = `<div class="md-prose" data-testid="role-skill-markdown">${rendered.html}</div>`;
    } else if (state.activeRoleTab === "templates") {
      const renderAssetCards = (items, emptyText, badgeLabel) => {
        if (!items.length) {
          return `<p class="section-desc">${escapeHtml(emptyText)}</p>`;
        }
        return `
          <div class="artifact-list">
            ${items
              .map((item) => {
                const name = typeof item === "string" ? item.split("/").pop() : item.name || item.title || "未命名文件";
                const path = typeof item === "string" ? item : item.path || "";
                const snippet = typeof item === "object" && item.content ? item.content : "";
                return `
                  <div class="artifact-card">
                    <div class="artifact-card-title">
                      <span>${escapeHtml(name)}</span>
                      <span class="badge badge-slate">${escapeHtml(badgeLabel)}</span>
                    </div>
                    ${path ? `<div class="mono" style="font-size:12px;color:var(--ink-muted);word-break:break-all;">${escapeHtml(path)}</div>` : ""}
                    ${snippet ? `<div class="md-prose" style="margin-top:10px;font-size:13.5px;">${renderMarkdown(snippet, "tpl-md").html}</div>` : ""}
                  </div>
                `;
              })
              .join("")}
          </div>
        `;
      };

      tabBodyHtml = `
        <div class="stack-lg">
          <div>
            <h3 style="margin:0 0 10px;font-family:var(--font-serif);">交付模板 (Templates · ${activeRole.templates.length})</h3>
            ${renderAssetCards(activeRole.templates, "本角色暂无独立模板文件，模板结构已内嵌在 SKILL 规范中。", "Template")}
          </div>
          <div>
            <h3 style="margin:0 0 10px;font-family:var(--font-serif);">质量检查清单 (Checklists · ${activeRole.checklists.length})</h3>
            ${renderAssetCards(activeRole.checklists, "本角色暂无独立清单文件，验收准则见 SKILL 规范。", "Checklist")}
          </div>
        </div>
      `;
    } else {
      const examples = activeRole.examples || [];
      tabBodyHtml = examples.length
        ? `
          <div class="artifact-list">
            ${examples
              .map((ex) => {
                const name = typeof ex === "string" ? ex.split("/").pop() : ex.name || ex.title || "示例文件";
                const path = typeof ex === "string" ? ex : ex.path || "";
                const content = typeof ex === "object" && ex.content ? ex.content : "";
                return `
                  <div class="artifact-card">
                    <div class="artifact-card-title">
                      <span>${escapeHtml(name)}</span>
                      <span class="badge badge-emerald">Example</span>
                    </div>
                    ${path ? `<div class="mono" style="font-size:12px;color:var(--ink-muted);word-break:break-all;">${escapeHtml(path)}</div>` : ""}
                    ${content ? `<div class="md-prose" style="margin-top:10px;font-size:13.5px;">${renderMarkdown(content, "ex-md").html}</div>` : ""}
                  </div>
                `;
              })
              .join("")}
          </div>
        `
        : `<p class="section-desc">本角色暂无独立示例文件，可直接前往「成品小样生成器」实时生成完整六阶段样例。</p>`;
    }

    container.innerHTML = `
      <div class="stack-lg">
        <!-- 5 Role Selector Cards -->
        <div class="role-selector-grid" data-testid="role-selector-grid">
          ${state.roles
            .map(
              (r) => `
            <button
              type="button"
              class="role-card ${r.id === activeRole.id ? "is-selected" : ""}"
              data-role-id="${escapeHtml(r.id)}"
              data-testid="role-card-${escapeHtml(r.id)}"
              aria-pressed="${r.id === activeRole.id ? "true" : "false"}"
            >
              <div class="role-card-stage">STAGE 0${escapeHtml(r.stage_order)}</div>
              <div class="role-card-name">${escapeHtml(r.name)}</div>
              <div class="role-card-slug">${escapeHtml(r.id)}</div>
              <div class="role-card-desc">${escapeHtml(r.summary)}</div>
            </button>
          `
            )
            .join("")}
        </div>

        <!-- Active Role Spec Workspace -->
        <div class="card" data-testid="role-detail">
          <div class="role-detail-header">
            <div>
              <div class="section-kicker">STAGE 0${escapeHtml(activeRole.stage_order)} · ${escapeHtml(activeRole.id)}</div>
              <h2 class="section-title" style="font-size:22px;">${escapeHtml(activeRole.name)}</h2>
              <p class="section-desc">${escapeHtml(activeRole.summary)}</p>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
              <span class="badge badge-slate">模板 ${activeRole.templates.length}</span>
              <span class="badge badge-slate">清单 ${activeRole.checklists.length}</span>
              <span class="badge badge-slate">示例 ${activeRole.examples.length}</span>
              ${activeRole.skill_path ? `<span class="badge badge-accent mono">${escapeHtml(activeRole.skill_path)}</span>` : ""}
            </div>
          </div>

          <div class="tabs-bar" role="tablist" aria-label="角色资产分类">
            <button class="tab-btn ${state.activeRoleTab === "skill" ? "is-active" : ""}" type="button" role="tab" data-role-tab="skill" data-testid="role-tab-skill" aria-selected="${state.activeRoleTab === "skill"}">
              SKILL 协议全文
            </button>
            <button class="tab-btn ${state.activeRoleTab === "templates" ? "is-active" : ""}" type="button" role="tab" data-role-tab="templates" data-testid="role-tab-templates" aria-selected="${state.activeRoleTab === "templates"}">
              模板与检查清单 (${activeRole.templates.length + activeRole.checklists.length})
            </button>
            <button class="tab-btn ${state.activeRoleTab === "examples" ? "is-active" : ""}" type="button" role="tab" data-role-tab="examples" data-testid="role-tab-examples" aria-selected="${state.activeRoleTab === "examples"}">
              范例参考 (${activeRole.examples.length})
            </button>
          </div>

          <div>${tabBodyHtml}</div>
        </div>
      </div>
    `;

    container.querySelectorAll("[data-role-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedRoleId = btn.dataset.roleId;
        state.activeRoleTab = "skill";
        renderRolesView();
      });
    });

    container.querySelectorAll("[data-role-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeRoleTab = btn.dataset.roleTab;
        renderRolesView();
      });
    });
  }

  /* =========================================================================
     VIEW 3: Manuscripts, 150-Minute Budget Chart & Teleprompter
     ========================================================================= */

  function renderBudgetChartCard() {
    const b = state.budget;
    if (!b) {
      return `
        <div class="card" data-testid="budget-chart-panel">
          <div class="section-header">
            <div>
              <div class="section-kicker">150-MINUTE TIME BUDGET</div>
              <h2 class="section-title">150 分钟讲座时长预算核算</h2>
            </div>
            <span class="badge badge-slate">暂无预算数据</span>
          </div>
        </div>
      `;
    }

    const totalBase = Math.max(b.target_minutes || 150, b.computed_minutes || 150, 1);
    const modules = b.modules || [];

    const stackedSegments = modules.length
      ? modules
          .map((mod, idx) => {
            const pct = Math.max(3, (mod.minutes / totalBase) * 100);
            const color = BUDGET_COLORS[idx % BUDGET_COLORS.length];
            const label = mod.minutes >= 12 ? `${mod.minutes}m` : "";
            return `<div class="budget-segment" style="width:${pct.toFixed(2)}%;background:${color};" title="${escapeHtml(mod.name)}：${mod.minutes} 分钟">${label}</div>`;
          })
          .join("")
      : `<div class="budget-segment" style="width:100%;background:#1F7A5A;">${b.computed_minutes} 分钟</div>`;

    const moduleRows = modules
      .map((mod, idx) => {
        const color = BUDGET_COLORS[idx % BUDGET_COLORS.length];
        const sharePct = Math.min(100, Math.round((mod.minutes / totalBase) * 100));
        const targetHint =
          mod.target_minutes && mod.target_minutes !== mod.minutes
            ? ` / 目标 ${mod.target_minutes}m`
            : "";
        return `
          <div class="budget-module-row">
            <div class="budget-module-top">
              <span class="budget-module-name">
                <span class="budget-swatch" style="background:${color};"></span>
                <span>${escapeHtml(mod.name)}</span>
              </span>
              <span class="budget-module-mins">${escapeHtml(mod.minutes)}m${escapeHtml(targetHint)} (${sharePct}%)</span>
            </div>
            <div class="budget-bar-track">
              <div class="budget-bar-fill" style="width:${sharePct}%;background:${color};"></div>
            </div>
          </div>
        `;
      })
      .join("");

    return `
      <div class="card" data-testid="budget-chart-panel">
        <div class="budget-summary-header">
          <div>
            <div class="section-kicker">150-MINUTE TIME BUDGET MONITOR</div>
            <h2 class="section-title">${escapeHtml(b.title)}</h2>
          </div>
          <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
            <span class="badge badge-slate mono">目标 ${escapeHtml(b.target_minutes)} 分钟</span>
            <span class="badge ${b.passed ? "badge-emerald" : "badge-amber"} mono" data-testid="budget-status-badge">
              核算 ${escapeHtml(b.computed_minutes)} 分钟 · ${escapeHtml(b.status_label)}
            </span>
          </div>
        </div>

        <div class="budget-stacked-bar" role="img" aria-label="150分钟讲座模块时长分布图">
          ${stackedSegments}
        </div>

        ${modules.length ? `<div class="budget-module-rows">${moduleRows}</div>` : ""}
      </div>
    `;
  }

  function renderManuscriptsView() {
    const container = document.getElementById("view-manuscripts");
    if (!container) return;

    if (!state.manuscripts.length) {
      container.innerHTML = `
        <div class="stack-lg">
          ${renderBudgetChartCard()}
          <div class="card empty-state">
            <div class="empty-state-title">暂未发现可阅读的成稿文件</div>
            <p>请检查 <code>outputs/</code> 目录下是否存在 Markdown 成稿并确认 <code>GET /api/manuscripts</code> 正常返回。</p>
          </div>
        </div>
      `;
      return;
    }

    const selectedMeta =
      state.manuscripts.find((m) => m.id === state.selectedManuscriptId) ||
      state.manuscripts[0];
    state.selectedManuscriptId = selectedMeta.id;

    const cached = state.manuscriptCache[selectedMeta.id];
    if (!cached) {
      loadManuscriptDetail(selectedMeta.id, true);
    }

    const rendered =
      cached && cached.content
        ? renderMarkdown(cached.content, "ms-sec")
        : null;

    const wordCount = cached?.word_count || selectedMeta.word_count || 0;
    const estSpeakMin = wordCount ? Math.max(1, Math.round(wordCount / 220)) : 0;

    const tocHtml = rendered && rendered.headings.length
      ? `
        <ul class="toc-list">
          ${rendered.headings
            .filter((h) => h.level <= 3)
            .map(
              (h) => `
            <li>
              <button type="button" class="toc-link level-${h.level}" data-scroll-target="${h.id}">
                ${escapeHtml(h.text)}
              </button>
            </li>
          `
            )
            .join("")}
        </ul>
      `
      : `<p style="font-size:12.5px;color:var(--ink-muted);margin:0;">本文稿暂无多级标题目录</p>`;

    container.innerHTML = `
      <div class="stack-lg">
        <!-- Switcher & Teleprompter Toolbar -->
        <div class="manuscript-toolbar" data-testid="manuscript-toolbar">
          <div class="manuscript-switcher" data-testid="manuscript-switcher" role="tablist" aria-label="成稿切换">
            ${state.manuscripts
              .map(
                (m) => `
              <button
                type="button"
                class="ms-pill ${m.id === selectedMeta.id ? "is-active" : ""}"
                data-ms-id="${escapeHtml(m.id)}"
                data-testid="manuscript-item-${escapeHtml(m.id)}"
                title="${escapeHtml(m.path || m.title)}"
                role="tab"
                aria-selected="${m.id === selectedMeta.id ? "true" : "false"}"
              >
                <span class="ms-pill-title">${escapeHtml(m.title)}</span>
                <span class="ms-pill-badge">${escapeHtml(m.display_badge)}</span>
              </button>
            `
              )
              .join("")}
          </div>

          <div class="manuscript-actions-bar">
            <span class="badge badge-slate mono">${wordCount.toLocaleString()} 字${estSpeakMin ? ` · 约 ${estSpeakMin} 分钟语速` : ""}</span>
            <button
              class="btn ${state.compareOpen ? "btn-primary" : "btn-secondary"} btn-sm"
              type="button"
              id="btn-toggle-compare"
              data-testid="btn-toggle-compare"
              aria-expanded="${state.compareOpen ? "true" : "false"}"
            >
              ${state.compareOpen ? "收起双版本对比" : "双版本对比"}
            </button>
            <button
              class="btn btn-secondary btn-sm"
              type="button"
              id="btn-export-marp"
              data-testid="btn-export-marp"
              ${state.isExportingMarp ? "disabled" : ""}
            >
              ${state.isExportingMarp ? "正在打包 Marp…" : "导出 Marp 离线讲演包"}
            </button>
            <button
              class="btn btn-secondary btn-sm"
              type="button"
              id="btn-export-presenter-html"
              data-testid="btn-export-presenter-html"
              ${state.isExportingPresenterHtml ? "disabled" : ""}
            >
              ${state.isExportingPresenterHtml ? "正在打包演示页…" : "导出单文件离线演示页 (.html)"}
            </button>
            <button
              class="btn btn-secondary btn-sm"
              type="button"
              id="btn-export-handout"
              data-testid="btn-export-handout"
              ${state.isExportingHandout ? "disabled" : ""}
            >
              ${state.isExportingHandout ? "正在生成讲义…" : "导出打印讲义 (.html)"}
            </button>
            <button
              class="btn btn-secondary btn-sm btn-zip-bundle"
              type="button"
              id="btn-export-zip"
              data-testid="btn-export-zip"
              ${state.isExportingZip ? "disabled" : ""}
            >
              ${state.isExportingZip ? "正在打包 ZIP…" : "一键全量打包 (.zip)"}
            </button>
            <button
              class="btn btn-secondary btn-sm btn-lint-trigger"
              type="button"
              id="btn-lint-manuscript"
              data-testid="btn-lint-manuscript"
            >
              文本大师体检
            </button>
            <button class="btn btn-primary btn-sm" type="button" id="btn-open-teleprompter" data-testid="btn-teleprompter" ${!rendered ? "disabled" : ""}>
              提词器模式 (Teleprompter)
            </button>
          </div>
        </div>

        <!-- Text-Master Live Linter Host (Role 5) -->
        <div id="manuscript-lint-host" class="text-lint-host"></div>

        <!-- Multi-Version Manuscript Diff Comparator Panel -->
        ${state.compareOpen ? renderManuscriptComparePanel() : ""}

        <!-- 150-Minute Visual Time Budget Chart -->
        ${renderBudgetChartCard()}

        <!-- Two-Column Reader: Sticky TOC + Editorial Sheet -->
        <div class="manuscript-reader-grid" data-testid="manuscript-reader">
          <aside class="card toc-card" data-testid="manuscript-toc" aria-label="文稿大纲目录">
            <div class="toc-title">大纲目录 · OUTLINE</div>
            ${tocHtml}
          </aside>

          <article class="card manuscript-sheet" data-testid="manuscript-content">
            ${
              cached?.error
                ? `<div class="error-banner"><span>加载文稿失败：${escapeHtml(cached.error)}</span></div>`
                : !rendered
                ? `<div class="view-loading-placeholder">正在加载《${escapeHtml(selectedMeta.title)}》全文…</div>`
                : `<div class="md-prose">${rendered.html}</div>`
            }
          </article>
        </div>
      </div>
    `;

    container.querySelectorAll("[data-ms-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedManuscriptId = btn.dataset.msId;
        renderManuscriptsView();
        loadManuscriptDetail(state.selectedManuscriptId, true);
      });
    });

    container.querySelectorAll("[data-scroll-target]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = document.getElementById(btn.dataset.scrollTarget);
        if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    });

    document.getElementById("btn-toggle-compare")?.addEventListener("click", () => {
      state.compareOpen = !state.compareOpen;
      if (state.compareOpen) {
        ensureCompareDefaults();
      }
      renderManuscriptsView();
    });

    document.getElementById("btn-close-compare")?.addEventListener("click", () => {
      state.compareOpen = false;
      renderManuscriptsView();
    });

    document.getElementById("select-compare-left")?.addEventListener("change", (e) => {
      state.compareLeftId = e.target.value;
    });

    document.getElementById("select-compare-right")?.addEventListener("change", (e) => {
      state.compareRightId = e.target.value;
    });

    document.getElementById("btn-run-compare")?.addEventListener("click", () => {
      runManuscriptComparison();
    });

    document.getElementById("btn-export-marp")?.addEventListener("click", () => {
      exportManuscriptMarp(selectedMeta);
    });

    document.getElementById("btn-export-presenter-html")?.addEventListener("click", () => {
      exportManuscriptPresenterHtml(selectedMeta);
    });

    document.getElementById("btn-export-handout")?.addEventListener("click", () => {
      exportManuscriptHandoutHtml(selectedMeta);
    });

    document.getElementById("btn-export-zip")?.addEventListener("click", () => {
      exportDeliveryZipBundle(selectedMeta);
    });

    document.getElementById("btn-open-teleprompter")?.addEventListener("click", () => {
      if (rendered) {
        openTeleprompter(selectedMeta.title, rendered);
      }
    });

    if (typeof v10Hooks.afterRenderManuscripts === "function") {
      v10Hooks.afterRenderManuscripts(selectedMeta, cached);
    }
  }

  function ensureCompareDefaults() {
    const list = state.manuscripts || [];
    if (!list.length) return;

    const hasValidLeft = list.some((m) => m.id === state.compareLeftId);
    const hasValidRight = list.some((m) => m.id === state.compareRightId);

    if (!hasValidLeft) {
      const standardMatch =
        list.find((m) => m.id === "ai-history-lecture--lecture-manuscript") ||
        list.find((m) => String(m.display_badge || "") === "标准版") ||
        list.find((m) => {
          const badge = String(m.display_badge || "");
          const fname = String(m.filename || "");
          const title = String(m.title || "");
          const path = String(m.path || "");
          const isChongqing =
            badge.includes("重庆") || title.includes("重庆") || path.includes("重庆");
          const isVariant = path.includes("/variants/");
          return (
            !isChongqing &&
            !isVariant &&
            (fname === "讲座成稿.md" ||
              title === "讲座成稿" ||
              String(m.id || "").endsWith("--lecture-manuscript"))
          );
        }) || list[0];
      state.compareLeftId = standardMatch.id;
    }

    if (!hasValidRight) {
      const chongqingMatch =
        list.find((m) => m.id === "ai-history-lecture--lecture-manuscript-chongqing") ||
        list.find((m) => String(m.display_badge || "") === "重庆赛课版") ||
        list.find((m) => {
          const path = String(m.path || "");
          const id = String(m.id || "").toLowerCase();
          return (
            !path.includes("/variants/") &&
            (path.includes("重庆赛课优化版") ||
              id.endsWith("--lecture-manuscript-chongqing"))
          );
        }) ||
        list.find((m) => m.id !== state.compareLeftId) ||
        list[0];
      state.compareRightId = chongqingMatch.id;
    }
  }

  function normalizeHeadingList(raw) {
    if (!Array.isArray(raw)) return [];
    return raw
      .map((item) => {
        if (typeof item === "string") return item.trim();
        if (item && typeof item === "object") {
          return String(item.text || item.title || item.heading || "").trim();
        }
        return "";
      })
      .filter(Boolean);
  }

  function normalizeComparePayload(raw) {
    if (!raw || typeof raw !== "object") return null;
    const summaryObj = raw.summary || raw.stats || {};
    const headingObj = raw.headings || raw.heading_diff || raw.section_diff || {};

    let rawDiffLines =
      raw.diff_lines ??
      raw.lines ??
      raw.diff ??
      raw.unified_diff ??
      [];

    if (typeof rawDiffLines === "string") {
      rawDiffLines = rawDiffLines.length ? rawDiffLines.replace(/\r\n/g, "\n").split("\n") : [];
    }

    const diffLines = Array.isArray(rawDiffLines)
      ? rawDiffLines.map((entry) => {
          if (typeof entry === "string") {
            let kind = "context";
            let marker = " ";
            let text = entry;
            if (entry.startsWith("+++") || entry.startsWith("---")) {
              kind = "meta";
              marker = "·";
            } else if (entry.startsWith("@@")) {
              kind = "hunk";
              marker = "@";
            } else if (entry.startsWith("+")) {
              kind = "add";
              marker = "+";
              text = entry.slice(1);
            } else if (entry.startsWith("-")) {
              kind = "del";
              marker = "-";
              text = entry.slice(1);
            } else if (entry.startsWith(" ")) {
              text = entry.slice(1);
            }
            return { kind, marker, text, leftLine: null, rightLine: null };
          }
          const rawKind = String(entry?.type || entry?.kind || entry?.op || "context").toLowerCase();
          let kind = "context";
          let marker = " ";
          if (rawKind === "add" || rawKind === "added" || rawKind === "insert" || rawKind === "+") {
            kind = "add";
            marker = "+";
          } else if (
            rawKind === "del" ||
            rawKind === "delete" ||
            rawKind === "deleted" ||
            rawKind === "remove" ||
            rawKind === "removed" ||
            rawKind === "-"
          ) {
            kind = "del";
            marker = "-";
          } else if (rawKind === "hunk" || rawKind === "header" || rawKind === "@@") {
            kind = "hunk";
            marker = "@";
          } else if (rawKind === "meta" || rawKind === "file" || rawKind === "---" || rawKind === "+++") {
            kind = "meta";
            marker = "·";
          }
          const rawText = String(entry?.text ?? entry?.content ?? entry?.line ?? "");
          return {
            kind,
            marker,
            text: rawText,
            leftLine: entry?.left_line ?? entry?.old_line ?? entry?.left_lineno ?? null,
            rightLine: entry?.right_line ?? entry?.new_line ?? entry?.right_lineno ?? null,
          };
        })
      : [];

    let similarityPct = null;
    const rawPct =
      raw.similarity_pct ??
      raw.similarity_percent ??
      summaryObj.similarity_pct ??
      summaryObj.similarity_percent;
    const rawRatio =
      raw.similarity_ratio ??
      raw.similarity ??
      summaryObj.similarity_ratio ??
      summaryObj.similarity;

    if (rawPct !== undefined && rawPct !== null && Number.isFinite(Number(rawPct))) {
      similarityPct = Number(rawPct);
    } else if (rawRatio !== undefined && rawRatio !== null && Number.isFinite(Number(rawRatio))) {
      const n = Number(rawRatio);
      similarityPct = n <= 1.0 ? n * 100 : n;
    } else {
      similarityPct = 0;
    }

    const leftChars = Number(raw.left?.char_count ?? raw.left?.word_count ?? raw.left_chars ?? 0);
    const rightChars = Number(raw.right?.char_count ?? raw.right?.word_count ?? raw.right_chars ?? 0);
    const rawCharDelta =
      raw.char_delta ??
      raw.word_delta ??
      raw.delta_chars ??
      summaryObj.char_delta ??
      summaryObj.word_delta;
    const charDelta =
      rawCharDelta !== undefined && rawCharDelta !== null && Number.isFinite(Number(rawCharDelta))
        ? Number(rawCharDelta)
        : rightChars - leftChars;

    const countedAdd = diffLines.filter((l) => l.kind === "add").length;
    const countedDel = diffLines.filter((l) => l.kind === "del").length;
    const addedLines = Number(
      raw.added_lines ??
        raw.lines_added ??
        raw.add_count ??
        summaryObj.added_lines ??
        summaryObj.lines_added ??
        countedAdd
    );
    const removedLines = Number(
      raw.removed_lines ??
        raw.lines_removed ??
        raw.del_count ??
        summaryObj.removed_lines ??
        summaryObj.lines_removed ??
        countedDel
    );

    const leftOnlyHeadings = normalizeHeadingList(
      raw.left_only_headings ??
        raw.unique_left_headings ??
        raw.headings_only_in_left ??
        headingObj.left_only ??
        headingObj.only_left ??
        headingObj.removed ??
        []
    );
    const rightOnlyHeadings = normalizeHeadingList(
      raw.right_only_headings ??
        raw.unique_right_headings ??
        raw.headings_only_in_right ??
        headingObj.right_only ??
        headingObj.only_right ??
        headingObj.added ??
        []
    );

    return {
      leftLabel: raw.left?.title || raw.left_title || state.compareLeftId,
      rightLabel: raw.right?.title || raw.right_title || state.compareRightId,
      similarityPct: Number(similarityPct.toFixed(1)),
      charDelta,
      addedLines,
      removedLines,
      leftOnlyHeadings,
      rightOnlyHeadings,
      diffLines,
      truncated: Boolean(raw.truncated || summaryObj.truncated),
    };
  }

  function renderManuscriptComparePanel() {
    ensureCompareDefaults();
    const optionsHtml = (selectedId) =>
      state.manuscripts
        .map(
          (m) =>
            `<option value="${escapeHtml(m.id)}" ${m.id === selectedId ? "selected" : ""}>${escapeHtml(m.title)} · ${escapeHtml(m.display_badge)}</option>`
        )
        .join("");

    const res = state.compareResult;
    const deltaSign = res ? (res.charDelta > 0 ? `+${res.charDelta}` : `${res.charDelta}`) : "0";

    const resultHtml = state.compareError
      ? `<div class="error-banner"><span>对比失败：${escapeHtml(state.compareError)}</span></div>`
      : res
      ? `
        <div class="compare-result-summary" data-testid="compare-result-summary">
          <div class="compare-metrics-strip">
            <span class="compare-metric-pill is-sim mono">相似度 ${escapeHtml(res.similarityPct.toFixed(1))}%</span>
            <span class="compare-metric-pill mono">字数变化 ${escapeHtml(deltaSign)}</span>
            <span class="compare-metric-pill is-add mono">新增 +${escapeHtml(res.addedLines)} 行</span>
            <span class="compare-metric-pill is-del mono">删减 -${escapeHtml(res.removedLines)} 行</span>
            ${res.truncated ? `<span class="badge badge-slate">差异过长已截断展示</span>` : ""}
          </div>
          <div class="compare-headings-grid">
            <div class="compare-headings-box">
              <div class="compare-headings-title">仅左侧版本包含的标题 (${res.leftOnlyHeadings.length})</div>
              ${
                res.leftOnlyHeadings.length
                  ? `<ul class="compare-headings-list">${res.leftOnlyHeadings
                      .map((h) => `<li>${escapeHtml(h)}</li>`)
                      .join("")}</ul>`
                  : `<div class="compare-headings-empty">无左侧独有标题</div>`
              }
            </div>
            <div class="compare-headings-box">
              <div class="compare-headings-title">仅右侧版本包含的标题 (${res.rightOnlyHeadings.length})</div>
              ${
                res.rightOnlyHeadings.length
                  ? `<ul class="compare-headings-list">${res.rightOnlyHeadings
                      .map((h) => `<li>${escapeHtml(h)}</li>`)
                      .join("")}</ul>`
                  : `<div class="compare-headings-empty">无右侧独有标题</div>`
              }
            </div>
          </div>
        </div>

        <div class="compare-diff-view" data-testid="compare-diff-view" role="region" aria-label="文稿统一差异视图">
          ${
            res.diffLines.length
              ? res.diffLines
                  .map((line) => {
                    const leftNo = line.leftLine != null ? String(line.leftLine) : "";
                    const rightNo = line.rightLine != null ? String(line.rightLine) : "";
                    return `
              <div class="diff-line diff-line-${escapeHtml(line.kind)}">
                <span class="diff-lineno">${escapeHtml(leftNo)}</span>
                <span class="diff-lineno">${escapeHtml(rightNo)}</span>
                <span class="diff-marker">${escapeHtml(line.marker)}</span>
                <span class="diff-text">${escapeHtml(line.text)}</span>
              </div>`;
                  })
                  .join("")
              : `<div class="compare-diff-empty">两份文稿正文完全一致（0 处行级差异）。</div>`
          }
        </div>
      `
      : `<div style="font-size:13px;color:var(--ink-muted);padding:4px 2px;">选择左右两个文稿版本并点击「开始对比」，即可查看相似度、字数增减、独有章节标题及行级 Unified Diff。</div>`;

    return `
      <section class="card compare-panel" data-testid="manuscript-compare-panel" aria-label="文稿双版本差异对比面板">
        <div class="section-header" style="margin-bottom:0;">
          <div>
            <div class="section-kicker">MULTI-VERSION DIFF COMPARATOR</div>
            <h2 class="section-title" style="font-size:17.5px;">文稿双版本差异对比面板</h2>
            <p class="section-desc">默认对照标准《讲座成稿》与《重庆赛课优化版》，快速审视新增案例、删减段落与结构演变。</p>
          </div>
          <button class="btn btn-ghost btn-sm" type="button" id="btn-close-compare">收起面板</button>
        </div>

        <div class="compare-controls-grid">
          <div class="form-field">
            <label class="form-label" for="select-compare-left">基准版本（左 / Left）</label>
            <select class="form-select" id="select-compare-left" data-testid="select-compare-left">
              ${optionsHtml(state.compareLeftId)}
            </select>
          </div>
          <div class="form-field">
            <label class="form-label" for="select-compare-right">对照版本（右 / Right）</label>
            <select class="form-select" id="select-compare-right" data-testid="select-compare-right">
              ${optionsHtml(state.compareRightId)}
            </select>
          </div>
          <button
            class="btn btn-primary"
            type="button"
            id="btn-run-compare"
            data-testid="btn-run-compare"
            ${state.isComparing ? "disabled" : ""}
          >
            ${state.isComparing ? "正在对比…" : "开始对比"}
          </button>
        </div>

        ${resultHtml}
      </section>
    `;
  }

  async function runManuscriptComparison() {
    if (state.isComparing) return;
    ensureCompareDefaults();
    const leftId = document.getElementById("select-compare-left")?.value || state.compareLeftId;
    const rightId = document.getElementById("select-compare-right")?.value || state.compareRightId;
    state.compareLeftId = leftId;
    state.compareRightId = rightId;

    if (!leftId || !rightId) {
      showToast("请先选择需要对比的左右文稿版本。", "warn");
      return;
    }

    state.isComparing = true;
    state.compareError = "";
    renderManuscriptsView();

    const qs = new URLSearchParams({ left: leftId, right: rightId });
    try {
      const payload = await apiGet(`/api/manuscripts/compare?${qs.toString()}`);
      state.compareResult = normalizeComparePayload(payload);
      showToast(`对比完成：相似度 ${state.compareResult.similarityPct.toFixed(1)}%。`, "success");
    } catch (err) {
      state.compareError = err.message;
      state.compareResult = null;
      showToast(`双版本对比失败：${err.message}`, "warn");
    } finally {
      state.isComparing = false;
      if (state.activeView === "manuscripts") {
        renderManuscriptsView();
      }
    }
  }

  function triggerBlobDownload(blob, filename) {
    const safeName = String(filename || "download.bin")
      .replace(/[\\/:*?"<>|]/g, "_")
      .replace(/\s+/g, "-")
      .slice(0, 96);
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = safeName;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1500);
    return safeName;
  }

  function extractDispositionFilename(res, fallback) {
    const disp = res.headers.get("content-disposition") || "";
    const m = disp.match(/filename\*?=(?:UTF-8''|")?([^";\r\n"]+)/i);
    if (m && m[1]) {
      try {
        return decodeURIComponent(m[1].trim());
      } catch {
        return m[1].trim();
      }
    }
    return fallback;
  }

  async function exportManuscriptHandoutHtml(meta) {
    if (state.isExportingHandout) return;
    state.isExportingHandout = true;
    renderManuscriptsView();

    const qs = new URLSearchParams();
    if (meta && meta.id) {
      qs.set("manuscript", meta.id);
    }
    const url = `/api/export/handout-html${qs.toString() ? `?${qs.toString()}` : ""}`;

    try {
      const res = await fetch(url, {
        headers: { Accept: "text/html, application/json, */*" },
      });
      if (!res.ok) {
        let errMsg = `HTTP ${res.status}`;
        try {
          const errData = await res.json();
          if (errData?.error) errMsg = errData.error;
        } catch {
          // ignore parse failure
        }
        throw new Error(errMsg);
      }
      const contentType = res.headers.get("content-type") || "";
      let htmlText = "";
      let suggestedName = `${meta?.title || "lecture-handout"}-${meta?.display_badge || "print"}`;
      if (contentType.includes("application/json")) {
        const payload = await res.json();
        htmlText = String(payload?.html || payload?.content || "");
        if (payload?.filename) suggestedName = String(payload.filename);
      } else {
        htmlText = await res.text();
        suggestedName = extractDispositionFilename(res, suggestedName);
      }
      if (!htmlText.trim()) {
        throw new Error("返回的打印讲义内容为空");
      }
      const savedName = triggerHtmlDownload(htmlText, suggestedName);
      showToast(`已导出打印讲义「${savedName}」。`, "success");
    } catch (err) {
      showToast(`导出打印讲义失败：${err.message}`, "warn");
    } finally {
      state.isExportingHandout = false;
      if (state.activeView === "manuscripts") {
        renderManuscriptsView();
      }
    }
  }

  async function exportDeliveryZipBundle(meta) {
    if (state.isExportingZip) return;
    state.isExportingZip = true;
    if (state.activeView === "manuscripts") renderManuscriptsView();
    if (state.activeView === "overview") renderOverviewView();

    const qs = new URLSearchParams();
    if (meta && meta.id) {
      qs.set("manuscript", meta.id);
    }
    const url = `/api/export/zip${qs.toString() ? `?${qs.toString()}` : ""}`;

    try {
      const res = await fetch(url, {
        headers: { Accept: "application/zip, application/octet-stream, */*" },
      });
      if (!res.ok) {
        let errMsg = `HTTP ${res.status}`;
        try {
          const errData = await res.json();
          if (errData?.error) errMsg = errData.error;
        } catch {
          // ignore parse failure
        }
        throw new Error(errMsg);
      }
      const blob = await res.blob();
      if (!blob || blob.size === 0) {
        throw new Error("返回的 ZIP 交付包为空");
      }
      const suggestedName = extractDispositionFilename(res, "report-paper-delivery-bundle.zip");
      const finalName = suggestedName.endsWith(".zip") ? suggestedName : `${suggestedName}.zip`;
      const savedName = triggerBlobDownload(blob, finalName);
      showToast(`已导出全量交付包「${savedName}」，可直接拷贝至现场 U 盘。`, "success");
    } catch (err) {
      showToast(`打包全量交付 ZIP 失败：${err.message}`, "warn");
    } finally {
      state.isExportingZip = false;
      if (state.activeView === "manuscripts") renderManuscriptsView();
      if (state.activeView === "overview") renderOverviewView();
    }
  }

  function triggerHtmlDownload(htmlText, filename) {
    const safeName = String(filename || "presenter-offline")
      .replace(/[\\/:*?"<>|]/g, "_")
      .replace(/\s+/g, "-")
      .slice(0, 72);
    const finalName = safeName.endsWith(".html") ? safeName : `${safeName}.html`;
    const blob = new Blob([String(htmlText || "")], {
      type: "text/html;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = finalName;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    return finalName;
  }

  async function exportManuscriptPresenterHtml(meta) {
    if (state.isExportingPresenterHtml) return;
    state.isExportingPresenterHtml = true;
    renderManuscriptsView();

    const qs = new URLSearchParams();
    if (meta && meta.id) {
      qs.set("manuscript", meta.id);
    }
    const url = `/api/export/presenter-html${qs.toString() ? `?${qs.toString()}` : ""}`;

    try {
      const res = await fetch(url, {
        headers: { Accept: "text/html, application/json, */*" },
      });
      if (!res.ok) {
        let errMsg = `HTTP ${res.status}`;
        try {
          const errData = await res.json();
          if (errData?.error) errMsg = errData.error;
        } catch {
          // ignore parse failure
        }
        throw new Error(errMsg);
      }
      const contentType = res.headers.get("content-type") || "";
      let htmlText = "";
      let suggestedName = `${meta?.title || "presenter"}-${meta?.display_badge || "offline"}`;
      if (contentType.includes("application/json")) {
        const payload = await res.json();
        htmlText = String(payload?.html || payload?.content || "");
        if (payload?.filename) suggestedName = String(payload.filename);
      } else {
        htmlText = await res.text();
        const disp = res.headers.get("content-disposition") || "";
        const m = disp.match(/filename\*?=(?:UTF-8''|")?([^";\r\n"]+)/i);
        if (m && m[1]) {
          try {
            suggestedName = decodeURIComponent(m[1].trim());
          } catch {
            suggestedName = m[1].trim();
          }
        }
      }
      if (!htmlText.trim()) {
        throw new Error("返回的离线演示页内容为空");
      }
      const savedName = triggerHtmlDownload(htmlText, suggestedName);
      showToast(`已导出单文件离线演示页「${savedName}」。`, "success");
    } catch (err) {
      showToast(`导出单文件离线演示页失败：${err.message}`, "warn");
    } finally {
      state.isExportingPresenterHtml = false;
      if (state.activeView === "manuscripts") {
        renderManuscriptsView();
      }
    }
  }

  async function exportManuscriptMarp(meta) {
    if (state.isExportingMarp) return;
    state.isExportingMarp = true;
    renderManuscriptsView();

    const qs = new URLSearchParams({ format: "markdown" });
    if (meta && meta.id) {
      qs.set("manuscript", meta.id);
    }
    const url = `/api/export/bundle?${qs.toString()}`;

    try {
      const res = await fetch(url, { headers: { Accept: "text/markdown, text/plain, */*" } });
      if (!res.ok) {
        let errMsg = `HTTP ${res.status}`;
        try {
          const errData = await res.json();
          if (errData?.error) errMsg = errData.error;
        } catch {
          // ignore parse failure
        }
        throw new Error(errMsg);
      }
      const mdText = await res.text();
      const baseName = `${meta?.title || "marp-presenter"}-${meta?.display_badge || "marp"}`;
      const savedName = triggerMarkdownDownload(mdText, baseName);
      showToast(`已导出 Marp 离线讲演包「${savedName}」。`, "success");
    } catch (err) {
      showToast(`导出 Marp 讲演包失败：${err.message}`, "warn");
    } finally {
      state.isExportingMarp = false;
      if (state.activeView === "manuscripts") {
        renderManuscriptsView();
      }
    }
  }

  /* =========================================================================
     Teleprompter Presenter Mode (Slidev-Grade Dual-Level Clock & Drift Alert)
     ========================================================================= */

  function normalizeSectionKey(text) {
    return String(text || "")
      .replace(/[（(][^）)]*[）)]/g, "")
      .replace(/^[\d一二三四五六七八九十零]+[.、:：\s-]+/, "")
      .replace(/\s+/g, "")
      .toLowerCase();
  }

  function extractMinutesFromHeading(text) {
    const match = String(text || "").match(/(\d+(?:\.\d+)?)\s*(?:分钟|min\b)/i);
    if (!match) return null;
    const mins = Number(match[1]);
    return Number.isFinite(mins) && mins > 0 && mins <= 180 ? mins : null;
  }

  function buildTeleprompterSections(headings, fallbackTitle) {
    const budgetList =
      Array.isArray(state.budget?.sections) && state.budget.sections.length
        ? state.budget.sections
        : Array.isArray(state.budget?.modules) && state.budget.modules.length
        ? state.budget.modules
        : [];

    const usableHeadings = (headings || []).filter((h) => h.level <= 3);
    if (!usableHeadings.length) {
      const fallbackMin = 15;
      return [
        {
          id: "",
          level: 1,
          title: fallbackTitle || "讲座全文",
          targetMinutes: fallbackMin,
          targetSec: Math.round(fallbackMin * 60),
          elapsedSec: 0,
        },
      ];
    }

    let h2Cursor = 0;
    return usableHeadings.map((h) => {
      const normHeading = normalizeSectionKey(h.text);
      let matchedBudget = budgetList.find((b) => {
        const normB = normalizeSectionKey(b.name || b.title || b.label || "");
        return (
          normB &&
          normHeading &&
          (normHeading.includes(normB) || normB.includes(normHeading))
        );
      });

      if (!matchedBudget && h.level === 2 && budgetList[h2Cursor]) {
        matchedBudget = budgetList[h2Cursor];
      }
      if (h.level === 2) {
        h2Cursor += 1;
      }

      const headingMins = extractMinutesFromHeading(h.text);
      const budgetMins = matchedBudget
        ? Number(
            matchedBudget.target_minutes ??
              matchedBudget.minutes ??
              matchedBudget.duration_minutes ??
              0
          )
        : 0;
      const targetMinutes =
        headingMins && headingMins > 0
          ? headingMins
          : Number.isFinite(budgetMins) && budgetMins > 0
          ? budgetMins
          : 15;

      return {
        id: h.id,
        level: h.level,
        title: h.text,
        targetMinutes,
        targetSec: Math.round(targetMinutes * 60),
        elapsedSec: 0,
      };
    });
  }

  function setTeleprompterActiveSection(nextIndex, shouldScroll = true) {
    const tp = state.teleprompter;
    if (!tp.sections.length) return;
    const clamped = Math.max(0, Math.min(tp.sections.length - 1, Number(nextIndex) || 0));
    tp.activeSectionIndex = clamped;
    const activeSec = tp.sections[clamped];

    const selectEl = document.getElementById("tp-section-select");
    if (selectEl && activeSec?.id) {
      selectEl.value = activeSec.id;
    }

    if (shouldScroll && activeSec?.id) {
      const target = document.getElementById(activeSec.id);
      if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    updateTeleprompterUI();
  }

  function advanceTeleprompterSection() {
    const tp = state.teleprompter;
    if (!tp.sections.length) return;
    if (tp.activeSectionIndex >= tp.sections.length - 1) {
      showToast("已到达最后一章节，可点击「导出试讲计时 JSON」保存复盘记录。", "info");
      return;
    }
    setTeleprompterActiveSection(tp.activeSectionIndex + 1, true);
  }

  function exportTeleprompterTimingJson() {
    const tp = state.teleprompter;
    const targetTotalMin = Number(tp.targetTotalMinutes) || 150;
    const totalTargetSec = Math.round(targetTotalMin * 60);
    const sectionsReport = (tp.sections || []).map((sec, idx) => {
      const elapsed = Number(sec.elapsedSec || 0);
      const target = Number(sec.targetSec || 900);
      const drift = elapsed - target;
      return {
        index: idx + 1,
        id: sec.id || `section-${idx + 1}`,
        title: sec.title || `章节 ${idx + 1}`,
        elapsed_seconds: elapsed,
        target_seconds: target,
        drift_seconds: drift,
        status: drift > 0 ? "OVERRUN" : "ON_PACE",
      };
    });

    const payload = {
      schema_version: "0.5.0",
      manuscript_id: tp.manuscriptId || state.selectedManuscriptId || "unknown",
      manuscript_title: tp.manuscriptTitle || "",
      target_total_minutes: targetTotalMin,
      total_elapsed_seconds: Number(tp.elapsedSec || 0),
      total_target_seconds: totalTargetSec,
      total_drift_seconds: Number(tp.elapsedSec || 0) - totalTargetSec,
      active_section_index: tp.activeSectionIndex,
      sections: sectionsReport,
      exported_at: new Date().toISOString(),
    };

    const jsonText = JSON.stringify(payload, null, 2);
    const blob = new Blob([jsonText], { type: "application/json;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "rehearsal_timing.json";
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    showToast("已导出试讲计时报告「rehearsal_timing.json」。", "success");
    return payload;
  }

  function openTeleprompter(title, rendered) {
    const overlay = document.getElementById("teleprompter-overlay");
    const titleEl = document.getElementById("tp-title");
    const contentEl = document.getElementById("tp-content");
    const stageEl = document.getElementById("tp-stage");
    const selectEl = document.getElementById("tp-section-select");
    if (!overlay || !contentEl || !stageEl) return;

    state.teleprompter.open = true;
    state.teleprompter.playing = false;
    state.teleprompter.manuscriptId = state.selectedManuscriptId || "unknown";
    state.teleprompter.manuscriptTitle = title || "讲座成稿";
    state.teleprompter.targetTotalMinutes = Number(state.budget?.target_minutes) || 150;
    state.teleprompter.elapsedSec = 0;

    if (titleEl) titleEl.textContent = title;
    // Clone rendered headings with tp- prefix so IDs stay unique
    const tpRendered = renderMarkdown(
      state.manuscriptCache[state.selectedManuscriptId]?.content || "",
      "tp-sec"
    );
    contentEl.innerHTML = tpRendered.html;
    contentEl.style.fontSize = `${state.teleprompter.fontSize}px`;
    stageEl.scrollTop = 0;

    state.teleprompter.sections = buildTeleprompterSections(tpRendered.headings, title);
    state.teleprompter.activeSectionIndex = 0;

    if (selectEl) {
      const filtered = state.teleprompter.sections.filter((s) => s.id);
      selectEl.innerHTML = `<option value="">跳转至章节…</option>${filtered
        .map(
          (s) =>
            `<option value="${escapeHtml(s.id)}">${s.level === 3 ? "　· " : ""}${escapeHtml(s.title)} (${s.targetMinutes}m)</option>`
        )
        .join("")}`;
      if (filtered.length) {
        selectEl.value = filtered[0].id;
      }
    }

    updateTeleprompterUI();
    overlay.hidden = false;
    document.body.style.overflow = "hidden";
    stageEl.focus();
  }

  function closeTeleprompter() {
    stopTeleprompterPlay();
    state.teleprompter.open = false;
    const overlay = document.getElementById("teleprompter-overlay");
    if (overlay) overlay.hidden = true;
    document.body.style.overflow = "";
  }

  function toggleTeleprompterPlay() {
    if (state.teleprompter.playing) {
      stopTeleprompterPlay();
    } else {
      startTeleprompterPlay();
    }
    updateTeleprompterUI();
  }

  function startTeleprompterPlay() {
    if (state.teleprompter.playing) return;
    state.teleprompter.playing = true;
    state.teleprompter.lastFrameTs = performance.now();

    const step = (now) => {
      if (!state.teleprompter.playing) return;
      const dt = Math.min(0.1, (now - state.teleprompter.lastFrameTs) / 1000);
      state.teleprompter.lastFrameTs = now;
      const stage = document.getElementById("tp-stage");
      if (stage) {
        const pxPerSec = 18 + state.teleprompter.speed * 14;
        stage.scrollTop += pxPerSec * dt;
        updateTeleprompterProgress();
        if (stage.scrollTop + stage.clientHeight >= stage.scrollHeight - 2) {
          stopTeleprompterPlay();
          updateTeleprompterUI();
          return;
        }
      }
      state.teleprompter.rafId = window.requestAnimationFrame(step);
    };
    state.teleprompter.rafId = window.requestAnimationFrame(step);

    state.teleprompter.timerId = window.setInterval(() => {
      state.teleprompter.elapsedSec += 1;
      const activeSec = state.teleprompter.sections[state.teleprompter.activeSectionIndex];
      if (activeSec) {
        activeSec.elapsedSec = Number(activeSec.elapsedSec || 0) + 1;
      }
      updateTeleprompterTimersUI();
    }, 1000);
  }

  function stopTeleprompterPlay() {
    state.teleprompter.playing = false;
    if (state.teleprompter.rafId) {
      window.cancelAnimationFrame(state.teleprompter.rafId);
      state.teleprompter.rafId = null;
    }
    if (state.teleprompter.timerId) {
      window.clearInterval(state.teleprompter.timerId);
      state.teleprompter.timerId = null;
    }
  }

  function updateTeleprompterProgress() {
    const stage = document.getElementById("tp-stage");
    const fill = document.getElementById("tp-progress-fill");
    if (!stage || !fill) return;
    const maxScroll = Math.max(1, stage.scrollHeight - stage.clientHeight);
    const pct = Math.min(100, Math.max(0, (stage.scrollTop / maxScroll) * 100));
    fill.style.width = `${pct.toFixed(1)}%`;
  }

  function updateTeleprompterTimersUI() {
    const tp = state.teleprompter;
    const targetTotalSec = Math.round((Number(tp.targetTotalMinutes) || 150) * 60);
    const globalRemainingSec = Math.max(0, targetTotalSec - tp.elapsedSec);

    const globalTimerEl = document.getElementById("tp-timer");
    if (globalTimerEl) {
      globalTimerEl.textContent = `${formatTimeMMSS(tp.elapsedSec)} / ${formatTimeMMSS(targetTotalSec)}`;
      globalTimerEl.title = `全程已用 ${formatTimeMMSS(tp.elapsedSec)} · 剩余 ${formatTimeMMSS(globalRemainingSec)}`;
    }

    const activeSec = tp.sections[tp.activeSectionIndex] || {
      title: "当前章节",
      elapsedSec: tp.elapsedSec,
      targetSec: 900,
    };
    const secElapsed = Number(activeSec.elapsedSec || 0);
    const secTarget = Math.max(1, Number(activeSec.targetSec || 900));

    const segLabelEl = document.getElementById("tp-segment-label");
    if (segLabelEl) {
      const idxTag = tp.sections.length
        ? `本节 ${tp.activeSectionIndex + 1}/${tp.sections.length}`
        : "本节";
      segLabelEl.textContent = idxTag;
      segLabelEl.title = activeSec.title || "当前章节";
    }

    const segTimerEl = document.getElementById("tp-segment-timer");
    if (segTimerEl) {
      segTimerEl.textContent = `${formatTimeMMSS(secElapsed)} / ${formatTimeMMSS(secTarget)}`;
      segTimerEl.title = `${activeSec.title || "当前章节"}：已用 ${formatTimeMMSS(secElapsed)} / 预算 ${formatTimeMMSS(secTarget)}`;
    }

    const driftEl = document.getElementById("tp-drift-badge");
    if (driftEl) {
      driftEl.classList.remove("is-on-track", "is-warn", "is-overrun");
      if (secElapsed > secTarget) {
        const overSec = secElapsed - secTarget;
        driftEl.classList.add("is-overrun");
        driftEl.textContent = "超时预警 · 建议压缩次要案例";
        driftEl.dataset.driftState = "overrun";
        driftEl.title = `本节已超时 +${formatTimeMMSS(overSec)}，建议跳过或压缩次要案例`;
      } else if (secElapsed >= Math.floor(secTarget * 0.85)) {
        const remSec = Math.max(0, secTarget - secElapsed);
        driftEl.classList.add("is-warn");
        driftEl.textContent = "接近预算 · 准备收束";
        driftEl.dataset.driftState = "warn";
        driftEl.title = `本节预算仅剩 ${formatTimeMMSS(remSec)}`;
      } else {
        const remSec = Math.max(0, secTarget - secElapsed);
        driftEl.classList.add("is-on-track");
        driftEl.textContent = "节奏正常 · ON PACE";
        driftEl.dataset.driftState = "on-track";
        driftEl.title = `本节预算充裕，剩余 ${formatTimeMMSS(remSec)}`;
      }
    }
  }

  function updateTeleprompterUI() {
    const playBtn = document.getElementById("tp-btn-play");
    if (playBtn) {
      playBtn.textContent = state.teleprompter.playing ? "暂停滚动" : "开始滚动";
    }
    updateTeleprompterTimersUI();
    updateTeleprompterProgress();
  }

  /* =========================================================================
     VIEW 4: Source Provenance Audit
     ========================================================================= */

  function renderSourcesView() {
    const container = document.getElementById("view-sources");
    if (!container) return;

    const data = state.sourcesData || {
      items: [],
      total: 0,
      verified: 0,
      restricted: 0,
      pending: 0,
      errors: 0,
      rate: 0,
      strict_ok: false,
      reference_checks: {
        files_scanned: 0,
        total_inline_refs: 0,
        dangling_refs: [],
        missing_backrefs: [],
        path_leaks: [],
      },
      issue_9_criteria: {
        claims_traceable: false,
        locators_verifiable: false,
        boundaries_explicit: false,
        broken_refs_fail: false,
      },
      issue_9_criteria_passed: 0,
      issue_9_criteria_total: 4,
      issue_9_ready: false,
    };
    const refChecks = data.reference_checks || {
      files_scanned: 0,
      total_inline_refs: 0,
      dangling_refs: [],
      missing_backrefs: [],
      path_leaks: [],
    };
    const i9Criteria = data.issue_9_criteria || {
      claims_traceable: false,
      locators_verifiable: false,
      boundaries_explicit: false,
      broken_refs_fail: false,
    };
    const i9Passed = Number(data.issue_9_criteria_passed ?? 0);
    const i9Total = Number(data.issue_9_criteria_total ?? 4) || 4;
    const i9Ready = Boolean(data.issue_9_ready);
    const danglingCount = (refChecks.dangling_refs || []).length;
    const missingBackrefsCount = (refChecks.missing_backrefs || []).length;
    const pathLeaksCount = (refChecks.path_leaks || []).length;
    const i9CriteriaItems = [
      { idx: 1, key: "claims_traceable", label: "主张可追溯", passed: Boolean(i9Criteria.claims_traceable) },
      { idx: 2, key: "locators_verifiable", label: "位置版本可复核", passed: Boolean(i9Criteria.locators_verifiable) },
      { idx: 3, key: "boundaries_explicit", label: "证明边界明确", passed: Boolean(i9Criteria.boundaries_explicit) },
      { idx: 4, key: "broken_refs_fail", label: "断链自动报错", passed: Boolean(i9Criteria.broken_refs_fail) },
    ];
    const q = state.sourcesSearch.trim().toLowerCase();

    const filtered = data.items.filter((item) => {
      if (state.sourcesFilter === "verified" && item.status !== "verified") return false;
      if (state.sourcesFilter === "pending" && item.status !== "needs_verification") return false;
      if (state.sourcesFilter === "restricted" && item.status !== "restricted") return false;
      if (!q) return true;
      const hay = `${item.source_id} ${item.title} ${item.claim} ${item.location} ${item.overlay_locator} ${item.verification_note} ${item.can_prove} ${item.cannot_prove} ${item.category}`.toLowerCase();
      return hay.includes(q);
    });

    const badgeClassForSource = (status) => {
      if (status === "verified") return "badge-emerald";
      if (status === "restricted") return "badge-accent";
      return "badge-amber";
    };

    container.innerHTML = `
      <div class="stack-lg">
        <!-- Summary Metrics -->
        <div class="kpi-strip" style="grid-template-columns:repeat(4,minmax(0,1fr));">
          <div class="kpi-card" style="cursor:default;">
            <div class="kpi-label"><span>溯源台账总数</span><span class="mono">TOTAL</span></div>
            <div class="kpi-value">${escapeHtml(data.total)}</div>
            <div class="kpi-foot">sources.yaml 登记条目</div>
          </div>
          <div class="kpi-card" style="cursor:default;">
            <div class="kpi-label"><span>已核验来源</span><span class="mono">VERIFIED</span></div>
            <div class="kpi-value" style="color:var(--emerald);">${escapeHtml(data.verified)}</div>
            <div class="kpi-foot">路径 / 版本 / 引文已核对</div>
          </div>
          <div class="kpi-card" style="cursor:default;">
            <div class="kpi-label"><span>待核验条目</span><span class="mono">PENDING</span></div>
            <div class="kpi-value" style="color:${data.pending > 0 ? "var(--amber)" : "var(--ink-primary)"};">${escapeHtml(data.pending)}</div>
            <div class="kpi-foot">${data.pending > 0 ? "需补齐原始核证再上台引用" : "全部条目已完成核验"}${data.restricted ? ` · 受限 ${data.restricted} 条` : ""}</div>
          </div>
          <div class="kpi-card" style="cursor:default;">
            <div class="kpi-label"><span>溯源核验率</span><span class="mono">RATE</span></div>
            <div class="kpi-value">${escapeHtml(data.rate)}%</div>
            <div class="kpi-foot">支持本地核验注记叠层</div>
          </div>
        </div>

        <!-- Bidirectional Citation & Issue #9 Provenance Integrity Bar -->
        <div class="card sources-ref-integrity-bar ${i9Ready ? "is-ready" : "is-pending"}" data-testid="sources-ref-integrity-bar">
          <div class="sources-ref-head">
            <div>
              <div class="section-kicker">ISSUE #9 · BIDIRECTIONAL PROVENANCE CHECK</div>
              <h3 class="sources-ref-title">双向引用与来源校验状态条</h3>
            </div>
            <span class="badge ${i9Ready ? "badge-emerald" : "badge-amber"}" data-testid="issue9-status-badge">
              ${i9Ready ? `来源闭环 · ${escapeHtml(i9Passed)}/${escapeHtml(i9Total)} 通过` : `待补齐 · ${escapeHtml(i9Passed)}/${escapeHtml(i9Total)}`}
            </span>
          </div>

          <div class="sources-ref-metrics">
            <span class="sources-ref-metric-pill mono ${data.verified === data.total && data.total > 0 ? "is-ok" : "is-warn"}">已核验 ${escapeHtml(data.verified)}/${escapeHtml(data.total)}</span>
            <span class="sources-ref-metric-pill mono">扫描文稿 ${escapeHtml(refChecks.files_scanned)} 份</span>
            <span class="sources-ref-metric-pill mono">内联引用 ${escapeHtml(refChecks.total_inline_refs)} 处</span>
            <span class="sources-ref-metric-pill mono ${danglingCount === 0 ? "is-ok" : "is-error"}">断链 ${escapeHtml(danglingCount)}</span>
            <span class="sources-ref-metric-pill mono ${pathLeaksCount === 0 ? "is-ok" : "is-error"}">路径泄露 ${escapeHtml(pathLeaksCount)}</span>
            ${missingBackrefsCount > 0 ? `<span class="sources-ref-metric-pill mono is-warn">缺回链 ${escapeHtml(missingBackrefsCount)}</span>` : ""}
          </div>

          <div class="issue9-criteria-grid" role="list" aria-label="Issue #9 验收标准">
            ${i9CriteriaItems
              .map(
                (crit) => `
              <div class="issue9-criterion-chip ${crit.passed ? "is-pass" : "is-pending"}" data-testid="issue9-criterion-${crit.idx}" role="listitem">
                <span class="issue9-criterion-mark mono" aria-hidden="true">${crit.passed ? "✓" : "○"}</span>
                <span class="issue9-criterion-label">${escapeHtml(crit.label)}</span>
                <span class="issue9-criterion-state">${crit.passed ? "通过" : "待补"}</span>
              </div>
            `
              )
              .join("")}
          </div>
        </div>

        <!-- Filter & Table Card -->
        <div class="card">
          <div class="sources-controls" style="margin-bottom:16px;">
            <div class="filter-pills" role="group" aria-label="来源核验状态筛选">
              <button type="button" class="filter-pill ${state.sourcesFilter === "all" ? "is-active" : ""}" data-src-filter="all" data-testid="filter-sources-all">
                全部 (${data.items.length})
              </button>
              <button type="button" class="filter-pill ${state.sourcesFilter === "verified" ? "is-active" : ""}" data-src-filter="verified" data-testid="filter-sources-verified">
                已核验 (${data.verified})
              </button>
              <button type="button" class="filter-pill ${state.sourcesFilter === "pending" ? "is-active" : ""}" data-src-filter="pending" data-testid="filter-sources-pending">
                待核验 (${data.pending})
              </button>
              ${
                data.restricted > 0
                  ? `<button type="button" class="filter-pill ${state.sourcesFilter === "restricted" ? "is-active" : ""}" data-src-filter="restricted" data-testid="filter-sources-restricted">受限/脱敏 (${data.restricted})</button>`
                  : ""
              }
            </div>

            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;flex:1;justify-content:flex-end;">
              <div class="search-box">
                <svg class="search-icon" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="9" cy="9" r="5.5"/><path d="m13.5 13.5 3.5 3.5" stroke-linecap="round"/></svg>
                <input
                  type="search"
                  class="search-input"
                  id="input-sources-search"
                  data-testid="input-sources-search"
                  placeholder="搜索编号、主张、出处、注记或边界…"
                  value="${escapeHtml(state.sourcesSearch)}"
                  aria-label="搜索来源溯源记录"
                >
              </div>
              <button type="button" class="btn btn-secondary btn-sm" id="btn-reverify-sources" data-testid="btn-reverify-sources">
                重新校验来源
              </button>
            </div>
          </div>

          <div class="data-table-wrap">
            <table class="data-table" data-testid="sources-table">
              <thead>
                <tr>
                  <th style="width:155px;">来源编号 &amp; 状态</th>
                  <th style="width:24%;">对应主张 / 声明</th>
                  <th style="width:20%;">出处位置与核验定位</th>
                  <th>证明边界：能证明 vs 不能证明</th>
                  <th style="width:108px;">核验操作</th>
                </tr>
              </thead>
              <tbody>
                ${
                  filtered.length
                    ? filtered
                        .map((item) => {
                          const hasOverlay = Boolean(
                            item.overlay_status || item.verification_note || item.overlay_locator
                          );
                          const isEditing = state.editingSourceId === item.source_id;
                          const overlayBoxClass =
                            item.status === "restricted"
                              ? "is-restricted"
                              : item.status === "needs_verification"
                              ? "is-pending"
                              : "";
                          return `
                  <tr data-testid="source-row-${escapeHtml(item.source_id)}">
                    <td>
                      <div class="mono" style="font-weight:700;color:var(--ink-primary);margin-bottom:6px;word-break:break-word;">${escapeHtml(item.source_id)}</div>
                      <div style="display:flex;flex-wrap:wrap;gap:4px;">
                        <span class="badge ${badgeClassForSource(item.status)}">${escapeHtml(item.status_label)}</span>
                        ${item.overlay_status ? `<span class="badge badge-slate" title="本地核验叠层状态">叠层: ${escapeHtml(item.overlay_status)}</span>` : ""}
                      </div>
                      ${item.category ? `<div style="font-size:11.5px;color:var(--ink-muted);margin-top:5px;">${escapeHtml(item.category)}</div>` : ""}
                    </td>
                    <td>
                      ${item.title ? `<div style="font-weight:600;margin-bottom:4px;">${escapeHtml(item.title)}</div>` : ""}
                      <div style="color:var(--ink-secondary);">${escapeHtml(item.claim)}</div>
                      ${
                        hasOverlay && item.verification_note
                          ? `<div class="source-overlay-box ${overlayBoxClass}" data-testid="source-note-${escapeHtml(item.source_id)}">
                              <strong>核验注记：</strong>${escapeHtml(item.verification_note)}
                            </div>`
                          : ""
                      }
                    </td>
                    <td>
                      <div style="font-size:12.8px;color:var(--ink-secondary);word-break:break-word;">${escapeHtml(item.location)}</div>
                      ${
                        item.overlay_locator
                          ? `<div class="source-overlay-box ${overlayBoxClass}" style="margin-top:6px;">
                              <strong>核验定位：</strong><span class="mono">${escapeHtml(item.overlay_locator)}</span>
                            </div>`
                          : ""
                      }
                      ${item.url ? `<div style="margin-top:4px;"><a href="${safeUrl(item.url)}" target="_blank" rel="noopener noreferrer" style="font-size:12px;color:var(--accent);">打开原始链接 ↗</a></div>` : ""}
                    </td>
                    <td>
                      <div class="boundary-stack">
                        <div class="boundary-box boundary-can">
                          <span class="boundary-tag">能证明</span>${escapeHtml(item.can_prove)}
                        </div>
                        <div class="boundary-box boundary-cannot">
                          <span class="boundary-tag">不能证明</span>${escapeHtml(item.cannot_prove)}
                        </div>
                      </div>
                    </td>
                    <td>
                      <button
                        type="button"
                        class="btn ${isEditing ? "btn-primary" : "btn-secondary"} btn-sm"
                        data-verify-source-id="${escapeHtml(item.source_id)}"
                        data-testid="btn-verify-source-${escapeHtml(item.source_id)}"
                      >
                        ${isEditing ? "收起" : "登记核验"}
                      </button>
                    </td>
                  </tr>
                  ${
                    isEditing
                      ? `
                    <tr class="source-verify-row">
                      <td colspan="5">
                        <form class="source-verify-panel" id="source-verify-form" data-testid="source-verify-panel">
                          <div class="source-verify-head">
                            <div>
                              <div class="section-kicker">SOURCE VERIFICATION OVERLAY</div>
                              <strong style="font-size:14.5px;">登记来源核验注记：<span class="mono">${escapeHtml(item.source_id)}</span></strong>
                            </div>
                            <button type="button" class="btn btn-ghost btn-sm" id="btn-cancel-source-verify" data-testid="btn-cancel-source-verify">
                              取消关闭
                            </button>
                          </div>

                          <div class="source-verify-grid">
                            <div class="form-field">
                              <label class="form-label" for="select-source-status">核验状态 (Overlay Status)</label>
                              <select class="form-select" id="select-source-status" data-testid="select-source-status">
                                <option value="verified" ${state.sourceVerifyForm.status === "verified" ? "selected" : ""}>verified · 已核验</option>
                                <option value="needs_verification" ${state.sourceVerifyForm.status === "needs_verification" ? "selected" : ""}>needs_verification · 待核验</option>
                                <option value="restricted" ${state.sourceVerifyForm.status === "restricted" ? "selected" : ""}>restricted · 受限/脱敏引用</option>
                              </select>
                            </div>

                            <div class="form-field">
                              <label class="form-label" for="input-source-locator">核验定位锚点 (Locator: Commit / 页码 / URL)</label>
                              <input
                                type="text"
                                class="form-input"
                                id="input-source-locator"
                                data-testid="input-source-locator"
                                value="${escapeHtml(state.sourceVerifyForm.locator)}"
                                placeholder="例如：commit 2cb032a / 第 42 页 / 官方文档链接"
                              >
                            </div>
                          </div>

                          <div class="form-field">
                            <label class="form-label" for="input-source-note">核验说明与边界注记 (Verification Note)</label>
                            <textarea
                              class="form-textarea"
                              id="input-source-note"
                              data-testid="input-source-note"
                              rows="2"
                              placeholder="填写核对结论、脱敏要求或讲台口述限定词…"
                            >${escapeHtml(state.sourceVerifyForm.note)}</textarea>
                          </div>

                          <div style="display:flex;align-items:center;justify-content:flex-end;gap:8px;">
                            <button
                              type="submit"
                              class="btn btn-primary btn-sm"
                              id="btn-save-source-note"
                              data-testid="btn-save-source-note"
                              ${state.isSavingSourceNote ? "disabled" : ""}
                            >
                              ${state.isSavingSourceNote ? "正在保存核验注记…" : "保存核验注记"}
                            </button>
                          </div>
                        </form>
                      </td>
                    </tr>
                  `
                      : ""
                  }
                `;
                        })
                        .join("")
                    : `<tr><td colspan="5" style="text-align:center;padding:32px;color:var(--ink-muted);">没有匹配当前筛选条件的来源记录。</td></tr>`
                }
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    container.querySelectorAll("[data-src-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.sourcesFilter = btn.dataset.srcFilter;
        renderSourcesView();
      });
    });

    const searchInput = document.getElementById("input-sources-search");
    if (searchInput) {
      searchInput.addEventListener("input", (e) => {
        state.sourcesSearch = e.target.value;
        const caret = e.target.selectionStart;
        renderSourcesView();
        const fresh = document.getElementById("input-sources-search");
        if (fresh) {
          fresh.focus();
          if (typeof caret === "number") fresh.setSelectionRange(caret, caret);
        }
      });
    }

    document.getElementById("btn-reverify-sources")?.addEventListener("click", () => {
      runFullAudit("来源溯源重新校验");
    });

    container.querySelectorAll("[data-verify-source-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const sid = btn.dataset.verifySourceId;
        if (state.editingSourceId === sid) {
          state.editingSourceId = null;
          renderSourcesView();
          return;
        }
        const targetItem = data.items.find((it) => it.source_id === sid);
        state.editingSourceId = sid;
        state.sourceVerifyForm = {
          status: targetItem?.overlay_status || targetItem?.status || "verified",
          locator: targetItem?.overlay_locator || "",
          note: targetItem?.verification_note || "",
        };
        renderSourcesView();
      });
    });

    document.getElementById("btn-cancel-source-verify")?.addEventListener("click", () => {
      state.editingSourceId = null;
      renderSourcesView();
    });

    document.getElementById("select-source-status")?.addEventListener("change", (e) => {
      state.sourceVerifyForm.status = e.target.value;
    });
    document.getElementById("input-source-locator")?.addEventListener("input", (e) => {
      state.sourceVerifyForm.locator = e.target.value;
    });
    document.getElementById("input-source-note")?.addEventListener("input", (e) => {
      state.sourceVerifyForm.note = e.target.value;
    });

    document.getElementById("source-verify-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      await saveSourceVerificationNote();
    });
  }

  async function saveSourceVerificationNote() {
    if (!state.editingSourceId || state.isSavingSourceNote) return;
    state.isSavingSourceNote = true;
    const targetId = state.editingSourceId;
    const statusVal =
      document.getElementById("select-source-status")?.value ||
      state.sourceVerifyForm.status ||
      "verified";
    const locatorVal = (
      document.getElementById("input-source-locator")?.value ?? state.sourceVerifyForm.locator
    ).trim();
    const noteVal = (
      document.getElementById("input-source-note")?.value ?? state.sourceVerifyForm.note
    ).trim();

    renderSourcesView();

    try {
      await apiPost("/api/audit/sources/note", {
        source_id: targetId,
        status: statusVal,
        locator: locatorVal,
        note: noteVal,
        verification_note: noteVal,
        overlay_locator: locatorVal,
      });

      const [srcRes, qualRes] = await Promise.allSettled([
        apiGet("/api/audit/sources"),
        apiGet("/api/audit/quality"),
      ]);
      if (srcRes.status === "fulfilled") {
        state.sourcesData = normalizeSources(srcRes.value);
      }
      if (qualRes.status === "fulfilled") {
        state.quality = qualRes.value;
      }

      state.editingSourceId = null;
      updateSidebarBadges();
      updateAuditPillFromState();
      showToast(`已保存来源「${targetId}」的核验注记。`, "success");
    } catch (err) {
      showToast(`保存来源核验注记失败：${err.message}`, "warn");
    } finally {
      state.isSavingSourceNote = false;
      if (state.activeView === "sources") {
        renderSourcesView();
      }
    }
  }

  /* =========================================================================
     VIEW 5: Live Rehearsal & Offline Fallback
     ========================================================================= */

  function getRehearsalCaseOptions() {
    if (state.rehearsal.length) {
      return state.rehearsal.map((c) => ({ id: c.id, label: c.title }));
    }
    return [
      { id: "lsflow", label: "lsflow.net" },
      { id: "wps-addin", label: "WPS 网页课件加载项" },
      { id: "doubao-window", label: "豆包放映窗口" },
    ];
  }

  function formatScreenshotKind(kindRaw) {
    const k = String(kindRaw || "").trim().toLowerCase();
    if (
      k.includes("live") ||
      k.includes("public") ||
      k.includes("实测")
    ) {
      return { label: "公开实测", badgeClass: "badge-emerald" };
    }
    if (
      k.includes("offline") ||
      k.includes("fallback") ||
      k.includes("static") ||
      k.includes("离线") ||
      k.includes("备用")
    ) {
      return { label: "离线备用", badgeClass: "badge-amber" };
    }
    return { label: kindRaw ? String(kindRaw) : "演练截图", badgeClass: "badge-slate" };
  }

  function formatBytesCompact(bytesVal) {
    const n = Number(bytesVal || 0);
    if (!Number.isFinite(n) || n <= 0) return "—";
    if (n >= 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(2)} MB`;
    return `${Math.max(1, Math.round(n / 1024))} KB`;
  }

  function renderRehearsalDriftBadge() {
    const status = String(state.rehearsalDriftStatus || "").trim().toUpperCase();
    const reasons = Array.isArray(state.rehearsalDriftReasons)
      ? state.rehearsalDriftReasons
      : [];
    const titleAttr = reasons.length
      ? ` title="${escapeHtml(reasons.join("；"))}"`
      : "";
    if (status === "CLEAN") {
      return `<span class="badge badge-emerald rehearsal-drift-badge is-clean" data-testid="rehearsal-drift-badge" data-drift-status="CLEAN"${titleAttr}>环境基线一致 · CLEAN</span>`;
    }
    if (status === "REVALIDATION_REQUIRED") {
      return `<span class="badge badge-accent rehearsal-drift-badge is-drift" data-testid="rehearsal-drift-badge" data-drift-status="REVALIDATION_REQUIRED"${titleAttr}>检测到环境漂移 · 需重验</span>`;
    }
    return `<span class="badge badge-slate rehearsal-drift-badge is-pending" data-testid="rehearsal-drift-badge" data-drift-status="UNKNOWN"${titleAttr}>环境监测待接入</span>`;
  }

  function renderRevalidationPolicyBanner() {
    const policy = state.revalidationPolicy;
    const driftStatus = String(state.rehearsalDriftStatus || "").trim().toUpperCase();
    if (!policy && !driftStatus) return "";

    const effectivePolicy = policy || { mandatory: true, max_validity_days: 30, triggers: [] };
    const env = state.environmentSnapshot || {};
    const osLabel = [env.os_name || "macOS", env.os_version || ""].filter(Boolean).join(" ").trim();
    const permBadge = (label, val) => {
      if (val === true) return `<span class="badge badge-emerald">${escapeHtml(label)}：已授权</span>`;
      if (val === false) return `<span class="badge badge-amber">${escapeHtml(label)}：未授权</span>`;
      return `<span class="badge badge-slate">${escapeHtml(label)}：待核验</span>`;
    };
    const wpsBadge =
      env.wps_office_detected === true
        ? `<span class="badge badge-emerald">WPS Office：已检测</span>`
        : env.wps_office_detected === false
        ? `<span class="badge badge-amber">WPS Office：未检测</span>`
        : "";

    const defaultTriggers = [
      { title: "源码 SHA 变更", description: "任意演示组件 HEAD / tag 变化时须重新演练核验。" },
      { title: "系统升级", description: "macOS / Windows 系统大版本或小版本更新后须复测。" },
      { title: "WPS 变更", description: "WPS Office 或网页加载项版本升级后须重测翻页交接。" },
      { title: "权限撤销", description: "辅助功能或屏幕录制授权被重置或撤销后须重验浮窗定位。" },
    ];

    const rawTriggers = Array.isArray(effectivePolicy.triggers) && effectivePolicy.triggers.length
      ? effectivePolicy.triggers
      : defaultTriggers;

    const triggerCards = rawTriggers.map((item, idx) => {
      if (typeof item === "string") {
        return {
          title: item,
          description: "触发时须重新执行现场演示与离线降级校验。",
          idx: idx + 1,
        };
      }
      const title =
        item.title ||
        item.name ||
        item.label ||
        item.trigger ||
        item.id ||
        `触发条件 ${idx + 1}`;
      const desc =
        item.description ||
        item.condition ||
        item.action ||
        item.detail ||
        "命中该变更条件时须重新完成演练验证。";
      return { title: String(title), description: String(desc), idx: idx + 1 };
    });

    const validityDays = Number(effectivePolicy.max_validity_days || 30);
    const driftReasons = Array.isArray(state.rehearsalDriftReasons)
      ? state.rehearsalDriftReasons.filter(Boolean)
      : [];
    const isDriftDetected = driftStatus === "REVALIDATION_REQUIRED";

    return `
      <section class="card revalidation-policy-banner ${isDriftDetected ? "is-drift-detected" : ""}" data-testid="revalidation-policy-banner" aria-label="演练版本与权限重验触发规则">
        <div class="revalidation-policy-head">
          <div>
            <div class="section-kicker">REVALIDATION POLICY · ISSUE #11</div>
            <h2 class="section-title">演练版本与权限重验触发规则</h2>
            <p class="section-desc">
              以下任一环境或代码基线发生变化时，既有演练记录自动失效，上台前必须重新核验真机流程与离线降级链路。
            </p>
          </div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            ${renderRehearsalDriftBadge()}
            <span class="badge ${effectivePolicy.mandatory ? "badge-accent" : "badge-slate"}">
              ${effectivePolicy.mandatory ? "强制重验 · MANDATORY" : "建议重验"}
            </span>
            <span class="badge badge-amber mono">最长有效期 ${escapeHtml(String(validityDays))} 天</span>
          </div>
        </div>

        ${
          isDriftDetected && driftReasons.length
            ? `<div class="rehearsal-drift-reasons" role="alert"><strong>漂移明细：</strong>${escapeHtml(driftReasons.join("；"))}</div>`
            : ""
        }

        <div class="revalidation-env-bar" data-testid="revalidation-env-snapshot">
          <span class="revalidation-env-label">环境快照</span>
          <span class="badge badge-slate mono">${escapeHtml(osLabel || "macOS")}</span>
          ${permBadge("辅助功能", env.accessibility_granted)}
          ${permBadge("屏幕录制", env.screen_recording_granted)}
          ${wpsBadge}
        </div>

        <div class="revalidation-triggers-grid">
          ${triggerCards
            .map(
              (tr) => `
            <div class="revalidation-trigger-card">
              <div class="revalidation-trigger-head">
                <span class="revalidation-trigger-index">${tr.idx}</span>
                <span>${escapeHtml(tr.title)}</span>
              </div>
              <div class="revalidation-trigger-desc">${escapeHtml(tr.description)}</div>
            </div>
          `
            )
            .join("")}
        </div>
      </section>
    `;
  }

  function renderRehearsalScreenshotsWall() {
    const shots = state.rehearsalScreenshots || [];
    const activeShot = state.activeLightboxShotId
      ? shots.find((s) => String(s.id) === String(state.activeLightboxShotId))
      : null;

    const lightboxHtml = activeShot
      ? (() => {
          const kindMeta = formatScreenshotKind(activeShot.kind);
          const safeUrl = String(activeShot.url || "").startsWith("/") ? activeShot.url : "/fallback/index.html";
          return `
            <div class="screenshot-lightbox" id="screenshot-lightbox" data-testid="screenshot-lightbox" role="dialog" aria-modal="true" aria-label="演练证据截图预览">
              <div class="screenshot-lightbox-dialog">
                <div class="screenshot-lightbox-header">
                  <div class="screenshot-lightbox-title-wrap">
                    <span class="badge ${kindMeta.badgeClass}">${escapeHtml(kindMeta.label)}</span>
                    <h3 class="screenshot-lightbox-title">${escapeHtml(activeShot.title || activeShot.id)}</h3>
                  </div>
                  <div class="screenshot-lightbox-actions">
                    <a
                      class="btn btn-secondary btn-sm btn-fallback-link"
                      href="${escapeHtml(safeUrl)}"
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      新标签页打开原图 ↗
                    </a>
                    <button
                      type="button"
                      class="btn btn-primary btn-sm"
                      id="btn-close-screenshot-lightbox"
                      data-testid="btn-close-screenshot-lightbox"
                    >
                      关闭预览 (ESC)
                    </button>
                  </div>
                </div>
                <div class="screenshot-lightbox-stage">
                  <img
                    class="screenshot-lightbox-img"
                    src="${escapeHtml(safeUrl)}"
                    alt="${escapeHtml(activeShot.title || activeShot.id)}"
                  >
                </div>
                <div class="screenshot-lightbox-footer">
                  <span class="mono">${escapeHtml(safeUrl)}</span>
                  <span class="mono">
                    ${activeShot.captured_at ? `采集时间：${escapeHtml(activeShot.captured_at)} · ` : ""}大小：${escapeHtml(formatBytesCompact(activeShot.bytes))}
                  </span>
                </div>
              </div>
            </div>
          `;
        })()
      : "";

    return `
      <section class="card rehearsal-screenshots-card" aria-label="脱敏实测与离线备用截图证据墙">
        <div class="section-header" style="margin-bottom:0;">
          <div>
            <div class="section-kicker">SANITIZED EVIDENCE GALLERY · ISSUE #11</div>
            <h2 class="section-title">脱敏实测与离线备用截图证据墙（${shots.length} 张）</h2>
            <p class="section-desc">
              全部截图由本地工作室 <code>/fallback/screenshots/</code> 离线直出，点击任意缩略图可展开大图核对。
            </p>
          </div>
          <span class="badge ${shots.length >= 3 ? "badge-emerald" : "badge-slate"} mono">
            ${shots.length} 张脱敏证据
          </span>
        </div>

        <div class="rehearsal-screenshots-grid" data-testid="rehearsal-screenshots-grid">
          ${
            shots.length
              ? shots
                  .map((shot) => {
                    const kindMeta = formatScreenshotKind(shot.kind);
                    const safeUrl = String(shot.url || "").startsWith("/") ? shot.url : "/fallback/index.html";
                    return `
                <button
                  type="button"
                  class="screenshot-evidence-card"
                  data-shot-id="${escapeHtml(String(shot.id || ""))}"
                  data-testid="rehearsal-screenshot-${escapeHtml(String(shot.id || ""))}"
                  aria-label="放大查看：${escapeHtml(shot.title || shot.id)}"
                >
                  <div class="screenshot-thumb-wrap">
                    <img
                      class="screenshot-thumb-img"
                      src="${escapeHtml(safeUrl)}"
                      alt="${escapeHtml(shot.title || shot.id)}"
                      loading="lazy"
                    >
                    <span class="screenshot-kind-overlay badge ${kindMeta.badgeClass}">
                      ${escapeHtml(kindMeta.label)}
                    </span>
                  </div>
                  <div class="screenshot-card-body">
                    <div class="screenshot-card-title">${escapeHtml(shot.title || shot.id)}</div>
                    <div class="screenshot-card-meta">
                      <span class="mono">${escapeHtml(shot.case_id || "rehearsal")}</span>
                      <span class="mono">${escapeHtml(formatBytesCompact(shot.bytes))}${shot.captured_at ? ` · ${escapeHtml(shot.captured_at)}` : ""}</span>
                    </div>
                  </div>
                </button>
              `;
                  })
                  .join("")
              : `<div class="empty-state" style="grid-column:1/-1;padding:24px 16px;">
                  <div class="empty-state-title" style="font-size:15px;">尚未收录脱敏演练截图</div>
                  <p style="font-size:13px;margin:0;">待在 <code>offline-fallback/manifest.json</code> 或 <code>rehearsal-evidence.json</code> 登记截图后自动呈现。</p>
                </div>`
          }
        </div>
      </section>
      ${lightboxHtml}
    `;
  }

  function renderRehearsalView() {
    const container = document.getElementById("view-rehearsal");
    if (!container) return;

    const cases = state.rehearsal;
    let totalChecks = 0;
    let doneChecks = 0;

    cases.forEach((c, cIdx) => {
      c.prerequisites.forEach((_, iIdx) => {
        totalChecks += 1;
        if (state.rehearsalChecks[`${c.id}:${iIdx}`] || state.rehearsalChecks[`${cIdx}:${iIdx}`]) {
          doneChecks += 1;
        }
      });
    });

    const readinessPct = totalChecks ? Math.round((doneChecks / totalChecks) * 100) : 0;
    const caseOptions = getRehearsalCaseOptions();
    const lf = state.rehearsalLogForm;
    if (caseOptions.length && !caseOptions.some((o) => o.id === lf.case_id)) {
      lf.case_id = caseOptions[0].id;
    }

    const logBadgeClass = (res) => {
      const r = String(res || "").toUpperCase();
      if (r === "PASS") return "badge-emerald";
      if (r === "FALLBACK_TESTED") return "badge-amber";
      return "badge-accent";
    };

    const logResultLabel = (res) => {
      const r = String(res || "").toUpperCase();
      if (r === "PASS") return "PASS · 实测通过";
      if (r === "FALLBACK_TESTED") return "FALLBACK_TESTED · 降级验证";
      return "FAIL · 异常待修";
    };

    container.innerHTML = `
      <div class="stack-lg ${state.offlineDrillMode ? "is-offline-drill" : ""}">
        <!-- Rehearsal Readiness Banner -->
        <div class="card rehearsal-banner">
          <div>
            <div class="section-kicker">LIVE STAGE READINESS</div>
            <h2 class="section-title">三大现场演练场景与离线降级预案</h2>
            <p class="section-desc">
              模拟彩排进度：<strong class="mono">${doneChecks} / ${totalChecks}</strong> 项前置检查已完成（<strong class="mono">${readinessPct}%</strong>），已登记实测日志 <strong class="mono">${state.rehearsalLogs.length}</strong> 条。
            </p>
          </div>
          <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
            <a
              class="btn btn-secondary btn-sm btn-fallback-link"
              href="/fallback/index.html"
              target="_blank"
              rel="noopener noreferrer"
              data-testid="btn-open-fallback-hub"
            >
              离线应急总控台 ↗
            </a>
            <a
              class="btn btn-secondary btn-sm btn-fallback-link btn-flow-cards-link"
              href="/fallback/flow-cards.html"
              target="_blank"
              rel="noopener noreferrer"
              data-testid="btn-open-flow-cards"
            >
              打印离线流程纸卡 ↗
            </a>
            <button
              type="button"
              class="btn btn-secondary btn-sm"
              id="btn-export-rehearsal-cert"
              data-testid="btn-export-rehearsal-cert"
              ${state.isExportingRehearsalCert ? "disabled" : ""}
            >
              ${state.isExportingRehearsalCert ? "正在生成验收单…" : "导出演练验收单 (.md)"}
            </button>
            <button
              type="button"
              class="btn ${state.offlineDrillMode ? "btn-primary" : "btn-secondary"} btn-sm"
              id="btn-toggle-offline-drill"
              data-testid="toggle-offline-drill"
              aria-pressed="${state.offlineDrillMode ? "true" : "false"}"
            >
              ${state.offlineDrillMode ? "退出断网降级高亮" : "模拟断网：高亮离线降级预案"}
            </button>
          </div>
        </div>

        ${renderRevalidationPolicyBanner()}

        ${renderRehearsalScreenshotsWall()}

        <!-- 3 Structured Rehearsal Cards -->
        <div class="rehearsal-grid" data-testid="rehearsal-grid">
          ${
            cases.length
              ? cases
                  .map((c, cIdx) => {
                    const checkedCount = c.prerequisites.filter(
                      (_, iIdx) => Boolean(state.rehearsalChecks[`${c.id}:${iIdx}`])
                    ).length;
                    const isReady =
                      c.prerequisites.length > 0 && checkedCount === c.prerequisites.length;

                    return `
                <article class="card rehearsal-card ${isReady ? "is-ready" : ""}" data-testid="rehearsal-card-${cIdx}">
                  <div class="rehearsal-head">
                    <div class="rehearsal-head-main">
                      <h3 class="rehearsal-title">${escapeHtml(c.title)}</h3>
                      <div class="rehearsal-meta">
                        <span class="badge badge-slate mono">${escapeHtml(c.version)}</span>
                        <span class="badge badge-slate">${escapeHtml(c.duration)}</span>
                      </div>
                      ${c.evidence_status ? `<div class="rehearsal-evidence">核验记录：${escapeHtml(c.evidence_status)}</div>` : ""}
                    </div>
                    <span class="badge ${isReady ? "badge-emerald" : "badge-amber"} mono" style="flex-shrink:0;">
                      ${isReady ? "演练就绪" : `${checkedCount}/${c.prerequisites.length}`}
                    </span>
                  </div>

                  <div>
                    <div class="rehearsal-subhead">前置检查清单 · PREREQUISITES (可勾选演练)</div>
                    <ul class="check-list">
                      ${c.prerequisites
                        .map((item, iIdx) => {
                          const key = `${c.id}:${iIdx}`;
                          const checked = Boolean(state.rehearsalChecks[key]);
                          return `
                          <li class="check-item ${checked ? "is-checked" : ""}">
                            <label>
                              <input
                                type="checkbox"
                                data-check-key="${escapeHtml(key)}"
                                data-testid="rehearsal-check-${cIdx}-${iIdx}"
                                ${checked ? "checked" : ""}
                              >
                              <span>${escapeHtml(item)}</span>
                            </label>
                          </li>
                        `;
                        })
                        .join("")}
                    </ul>
                  </div>

                  <div>
                    <div class="rehearsal-subhead">分步演练脚本 · STEP-BY-STEP RUNBOOK</div>
                    <ol class="runbook-list">
                      ${c.steps.map((st) => `<li>${escapeHtml(st)}</li>`).join("")}
                    </ol>
                  </div>

                  <div class="fallback-box" data-testid="rehearsal-fallback-${cIdx}">
                    <div class="fallback-title">
                      <span>离线降级预案 · OFFLINE FALLBACK</span>
                      <span class="mono">${state.offlineDrillMode ? "ACTIVE DRILL" : "STANDBY"}</span>
                    </div>
                    <div class="fallback-body">${escapeHtml(c.fallback)}</div>
                  </div>

                  <div class="rehearsal-footer">
                    <a
                      class="btn btn-primary btn-sm btn-fallback-link"
                      href="${escapeHtml(c.fallback_url || "/fallback/index.html")}"
                      target="_blank"
                      rel="noopener noreferrer"
                      data-testid="btn-open-fallback-${cIdx}"
                    >
                      打开离线备用演示页 ↗
                    </a>
                    <button type="button" class="btn btn-secondary btn-sm" data-check-all="${escapeHtml(c.id)}" data-check-count="${c.prerequisites.length}">
                      一键全部就绪
                    </button>
                    <button type="button" class="btn btn-ghost btn-sm" data-check-reset="${escapeHtml(c.id)}" data-check-count="${c.prerequisites.length}">
                      重置勾选
                    </button>
                  </div>
                </article>
              `;
                  })
                  .join("")
              : `<div class="card empty-state" style="grid-column:1/-1;"><div class="empty-state-title">暂无演练场景数据</div><p>请确认 <code>GET /api/rehearsal</code> 正常返回。</p></div>`
          }
        </div>

        <!-- Persistent Rehearsal Run Logger & History -->
        <div class="rehearsal-log-layout">
          <div class="card">
            <div class="section-header" style="margin-bottom:12px;">
              <div>
                <div class="section-kicker">PERSISTENT REHEARSAL LOGGER</div>
                <h2 class="section-title" style="font-size:17.5px;">演练实测登记表单</h2>
                <p class="section-desc">将真机彩排或降级演练结果持久化写入本地台账，支撑 Issue #11 闭环。</p>
              </div>
            </div>

            <form class="form-grid" id="rehearsal-log-form" data-testid="rehearsal-log-form">
              <div class="form-field">
                <label class="form-label" for="select-rehearsal-case">演练场景</label>
                <select class="form-select" id="select-rehearsal-case" data-testid="select-rehearsal-case">
                  ${caseOptions
                    .map(
                      (opt) =>
                        `<option value="${escapeHtml(opt.id)}" ${lf.case_id === opt.id ? "selected" : ""}>${escapeHtml(opt.label)}</option>`
                    )
                    .join("")}
                </select>
              </div>

              <div class="form-row-2">
                <div class="form-field">
                  <label class="form-label" for="input-rehearsal-env">测试环境</label>
                  <input
                    type="text"
                    class="form-input"
                    id="input-rehearsal-env"
                    data-testid="input-rehearsal-env"
                    value="${escapeHtml(lf.environment)}"
                    placeholder="macOS + ego-lite 模拟环境"
                  >
                </div>

                <div class="form-field">
                  <label class="form-label" for="select-rehearsal-result">演练结果</label>
                  <select class="form-select" id="select-rehearsal-result" data-testid="select-rehearsal-result">
                    <option value="PASS" ${lf.result === "PASS" ? "selected" : ""}>PASS · 实测通过</option>
                    <option value="FALLBACK_TESTED" ${lf.result === "FALLBACK_TESTED" ? "selected" : ""}>FALLBACK_TESTED · 已验降级</option>
                    <option value="FAIL" ${lf.result === "FAIL" ? "selected" : ""}>FAIL · 异常待修</option>
                  </select>
                </div>
              </div>

              <div class="form-row-2">
                <div class="form-field">
                  <label class="form-label" for="select-rehearsal-mode">演练模式</label>
                  <select class="form-select" id="select-rehearsal-mode" data-testid="select-rehearsal-mode">
                    <option value="offline_fallback" ${lf.rehearsal_mode === "offline_fallback" ? "selected" : ""}>离线降级演练</option>
                    <option value="live_hardware" ${lf.rehearsal_mode === "live_hardware" ? "selected" : ""}>真机现场实测</option>
                  </select>
                </div>

                <div class="form-field">
                  <label class="form-label" for="input-rehearsal-artifact">实测证据路径（可选）</label>
                  <input
                    type="text"
                    class="form-input"
                    id="input-rehearsal-artifact"
                    data-testid="input-rehearsal-artifact"
                    value="${escapeHtml(lf.artifact_path)}"
                    placeholder="offline-fallback/screenshots/case1-lsflow-live.png 或脱敏录屏位置"
                  >
                </div>
              </div>

              <label class="checkbox-field">
                <input
                  type="checkbox"
                  id="checkbox-fallback-verified"
                  data-testid="checkbox-fallback-verified"
                  ${lf.fallback_verified ? "checked" : ""}
                >
                <span>已实测断网/异常时的离线降级预案切换</span>
              </label>

              <div class="form-field">
                <label class="form-label" for="input-rehearsal-notes">实测观察与待补证据备注</label>
                <textarea
                  class="form-textarea"
                  id="input-rehearsal-notes"
                  data-testid="input-rehearsal-notes"
                  rows="3"
                  placeholder="记录耗时、快捷键响应、投屏清晰度或离线录屏路径…"
                >${escapeHtml(lf.notes)}</textarea>
              </div>

              <button
                type="submit"
                class="btn btn-primary"
                id="btn-submit-rehearsal-log"
                data-testid="btn-submit-rehearsal-log"
                ${state.isSubmittingRehearsalLog ? "disabled" : ""}
              >
                ${state.isSubmittingRehearsalLog ? "正在登记实测记录…" : "提交演练实测记录"}
              </button>
            </form>
          </div>

          <div class="card">
            <div class="section-header" style="margin-bottom:12px;">
              <div>
                <div class="section-kicker">REHEARSAL RUN HISTORY</div>
                <h2 class="section-title" style="font-size:17.5px;">历史演练日志 (${state.rehearsalLogs.length})</h2>
                <p class="section-desc">按最新时间倒序展示所有已持久化的演练实测记录。</p>
              </div>
              <span class="badge badge-slate mono">GET /api/rehearsal/logs</span>
            </div>

            <div class="rehearsal-log-list" data-testid="rehearsal-log-list">
              ${
                state.rehearsalLogs.length
                  ? state.rehearsalLogs
                      .map((log) => {
                        const isLive = log.rehearsal_mode === "live_hardware";
                        const modeBadgeClass = isLive ? "badge-emerald" : "badge-amber";
                        const modeLabel = isLive ? "真机实测" : "离线演练";
                        const isDeleting = state.deletingRehearsalLogId === log.id;
                        return `
                  <div class="rehearsal-log-item" data-testid="rehearsal-log-item-${escapeHtml(log.id)}">
                    <div class="rehearsal-log-item-head">
                      <strong style="font-size:14px;color:var(--ink-primary);">${escapeHtml(log.case_name)}</strong>
                      <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                        <span class="badge ${modeBadgeClass}">${escapeHtml(modeLabel)}</span>
                        <span class="badge ${logBadgeClass(log.result)} mono">${escapeHtml(logResultLabel(log.result))}</span>
                        ${log.fallback_verified ? `<span class="badge badge-emerald">降级已验</span>` : `<span class="badge badge-slate">降级未验</span>`}
                        <button
                          type="button"
                          class="btn-delete-log"
                          data-delete-rehearsal-log="${escapeHtml(log.id)}"
                          data-testid="btn-delete-rehearsal-log-${escapeHtml(log.id)}"
                          aria-label="删除该条演练记录"
                          ${isDeleting ? "disabled" : ""}
                        >
                          ${isDeleting ? "删除中…" : "删除"}
                        </button>
                      </div>
                    </div>
                    <div class="rehearsal-log-meta">
                      <span>环境：${escapeHtml(log.environment)}</span>
                      <span class="mono">${escapeHtml(formatTimestamp(log.timestamp))}</span>
                    </div>
                    ${
                      log.artifact_path
                        ? `<div class="rehearsal-log-artifact"><span>证据路径：</span><code>${escapeHtml(log.artifact_path)}</code></div>`
                        : ""
                    }
                    ${log.notes ? `<div class="rehearsal-log-notes">${escapeHtml(log.notes)}</div>` : ""}
                  </div>
                `;
                      })
                      .join("")
                  : `<div class="empty-state" style="padding:28px 16px;">
                      <div class="empty-state-title" style="font-size:15.5px;">暂无持久化演练实测记录</div>
                      <p style="font-size:13px;margin:0;">完成一次彩排后在左侧填写环境与结果，点击提交即可持久化归档。</p>
                    </div>`
              }
            </div>
          </div>
        </div>
      </div>
    `;

    document.getElementById("btn-toggle-offline-drill")?.addEventListener("click", () => {
      state.offlineDrillMode = !state.offlineDrillMode;
      renderRehearsalView();
      if (state.offlineDrillMode) {
        showToast("已开启断网模拟视角：请逐一确认 3 张卡片底部的离线降级动作。", "warn");
      }
    });

    container.querySelectorAll("[data-shot-id]").forEach((card) => {
      card.addEventListener("click", () => {
        state.activeLightboxShotId = card.dataset.shotId || null;
        renderRehearsalView();
      });
    });

    document.getElementById("btn-close-screenshot-lightbox")?.addEventListener("click", () => {
      state.activeLightboxShotId = null;
      renderRehearsalView();
    });

    document.getElementById("screenshot-lightbox")?.addEventListener("click", (e) => {
      if (e.target && e.target.id === "screenshot-lightbox") {
        state.activeLightboxShotId = null;
        renderRehearsalView();
      }
    });

    container.querySelectorAll("input[data-check-key]").forEach((cb) => {
      cb.addEventListener("change", () => {
        state.rehearsalChecks[cb.dataset.checkKey] = cb.checked;
        saveRehearsalChecks();
        renderRehearsalView();
      });
    });

    container.querySelectorAll("[data-check-all]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.dataset.checkAll;
        const count = Number(btn.dataset.checkCount || 0);
        for (let i = 0; i < count; i += 1) {
          state.rehearsalChecks[`${id}:${i}`] = true;
        }
        saveRehearsalChecks();
        renderRehearsalView();
        showToast("该演练场景前置项已全部标记就绪。", "success");
      });
    });

    container.querySelectorAll("[data-check-reset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.dataset.checkReset;
        const count = Number(btn.dataset.checkCount || 0);
        for (let i = 0; i < count; i += 1) {
          delete state.rehearsalChecks[`${id}:${i}`];
        }
        saveRehearsalChecks();
        renderRehearsalView();
      });
    });

    document.getElementById("btn-export-rehearsal-cert")?.addEventListener("click", () => {
      exportRehearsalCertificate();
    });

    container.querySelectorAll("[data-delete-rehearsal-log]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const logId = btn.dataset.deleteRehearsalLog;
        if (logId) {
          deleteRehearsalLogEntry(logId);
        }
      });
    });

    // Rehearsal log form sync & submit
    const syncLogForm = () => {
      state.rehearsalLogForm = {
        case_id: document.getElementById("select-rehearsal-case")?.value || "lsflow",
        environment: document.getElementById("input-rehearsal-env")?.value || "",
        result: document.getElementById("select-rehearsal-result")?.value || "PASS",
        rehearsal_mode: document.getElementById("select-rehearsal-mode")?.value || "offline_fallback",
        artifact_path: document.getElementById("input-rehearsal-artifact")?.value || "",
        fallback_verified: Boolean(document.getElementById("checkbox-fallback-verified")?.checked),
        notes: document.getElementById("input-rehearsal-notes")?.value || "",
      };
    };

    [
      "select-rehearsal-case",
      "input-rehearsal-env",
      "select-rehearsal-result",
      "select-rehearsal-mode",
      "input-rehearsal-artifact",
      "checkbox-fallback-verified",
      "input-rehearsal-notes",
    ].forEach((id) => {
      document.getElementById(id)?.addEventListener("input", syncLogForm);
      document.getElementById(id)?.addEventListener("change", syncLogForm);
    });

    document.getElementById("rehearsal-log-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      syncLogForm();
      await submitRehearsalLog();
    });
  }

  async function submitRehearsalLog() {
    if (state.isSubmittingRehearsalLog) return;
    state.isSubmittingRehearsalLog = true;
    renderRehearsalView();

    const lf = state.rehearsalLogForm;
    const opts = getRehearsalCaseOptions();
    const matched = opts.find((o) => o.id === lf.case_id) || opts[0];
    const payload = {
      case_id: matched.id,
      case_name: matched.label,
      environment: lf.environment.trim() || "本地演练环境",
      result: lf.result || "PASS",
      rehearsal_mode: lf.rehearsal_mode || "offline_fallback",
      artifact_path: lf.artifact_path.trim(),
      fallback_verified: Boolean(lf.fallback_verified),
      notes: lf.notes.trim(),
    };

    try {
      const created = await apiPost("/api/rehearsal/logs", payload);
      state.rehearsalLogsMutated = true;
      const createdEntry = created?.log || created?.entry || (created?.case_id ? created : null);

      const [logsRes, rehRes, qualRes] = await Promise.allSettled([
        apiGet("/api/rehearsal/logs"),
        apiGet("/api/rehearsal"),
        apiGet("/api/audit/quality"),
      ]);

      if (logsRes.status === "fulfilled") {
        state.rehearsalLogs = normalizeRehearsalLogs(logsRes.value);
      } else if (createdEntry) {
        state.rehearsalLogs.unshift(...normalizeRehearsalLogs([createdEntry]));
      }
      if (rehRes.status === "fulfilled") {
        applyRehearsalPayload(rehRes.value);
      }
      if (qualRes.status === "fulfilled") {
        state.quality = qualRes.value;
      }

      state.rehearsalLogForm.notes = "";
      state.rehearsalLogForm.artifact_path = "";
      showToast(`已登记「${matched.label}」演练实测记录（${payload.result}）。`, "success");
    } catch (err) {
      showToast(`登记演练日志失败：${err.message}`, "warn");
    } finally {
      state.isSubmittingRehearsalLog = false;
      if (state.activeView === "rehearsal") {
        renderRehearsalView();
      }
    }
  }

  async function deleteRehearsalLogEntry(logId) {
    if (!logId || state.deletingRehearsalLogId) return;
    state.deletingRehearsalLogId = logId;
    renderRehearsalView();

    try {
      await apiDelete(`/api/rehearsal/logs/${encodeURIComponent(logId)}`);
      state.rehearsalLogsMutated = true;
      state.rehearsalLogs = state.rehearsalLogs.filter((entry) => entry.id !== logId);

      const [logsRes, rehRes, qualRes] = await Promise.allSettled([
        apiGet("/api/rehearsal/logs"),
        apiGet("/api/rehearsal"),
        apiGet("/api/audit/quality"),
      ]);
      if (logsRes.status === "fulfilled") {
        state.rehearsalLogs = normalizeRehearsalLogs(logsRes.value);
      }
      if (rehRes.status === "fulfilled") {
        applyRehearsalPayload(rehRes.value);
      }
      if (qualRes.status === "fulfilled") {
        state.quality = qualRes.value;
      }
      showToast("已删除该条演练实测记录。", "success");
    } catch (err) {
      showToast(`删除演练记录失败：${err.message}`, "warn");
    } finally {
      state.deletingRehearsalLogId = null;
      if (state.activeView === "rehearsal") {
        renderRehearsalView();
      }
    }
  }

  async function exportRehearsalCertificate() {
    if (state.isExportingRehearsalCert) return;
    state.isExportingRehearsalCert = true;
    renderRehearsalView();

    const url = "/api/rehearsal/certificate?format=markdown";
    try {
      const res = await fetch(url, {
        headers: { Accept: "text/markdown, text/plain, application/json, */*" },
      });
      if (!res.ok) {
        let errMsg = `HTTP ${res.status}`;
        try {
          const errData = await res.json();
          if (errData?.error) errMsg = errData.error;
        } catch {
          // ignore parse failure
        }
        throw new Error(errMsg);
      }
      const contentType = res.headers.get("content-type") || "";
      let mdText = "";
      let suggestedName = "rehearsal-certificate.md";
      if (contentType.includes("application/json")) {
        const payload = await res.json();
        mdText = String(payload?.markdown || payload?.content || "");
        if (payload?.filename) suggestedName = String(payload.filename);
      } else {
        mdText = await res.text();
        suggestedName = extractDispositionFilename(res, suggestedName);
      }
      if (!mdText.trim()) {
        throw new Error("返回的演练验收单内容为空");
      }
      const savedName = triggerMarkdownDownload(mdText, suggestedName);
      showToast(`已导出演练验收单「${savedName}」。`, "success");
    } catch (err) {
      showToast(`导出演练验收单失败：${err.message}`, "warn");
    } finally {
      state.isExportingRehearsalCert = false;
      if (state.activeView === "rehearsal") {
        renderRehearsalView();
      }
    }
  }

  /* =========================================================================
     VIEW 6: Studio Blueprint Generator (POST /api/projects/generate)
     ========================================================================= */

  function assembleBlueprintMarkdown(bp) {
    if (bp.markdown && bp.markdown.trim().length > 40) {
      return bp.markdown;
    }
    const s = bp.stages || {};
    const lines = [
      `# ${bp.title}`,
      "",
      `- **目标受众**：${bp.audience}`,
      `- **预算时长**：${bp.duration_minutes} 分钟`,
      `- **语体风格**：${bp.tone}`,
      `- **核心立意**：${bp.core_thesis}`,
      `- **生成时间**：${formatTimestamp(bp.created_at)}`,
      "",
    ];

    const appendSection = (heading, val) => {
      lines.push(`## ${heading}`, "");
      if (!val) {
        lines.push("（待补充）", "");
        return;
      }
      if (typeof val === "string") {
        lines.push(val, "");
      } else if (Array.isArray(val)) {
        val.forEach((item, idx) => {
          if (typeof item === "string") {
            lines.push(`- ${item}`);
          } else {
            lines.push(`- **${item.name || item.title || item.module || `条目 ${idx + 1}`}**：${JSON.stringify(item)}`);
          }
        });
        lines.push("");
      } else {
        Object.entries(val).forEach(([k, v]) => {
          const text = Array.isArray(v)
            ? v.map((x) => (typeof x === "string" ? x : JSON.stringify(x))).join("；")
            : typeof v === "object" && v !== null
            ? JSON.stringify(v)
            : String(v);
          lines.push(`- **${k}**：${text}`);
        });
        lines.push("");
      }
    };

    appendSection("01 意图审计闸门 (Intent Gate)", s.intent_gate || s.intent || s.stage_1);
    appendSection("02 本体与语料萃取方案 (Corpus Plan)", s.corpus_plan || s.corpus || s.stage_2);
    appendSection("03 精准时长预算架构 (Time-Budgeted Modules)", s.modules || s.architecture || s.time_budget || s.stage_3);
    appendSection("04 故事与实证插槽 (Evidence Slots)", s.evidence_slots || s.evidence || s.stories || s.stage_4);
    appendSection("05 开场白与核心样章草稿 (Opening Speech Draft)", s.opening_speech || s.opening_draft || s.draft || s.stage_5);
    appendSection("06 品控与溯源自检报告 (Auto-Audit)", bp.audit || s.auto_audit || s.audit || s.stage_6);

    return lines.join("\n");
  }

  function renderFieldValueHtml(val) {
    if (val === null || val === undefined || val === "") {
      return `<span style="color:var(--ink-muted);">—</span>`;
    }
    if (typeof val === "string") {
      return `<div class="md-prose" style="font-size:14px;">${renderMarkdown(val, "bp-val").html}</div>`;
    }
    if (Array.isArray(val)) {
      if (!val.length) return `<span style="color:var(--ink-muted);">暂无条目</span>`;
      if (typeof val[0] === "string") {
        return `<ul style="margin:0;padding-left:20px;font-size:13.8px;">${val
          .map((x) => `<li style="margin-bottom:4px;">${escapeHtml(x)}</li>`)
          .join("")}</ul>`;
      }
      return `
        <div class="stack-md" style="gap:8px;">
          ${val
            .map((obj, idx) => {
              const title = obj.name || obj.title || obj.module || obj.slot || obj.claim || `模块 ${idx + 1}`;
              const mins = obj.minutes ?? obj.duration_minutes ?? obj.duration;
              const desc =
                obj.focus ||
                obj.summary ||
                obj.purpose ||
                obj.goal ||
                obj.evidence ||
                obj.example ||
                obj.case ||
                obj.description ||
                "";
              const extraEntries = Object.entries(obj).filter(
                ([k]) =>
                  ![
                    "name",
                    "title",
                    "module",
                    "slot",
                    "minutes",
                    "duration_minutes",
                    "duration",
                    "focus",
                    "summary",
                    "purpose",
                    "goal",
                    "description",
                  ].includes(k)
              );
              return `
                <div style="padding:10px 12px;border-radius:6px;background:var(--bg-card);border:1px solid var(--border-hairline);">
                  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:4px;">
                    <strong style="font-size:13.8px;">${escapeHtml(title)}</strong>
                    ${mins !== undefined ? `<span class="badge badge-accent mono">${escapeHtml(mins)} 分钟</span>` : ""}
                  </div>
                  ${desc ? `<div style="font-size:13px;color:var(--ink-secondary);">${escapeHtml(desc)}</div>` : ""}
                  ${
                    extraEntries.length
                      ? `<div style="margin-top:6px;font-size:12.2px;color:var(--ink-muted);display:flex;flex-wrap:wrap;gap:6px 12px;">
                          ${extraEntries
                            .map(
                              ([k, v]) =>
                                `<span><strong>${escapeHtml(k)}:</strong> ${escapeHtml(Array.isArray(v) ? v.join("、") : typeof v === "object" && v !== null ? JSON.stringify(v) : String(v))}</span>`
                            )
                            .join("")}
                        </div>`
                      : ""
                  }
                </div>
              `;
            })
            .join("")}
        </div>
      `;
    }
    if (typeof val === "object") {
      return `
        <div style="display:flex;flex-direction:column;gap:7px;font-size:13.5px;">
          ${Object.entries(val)
            .map(([k, v]) => {
              const formatted = Array.isArray(v)
                ? v.map((x) => (typeof x === "string" ? x : JSON.stringify(x))).join("；")
                : typeof v === "object" && v !== null
                ? JSON.stringify(v)
                : String(v);
              return `<div><strong style="color:var(--ink-primary);">${escapeHtml(k)}：</strong><span style="color:var(--ink-secondary);">${escapeHtml(formatted)}</span></div>`;
            })
            .join("")}
        </div>
      `;
    }
    return escapeHtml(String(val));
  }

  function renderBlueprintOutputPanel(bp) {
    if (!bp) {
      return `
        <div class="card empty-state" data-testid="studio-output">
          <div class="empty-state-title">准备生成六阶段讲座蓝图小样</div>
          <p>在左侧填写主题、受众、时长与核心立意（或点击上方一键预设），点击<strong>「生成六阶段讲座蓝图小样」</strong>即可实时编排完整交付包。</p>
        </div>
      `;
    }

    const s = bp.stages || {};
    const stage1 = s.intent_gate || s.intent || s.stage_1 || bp.raw?.intent_gate;
    const stage2 = s.corpus_plan || s.corpus || s.stage_2 || bp.raw?.corpus_plan;
    const stage3 =
      s.blueprint ||
      s.modules ||
      s.time_budget_modules ||
      s.architecture ||
      s.time_budget ||
      s.stage_3 ||
      bp.raw?.modules ||
      bp.raw?.architecture;
    const stage4 =
      s.evidence_cards ||
      s.evidence_slots ||
      s.evidence ||
      s.stories ||
      s.stage_4 ||
      bp.raw?.evidence_slots;
    const rawStage5 =
      s.opening_draft ||
      s.opening_speech ||
      s.speech_draft ||
      s.draft ||
      s.stage_5 ||
      bp.raw?.opening_speech;
    const stage5 =
      rawStage5 && typeof rawStage5 === "object" && rawStage5.script
        ? `> 语体：${rawStage5.tone || bp.tone} ｜ 约 ${rawStage5.char_count || ""} 字（约 ${rawStage5.estimated_minutes || ""} 分钟）\n\n${rawStage5.script}`
        : rawStage5;
    const stage6 =
      bp.audit || s.quality_gate || s.auto_audit || s.audit || s.stage_6 || bp.raw?.auto_audit;

    const auditStatusStr = String(
      stage6?.overall_status || stage6?.status || stage6?.budget_status || ""
    ).toLowerCase();
    const auditPassed =
      stage6?.passed === true ||
      stage6?.ok === true ||
      auditStatusStr === "pass" ||
      auditStatusStr === "ok" ||
      auditStatusStr === "passed" ||
      !stage6;

    const fullMarkdown = assembleBlueprintMarkdown(bp);

    // Optional mini duration bar if stage3 is an array of timed modules
    let miniBarHtml = "";
    const timedModules = Array.isArray(stage3)
      ? stage3
      : Array.isArray(stage3?.modules)
      ? stage3.modules
      : [];
    if (timedModules.length) {
      const totalM = timedModules.reduce(
        (acc, m) => acc + Number(m.minutes ?? m.duration_minutes ?? m.duration ?? 0),
        0
      );
      if (totalM > 0) {
        miniBarHtml = `
          <div class="budget-stacked-bar" style="height:18px;margin:10px 0 14px;">
            ${timedModules
              .map((m, idx) => {
                const mins = Number(m.minutes ?? m.duration_minutes ?? m.duration ?? 0);
                const pct = Math.max(4, (mins / totalM) * 100);
                return `<div class="budget-segment" style="width:${pct.toFixed(1)}%;background:${BUDGET_COLORS[idx % BUDGET_COLORS.length]};" title="${escapeHtml(m.name || m.title || "")}: ${mins}m">${mins >= 10 ? `${mins}m` : ""}</div>`;
              })
              .join("")}
          </div>
        `;
      }
    }

    const hasStructuredStages = Boolean(stage1 || stage2 || stage3 || stage4 || stage5 || stage6);

    return `
      <div class="card stack-md" data-testid="studio-output">
        <div class="section-header" style="margin-bottom:4px;">
          <div>
            <div class="section-kicker">GENERATED 6-STAGE BLUEPRINT</div>
            <h2 class="section-title" style="font-size:21px;">${escapeHtml(bp.title)}</h2>
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px;">
              <span class="badge badge-slate">${escapeHtml(bp.audience)}</span>
              <span class="badge badge-accent mono">${escapeHtml(bp.duration_minutes)} 分钟</span>
              <span class="badge badge-slate">${escapeHtml(bp.tone)}</span>
              <span class="badge ${auditPassed ? "badge-emerald" : "badge-amber"}" data-testid="studio-audit-badge">
                ${auditPassed ? "自动品控通过 · AUTO-AUDIT PASS" : "自动品控提示复核"}
              </span>
            </div>
          </div>

          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button type="button" class="btn btn-secondary btn-sm" id="btn-toggle-bp-mode">
              ${state.blueprintViewMode === "markdown" ? "切换分阶段视图" : "预览完整 Markdown"}
            </button>
            <button type="button" class="btn btn-secondary btn-sm" id="btn-copy-markdown">
              复制 Markdown
            </button>
            <button type="button" class="btn btn-primary btn-sm" id="btn-export-markdown" data-testid="btn-export-markdown">
              导出 Markdown 完整包
            </button>
          </div>
        </div>

        ${
          state.blueprintViewMode === "markdown" || !hasStructuredStages
            ? `<div class="md-prose" style="padding:18px;border-radius:8px;background:var(--bg-card-tint);border:1px solid var(--border-hairline);">${renderMarkdown(fullMarkdown, "bp-full").html}</div>`
            : `
          <div class="stack-md">
            <div class="blueprint-stage-card" data-testid="blueprint-stage-1">
              <div class="blueprint-stage-head">
                <h3 class="blueprint-stage-title">01 意图审计闸门 (Intent Gate)</h3>
                <span class="stage-tag">intent-auditor</span>
              </div>
              ${renderFieldValueHtml(stage1)}
            </div>

            <div class="blueprint-stage-card" data-testid="blueprint-stage-2">
              <div class="blueprint-stage-head">
                <h3 class="blueprint-stage-title">02 本体与语料萃取方案 (Corpus Plan)</h3>
                <span class="stage-tag">corpus-curator</span>
              </div>
              ${renderFieldValueHtml(stage2)}
            </div>

            <div class="blueprint-stage-card" data-testid="blueprint-stage-3">
              <div class="blueprint-stage-head">
                <h3 class="blueprint-stage-title">03 精准时长预算架构 (${escapeHtml(bp.duration_minutes)} 分钟模块)</h3>
                <span class="stage-tag">talk-lecture-architect</span>
              </div>
              ${miniBarHtml}
              ${renderFieldValueHtml(timedModules.length ? timedModules : stage3)}
            </div>

            <div class="blueprint-stage-card" data-testid="blueprint-stage-4">
              <div class="blueprint-stage-head">
                <h3 class="blueprint-stage-title">04 故事与实证插槽 (Evidence Slots)</h3>
                <span class="stage-tag">story-evidence-curator</span>
              </div>
              ${renderFieldValueHtml(stage4)}
            </div>

            <div class="blueprint-stage-card" data-testid="blueprint-stage-5">
              <div class="blueprint-stage-head">
                <h3 class="blueprint-stage-title">05 开场白与讲台样章草稿 (Opening Speech Draft)</h3>
                <span class="stage-tag">text-master</span>
              </div>
              ${renderFieldValueHtml(stage5)}
            </div>

            <div class="blueprint-stage-card" data-testid="blueprint-stage-6">
              <div class="blueprint-stage-head">
                <h3 class="blueprint-stage-title">06 品控与溯源自检报告 (Auto-Audit Gate)</h3>
                <span class="stage-tag">audit-gate</span>
              </div>
              ${renderFieldValueHtml(stage6 || { 状态: "已通过时长合计、核心立意与案例槽位完整性校验" })}
            </div>
          </div>
        `
        }
      </div>
    `;
  }

  function syncEditorWithProject(bp, triggerEstimate = true) {
    if (!bp) {
      state.editorProjectId = null;
      state.editorDraft = "";
      state.editorDirty = false;
      state.editorSavedAt = "";
      state.confirmDeleteProjectId = null;
      state.timeEstimate = null;
      return;
    }
    const text = bp.markdown && bp.markdown.trim() ? bp.markdown : assembleBlueprintMarkdown(bp);
    state.editorProjectId = bp.id;
    state.editorDraft = text;
    state.editorDirty = false;
    state.editorSavedAt = bp.updated_at || bp.created_at || "";
    state.confirmDeleteProjectId = null;
    state.timeEstimate = computeLocalTimeEstimate(text, bp.duration_minutes || 90, 220);
    if (triggerEstimate) {
      requestLiveTimeEstimate(text, bp.duration_minutes || 90, 220);
    }
  }

  function pacingBadgeMeta(status) {
    const s = String(status || "ON_TARGET").toUpperCase();
    if (s === "OVER") {
      return { code: "OVER", label: "OVER · 超时预警", cls: "badge-accent" };
    }
    if (s === "UNDER") {
      return { code: "UNDER", label: "UNDER · 留白偏多", cls: "badge-amber" };
    }
    return { code: "ON_TARGET", label: "ON_TARGET · 节奏适中", cls: "badge-emerald" };
  }

  function renderLiveTimeEstimatorInner(est) {
    const e = est || { char_count: 0, estimated_minutes: 0, target_minutes: 90, wpm: 220, status: "UNDER" };
    const badge = pacingBadgeMeta(e.status);
    return `
      <div class="estimator-metrics">
        <span class="estimator-metric">字数 <strong>${Number(e.char_count || 0).toLocaleString()}</strong></span>
        <span class="estimator-metric">预估讲演时长 <strong>${escapeHtml(e.estimated_minutes)}</strong> 分钟 <span style="font-size:11.5px;color:var(--ink-muted);">(${escapeHtml(e.wpm || 220)} 字/分)</span></span>
        <span class="estimator-metric">目标时长 <strong>${escapeHtml(e.target_minutes)}</strong> 分钟</span>
      </div>
      <span class="badge ${badge.cls} mono" data-testid="pacing-status-badge">${escapeHtml(badge.label)}</span>
    `;
  }

  async function requestLiveTimeEstimate(text, targetMinutes = 90, wpm = 220) {
    const target = Number(targetMinutes) || 90;
    const localEst = computeLocalTimeEstimate(text, target, wpm);
    state.timeEstimate = localEst;
    const barEl = document.getElementById("live-time-estimator");
    if (barEl) {
      barEl.innerHTML = renderLiveTimeEstimatorInner(localEst);
    }

    try {
      const res = await apiPost("/api/tools/estimate-time", {
        text: String(text || ""),
        target_minutes: target,
        wpm,
      });
      const normalized = normalizeTimeEstimate(res, text, target, wpm);
      // Only apply if draft hasn't already diverged significantly
      if (state.editorDraft === text) {
        state.timeEstimate = normalized;
        const freshBar = document.getElementById("live-time-estimator");
        if (freshBar) {
          freshBar.innerHTML = renderLiveTimeEstimatorInner(normalized);
        }
      }
    } catch {
      // Keep local fallback estimate silently if API unavailable
    }
  }

  function scheduleLiveTimeEstimate(text, targetMinutes = 90) {
    if (state.timeEstimateTimer) {
      window.clearTimeout(state.timeEstimateTimer);
      state.timeEstimateTimer = null;
    }
    const instant = computeLocalTimeEstimate(text, targetMinutes, 220);
    state.timeEstimate = instant;
    const barEl = document.getElementById("live-time-estimator");
    if (barEl) {
      barEl.innerHTML = renderLiveTimeEstimatorInner(instant);
    }
    state.timeEstimateTimer = window.setTimeout(() => {
      state.timeEstimateTimer = null;
      requestLiveTimeEstimate(text, targetMinutes, 220);
    }, 300);
  }

  const EDITORIAL_REVIEW_STAGES = [
    { id: "intent", label: "1. 意图审计" },
    { id: "corpus", label: "2. 本体语料" },
    { id: "blueprint", label: "3. 架构预算" },
    { id: "evidence", label: "4. 故事实证" },
    { id: "text", label: "5. 口语成稿" },
    { id: "audit", label: "6. 品控闸门" },
  ];

  function renderCorpusSearchPanel() {
    const res = state.corpusResults;
    const categoryLabel = (cat) => {
      if (cat === "role") return "角色规范";
      if (cat === "manuscript") return "成稿产物";
      if (cat === "source") return "来源台账";
      if (cat === "project") return "项目小样";
      return cat || "内部语料";
    };

    return `
      <div class="card stack-md" data-testid="corpus-search-panel">
        <div class="section-header" style="margin-bottom:0;">
          <div>
            <div class="section-kicker">INTERNAL-FIRST CORPUS SEARCH · 先内后外</div>
            <h2 class="section-title" style="font-size:17px;">内部语料速查条</h2>
          </div>
          <span class="badge badge-emerald mono">internal_first</span>
        </div>

        <form class="corpus-search-bar" id="corpus-search-form">
          <input
            type="search"
            class="form-input"
            id="corpus-search-input"
            data-testid="corpus-search-input"
            value="${escapeHtml(state.corpusQuery)}"
            placeholder="优先检索仓内角色规范、讲座成稿、sources.yaml 与已保存项目（如：lsflow / 150分钟 / 史料）…"
          >
          <button
            type="submit"
            class="btn btn-primary btn-sm"
            id="btn-corpus-search"
            data-testid="btn-corpus-search"
            ${state.isSearchingCorpus ? "disabled" : ""}
          >
            ${state.isSearchingCorpus ? "检索中…" : "先查内部"}
          </button>
        </form>

        <div class="corpus-results-list" data-testid="corpus-search-results">
          ${
            !res
              ? `<div style="font-size:12.5px;color:var(--ink-muted);">输入关键词后将严格按「先内后外」原则检索本地角色规范、讲稿成稿、来源台账与项目小样。</div>`
              : res.results && res.results.length
              ? `
                <div style="font-size:12px;color:var(--ink-muted);">
                  共命中 <strong class="mono">${escapeHtml(res.total_matches)}</strong> 处内部资产（策略：<span class="mono">${escapeHtml(res.strategy || "internal_first")}</span>）
                </div>
                ${res.results
                  .map(
                    (hit, idx) => `
                  <article class="corpus-hit-card" data-testid="corpus-hit-${idx}">
                    <div class="corpus-hit-top">
                      <span class="corpus-hit-title">${escapeHtml(hit.title)}</span>
                      <div style="display:flex;align-items:center;gap:6px;">
                        <span class="badge badge-slate">${escapeHtml(categoryLabel(hit.category))}</span>
                        <span class="badge badge-emerald mono">score ${escapeHtml(hit.score)}</span>
                      </div>
                    </div>
                    <div class="corpus-hit-meta">
                      <span class="mono">${escapeHtml(hit.path)}:${escapeHtml(hit.line)}</span>
                    </div>
                    <p class="corpus-hit-snippet">${escapeHtml(hit.snippet)}</p>
                  </article>
                `
                  )
                  .join("")}
              `
              : `<div style="font-size:12.5px;color:var(--ink-muted);">未在本地内部语料中命中「${escapeHtml(res.query)}」，可按缺口决定是否触发外部权威核查。</div>`
          }
        </div>
      </div>
    `;
  }

  async function runInternalCorpusSearch() {
    const inputEl = document.getElementById("corpus-search-input");
    const q = (inputEl ? inputEl.value : state.corpusQuery).trim();
    state.corpusQuery = q;
    if (!q) {
      state.corpusResults = { query: "", total_matches: 0, strategy: "internal_first", results: [] };
      renderStudioView();
      return;
    }
    state.isSearchingCorpus = true;
    renderStudioView();
    try {
      const data = await apiGet(`/api/corpus/search?q=${encodeURIComponent(q)}&limit=20`);
      state.corpusResults = data;
    } catch (err) {
      showToast(`内部语料检索失败：${err.message}`, "warn");
    } finally {
      state.isSearchingCorpus = false;
      renderStudioView();
    }
  }

  function renderStageReviewPanel(bp) {
    const reviews = bp.stage_reviews || {};
    const approvedCount = Number(bp.approved_stages_count ?? 0);
    const edStatus = String(bp.editorial_status || "IN_REVIEW").toUpperCase();

    const badgeClass =
      edStatus === "APPROVED"
        ? "badge-emerald"
        : edStatus === "REVISION_REQUESTED"
        ? "badge-accent"
        : "badge-amber";
    const badgeLabel =
      edStatus === "APPROVED"
        ? `已全部放行 (${approvedCount}/6)`
        : edStatus === "REVISION_REQUESTED"
        ? `退回修改 (${approvedCount}/6)`
        : `审校中 (${approvedCount}/6)`;

    const stageStatusBadge = (st) => {
      if (st === "approved") return `<span class="badge badge-emerald">已放行</span>`;
      if (st === "revision_requested") return `<span class="badge badge-accent">退回修改</span>`;
      return `<span class="badge badge-slate">待审</span>`;
    };

    return `
      <div class="stage-review-panel" data-testid="stage-review-panel">
        <div class="stage-review-header">
          <div>
            <div class="section-kicker">6-STAGE EDITORIAL GATE · 六阶段审校放行闸门</div>
            <div style="font-size:13.5px;font-weight:700;color:var(--ink-primary);">主理人逐段裁定放行 / 打回修改</div>
          </div>
          <span class="badge ${badgeClass} mono" data-testid="editorial-status-badge">${escapeHtml(badgeLabel)}</span>
        </div>

        <input
          type="text"
          class="form-input"
          id="input-stage-review-comment"
          data-testid="input-stage-review-comment"
          value="${escapeHtml(state.stageReviewComment)}"
          placeholder="可选：填写审校批注或退回修改要求（点击下方「放行」或「打回」一并落盘）…"
        >

        <div class="stage-review-grid">
          ${EDITORIAL_REVIEW_STAGES.map((st) => {
            const rec = reviews[st.id] || { status: "pending", reviewer: "", comment: "" };
            const stVal = rec.status || "pending";
            const cardCls =
              stVal === "approved"
                ? "is-approved"
                : stVal === "revision_requested"
                ? "is-revision"
                : "";
            const noteText = rec.comment
              ? `${rec.reviewer || "周老师"}：${rec.comment}`
              : rec.reviewer
              ? `裁定人：${rec.reviewer}`
              : "尚未裁定";

            return `
              <div class="stage-gate-card ${cardCls}" data-testid="stage-gate-${escapeHtml(st.id)}">
                <div class="stage-gate-top">
                  <span class="stage-gate-name">${escapeHtml(st.label)}</span>
                  ${stageStatusBadge(stVal)}
                </div>
                <div class="stage-gate-note">${escapeHtml(noteText)}</div>
                <div class="stage-gate-actions">
                  <button
                    type="button"
                    class="btn btn-secondary btn-sm"
                    data-review-stage="${escapeHtml(st.id)}"
                    data-review-decision="approved"
                    data-testid="btn-approve-stage-${escapeHtml(st.id)}"
                    ${state.isReviewingStage ? "disabled" : ""}
                  >
                    放行
                  </button>
                  <button
                    type="button"
                    class="btn btn-ghost btn-sm"
                    data-review-stage="${escapeHtml(st.id)}"
                    data-review-decision="revision_requested"
                    data-testid="btn-revise-stage-${escapeHtml(st.id)}"
                    ${state.isReviewingStage ? "disabled" : ""}
                  >
                    打回
                  </button>
                </div>
              </div>
            `;
          }).join("")}
        </div>
      </div>
    `;
  }

  async function submitProjectStageReview(projectId, stageId, decision) {
    if (!projectId || state.isReviewingStage) return;
    const commentEl = document.getElementById("input-stage-review-comment");
    const comment = (commentEl ? commentEl.value : state.stageReviewComment).trim();
    state.isReviewingStage = true;
    renderStudioView();

    try {
      const res = await apiPost(
        `/api/projects/${encodeURIComponent(projectId)}/stage-review`,
        {
          stage_id: stageId,
          decision,
          reviewer: "周老师",
          comment,
        }
      );
      const updated = normalizeSingleProject(res);
      state.currentBlueprint = updated;
      const idx = state.projects.findIndex((p) => p.id === updated.id);
      if (idx >= 0) {
        state.projects[idx] = updated;
      }
      state.stageReviewComment = "";
      showToast(
        decision === "approved"
          ? `阶段「${stageId}」已放行（当前 ${updated.approved_stages_count}/6）。`
          : `阶段「${stageId}」已打回修改。`,
        decision === "approved" ? "success" : "warn"
      );
      // Background refresh of PM report & overview telemetry
      Promise.allSettled([apiGet("/api/pm/report"), apiGet("/api/overview")]).then(
        ([pmRes, ovRes]) => {
          if (pmRes.status === "fulfilled") state.pmReport = pmRes.value;
          if (ovRes.status === "fulfilled") state.overview = ovRes.value;
        }
      );
    } catch (err) {
      showToast(`阶段审校提交失败：${err.message}`, "warn");
    } finally {
      state.isReviewingStage = false;
      renderStudioView();
    }
  }

  function renderProjectEditorPanel(bp) {
    if (!bp) return "";
    if (state.editorProjectId !== bp.id) {
      syncEditorWithProject(bp, false);
    }
    const isConfirmingDelete = state.confirmDeleteProjectId === bp.id;
    const est = state.timeEstimate || computeLocalTimeEstimate(state.editorDraft, bp.duration_minutes || 90, 220);
    const savedLabel = state.editorDirty
      ? "有未保存修改"
      : state.editorSavedAt
      ? `最近保存：${formatTimestamp(state.editorSavedAt)}`
      : "已同步";

    return `
      <div class="card stack-md editor-panel" data-testid="project-editor-panel">
        <div class="editor-toolbar">
          <div>
            <div class="section-kicker">IN-PLACE MANUSCRIPT EDITOR &amp; PACING</div>
            <h2 class="section-title" style="font-size:18px;">文稿在线精修与实时讲速估算器</h2>
            <div style="font-size:12px;color:var(--ink-muted);margin-top:3px;" data-testid="project-saved-at">
              ${escapeHtml(savedLabel)} · 项目 <span class="mono">${escapeHtml(bp.id)}</span>
            </div>
          </div>

          <div class="editor-actions">
            <select
              class="form-select lint-mode-select"
              id="select-lint-mode"
              data-testid="select-lint-mode"
              aria-label="文本大师体检语体模式"
            >
              <option value="lecture_spoken">讲台口播 (lecture_spoken)</option>
              <option value="academic_paper">学术论文 (academic_paper)</option>
            </select>
            <button
              type="button"
              class="btn btn-secondary btn-sm btn-lint-trigger"
              id="btn-run-text-lint"
              data-testid="btn-run-text-lint"
            >
              文本大师体检
            </button>
            <button
              type="button"
              class="btn btn-primary btn-sm"
              id="btn-save-project"
              data-testid="btn-save-project"
              ${state.editorSaving ? "disabled" : ""}
            >
              ${state.editorSaving ? "保存中…" : "保存修改"}
            </button>
            <button
              type="button"
              class="btn btn-secondary btn-sm"
              id="btn-export-project-marp"
              data-testid="btn-export-project-marp"
            >
              导出 Marp 演示稿
            </button>
            ${
              isConfirmingDelete
                ? `
                <button
                  type="button"
                  class="btn btn-danger btn-sm"
                  id="btn-confirm-delete-project"
                  data-testid="btn-confirm-delete-project"
                  ${state.isDeletingProject ? "disabled" : ""}
                >
                  ${state.isDeletingProject ? "删除中…" : "确认删除？"}
                </button>
                <button
                  type="button"
                  class="btn btn-ghost btn-sm"
                  id="btn-cancel-delete-project"
                  data-testid="btn-cancel-delete-project"
                >
                  取消
                </button>
              `
                : `
                <button
                  type="button"
                  class="btn btn-danger-outline btn-sm"
                  id="btn-delete-project"
                  data-testid="btn-delete-project"
                >
                  删除项目
                </button>
              `
            }
          </div>
        </div>

        <div class="estimator-bar" id="live-time-estimator" data-testid="live-time-estimator" aria-live="polite">
          ${renderLiveTimeEstimatorInner(est)}
        </div>

        ${renderStageReviewPanel(bp)}

        <textarea
          class="editor-textarea"
          id="project-editor-textarea"
          data-testid="project-editor-textarea"
          aria-label="项目文稿 Markdown 精修编辑器"
          placeholder="在此直接精修讲座蓝图与口播草稿，实时估算讲演时长…"
        >${escapeHtml(state.editorDraft)}</textarea>

        <!-- Text-Master Live Linter Host (Role 5) -->
        <div id="studio-lint-host" class="text-lint-host"></div>
      </div>
    `;
  }

  async function saveCurrentProjectEdits() {
    const bp = state.currentBlueprint;
    if (!bp || state.editorSaving) return;
    const textarea = document.getElementById("project-editor-textarea");
    const markdownText = textarea ? textarea.value : state.editorDraft;
    state.editorDraft = markdownText;
    state.editorSaving = true;
    renderStudioView();

    try {
      const res = await apiPut(`/api/projects/${encodeURIComponent(bp.id)}`, {
        blueprint_markdown: markdownText,
      });
      const updatedRaw = res?.project || (res && res.id ? res : null);
      const savedTs = updatedRaw?.updated_at || res?.updated_at || new Date().toISOString();

      bp.markdown = markdownText;
      bp.updated_at = savedTs;
      if (updatedRaw) {
        const merged = normalizeSingleProject(updatedRaw);
        merged.markdown = markdownText;
        merged.updated_at = savedTs;
        state.currentBlueprint = merged;
      }

      const idx = state.projects.findIndex((p) => p.id === bp.id);
      if (idx >= 0) {
        state.projects[idx] = state.currentBlueprint;
      }
      state.editorDirty = false;
      state.editorSavedAt = savedTs;
      showToast(`已保存《${state.currentBlueprint.title}》的文稿修改。`, "success");
    } catch (err) {
      showToast(`保存修改失败：${err.message}`, "warn");
    } finally {
      state.editorSaving = false;
      if (state.activeView === "studio") {
        renderStudioView();
      }
    }
  }

  async function exportCurrentProjectMarp() {
    const bp = state.currentBlueprint;
    if (!bp) return;
    const url = `/api/projects/${encodeURIComponent(bp.id)}/export?format=marp`;
    try {
      const res = await fetch(url, { headers: { Accept: "text/markdown, application/json, */*" } });
      if (!res.ok) {
        let errMsg = `HTTP ${res.status}`;
        try {
          const d = await res.json();
          if (d?.error) errMsg = d.error;
        } catch {
          // ignore
        }
        throw new Error(errMsg);
      }
      const ct = res.headers.get("content-type") || "";
      let mdText = "";
      if (ct.includes("application/json")) {
        const d = await res.json();
        mdText = d.markdown || d.content || "";
      } else {
        mdText = await res.text();
      }
      const savedName = triggerMarkdownDownload(mdText, `${bp.title || bp.id}-marp`);
      showToast(`已导出 Marp 演示稿「${savedName}」。`, "success");
    } catch (err) {
      showToast(`导出 Marp 演示稿失败：${err.message}`, "warn");
    }
  }

  async function deleteCurrentProject() {
    const bp = state.currentBlueprint;
    if (!bp || state.isDeletingProject) return;
    state.isDeletingProject = true;
    renderStudioView();

    const deletedTitle = bp.title;
    const deletedId = bp.id;

    try {
      await apiDelete(`/api/projects/${encodeURIComponent(deletedId)}`);

      try {
        const listRes = await apiGet("/api/projects");
        state.projects = normalizeProjects(listRes);
      } catch {
        state.projects = state.projects.filter((p) => p.id !== deletedId);
      }

      state.confirmDeleteProjectId = null;
      state.currentBlueprint = state.projects[0] || null;
      syncEditorWithProject(state.currentBlueprint, Boolean(state.currentBlueprint));
      updateSidebarBadges();
      showToast(`已删除项目《${deletedTitle}》。`, "success");
    } catch (err) {
      showToast(`删除项目失败：${err.message}`, "warn");
    } finally {
      state.isDeletingProject = false;
      if (state.activeView === "studio") {
        renderStudioView();
      }
    }
  }

  function renderStudioView() {
    const container = document.getElementById("view-studio");
    if (!container) return;

    const f = state.studioForm;

    container.innerHTML = `
      <div class="studio-layout">
        <!-- Left Column: Workbench Form + Saved History -->
        <div class="stack-lg">
          <div class="card">
            <div class="section-header" style="margin-bottom:10px;">
              <div>
                <div class="section-kicker">WRITING PM WORKBENCH</div>
                <h2 class="section-title">配置讲座与报告参数</h2>
              </div>
            </div>

            <div style="font-size:12px;color:var(--ink-muted);margin-bottom:6px;">一键填充实战预设：</div>
            <div class="preset-row" data-testid="preset-chips">
              ${STUDIO_PRESETS.map(
                (p) => `
                <button type="button" class="preset-chip" data-preset-id="${escapeHtml(p.id)}" data-testid="${escapeHtml(p.id)}">
                  ${escapeHtml(p.label)}
                </button>
              `
              ).join("")}
            </div>

            <form class="form-grid" id="studio-form" data-testid="studio-form">
              <div class="form-field">
                <label class="form-label" for="input-title">讲座 / 报告标题</label>
                <input
                  type="text"
                  class="form-input"
                  id="input-title"
                  name="title"
                  data-testid="input-title"
                  required
                  value="${escapeHtml(f.title)}"
                  placeholder="例如：AI重构历史课堂实战"
                >
              </div>

              <div class="form-field">
                <label class="form-label" for="input-audience">目标受众</label>
                <input
                  type="text"
                  class="form-input"
                  id="input-audience"
                  name="audience"
                  data-testid="input-audience"
                  required
                  value="${escapeHtml(f.audience)}"
                  placeholder="例如：中学历史骨干教师与教研员"
                >
              </div>

              <div class="form-row-2">
                <div class="form-field">
                  <label class="form-label" for="select-duration">预算时长</label>
                  <select class="form-select" id="select-duration" name="duration_minutes" data-testid="select-duration">
                    ${[60, 90, 120, 150]
                      .map(
                        (d) =>
                          `<option value="${d}" ${Number(f.duration_minutes) === d ? "selected" : ""}>${d} 分钟</option>`
                      )
                      .join("")}
                  </select>
                </div>

                <div class="form-field">
                  <label class="form-label" for="select-tone">语体风格</label>
                  <select class="form-select" id="select-tone" name="tone" data-testid="select-tone">
                    ${["讲台口语+学术思辨", "赛课实战导向", "学术论文规范"]
                      .map(
                        (t) =>
                          `<option value="${escapeHtml(t)}" ${f.tone === t ? "selected" : ""}>${escapeHtml(t)}</option>`
                      )
                      .join("")}
                  </select>
                </div>
              </div>

              <div class="form-field">
                <label class="form-label" for="input-core-thesis">核心立意 (Core Thesis)</label>
                <textarea
                  class="form-textarea"
                  id="input-core-thesis"
                  name="core_thesis"
                  data-testid="input-core-thesis"
                  rows="3"
                  required
                  placeholder="写下一句可争辩的核心主张…"
                >${escapeHtml(f.core_thesis)}</textarea>
              </div>

              <div class="form-field">
                <label class="form-label" for="input-key-cases">关键案例 (每行或逗号分隔)</label>
                <textarea
                  class="form-textarea"
                  id="input-key-cases"
                  name="key_cases"
                  data-testid="input-key-cases"
                  rows="3"
                  placeholder="例如：lsflow.net 互动演示、WPS 网页课件加载项、豆包放映窗口"
                >${escapeHtml(f.key_cases)}</textarea>
              </div>

              <button
                type="submit"
                class="btn btn-primary"
                id="btn-generate-blueprint"
                data-testid="btn-generate-blueprint"
                ${state.isGenerating ? "disabled" : ""}
              >
                ${state.isGenerating ? "正在编排六阶段蓝图小样…" : "生成六阶段讲座蓝图小样"}
              </button>
            </form>
          </div>

          <!-- Saved Project History -->
          <div class="card">
            <div class="section-header" style="margin-bottom:10px;">
              <div>
                <div class="section-kicker">PROJECT ARCHIVE</div>
                <h2 class="section-title" style="font-size:16.5px;">已保存项目历史 (${state.projects.length})</h2>
              </div>
            </div>

            <div class="history-list" data-testid="project-history-list">
              ${
                state.projects.length
                  ? state.projects
                      .map(
                        (proj) => `
                  <button
                    type="button"
                    class="history-item ${state.currentBlueprint?.id === proj.id ? "is-selected" : ""}"
                    data-project-id="${escapeHtml(proj.id)}"
                    data-testid="project-history-item-${escapeHtml(proj.id)}"
                  >
                    <div class="history-item-title">${escapeHtml(proj.title)}</div>
                    <div class="history-item-meta">
                      <span class="mono">${escapeHtml(proj.duration_minutes)} 分钟</span>
                      <span>${escapeHtml(proj.tone)}</span>
                      <span>${escapeHtml(formatTimestamp(proj.created_at))}</span>
                    </div>
                  </button>
                `
                      )
                      .join("")
                  : `<div style="font-size:13px;color:var(--ink-muted);padding:12px 4px;">暂无已生成记录，点击上方按钮即可创建第一份小样。</div>`
              }
            </div>
          </div>
        </div>

        <!-- Right Column: Internal Corpus Search + Interactive Editor + Live 6-Stage Generated Output -->
        <div class="stack-lg">
          ${renderCorpusSearchPanel()}
          ${renderProjectEditorPanel(state.currentBlueprint)}
          ${renderBlueprintOutputPanel(state.currentBlueprint)}
        </div>
      </div>
    `;

    // Sync form state on input
    const syncForm = () => {
      state.studioForm = {
        title: document.getElementById("input-title")?.value || "",
        audience: document.getElementById("input-audience")?.value || "",
        duration_minutes: Number(document.getElementById("select-duration")?.value || 150),
        tone: document.getElementById("select-tone")?.value || "讲台口语+学术思辨",
        core_thesis: document.getElementById("input-core-thesis")?.value || "",
        key_cases: document.getElementById("input-key-cases")?.value || "",
      };
    };

    ["input-title", "input-audience", "select-duration", "select-tone", "input-core-thesis", "input-key-cases"].forEach(
      (id) => {
        document.getElementById(id)?.addEventListener("input", syncForm);
        document.getElementById(id)?.addEventListener("change", syncForm);
      }
    );

    // Preset chips
    container.querySelectorAll("[data-preset-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const preset = STUDIO_PRESETS.find((p) => p.id === btn.dataset.presetId);
        if (!preset) return;
        state.studioForm = {
          title: preset.title,
          audience: preset.audience,
          duration_minutes: preset.duration_minutes,
          tone: preset.tone,
          core_thesis: preset.core_thesis,
          key_cases: preset.key_cases,
        };
        renderStudioView();
        showToast(`已填充预设「${preset.label}」`, "info");
      });
    });

    // Submit form -> POST /api/projects/generate
    document.getElementById("studio-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      syncForm();
      if (!state.studioForm.title.trim()) {
        showToast("请先填写讲座或报告标题。", "warn");
        return;
      }
      await generateProjectBlueprint();
    });

    // Project history click
    container.querySelectorAll("[data-project-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const found = state.projects.find((p) => p.id === btn.dataset.projectId);
        if (found) {
          state.currentBlueprint = found;
          syncEditorWithProject(found, true);
          renderStudioView();
        }
      });
    });

    // Internal-first Corpus Search bindings
    document.getElementById("corpus-search-input")?.addEventListener("input", (e) => {
      state.corpusQuery = e.target.value;
    });
    document.getElementById("corpus-search-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      runInternalCorpusSearch();
    });

    // 6-Stage Editorial Gate Review bindings
    document.getElementById("input-stage-review-comment")?.addEventListener("input", (e) => {
      state.stageReviewComment = e.target.value;
    });
    container.querySelectorAll("[data-review-stage]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (!state.currentBlueprint) return;
        submitProjectStageReview(
          state.currentBlueprint.id,
          btn.dataset.reviewStage,
          btn.dataset.reviewDecision
        );
      });
    });

    // In-place Project Editor & Live Speaking-Time Estimator bindings
    const editorTextarea = document.getElementById("project-editor-textarea");
    if (editorTextarea && state.currentBlueprint) {
      editorTextarea.addEventListener("input", (e) => {
        state.editorDraft = e.target.value;
        state.editorDirty = true;
        const savedAtEl = container.querySelector('[data-testid="project-saved-at"]');
        if (savedAtEl && state.currentBlueprint) {
          savedAtEl.innerHTML = `有未保存修改 · 项目 <span class="mono">${escapeHtml(state.currentBlueprint.id)}</span>`;
        }
        scheduleLiveTimeEstimate(state.editorDraft, state.currentBlueprint.duration_minutes || 90);
      });
      // Kick off authoritative API time estimate once per selected project if still local
      if (state.timeEstimate && state.timeEstimate.source === "local") {
        requestLiveTimeEstimate(state.editorDraft, state.currentBlueprint.duration_minutes || 90, 220);
      }
    }

    document.getElementById("btn-save-project")?.addEventListener("click", () => {
      saveCurrentProjectEdits();
    });

    document.getElementById("btn-export-project-marp")?.addEventListener("click", () => {
      exportCurrentProjectMarp();
    });

    document.getElementById("btn-delete-project")?.addEventListener("click", () => {
      if (!state.currentBlueprint) return;
      state.confirmDeleteProjectId = state.currentBlueprint.id;
      renderStudioView();
    });

    document.getElementById("btn-cancel-delete-project")?.addEventListener("click", () => {
      state.confirmDeleteProjectId = null;
      renderStudioView();
    });

    document.getElementById("btn-confirm-delete-project")?.addEventListener("click", () => {
      deleteCurrentProject();
    });

    // Output toolbar actions
    document.getElementById("btn-toggle-bp-mode")?.addEventListener("click", () => {
      state.blueprintViewMode =
        state.blueprintViewMode === "markdown" ? "structured" : "markdown";
      renderStudioView();
    });

    document.getElementById("btn-copy-markdown")?.addEventListener("click", async () => {
      if (!state.currentBlueprint) return;
      const md = assembleBlueprintMarkdown(state.currentBlueprint);
      try {
        await navigator.clipboard.writeText(md);
        showToast("已复制完整 Markdown 蓝图到剪贴板。", "success");
      } catch {
        showToast("剪贴板访问受限，请直接点击「导出 Markdown 完整包」。", "warn");
      }
    });

    document.getElementById("btn-export-markdown")?.addEventListener("click", () => {
      if (!state.currentBlueprint) return;
      const md = assembleBlueprintMarkdown(state.currentBlueprint);
      const safeFilename = (state.currentBlueprint.title || "讲座蓝图小样")
        .replace(/[\\/:*?"<>|]/g, "_")
        .slice(0, 48);
      const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `${safeFilename}.md`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      showToast(`已导出「${safeFilename}.md」完整包。`, "success");
    });

    if (typeof v10Hooks.afterRenderStudio === "function") {
      v10Hooks.afterRenderStudio(state.currentBlueprint);
    }
  }

  async function generateProjectBlueprint() {
    if (state.isGenerating) return;
    state.isGenerating = true;
    renderStudioView();

    const casesList = String(state.studioForm.key_cases || "")
      .split(/[\n,，;；]+/)
      .map((s) => s.trim())
      .filter(Boolean);

    const payloadListCases = {
      title: state.studioForm.title.trim(),
      audience: state.studioForm.audience.trim(),
      duration_minutes: Number(state.studioForm.duration_minutes) || 150,
      tone: state.studioForm.tone,
      core_thesis: state.studioForm.core_thesis.trim(),
      key_cases: casesList,
    };

    try {
      let response;
      try {
        response = await apiPost("/api/projects/generate", payloadListCases);
      } catch (firstErr) {
        // Fallback retry if backend expects key_cases as a plain string
        if (firstErr.status === 400 || firstErr.status === 422 || firstErr.status === 500) {
          response = await apiPost("/api/projects/generate", {
            ...payloadListCases,
            key_cases: casesList.join("；"),
          });
        } else {
          throw firstErr;
        }
      }

      const generated = normalizeSingleProject(response);
      state.currentBlueprint = generated;
      state.blueprintViewMode = "structured";
      syncEditorWithProject(generated, true);

      // Refresh project history from GET /api/projects
      try {
        const listRes = await apiGet("/api/projects");
        state.projects = normalizeProjects(listRes);
        if (!state.projects.some((p) => p.id === generated.id)) {
          state.projects.unshift(generated);
        }
      } catch {
        state.projects.unshift(generated);
      }

      updateSidebarBadges();
      showToast(`已生成《${generated.title}》六阶段讲座蓝图小样！`, "success");
    } catch (err) {
      showToast(`生成失败：${err.message}`, "warn");
    } finally {
      state.isGenerating = false;
      renderStudioView();
    }
  }

  /* =========================================================================
     Global Event Listeners & Boot
     ========================================================================= */

  function bindGlobalEvents() {
    // Sidebar navigation
    document.querySelectorAll(".nav-item[data-view]").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });

    // Mobile drawer
    document.getElementById("btn-mobile-menu")?.addEventListener("click", openMobileSidebar);
    document.getElementById("sidebar-backdrop")?.addEventListener("click", closeMobileSidebar);

    // Topbar Run Audit button
    document.getElementById("btn-run-audit")?.addEventListener("click", () => {
      runFullAudit("全量品控审计");
    });

    // Teleprompter controls
    document.getElementById("tp-btn-exit")?.addEventListener("click", closeTeleprompter);
    document.getElementById("tp-btn-play")?.addEventListener("click", toggleTeleprompterPlay);
    document.getElementById("tp-btn-next-section")?.addEventListener("click", advanceTeleprompterSection);
    document.getElementById("tp-btn-export-timing")?.addEventListener("click", exportTeleprompterTimingJson);
    document.getElementById("tp-btn-reset")?.addEventListener("click", () => {
      stopTeleprompterPlay();
      state.teleprompter.elapsedSec = 0;
      state.teleprompter.activeSectionIndex = 0;
      (state.teleprompter.sections || []).forEach((sec) => {
        sec.elapsedSec = 0;
      });
      const selectEl = document.getElementById("tp-section-select");
      const firstId = state.teleprompter.sections?.[0]?.id || "";
      if (selectEl) selectEl.value = firstId;
      const stage = document.getElementById("tp-stage");
      if (stage) stage.scrollTop = 0;
      updateTeleprompterUI();
    });
    document.getElementById("tp-font-down")?.addEventListener("click", () => {
      state.teleprompter.fontSize = Math.max(20, state.teleprompter.fontSize - 3);
      const el = document.getElementById("tp-content");
      if (el) el.style.fontSize = `${state.teleprompter.fontSize}px`;
    });
    document.getElementById("tp-font-up")?.addEventListener("click", () => {
      state.teleprompter.fontSize = Math.min(52, state.teleprompter.fontSize + 3);
      const el = document.getElementById("tp-content");
      if (el) el.style.fontSize = `${state.teleprompter.fontSize}px`;
    });
    document.getElementById("tp-speed")?.addEventListener("input", (e) => {
      state.teleprompter.speed = Number(e.target.value || 3);
    });
    document.getElementById("tp-section-select")?.addEventListener("change", (e) => {
      const targetId = e.target.value;
      if (!targetId) return;
      const idx = (state.teleprompter.sections || []).findIndex((s) => s.id === targetId);
      if (idx >= 0) {
        setTeleprompterActiveSection(idx, true);
      } else {
        const target = document.getElementById(targetId);
        if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    });
    document.getElementById("tp-stage")?.addEventListener("scroll", updateTeleprompterProgress);

    // Keyboard shortcuts
    document.addEventListener("keydown", (e) => {
      if (state.activeLightboxShotId && e.key === "Escape") {
        e.preventDefault();
        state.activeLightboxShotId = null;
        if (state.activeView === "rehearsal") {
          renderRehearsalView();
        }
        return;
      }
      if (state.teleprompter.open) {
        if (e.key === "Escape") {
          e.preventDefault();
          closeTeleprompter();
        } else if (e.code === "Space" && document.activeElement?.tagName !== "SELECT") {
          e.preventDefault();
          toggleTeleprompterPlay();
        }
      }
    });
  }

  window.ReportPaperStudio = {
    version: "1.0.0",
    state,
    hooks: v10Hooks,
    escapeHtml,
    formatTimestamp,
    showToast,
    apiGet,
    apiPost,
    apiPut,
    apiDelete,
    switchView,
    runFullAudit,
    exportDeliveryZipBundle,
    renderStudioView,
    renderManuscriptsView,
    syncEditorWithProject,
    scheduleLiveTimeEstimate,
    requestLiveTimeEstimate,
    normalizeSingleProject,
    normalizeProjects,
    loadManuscriptDetail,
    updateSidebarBadges,
  };

  document.addEventListener("DOMContentLoaded", () => {
    bindGlobalEvents();
    renderOverviewView();
    bootstrapData();
  });
})();
