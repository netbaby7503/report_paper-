(() => {
  "use strict";

  const studio = window.ReportPaperStudio;
  if (!studio) return;

  const {
    state: appState,
    hooks,
    escapeHtml,
    showToast,
    apiGet,
    apiPost,
    apiDelete,
    switchView,
    runFullAudit,
    exportDeliveryZipBundle,
    syncEditorWithProject,
    requestLiveTimeEstimate,
    normalizeSingleProject,
    normalizeProjects,
    loadManuscriptDetail,
    updateSidebarBadges,
  } = studio;

  /* =========================================================================
     v1.0.0 Local Workbench State
     ========================================================================= */

  const v10State = {
    stories: [],
    totalStoriesCount: 0,
    allTags: [],
    searchQuery: "",
    activeTag: "",
    storiesLoading: false,
    storiesLoadedOnce: false,
    storiesError: "",
    storiesSearchTimer: null,
    isCreatingStory: false,
    deletingStoryId: null,
    storyForm: {
      title: "",
      scenario: "",
      narrative: "",
      source_id: "",
      boundary: "",
      duration_minutes: "3",
      tags: "",
    },
    lint: {
      manuscript: {
        loading: false,
        error: "",
        result: null,
        mode: "lecture_spoken",
        targetLabel: "",
      },
      studio: {
        loading: false,
        error: "",
        result: null,
        mode: "lecture_spoken",
        targetLabel: "",
      },
    },
    palette: {
      open: false,
      query: "",
      activeIndex: 0,
      isVerifyingAll: false,
    },
  };

  /* =========================================================================
     Data Normalizers (Resilient to v1.0.0 API Shapes)
     ========================================================================= */

  function normalizeStoryCard(item, idx = 0) {
    const rawOrigin = String(item?.origin || item?.source_origin || "").trim().toLowerCase();
    const isCustom =
      rawOrigin === "custom" ||
      rawOrigin === "user" ||
      rawOrigin === "自定义" ||
      item?.is_custom === true ||
      item?.editable === true ||
      item?.deletable === true;

    const rawTags = Array.isArray(item?.tags)
      ? item.tags
      : typeof item?.tags === "string"
      ? item.tags.split(/[,，;；\s]+/)
      : [];
    const tags = rawTags.map((t) => String(t || "").trim()).filter(Boolean);

    const rawDuration =
      item?.duration_minutes ?? item?.duration ?? item?.estimated_minutes ?? "";
    let durationLabel = "";
    if (typeof rawDuration === "number" && Number.isFinite(rawDuration)) {
      durationLabel = `${rawDuration} 分钟`;
    } else if (String(rawDuration || "").trim()) {
      const s = String(rawDuration).trim();
      durationLabel = /^\d+(\.\d+)?$/.test(s) ? `${s} 分钟` : s;
    }

    const sourceId = String(
      item?.source_id ||
        (Array.isArray(item?.source_ids) ? item.source_ids.join(", ") : "") ||
        ""
    ).trim();

    return {
      id: String(item?.id || `story-${idx + 1}`),
      origin: isCustom ? "custom" : "builtin",
      originLabel: isCustom ? "自定义" : "内置实证",
      isCustom,
      title: String(item?.title || item?.name || `未命名素材 ${idx + 1}`),
      scenario: String(item?.scenario || item?.scene || item?.usage_scenario || "").trim(),
      narrative: String(item?.narrative || item?.content || item?.story || item?.body || "").trim(),
      source_id: sourceId,
      boundary: String(
        item?.boundary || item?.boundary_note || item?.evidence_boundary || ""
      ).trim(),
      duration_minutes: rawDuration,
      durationLabel: durationLabel || "3 分钟",
      tags,
    };
  }

  function normalizeStoriesResponse(raw) {
    const list = Array.isArray(raw)
      ? raw
      : Array.isArray(raw?.stories)
      ? raw.stories
      : Array.isArray(raw?.items)
      ? raw.items
      : [];
    const stories = list.map((item, idx) => normalizeStoryCard(item, idx));
    const total = Number(raw?.total_all ?? raw?.total_count ?? raw?.total ?? stories.length);
    const responseTags = Array.isArray(raw?.tags)
      ? raw.tags.map((t) => String(t || "").trim()).filter(Boolean)
      : [];
    return { stories, total, responseTags };
  }

  function computeLintGrade(score) {
    const n = Number(score);
    if (!Number.isFinite(n)) return "B";
    if (n >= 90) return "A";
    if (n >= 80) return "B";
    if (n >= 70) return "C";
    return "D";
  }

  function normalizeLintResponse(raw, requestedMode) {
    const data = raw?.report || raw?.result || raw || {};
    const score = Number(
      data.score ?? data.style_score ?? data.overall_score ?? data.total_score ?? 0
    );
    const grade = String(data.grade || data.level || computeLintGrade(score)).trim();
    const mode = String(data.mode || requestedMode || "lecture_spoken").trim();

    const rawCliches =
      data.cliche_hits ||
      data.ai_cliches ||
      data.cliches ||
      data.ai_cliche_hits ||
      [];
    const cliches = (Array.isArray(rawCliches) ? rawCliches : []).map((hit) => {
      if (typeof hit === "string") {
        return { phrase: hit, line: null, replacement: "建议替换为具体课堂场景或史料细节", snippet: "" };
      }
      return {
        phrase: String(hit?.phrase || hit?.term || hit?.match || hit?.text || hit?.pattern || "套话"),
        line: hit?.line ?? hit?.line_number ?? hit?.lineno ?? null,
        replacement: String(
          hit?.replacement ||
            hit?.suggestion ||
            hit?.natural_replacement ||
            hit?.rewrite ||
            hit?.advice ||
            "建议改写为更贴近现场口语或史料实证的表达"
        ),
        snippet: String(hit?.snippet || hit?.context || "").trim(),
      };
    });

    const rawLong =
      data.long_sentences ||
      data.long_sentence_hits ||
      data.overlong_sentences ||
      [];
    const longSentences = (Array.isArray(rawLong) ? rawLong : []).map((hit) => {
      if (typeof hit === "string") {
        return { line: null, length: hit.length, snippet: hit };
      }
      const snippet = String(hit?.snippet || hit?.text || hit?.sentence || hit?.excerpt || "").trim();
      const length = Number(
        hit?.length ?? hit?.char_length ?? hit?.chars ?? hit?.count ?? snippet.length
      );
      return {
        line: hit?.line ?? hit?.line_number ?? hit?.lineno ?? null,
        length: Number.isFinite(length) ? length : snippet.length,
        snippet,
      };
    });

    const rawSuggestions =
      data.suggestions ||
      data.revision_suggestions ||
      data.recommendations ||
      data.actions ||
      [];
    const suggestions = (Array.isArray(rawSuggestions) ? rawSuggestions : []).map((s, idx) => {
      if (typeof s === "string") {
        return { priority: `P${idx + 1}`, text: s };
      }
      const text = String(
        s?.message || s?.suggestion || s?.text || s?.detail || s?.title || ""
      ).trim();
      const priority = String(s?.priority || s?.severity || `P${idx + 1}`).toUpperCase();
      return { priority, text: text || JSON.stringify(s) };
    });

    return {
      score: Number.isFinite(score) ? Math.round(score) : 0,
      grade,
      mode,
      cliches,
      longSentences,
      suggestions,
      summary: String(data.summary || "").trim(),
    };
  }

  /* =========================================================================
     Module 1: Story & Evidence Card Bank (Role 4: story-evidence-curator)
     ========================================================================= */

  function updateStoriesBadge() {
    const el = document.getElementById("badge-stories");
    if (!el) return;
    if (!v10State.storiesLoadedOnce && v10State.totalStoriesCount === 0) {
      el.textContent = "—";
      return;
    }
    el.textContent = String(v10State.totalStoriesCount);
  }

  function mergeKnownTags(stories, responseTags) {
    const set = new Set(v10State.allTags);
    (responseTags || []).forEach((t) => {
      if (t) set.add(t);
    });
    (stories || []).forEach((s) => {
      (s.tags || []).forEach((t) => {
        if (t) set.add(t);
      });
    });
    v10State.allTags = Array.from(set).sort((a, b) => a.localeCompare(b, "zh-CN"));
  }

  async function fetchStories({ silent = false, partialUpdate = false } = {}) {
    v10State.storiesLoading = true;
    v10State.storiesError = "";
    if (!silent && appState.activeView === "stories") {
      if (partialUpdate) {
        renderStoriesGridRegion();
      } else {
        renderStoriesView();
      }
    }

    const qs = new URLSearchParams();
    const q = String(v10State.searchQuery || "").trim();
    const tag = String(v10State.activeTag || "").trim();
    if (q) qs.set("q", q);
    if (tag) qs.set("tag", tag);

    const url = `/api/stories${qs.toString() ? `?${qs.toString()}` : ""}`;
    try {
      const raw = await apiGet(url);
      const { stories, total, responseTags } = normalizeStoriesResponse(raw);
      v10State.stories = stories;
      v10State.storiesLoadedOnce = true;
      if (!q && !tag) {
        v10State.totalStoriesCount = stories.length;
        v10State.allTags = [];
      } else if (Number.isFinite(total) && total >= stories.length) {
        v10State.totalStoriesCount = Math.max(v10State.totalStoriesCount, total);
      }
      mergeKnownTags(stories, responseTags);
      updateStoriesBadge();
    } catch (err) {
      v10State.storiesError = err.message || "加载故事与实证素材库失败";
      if (!silent) {
        showToast(`故事素材库加载失败：${v10State.storiesError}`, "warn");
      }
    } finally {
      v10State.storiesLoading = false;
      if (appState.activeView === "stories") {
        if (partialUpdate) {
          renderStoriesTagBarRegion();
          renderStoriesGridRegion();
        } else {
          renderStoriesView();
        }
      }
    }
  }

  function renderStoryCardHtml(card) {
    const isDeleting = v10State.deletingStoryId === card.id;
    const originBadgeClass = card.isCustom ? "badge-accent" : "badge-emerald";
    const tagsHtml = (card.tags || [])
      .map((t) => `<span class="story-tag-chip">${escapeHtml(t)}</span>`)
      .join("");

    return `
      <article class="card story-card" data-testid="story-card-${escapeHtml(card.id)}" data-story-id="${escapeHtml(card.id)}">
        <div class="story-card-head">
          <div class="story-card-badges">
            <span class="badge ${originBadgeClass}">${escapeHtml(card.originLabel)}</span>
            ${
              card.source_id
                ? `<span class="cite-chip mono" title="关联来源编号">${escapeHtml(card.source_id)}</span>`
                : `<span class="badge badge-slate">待标来源</span>`
            }
            <span class="badge badge-slate mono">${escapeHtml(card.durationLabel)}</span>
          </div>
          ${
            card.isCustom
              ? `
              <button
                type="button"
                class="btn-delete-log story-delete-btn"
                data-delete-story="${escapeHtml(card.id)}"
                data-testid="btn-delete-story-${escapeHtml(card.id)}"
                aria-label="删除自定义故事卡"
                ${isDeleting ? "disabled" : ""}
              >
                ${isDeleting ? "删除中…" : "删除"}
              </button>
            `
              : ""
          }
        </div>

        <h3 class="story-card-title">${escapeHtml(card.title)}</h3>

        ${
          card.scenario
            ? `<div class="story-meta-row"><span class="story-meta-label">适用场景</span><span class="story-meta-val">${escapeHtml(card.scenario)}</span></div>`
            : ""
        }

        <p class="story-narrative">${escapeHtml(card.narrative)}</p>

        ${
          card.boundary
            ? `
            <div class="story-boundary-box">
              <span class="story-boundary-label">证据边界</span>
              <span>${escapeHtml(card.boundary)}</span>
            </div>
          `
            : ""
        }

        <div class="story-card-footer">
          <div class="story-tags-wrap">${tagsHtml}</div>
          <button
            type="button"
            class="btn btn-primary btn-sm"
            data-insert-story="${escapeHtml(card.id)}"
            data-testid="btn-insert-story-${escapeHtml(card.id)}"
          >
            插入到写作草稿
          </button>
        </div>
      </article>
    `;
  }

  function renderStoriesTagBarHtml() {
    const allActive = !v10State.activeTag;
    const pills = [
      `<button type="button" class="story-filter-pill ${allActive ? "is-active" : ""}" data-story-tag="" data-testid="stories-tag-all">全部素材 (${v10State.totalStoriesCount || v10State.stories.length})</button>`,
      ...v10State.allTags.map(
        (tag) => `
          <button
            type="button"
            class="story-filter-pill ${v10State.activeTag === tag ? "is-active" : ""}"
            data-story-tag="${escapeHtml(tag)}"
          >
            ${escapeHtml(tag)}
          </button>
        `
      ),
    ];
    return pills.join("");
  }

  function renderStoriesGridHtml() {
    if (v10State.storiesError) {
      return `
        <div class="card error-banner">
          <span>加载故事与实证素材库失败：${escapeHtml(v10State.storiesError)}</span>
          <button type="button" class="btn btn-secondary btn-sm" id="btn-retry-stories">重新加载</button>
        </div>
      `;
    }
    if (v10State.storiesLoading && !v10State.storiesLoadedOnce) {
      return `<div class="view-loading-placeholder">正在从本地素材库载入故事与实证卡片…</div>`;
    }
    if (!v10State.stories.length) {
      return `
        <div class="stories-grid" data-testid="stories-grid">
          <div class="card story-empty-state">
            <div style="font-weight:600;color:var(--ink-primary);margin-bottom:4px;">未匹配到符合条件的故事或实证卡片</div>
            <div style="font-size:13px;color:var(--ink-muted);">请尝试清空检索词、切换标签，或在右侧新增自定义故事素材卡。</div>
          </div>
        </div>
      `;
    }
    return `
      <div class="stories-grid" data-testid="stories-grid">
        ${v10State.stories.map((card) => renderStoryCardHtml(card)).join("")}
      </div>
    `;
  }

  function bindStoriesTagBarEvents(host) {
    if (!host) return;
    host.querySelectorAll("[data-story-tag]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const nextTag = btn.dataset.storyTag || "";
        v10State.activeTag = v10State.activeTag === nextTag && nextTag !== "" ? "" : nextTag;
        fetchStories({ partialUpdate: true });
      });
    });
  }

  function bindStoriesGridEvents(host) {
    if (!host) return;
    host.querySelector("#btn-retry-stories")?.addEventListener("click", () => {
      fetchStories();
    });

    host.querySelectorAll("[data-insert-story]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.dataset.insertStory;
        const card = v10State.stories.find((s) => s.id === id);
        if (card) {
          insertStoryIntoStudioDraft(card);
        }
      });
    });

    host.querySelectorAll("[data-delete-story]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.dataset.deleteStory;
        if (id) {
          deleteCustomStory(id);
        }
      });
    });
  }

  function renderStoriesTagBarRegion() {
    const tagBar = document.getElementById("stories-tag-bar");
    if (!tagBar) return;
    tagBar.innerHTML = renderStoriesTagBarHtml();
    bindStoriesTagBarEvents(tagBar);
  }

  function renderStoriesGridRegion() {
    const gridHost = document.getElementById("stories-grid-host");
    if (!gridHost) return;
    gridHost.innerHTML = renderStoriesGridHtml();
    bindStoriesGridEvents(gridHost);

    const countEl = document.getElementById("stories-result-count");
    if (countEl) {
      countEl.textContent = `当前显示 ${v10State.stories.length} 张素材卡`;
    }
  }

  function renderStoriesView() {
    const container = document.getElementById("view-stories");
    if (!container) return;

    if (!v10State.storiesLoadedOnce && !v10State.storiesLoading) {
      fetchStories();
    }

    const f = v10State.storyForm;

    container.innerHTML = `
      <div class="stack-lg">
        <div class="card stories-hero-card">
          <div class="section-header" style="margin-bottom:12px;">
            <div>
              <div class="section-kicker">ROLE 4 · STORY &amp; EVIDENCE CURATOR</div>
              <h2 class="section-title">故事与实证素材库</h2>
              <p class="section-desc">
                将课堂案例、史料实证与反例边界沉淀为可复用素材卡，一键插入写作工作室草稿并联动讲速估算。
              </p>
            </div>
            <div class="stories-hero-stats">
              <span class="badge badge-slate mono" id="stories-result-count">当前显示 ${v10State.stories.length} 张素材卡</span>
            </div>
          </div>

          <div class="stories-filter-row">
            <div class="stories-search-box">
              <input
                type="search"
                class="form-input"
                id="input-stories-search"
                data-testid="input-stories-search"
                value="${escapeHtml(v10State.searchQuery)}"
                placeholder="检索故事标题、适用场景、叙事要点或来源编号…"
                aria-label="检索故事与实证素材"
              >
              ${
                v10State.searchQuery || v10State.activeTag
                  ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-clear-stories-filter">重置筛选</button>`
                  : ""
              }
            </div>
            <div class="stories-tag-bar" id="stories-tag-bar" data-testid="stories-tag-bar" role="group" aria-label="素材标签筛选">
              ${renderStoriesTagBarHtml()}
            </div>
          </div>
        </div>

        <div class="stories-workspace-grid">
          <div class="stack-md" id="stories-grid-host">
            ${renderStoriesGridHtml()}
          </div>

          <aside class="card story-create-card">
            <div class="section-header" style="margin-bottom:12px;">
              <div>
                <div class="section-kicker">ADD CUSTOM CARD</div>
                <h3 class="section-title" style="font-size:17px;">新增故事/实证素材卡</h3>
              </div>
            </div>

            <form class="form-grid" id="story-create-form" data-testid="story-create-form">
              <div class="form-field">
                <label class="form-label" for="input-story-title">素材卡标题 *</label>
                <input
                  type="text"
                  class="form-input"
                  id="input-story-title"
                  name="title"
                  data-testid="input-story-title"
                  required
                  value="${escapeHtml(f.title)}"
                  placeholder="例如：洋务运动史料互证课堂反转"
                >
              </div>

              <div class="form-field">
                <label class="form-label" for="input-story-scenario">适用场景 *</label>
                <input
                  type="text"
                  class="form-input"
                  id="input-story-scenario"
                  name="scenario"
                  data-testid="input-story-scenario"
                  required
                  value="${escapeHtml(f.scenario)}"
                  placeholder="例如：破冰导入 / 证据边界论证段落"
                >
              </div>

              <div class="form-field">
                <label class="form-label" for="input-story-narrative">叙事与实证要点 *</label>
                <textarea
                  class="form-textarea"
                  id="input-story-narrative"
                  name="narrative"
                  data-testid="input-story-narrative"
                  rows="4"
                  required
                  placeholder="写清时间、冲突、关键史料或课堂对话细节…"
                >${escapeHtml(f.narrative)}</textarea>
              </div>

              <div class="form-row-2">
                <div class="form-field">
                  <label class="form-label" for="input-story-source-id">来源编号 (source_id)</label>
                  <input
                    type="text"
                    class="form-input mono"
                    id="input-story-source-id"
                    name="source_id"
                    data-testid="input-story-source-id"
                    value="${escapeHtml(f.source_id)}"
                    placeholder="如 S01 / E02"
                  >
                </div>

                <div class="form-field">
                  <label class="form-label" for="input-story-duration">建议时长 (分钟)</label>
                  <input
                    type="number"
                    class="form-input mono"
                    id="input-story-duration"
                    name="duration_minutes"
                    min="1"
                    max="45"
                    value="${escapeHtml(f.duration_minutes)}"
                  >
                </div>
              </div>

              <div class="form-field">
                <label class="form-label" for="input-story-boundary">证据边界说明</label>
                <input
                  type="text"
                  class="form-input"
                  id="input-story-boundary"
                  name="boundary"
                  data-testid="input-story-boundary"
                  value="${escapeHtml(f.boundary)}"
                  placeholder="能证明什么 / 不能外推什么"
                >
              </div>

              <div class="form-field">
                <label class="form-label" for="input-story-tags">标签 (逗号分隔，可选)</label>
                <input
                  type="text"
                  class="form-input"
                  id="input-story-tags"
                  name="tags"
                  value="${escapeHtml(f.tags)}"
                  placeholder="例如：课堂实证, 史料互证"
                >
              </div>

              <button
                type="submit"
                class="btn btn-primary"
                id="btn-create-story"
                data-testid="btn-create-story"
                ${v10State.isCreatingStory ? "disabled" : ""}
              >
                ${v10State.isCreatingStory ? "正在保存素材卡…" : "保存故事/实证素材卡"}
              </button>
            </form>
          </aside>
        </div>
      </div>
    `;

    // Bind search input with debounced partial refresh (preserves input focus)
    const searchInput = document.getElementById("input-stories-search");
    if (searchInput) {
      const triggerSearch = (immediate = false) => {
        v10State.searchQuery = searchInput.value;
        if (v10State.storiesSearchTimer) {
          window.clearTimeout(v10State.storiesSearchTimer);
        }
        if (immediate) {
          fetchStories({ partialUpdate: true });
        } else {
          v10State.storiesSearchTimer = window.setTimeout(() => {
            fetchStories({ partialUpdate: true });
          }, 150);
        }
      };
      searchInput.addEventListener("input", () => triggerSearch(false));
      searchInput.addEventListener("search", () => triggerSearch(true));
    }

    document.getElementById("btn-clear-stories-filter")?.addEventListener("click", () => {
      v10State.searchQuery = "";
      v10State.activeTag = "";
      fetchStories();
    });

    bindStoriesTagBarEvents(document.getElementById("stories-tag-bar"));
    bindStoriesGridEvents(document.getElementById("stories-grid-host"));

    const form = document.getElementById("story-create-form");
    if (form) {
      form.addEventListener("input", (e) => {
        const name = e.target?.name;
        if (name && Object.prototype.hasOwnProperty.call(v10State.storyForm, name)) {
          v10State.storyForm[name] = e.target.value;
        }
      });
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        createCustomStory();
      });
    }
  }

  async function createCustomStory() {
    if (v10State.isCreatingStory) return;
    const readVal = (id, fallback) => {
      const el = document.getElementById(id);
      return String((el ? el.value : fallback) || "").trim();
    };
    const title = readVal("input-story-title", v10State.storyForm.title);
    const scenario = readVal("input-story-scenario", v10State.storyForm.scenario);
    const narrative = readVal("input-story-narrative", v10State.storyForm.narrative);
    const sourceId = readVal("input-story-source-id", v10State.storyForm.source_id);
    const boundary = readVal("input-story-boundary", v10State.storyForm.boundary);
    const durationRaw = readVal("input-story-duration", v10State.storyForm.duration_minutes);
    const tagsRaw = readVal("input-story-tags", v10State.storyForm.tags);
    const durationNum = Math.max(1, Number(durationRaw) || 3);
    const parsedTags = tagsRaw
      .split(/[,，;；]+/)
      .map((t) => t.trim())
      .filter(Boolean);
    const tags = parsedTags.length ? parsedTags : ["自定义实证"];

    if (!title || !narrative) {
      showToast("请填写素材卡标题与叙事要点。", "warn");
      return;
    }

    v10State.isCreatingStory = true;
    renderStoriesView();

    try {
      await apiPost("/api/stories", {
        title,
        scenario,
        narrative,
        source_id: sourceId,
        boundary,
        boundary_note: boundary,
        duration_minutes: durationNum,
        tags,
      });

      v10State.storyForm = {
        title: "",
        scenario: "",
        narrative: "",
        source_id: "",
        boundary: "",
        duration_minutes: "3",
        tags: "",
      };
      v10State.searchQuery = "";
      v10State.activeTag = "";
      await fetchStories({ silent: true });
      showToast(`已新增故事素材卡《${title}》。`, "success");
    } catch (err) {
      showToast(`保存素材卡失败：${err.message}`, "warn");
    } finally {
      v10State.isCreatingStory = false;
      if (appState.activeView === "stories") {
        renderStoriesView();
      }
    }
  }

  async function deleteCustomStory(storyId) {
    if (!storyId || v10State.deletingStoryId) return;
    v10State.deletingStoryId = storyId;
    renderStoriesGridRegion();

    try {
      await apiDelete(`/api/stories/${encodeURIComponent(storyId)}`);
      v10State.stories = v10State.stories.filter((s) => s.id !== storyId);
      v10State.totalStoriesCount = Math.max(0, v10State.totalStoriesCount - 1);
      updateStoriesBadge();
      await fetchStories({ silent: true, partialUpdate: true });
      showToast("已删除自定义故事素材卡。", "success");
    } catch (err) {
      showToast(`删除素材卡失败：${err.message}`, "warn");
    } finally {
      v10State.deletingStoryId = null;
      if (appState.activeView === "stories") {
        renderStoriesGridRegion();
      }
    }
  }

  function formatStoryMarkdownSnippet(card) {
    const lines = [
      `### 【故事与实证插槽】${card.title}`,
      `- **适用场景**：${card.scenario || "课堂核心论证与案例支撑"}`,
      `- **来源编号**：${card.source_id ? `[${card.source_id}]` : "待补充来源溯源"}`,
      `- **建议时长**：${card.durationLabel || "3 分钟"}`,
      `- **叙事要点**：${card.narrative}`,
      `- **证据边界**：${card.boundary || "现场讲述须说明适用前提，避免越界外推"}`,
    ];
    return lines.join("\n");
  }

  async function ensureActiveStudioProject() {
    if (appState.currentBlueprint) {
      if (appState.editorProjectId !== appState.currentBlueprint.id) {
        syncEditorWithProject(appState.currentBlueprint, false);
      }
      return appState.currentBlueprint;
    }

    // Try existing projects in state first; refresh from API if empty
    if (!appState.projects.length) {
      try {
        const listRes = await apiGet("/api/projects");
        appState.projects = normalizeProjects(listRes);
        updateSidebarBadges();
      } catch {
        // Proceed to fallback creation
      }
    }

    if (appState.projects.length > 0) {
      let chosen = appState.projects[0];
      if (!chosen.markdown || !chosen.markdown.trim()) {
        try {
          const detailRes = await apiGet(`/api/projects/${encodeURIComponent(chosen.id)}`);
          chosen = normalizeSingleProject(detailRes?.project || detailRes);
          appState.projects[0] = chosen;
        } catch {
          // Use summary record as-is
        }
      }
      appState.currentBlueprint = chosen;
      syncEditorWithProject(chosen, false);
      return chosen;
    }

    // No saved projects yet — generate a starter project so editor opens cleanly
    try {
      const f = appState.studioForm || {};
      const genRes = await apiPost("/api/projects/generate", {
        title: f.title || "AI重构历史课堂实战：故事实证工作草稿",
        audience: f.audience || "中学历史骨干教师与教研员",
        duration_minutes: Number(f.duration_minutes) || 120,
        tone: f.tone || "讲台口语+学术思辨",
        core_thesis:
          f.core_thesis ||
          "以真实课堂案例与史料证据构建可迁移的讲座叙事框架。",
        key_cases: ["故事实证插槽联动演练"],
      });
      const generated = normalizeSingleProject(genRes);
      appState.projects.unshift(generated);
      appState.currentBlueprint = generated;
      syncEditorWithProject(generated, false);
      updateSidebarBadges();
      return generated;
    } catch {
      const fallback = normalizeSingleProject({
        id: "draft-story-workbench",
        title: "讲座故事实证草稿",
        audience: "教研与学术演讲受众",
        duration_minutes: 90,
        tone: "讲台口语+学术思辨",
        blueprint_markdown: "# 讲座故事实证草稿\n",
      });
      appState.currentBlueprint = fallback;
      syncEditorWithProject(fallback, false);
      return fallback;
    }
  }

  async function insertStoryIntoStudioDraft(card) {
    const bp = await ensureActiveStudioProject();
    const snippet = formatStoryMarkdownSnippet(card);
    const current = String(appState.editorDraft || "").trimEnd();
    const nextDraft = current ? `${current}\n\n${snippet}\n` : `${snippet}\n`;

    appState.editorDraft = nextDraft;
    appState.editorDirty = true;

    switchView("studio");

    const textarea = document.getElementById("project-editor-textarea");
    if (textarea) {
      textarea.value = nextDraft;
      textarea.scrollTop = textarea.scrollHeight;
      textarea.focus();
    }

    requestLiveTimeEstimate(nextDraft, bp?.duration_minutes || 90, 220);
    showToast(`已将素材卡《${card.title}》插入写作草稿并刷新讲速估算。`, "success");
  }

  /* =========================================================================
     Module 2: Live Text-Master Dual-Register Style Linter (Role 5)
     ========================================================================= */

  function clearLintHost(hostId) {
    const el = document.getElementById(hostId);
    if (el) el.innerHTML = "";
  }

  function scoreBadgeClass(score) {
    if (score >= 85) return "badge-emerald";
    if (score >= 70) return "badge-amber";
    return "badge-accent";
  }

  function modeDisplayLabel(mode) {
    return mode === "academic_paper"
      ? "学术论文语体 (academic_paper)"
      : "讲台口播语体 (lecture_spoken)";
  }

  function renderLintPanelHtml(scope, slot) {
    if (!slot.loading && !slot.error && !slot.result) {
      return "";
    }

    if (slot.loading) {
      return `
        <section class="card text-lint-panel" data-testid="text-lint-panel" aria-live="polite">
          <div class="text-lint-header">
            <div>
              <div class="section-kicker">ROLE 5 · TEXT-MASTER LINTER</div>
              <h3 class="section-title" style="font-size:16.5px;">文本大师双语体体检中…</h3>
            </div>
            <span class="badge badge-slate mono">${escapeHtml(modeDisplayLabel(slot.mode))}</span>
          </div>
          <div style="font-size:13.5px;color:var(--ink-secondary);padding:8px 0;">
            正在扫描 AI 套话密度、口播长句气口与语体一致性…
          </div>
        </section>
      `;
    }

    if (slot.error) {
      return `
        <section class="card text-lint-panel" data-testid="text-lint-panel" aria-live="polite">
          <div class="text-lint-header">
            <div>
              <div class="section-kicker">ROLE 5 · TEXT-MASTER LINTER</div>
              <h3 class="section-title" style="font-size:16.5px;">文本体检请求失败</h3>
            </div>
            <button type="button" class="btn btn-ghost btn-sm" data-close-lint="${escapeHtml(scope)}">关闭</button>
          </div>
          <div class="error-banner" style="margin-top:8px;">
            <span>${escapeHtml(slot.error)}</span>
          </div>
        </section>
      `;
    }

    const r = slot.result;
    const scoreCls = scoreBadgeClass(r.score);

    const clichesHtml = r.cliches.length
      ? `<ul class="lint-hit-list">
          ${r.cliches
            .map(
              (c) => `
            <li class="lint-hit-item">
              <div class="lint-hit-head">
                <span class="badge badge-accent">${escapeHtml(c.phrase)}</span>
                ${c.line != null ? `<span class="mono lint-line-tag">第 ${escapeHtml(c.line)} 行</span>` : ""}
              </div>
              <div class="lint-hit-advice">自然改写建议：${escapeHtml(c.replacement)}</div>
            </li>
          `
            )
            .join("")}
        </ul>`
      : `<div class="lint-empty-ok">未检出高频 AI 套话，语体自然度良好。</div>`;

    const longHtml = r.longSentences.length
      ? `<ul class="lint-hit-list">
          ${r.longSentences
            .map(
              (item) => `
            <li class="lint-hit-item">
              <div class="lint-hit-head">
                ${item.line != null ? `<span class="mono lint-line-tag">第 ${escapeHtml(item.line)} 行</span>` : ""}
                <span class="badge badge-amber mono">${escapeHtml(item.length)} 字</span>
              </div>
              <div class="lint-hit-snippet">${escapeHtml(item.snippet)}</div>
            </li>
          `
            )
            .join("")}
        </ul>`
      : `<div class="lint-empty-ok">未检出超长口播句，停顿与气口节奏适中。</div>`;

    const suggestionsHtml = r.suggestions.length
      ? `<ol class="lint-suggestions-list">
          ${r.suggestions
            .map(
              (s) => `
            <li class="lint-suggestion-item">
              <span class="badge badge-slate mono">${escapeHtml(s.priority)}</span>
              <span>${escapeHtml(s.text)}</span>
            </li>
          `
            )
            .join("")}
        </ol>`
      : `<div class="lint-empty-ok">当前文稿已符合目标语体规范，可直接进入排练或定稿。</div>`;

    return `
      <section class="card text-lint-panel" data-testid="text-lint-panel" aria-live="polite">
        <div class="text-lint-header">
          <div>
            <div class="section-kicker">ROLE 5 · TEXT-MASTER DUAL-REGISTER LINTER</div>
            <h3 class="section-title" style="font-size:17px;">
              文本大师体检报告${slot.targetLabel ? ` · ${escapeHtml(slot.targetLabel)}` : ""}
            </h3>
          </div>
          <div class="text-lint-header-actions">
            <span class="badge badge-slate mono">${escapeHtml(modeDisplayLabel(r.mode))}</span>
            <span class="badge ${scoreCls} mono text-lint-score-badge" data-testid="text-lint-score">
              语体分 ${escapeHtml(r.score)} / 100 · ${escapeHtml(r.grade)}
            </span>
            <button type="button" class="btn btn-ghost btn-sm" data-close-lint="${escapeHtml(scope)}">收起</button>
          </div>
        </div>

        <div class="text-lint-grid">
          <div class="lint-block" data-testid="text-lint-cliches">
            <div class="lint-block-title">
              <span>AI 套话检出</span>
              <span class="mono lint-count-pill">${r.cliches.length} 处</span>
            </div>
            ${clichesHtml}
          </div>

          <div class="lint-block" data-testid="text-lint-long-sentences">
            <div class="lint-block-title">
              <span>超长口播句预警</span>
              <span class="mono lint-count-pill">${r.longSentences.length} 处</span>
            </div>
            ${longHtml}
          </div>
        </div>

        <div class="lint-block lint-suggestions-block" data-testid="text-lint-suggestions">
          <div class="lint-block-title">
            <span>优先精修建议</span>
            <span class="mono lint-count-pill">${r.suggestions.length} 条</span>
          </div>
          ${suggestionsHtml}
        </div>
      </section>
    `;
  }

  function renderLintHostForScope(scope) {
    const activeView = appState.activeView;
    const isManuscriptActive = scope === "manuscript" && activeView === "manuscripts";
    const isStudioActive = scope === "studio" && activeView === "studio";

    // Strict-mode guarantee: only ONE [data-testid="text-lint-panel"] in DOM at any time
    if (isManuscriptActive) {
      clearLintHost("studio-lint-host");
      const host = document.getElementById("manuscript-lint-host");
      if (!host) return;
      host.innerHTML = renderLintPanelHtml("manuscript", v10State.lint.manuscript);
      host.querySelector("[data-close-lint]")?.addEventListener("click", () => {
        v10State.lint.manuscript.result = null;
        v10State.lint.manuscript.error = "";
        clearLintHost("manuscript-lint-host");
      });
    } else if (isStudioActive) {
      clearLintHost("manuscript-lint-host");
      const host = document.getElementById("studio-lint-host");
      if (!host) return;
      host.innerHTML = renderLintPanelHtml("studio", v10State.lint.studio);
      host.querySelector("[data-close-lint]")?.addEventListener("click", () => {
        v10State.lint.studio.result = null;
        v10State.lint.studio.error = "";
        clearLintHost("studio-lint-host");
      });
    } else {
      clearLintHost("manuscript-lint-host");
      clearLintHost("studio-lint-host");
    }
  }

  async function executeTextLint(scope, text, mode, targetLabel) {
    const slot = v10State.lint[scope];
    if (!slot) return;
    const cleanText = String(text || "").trim();
    if (!cleanText) {
      showToast("当前文稿内容为空，无法执行文本大师体检。", "warn");
      return;
    }

    slot.loading = true;
    slot.error = "";
    slot.mode = mode || "lecture_spoken";
    slot.targetLabel = targetLabel || "";
    renderLintHostForScope(scope);

    try {
      const raw = await apiPost("/api/tools/lint-text", {
        text: cleanText,
        mode: slot.mode,
      });
      slot.result = normalizeLintResponse(raw, slot.mode);
      showToast(
        `文本大师体检完成：语体分 ${slot.result.score}/100 (${slot.result.grade})，检出套话 ${slot.result.cliches.length} 处。`,
        slot.result.score >= 80 ? "success" : "warn"
      );
    } catch (err) {
      slot.error = err.message || "文本体检接口调用失败";
      slot.result = null;
      showToast(`文本大师体检失败：${slot.error}`, "warn");
    } finally {
      slot.loading = false;
      renderLintHostForScope(scope);
    }
  }

  function handleAfterRenderManuscripts(selectedMeta, cached) {
    const btn = document.getElementById("btn-lint-manuscript");
    if (btn) {
      btn.addEventListener("click", async () => {
        const msId = selectedMeta?.id || appState.selectedManuscriptId;
        let detail = cached || (msId ? appState.manuscriptCache[msId] : null);
        if ((!detail || !detail.content) && msId) {
          await loadManuscriptDetail(msId, false);
          detail = appState.manuscriptCache[msId];
        }
        const text = detail?.content || "";
        executeTextLint("manuscript", text, "lecture_spoken", selectedMeta?.title || "当前成稿");
      });
    }

    if (appState.activeView === "manuscripts") {
      renderLintHostForScope("manuscript");
    }
  }

  function handleAfterRenderStudio(currentBlueprint) {
    const modeSelect = document.getElementById("select-lint-mode");
    if (modeSelect) {
      modeSelect.value = v10State.lint.studio.mode || "lecture_spoken";
      modeSelect.addEventListener("change", (e) => {
        v10State.lint.studio.mode = e.target.value || "lecture_spoken";
      });
    }

    const lintBtn = document.getElementById("btn-run-text-lint");
    if (lintBtn) {
      lintBtn.addEventListener("click", () => {
        const textarea = document.getElementById("project-editor-textarea");
        const draftText = textarea ? textarea.value : appState.editorDraft;
        const selectedMode =
          document.getElementById("select-lint-mode")?.value ||
          v10State.lint.studio.mode ||
          "lecture_spoken";
        v10State.lint.studio.mode = selectedMode;
        executeTextLint(
          "studio",
          draftText,
          selectedMode,
          currentBlueprint?.title || "写作草稿"
        );
      });
    }

    if (appState.activeView === "studio") {
      renderLintHostForScope("studio");
    }
  }

  function handleViewChange(nextView) {
    if (nextView === "manuscripts") {
      clearLintHost("studio-lint-host");
    } else if (nextView === "studio") {
      clearLintHost("manuscript-lint-host");
    } else {
      clearLintHost("manuscript-lint-host");
      clearLintHost("studio-lint-host");
    }
  }

  /* =========================================================================
     Module 3: Global Command Palette (⌘K / Ctrl+K)
     ========================================================================= */

  async function runVerifyAllCommand() {
    if (v10State.palette.isVerifyingAll) return;
    v10State.palette.isVerifyingAll = true;
    showToast("正在运行平台全量总检 (verify-all)…", "info");

    try {
      const raw = await apiGet("/api/verify-all");
      const gates = Array.isArray(raw?.gates)
        ? raw.gates
        : Array.isArray(raw?.checks)
        ? raw.checks
        : Array.isArray(raw?.results)
        ? raw.results
        : [];
      const total = Number(raw?.gates_total ?? raw?.total_checks ?? raw?.total ?? gates.length);
      const passedCount = Number(
        raw?.gates_passed ??
          raw?.passed_checks ??
          raw?.passed_count ??
          gates.filter((c) => {
            const st = String(c?.status || "").toLowerCase();
            return c?.passed === true || c?.ok === true || st === "pass" || st === "ok";
          }).length
      );
      const summaryObj = raw?.summary && typeof raw.summary === "object" ? raw.summary : null;
      const warnedCount = Number(
        summaryObj?.warned ??
          gates.filter((c) => String(c?.status || "").toLowerCase() === "warn").length
      );
      const failedCount = Number(
        summaryObj?.failed ??
          gates.filter((c) => String(c?.status || "").toLowerCase() === "fail").length
      );
      const overallRaw = String(raw?.overall || raw?.status || "").trim();
      const overallLower = overallRaw.toLowerCase();
      const allPassed =
        raw?.passed === true ||
        raw?.ok === true ||
        overallLower === "pass" ||
        overallLower === "ok" ||
        overallLower === "passed" ||
        (total > 0 && passedCount === total && failedCount === 0 && warnedCount === 0);
      const overallLabel = overallRaw ? overallRaw.toUpperCase() : allPassed ? "PASS" : "WARN";

      let summaryTail = "";
      if (typeof raw?.summary === "string" && raw.summary.trim()) {
        summaryTail = raw.summary.trim();
      } else if (total > 0) {
        const extras = [];
        if (warnedCount > 0) extras.push(`告警 ${warnedCount}`);
        if (failedCount > 0) extras.push(`失败 ${failedCount}`);
        summaryTail = `${passedCount}/${total} 闸门通过${extras.length ? `（${extras.join("，")}）` : ""}`;
      } else {
        summaryTail = allPassed ? "全部检查通过" : "存在待处理项";
      }

      showToast(
        `平台全量总检 ${overallLabel}：${summaryTail}`,
        allPassed ? "success" : "warn"
      );
    } catch (err) {
      showToast(`平台全量总检 (verify-all) 失败：${err.message}`, "warn");
    } finally {
      v10State.palette.isVerifyingAll = false;
    }
  }

  function buildCommandCatalog() {
    return [
      {
        id: "view-overview",
        group: "视图跳转",
        title: "总览与流水线",
        subtitle: "查看六阶段编排进度、KPI 指标与品控总览",
        keywords: "overview 总览 流水线 pipeline 首页",
        shortcut: "VIEW",
        run: () => switchView("overview"),
      },
      {
        id: "view-roles",
        group: "视图跳转",
        title: "五角色技能库",
        subtitle: "查阅五大写作编排角色规范、模板与检查清单",
        keywords: "roles 五角色 技能库 skill pm",
        shortcut: "VIEW",
        run: () => switchView("roles"),
      },
      {
        id: "view-manuscripts",
        group: "视图跳转",
        title: "成稿阅读与预算",
        subtitle: "阅读讲座成稿、150 分钟时长预算、双版本对比与提词器",
        keywords: "manuscripts 成稿 阅读 预算 提词器 teleprompter",
        shortcut: "VIEW",
        run: () => switchView("manuscripts"),
      },
      {
        id: "view-stories",
        group: "视图跳转",
        title: "故事与实证库",
        subtitle: "检索/新建故事与实证素材卡，一键插入写作草稿",
        keywords: "stories 故事 实证 素材库 curator role4",
        shortcut: "VIEW",
        run: () => switchView("stories"),
      },
      {
        id: "view-sources",
        group: "视图跳转",
        title: "来源溯源审计",
        subtitle: "核查 sources.yaml 证据链、核验状态与证明边界",
        keywords: "sources 来源 溯源 审计 provenance yaml",
        shortcut: "VIEW",
        run: () => switchView("sources"),
      },
      {
        id: "view-rehearsal",
        group: "视图跳转",
        title: "现场演练与降级",
        subtitle: "演练 3 大现场演示、切换离线降级模式与导出演练验收单",
        keywords: "rehearsal 现场 演练 降级 离线 fallback",
        shortcut: "VIEW",
        run: () => switchView("rehearsal"),
      },
      {
        id: "view-studio",
        group: "视图跳转",
        title: "写作与小样工作室",
        subtitle: "生成六阶段讲座蓝图、在线精修草稿与实时语体体检",
        keywords: "studio 写作 小样 工作室 editor 草稿",
        shortcut: "VIEW",
        run: () => switchView("studio"),
      },
      {
        id: "action-audit",
        group: "品控与交付",
        title: "运行全量品控审计",
        subtitle: "即时校验时长预算、来源溯源完整度与演示降级状态",
        keywords: "audit 全量 品控 审计 check",
        shortcut: "ACTION",
        run: () => runFullAudit("命令面板 · 全量品控审计"),
      },
      {
        id: "action-verify-all",
        group: "品控与交付",
        title: "平台全量总检 (verify-all)",
        subtitle: "调用 /api/verify-all 汇总系统健康、溯源、预算与演练状态",
        keywords: "verify-all verify 总检 全量 验收 诊断 doctor",
        shortcut: "API",
        run: () => runVerifyAllCommand(),
      },
      {
        id: "action-export-zip",
        group: "品控与交付",
        title: "一键打包 U 盘交付包 (.zip)",
        subtitle: "导出离线演示页、打印讲义与演练素材完整 ZIP 压缩包",
        keywords: "zip 打包 导出 交付包 u盘 bundle export",
        shortcut: "ZIP",
        run: () => {
          const activeMs =
            appState.manuscripts.find((m) => m.id === appState.selectedManuscriptId) || null;
          exportDeliveryZipBundle(activeMs);
        },
      },
    ];
  }

  function getFilteredCommands() {
    const all = buildCommandCatalog();
    const q = String(v10State.palette.query || "").trim().toLowerCase();
    if (!q) return all;
    return all.filter((cmd) => {
      const hay = `${cmd.title} ${cmd.subtitle} ${cmd.keywords} ${cmd.group}`.toLowerCase();
      return hay.includes(q);
    });
  }

  function renderCommandPaletteList() {
    const listEl = document.getElementById("command-palette-list");
    if (!listEl) return;

    const commands = getFilteredCommands();
    if (!commands.length) {
      listEl.innerHTML = `<div class="cmd-palette-empty">未匹配到相关视图或命令，请换个关键词试试。</div>`;
      return;
    }

    if (v10State.palette.activeIndex >= commands.length) {
      v10State.palette.activeIndex = 0;
    }

    listEl.innerHTML = commands
      .map((cmd, idx) => {
        const isActive = idx === v10State.palette.activeIndex;
        return `
          <button
            type="button"
            class="cmd-palette-item ${isActive ? "is-active" : ""}"
            role="option"
            aria-selected="${isActive ? "true" : "false"}"
            data-cmd-id="${escapeHtml(cmd.id)}"
            data-testid="cmd-item-${escapeHtml(cmd.id)}"
          >
            <div class="cmd-item-main">
              <span class="cmd-item-title">${escapeHtml(cmd.title)}</span>
              <span class="cmd-item-sub">${escapeHtml(cmd.subtitle)}</span>
            </div>
            <span class="cmd-item-tag mono">${escapeHtml(cmd.shortcut)}</span>
          </button>
        `;
      })
      .join("");

    listEl.querySelectorAll("[data-cmd-id]").forEach((btn, idx) => {
      btn.addEventListener("mouseenter", () => {
        v10State.palette.activeIndex = idx;
        listEl.querySelectorAll(".cmd-palette-item").forEach((el, i) => {
          el.classList.toggle("is-active", i === idx);
          el.setAttribute("aria-selected", i === idx ? "true" : "false");
        });
      });
      btn.addEventListener("click", () => {
        executeCommandById(btn.dataset.cmdId);
      });
    });
  }

  function executeCommandById(cmdId) {
    const cmd = buildCommandCatalog().find((c) => c.id === cmdId);
    closeCommandPalette();
    if (cmd && typeof cmd.run === "function") {
      cmd.run();
    }
  }

  function openCommandPalette() {
    const overlay = document.getElementById("command-palette");
    if (!overlay) return;
    v10State.palette.open = true;
    v10State.palette.query = "";
    v10State.palette.activeIndex = 0;
    overlay.hidden = false;

    const input = document.getElementById("command-palette-input");
    if (input) {
      input.value = "";
      window.setTimeout(() => input.focus(), 10);
    }
    renderCommandPaletteList();
  }

  function closeCommandPalette() {
    const overlay = document.getElementById("command-palette");
    if (!overlay) return;
    v10State.palette.open = false;
    overlay.hidden = true;
  }

  function initCommandPalette() {
    const triggerBtn = document.getElementById("btn-open-command-palette");
    const closeBtn = document.getElementById("btn-close-command-palette");
    const overlay = document.getElementById("command-palette");
    const input = document.getElementById("command-palette-input");

    triggerBtn?.addEventListener("click", () => openCommandPalette());
    closeBtn?.addEventListener("click", () => closeCommandPalette());

    overlay?.addEventListener("click", (e) => {
      if (e.target === overlay) {
        closeCommandPalette();
      }
    });

    input?.addEventListener("input", (e) => {
      v10State.palette.query = e.target.value;
      v10State.palette.activeIndex = 0;
      renderCommandPaletteList();
    });

    document.addEventListener("keydown", (e) => {
      // Meta+K / Ctrl+K opens or toggles command palette
      if ((e.metaKey || e.ctrlKey) && String(e.key || "").toLowerCase() === "k") {
        e.preventDefault();
        if (v10State.palette.open) {
          closeCommandPalette();
        } else {
          openCommandPalette();
        }
        return;
      }

      if (!v10State.palette.open) return;

      if (e.key === "Escape") {
        e.preventDefault();
        closeCommandPalette();
        return;
      }

      const commands = getFilteredCommands();
      if (!commands.length) return;

      if (e.key === "ArrowDown") {
        e.preventDefault();
        v10State.palette.activeIndex = (v10State.palette.activeIndex + 1) % commands.length;
        renderCommandPaletteList();
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        v10State.palette.activeIndex =
          (v10State.palette.activeIndex - 1 + commands.length) % commands.length;
        renderCommandPaletteList();
      } else if (e.key === "Enter") {
        e.preventDefault();
        const activeCmd = commands[v10State.palette.activeIndex] || commands[0];
        if (activeCmd) {
          executeCommandById(activeCmd.id);
        }
      }
    });
  }

  /* =========================================================================
     Register Hooks & Boot
     ========================================================================= */

  hooks.renderStoriesView = renderStoriesView;
  hooks.afterRenderManuscripts = handleAfterRenderManuscripts;
  hooks.afterRenderStudio = handleAfterRenderStudio;
  hooks.onViewChange = handleViewChange;

  function bootV10Workbench() {
    initCommandPalette();
    fetchStories({ silent: true });
    if (appState.activeView === "stories") {
      renderStoriesView();
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootV10Workbench);
  } else {
    bootV10Workbench();
  }
})();
