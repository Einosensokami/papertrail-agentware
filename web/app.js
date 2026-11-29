(function () {
  "use strict";

  const MAX_UPLOAD_BYTES = 2000000;
  const MAX_UPLOAD_FILES = 20;
  const FIELDS = ["research_question", "method", "data", "results", "limitations"];

  const I18N = {
    en: {
      brand_subtitle: "Local Research & Evidence Workbench · 127.0.0.1",
      mode_checking: "Checking local backend...",
      mode_local: "Local Connected · 127.0.0.1",
      mode_offline: "Backend Not Connected — Run python run.py",
      tab_workspace: "Workspace & Agent",
      tab_library: "Reading List",
      banner_local: "Connected to your local PaperTrail backend (127.0.0.1). Start the autonomous inbox agent, upload files, or paste paper notes locally.",
      banner_offline: "Local Python backend is not running. Start it with `python run.py` so the agent, file upload, and Reading List work.",
      footer_license: "Local-only PaperTrail application (127.0.0.1) · MIT License · Zero external dependencies.",
      agent_card_title: "Autonomous Inbox Agent & Kill Switch",
      agent_desc: "Continuously polls your confined local `inbox/` folder, automatically extracts & verifies new papers, deduplicates repeats, and halts cleanly on Emergency Stop.",
      btn_agent_start: "Start Autonomous Agent",
      btn_agent_stop: "Emergency Stop (Kill Switch)",
      lbl_interval: "Poll interval:",
      lbl_mode: "Extraction Mode:",
      mode_det: "Deterministic (Offline)",
      mode_ai: "OpenAI AI Extraction",
      ai_key_hint: "Enter your OpenAI API key below (RAM-only for this local session) or run `python run.py` after setting OPENAI_API_KEY.",
      lbl_api_key: "OpenAI API Key (RAM Only):",
      btn_save_key: "Save Key (RAM Only)",
      btn_test_key: "Test Connection",
      btn_testing: "Testing...",
      btn_clear_key: "Clear Key",
      key_status_session: "AI Ready (RAM)",
      key_status_env: "AI Ready (Env)",
      key_status_none: "Offline Only (No Key)",
      step_1: "1. Set OpenAI Key (optional)",
      step_2: "2. Drop files or paste abstract",
      step_3: "3. Compare verified quotes in Reading List",
      upload_card_title: "Upload Local Files → inbox/ (.json, .html, .md, .txt)",
      dropzone_hint: "Drop or select local files here — they are sent straight into inbox/ for the Autonomous Agent (up to 20 files, 2 MB total; .json, .html, .htm, .md, .txt).",
      btn_select_files: "Select Files → inbox/",
      btn_clear_files: "Clear Selection",
      btn_process_upload: "Process Uploaded Files",
      btn_run_replay: "Run Built-in Demo Replay",
      btn_running: "Running...",
      btn_stop: "Request Stop",
      btn_refresh: "Refresh",
      btn_open_library: "Open Reading List",
      btn_reset_workspace: "Clear Local Data",
      confirm_reset_workspace: "Clear all saved papers, runs, and inbox files in this local workspace?",
      lbl_abstract: "Original Abstract / Source Text",
      paste_card_title: "Quick Paste Paper / Notes",
      paste_tip: "Tip: Offline Rules mode checks single-line labels ('Research question: We investigate whether ...'); AI Extraction mode pulls exact quotes directly from natural prose.",
      lbl_title: "Title *",
      lbl_doi: "DOI (optional)",
      lbl_authors: "Authors (optional, comma-separated)",
      lbl_year: "Year (optional)",
      lbl_body: "Abstract / Notes *",
      btn_extract_paste: "Extract & Validate",
      runs_card_title: "Latest Processing Summary",
      select_run_label: "History:",
      no_runs_local: "No papers processed yet. Drop files above, paste an abstract, or run Demo Replay.",
      col_item_num: "Item",
      col_result: "Result",
      col_explanation: "What Happened",
      col_record: "Record ID",
      col_state: "State",
      col_reason: "Reason Code",
      col_identity: "Identity",
      stat_saved: "Saved / Updated",
      stat_review: "Needs Review",
      stat_dup: "Skipped Duplicates",
      stat_failed: "Invalid / Failed",
      tech_details_label: "Advanced: Technical Audit Details (Run ID / Raw Codes / Event Log)",
      papers_saved_unit: " papers saved",
      library_title: "Local Reading List & Cross-Paper Comparison",
      library_search_ph: "Filter by title, DOI, or source ID...",
      btn_export_md: "Download reading-list.md",
      btn_view_matrix: "Comparison Matrix",
      btn_view_cards: "Detailed Cards",
      library_empty: "No saved papers yet. Drop paper files or paste an abstract in the Workspace tab.",
      library_offline: "Connect to local `python run.py` to inspect saved papers and verified quotes.",
      quote_check_note: "Quote matched means the quotation matches the source verbatim; field classification and research conclusions still need review. No quote extracted does not prove the information is absent.",
    },
    zh: {
      brand_subtitle: "本機 AI 文獻整理與查證工作台 · 127.0.0.1",
      mode_checking: "正在偵測本機後端...",
      mode_local: "本機已連線 · 127.0.0.1",
      mode_offline: "未連線至本機伺服器 — 請執行 python run.py",
      tab_workspace: "工作台與自主代理",
      tab_library: "閱讀清單與比較表",
      banner_local: "已連線本機工作台。把論文檔拖進下方就會自動分析與核對原文；所有金鑰只存記憶體。",
      banner_offline: "尚未偵測到本機 Python 後端。請先執行 `python run.py`。",
      footer_license: "本機專用 PaperTrail 應用 (127.0.0.1) · MIT 授權 · 零外部依賴。",
      agent_card_title: "自主收件匣與 AI 設定",
      agent_desc: "自動把你投入的論文整理成研究重點，逐字核對引文與原文，並自動攔截重複或 DOI 衝突。",
      btn_agent_start: "啟動自動監控",
      btn_agent_stop: "緊急停止 (Kill Switch)",
      lbl_interval: "檢查頻率：",
      lbl_mode: "整理方式：",
      mode_det: "離線規則 (免金鑰)",
      mode_ai: "AI 語意整理",
      ai_key_hint: "貼上 OpenAI API Key 即可對自然語言摘要自動抓重點；未填時仍可用離線模式與演示範例。",
      lbl_api_key: "OpenAI API Key（僅存記憶體）：",
      btn_save_key: "套用金鑰 (RAM)",
      btn_test_key: "測試連線",
      btn_testing: "測試中...",
      btn_clear_key: "清除金鑰",
      key_status_session: "AI 已就緒 (記憶體)",
      key_status_env: "AI 已就緒 (環境變數)",
      key_status_none: "僅離線模式 (未設定金鑰)",
      step_1: "① 設定 OpenAI 金鑰（選填）",
      step_2: "② 拖曳論文檔或貼上摘要",
      step_3: "③ 到「閱讀清單」看跨論文比較表",
      upload_card_title: "投入論文檔自動整理 (.json, .html, .md, .txt)",
      dropzone_hint: "拖曳或選取論文檔後，系統會自動送入 inbox/ 交給代理分析與查證（最多 20 個檔、2 MB 以內）。",
      btn_select_files: "選取檔案投入 inbox/",
      btn_clear_files: "清除選取",
      btn_process_upload: "執行上傳檔案處理",
      btn_run_replay: "跑一次內建示範範例",
      btn_running: "處理中...",
      btn_stop: "中止這次執行",
      btn_refresh: "重新整理",
      btn_open_library: "查看閱讀清單與比較表",
      btn_reset_workspace: "清空本機資料",
      confirm_reset_workspace: "確定要清空本機工作區的所有已收錄論文、執行紀錄與 inbox/ 檔案嗎？",
      lbl_abstract: "原始摘要 / 來源內文",
      paste_card_title: "快速貼上論文摘要或筆記",
      paste_tip: "提示：離線規則需貼單行標籤（'Research question: ...'）；AI 語意整理可直接從整段自然語言擷取原文佐證。",
      lbl_title: "論文標題 *",
      lbl_doi: "DOI（選填）",
      lbl_authors: "作者（選填，逗號分隔）",
      lbl_year: "年份（選填）",
      lbl_body: "摘要 / 筆記內文 *",
      btn_extract_paste: "開始整理並核對原文",
      runs_card_title: "最近整理結果",
      select_run_label: "切換歷史紀錄：",
      no_runs_local: "還沒有處理紀錄。拖曳上方檔案、貼上摘要，或按「跑一次內建示範範例」試試看。",
      col_item_num: "篇別",
      col_result: "處理結果",
      col_explanation: "系統說明",
      col_record: "紀錄編號",
      col_state: "狀態",
      col_reason: "原因代碼",
      col_identity: "身分判定",
      stat_saved: "已收錄 / 更新",
      stat_review: "待人工確認",
      stat_dup: "重複已略過",
      stat_failed: "格式錯誤 / 失敗",
      tech_details_label: "進階：技術稽核明細 (Run ID / 原始代碼 / 事件時間軸)",
      papers_saved_unit: " 篇已收錄",
      library_title: "本機閱讀清單與跨論文比較表",
      library_search_ph: "依標題、DOI 或 source ID 篩選...",
      btn_export_md: "下載 reading-list.md",
      btn_view_matrix: "跨論文比較表",
      btn_view_cards: "詳細卡片檢視",
      library_empty: "目前還沒有收錄任何論文。請先在工作台拖入論文檔或貼上摘要。",
      library_offline: "請先執行本機 `python run.py`，即可檢視已收錄的文獻與跨論文比較表。",
      quote_check_note: "引文已核對只代表與原文逐字相符，欄位分類與研究結論仍需審閱。未抽出佐證不代表原文一定沒有相關資訊。",
    },
  };

  const state = {
    lang: localStorage.getItem("papertrail_lang") === "zh" ? "zh" : "en",
    activeTab: "workspace",
    localMode: false,
    openaiConfigured: false,
    openaiModel: "gpt-4o-mini",
    openaiSource: "none",
    apiKeyDraft: "",
    modelDraft: "gpt-4o-mini",
    extractionMode: "deterministic",
    agentStatus: null,
    agentPollTimer: null,
    agentInterval: 3,
    localRuns: [],
    localVersionsTotal: 0,
    selectedRunId: null,
    selectedRunDetail: null,
    libraryPapers: [],
    libraryFilter: "",
    libraryView: "matrix",
    selectedFiles: [],
    pasteForm: { title: "", doi: "", authors: "", year: "", body: "" },
    actionMessage: null,
    actionError: null,
    busy: false,
    testingKey: false,
  };

  function t(key) {
    return (I18N[state.lang] && I18N[state.lang][key]) || I18N.en[key] || key;
  }

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v === undefined || v === null) continue;
        if (k === "className") node.className = v;
        else if (k === "textContent") node.textContent = String(v);
        else if (k === "disabled") node.disabled = Boolean(v);
        else if (k === "value") node.value = String(v);
        else node.setAttribute(k, String(v));
      }
    }
    if (children) {
      for (const child of Array.isArray(children) ? children : [children]) {
        if (child === null || child === undefined) continue;
        node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
      }
    }
    return node;
  }

  function clearNode(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function statePillClass(val) {
    const s = String(val || "").toLowerCase();
    if (["passed", "succeeded", "added", "updated", "supported", "true", "watching"].includes(s)) return "pill pill-ok";
    if (["partial", "needs_review", "ambiguous", "processing"].includes(s)) return "pill pill-warn";
    if (["failed", "conflict", "false"].includes(s)) return "pill pill-err";
    return "pill pill-neutral";
  }

  function shortHash(val) {
    const s = String(val || "");
    if (s.length <= 22) return s;
    return s.slice(0, 18) + "..." + s.slice(-6);
  }

  function shortQuote(val, maxLen) {
    const s = String(val || "");
    return s.length <= maxLen ? s : s.slice(0, maxLen) + "...";
  }

  function agentStateLabel(agentState, filesProcessed) {
    const zh = state.lang === "zh";
    const s = String(agentState || "idle").toLowerCase();
    const count = Number(filesProcessed || 0);
    if (s === "watching") {
      return zh ? ("自動監控中 · 已自動整理 " + count + " 個檔") : ("Auto-watching · " + count + " files processed");
    }
    if (s === "processing") {
      return zh ? "正在分析論文中..." : "Analyzing papers...";
    }
    if (s === "stopped") {
      return zh ? "已停止 · 隨時可重新啟動" : "Stopped · Click Start to resume";
    }
    return zh ? "待機中 · 拖曳檔案即可開始" : "Ready · Drop files to start";
  }

  function outcomeStateLabel(val) {
    const zh = state.lang === "zh";
    const s = String(val || "").toLowerCase();
    const map = {
      added: zh ? "已新增收錄" : "Saved",
      updated: zh ? "已更新版本" : "Updated",
      partial: zh ? "已部分收錄" : "Saved (Partial)",
      duplicate: zh ? "重複略過" : "Duplicate Skipped",
      needs_review: zh ? "待人工確認" : "Needs Review",
      failed: zh ? "失敗 / 拒絕" : "Failed",
    };
    return map[s] || s;
  }

  function outcomeExplanation(outcome) {
    const zh = state.lang === "zh";
    const code = String(outcome.identity_reason_code || outcome.reason_code || "");
    const reason = String(outcome.reason_code || "");
    if (code === "title_doi_conflict") {
      return zh
        ? "標題與既有論文相同，但 DOI 互相衝突，已攔截避免覆蓋"
        : "Same title as a saved paper but conflicting DOI — held for review";
    }
    if (code === "identity_conflict" || code === "version_content_conflict") {
      return zh
        ? "識別碼或版本內容衝突，已攔截待人工確認"
        : "Conflicting paper identity or version content — held for review";
    }
    if (["title_suggestion", "invalid_doi", "older_version", "unknown_version"].includes(code)) {
      return zh
        ? "疑似重複或 DOI／版本格式異常，請人工確認"
        : "Possible duplicate or unusual DOI/version — needs manual check";
    }
    if (["known_version", "doi_match", "title_corroborated", "duplicate"].includes(code) || reason === "duplicate") {
      return zh
        ? "與已收錄論文相同，自動略過不重複寫入"
        : "Already in your reading list — skipped automatically";
    }
    if (reason === "validated") {
      return zh
        ? "全部欄位已通過原文逐字核對並收錄"
        : "All fields verified verbatim against source text and saved";
    }
    if (reason === "partial_coverage") {
      return zh
        ? "已收錄（通過原文核對；僅摘要或部分欄位原文未提及）"
        : "Saved with verified quotes (abstract-only or some fields not stated)";
    }
    if (reason === "invalid_evidence") {
      return zh
        ? "AI 回傳引文未通過原文核對，已安全退回待確認"
        : "Model quote failed verbatim check — held for review";
    }
    if (reason === "document_unavailable") {
      return zh ? "檔案中無可讀取的論文內文" : "No readable paper text found in file";
    }
    if (reason === "record_rejected") {
      return zh ? "檔案格式或欄位不符合規範，已略過" : "File or record format was invalid and safely skipped";
    }
    return code || reason || "-";
  }

  function fieldLabel(fname) {
    const zh = state.lang === "zh";
    const map = {
      research_question: zh ? "研究問題" : "Research Question",
      method: zh ? "研究方法" : "Method",
      data: zh ? "資料與實驗" : "Data & Setup",
      results: zh ? "主要結果" : "Key Results",
      limitations: zh ? "研究限制" : "Limitations",
    };
    return map[fname] || fname;
  }

  function modeLabel(mode) {
    const zh = state.lang === "zh";
    if (mode === "model_assisted") return zh ? "AI 語意整理" : "AI Extraction";
    if (mode === "deterministic") return zh ? "離線規則" : "Offline Rules";
    return String(mode || "");
  }

  function availabilityLabel(avail) {
    const zh = state.lang === "zh";
    if (avail === "abstract_only") return zh ? "僅摘要" : "Abstract only";
    if (avail === "fulltext") return zh ? "全文" : "Full text";
    if (avail === "unavailable") return zh ? "無內文" : "No text";
    return String(avail || "");
  }

  function fallbackLabel(reason) {
    const zh = state.lang === "zh";
    const map = {
      adapter_error: zh ? "AI 呼叫失敗，改用離線規則" : "AI call failed — fell back to offline rules",
      adapter_timeout: zh ? "AI 回應逾時，改用離線規則" : "AI timed out — fell back to offline rules",
      adapter_unavailable: zh ? "未設定 AI 金鑰，改用離線規則" : "No AI key — used offline rules",
      adapter_invalid_proposal: zh ? "AI 回應未通過驗證，改用離線規則" : "AI output failed check — fell back to offline rules",
    };
    return map[reason] || String(reason || "");
  }

  function formatShortTime(isoStr) {
    if (!isoStr) return "";
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return String(isoStr).slice(0, 16);
    const pad = (n) => String(n).padStart(2, "0");
    return pad(d.getMonth() + 1) + "/" + pad(d.getDate()) + " " + pad(d.getHours()) + ":" + pad(d.getMinutes()) + ":" + pad(d.getSeconds());
  }

  function runTotalCount(counts) {
    if (!counts) return 0;
    return Object.values(counts).reduce((acc, v) => acc + Number(v || 0), 0);
  }

  function isSafeHttpsUrl(url) {
    return typeof url === "string" && /^https:\/\/[A-Za-z0-9.-]+/.test(url) && !/[\s<>"']/.test(url);
  }

  function updateBanner() {
    const modeBadge = document.getElementById("mode-badge");
    const banner = document.getElementById("status-banner");
    if (state.actionError) {
      banner.className = "banner banner-err";
      banner.textContent = state.actionError;
    } else if (state.actionMessage) {
      banner.className = "banner banner-info";
      banner.textContent = state.actionMessage;
    } else if (state.localMode) {
      banner.className = "banner banner-info";
      banner.textContent = t("banner_local");
    } else {
      banner.className = "banner banner-warn";
      banner.textContent = t("banner_offline");
    }

    if (state.localMode) {
      modeBadge.className = "pill pill-ok";
      modeBadge.textContent = t("mode_local");
    } else {
      modeBadge.className = "pill pill-warn";
      modeBadge.textContent = t("mode_offline");
    }
  }

  function updateStaticTranslations() {
    document.documentElement.lang = state.lang === "zh" ? "zh-Hant" : "en";
    document.querySelectorAll("[data-i18n]").forEach((node) => {
      const key = node.getAttribute("data-i18n");
      if (key) node.textContent = t(key);
    });
    updateBanner();
    document.getElementById("lang-en").classList.toggle("is-active", state.lang === "en");
    document.getElementById("lang-zh").classList.toggle("is-active", state.lang === "zh");
  }

  async function refreshLocalRuns(reloadDetail) {
    if (!state.localMode) return;
    const resp = await fetch("./api/runs", { cache: "no-store" });
    if (!resp.ok) return;
    const data = await resp.json();
    state.localRuns = data.runs || [];
    state.localVersionsTotal = data.canonical_versions_total || 0;
    if (!state.selectedRunId && state.localRuns.length > 0) {
      state.selectedRunId = state.localRuns[0].run_id;
      reloadDetail = true;
    }
    if (reloadDetail && state.selectedRunId) {
      const detailResp = await fetch("./api/runs/" + encodeURIComponent(state.selectedRunId), { cache: "no-store" });
      if (detailResp.ok) state.selectedRunDetail = await detailResp.json();
    }
  }

  async function refreshLibrary() {
    if (!state.localMode) return;
    const resp = await fetch("./api/library", {
      headers: { "X-PaperTrail-Local": "1" },
      cache: "no-store",
    });
    if (resp.ok) {
      const data = await resp.json();
      state.libraryPapers = data.papers || [];
      state.localVersionsTotal = data.canonical_versions_total || 0;
    }
  }

  async function refreshAgentStatus() {
    if (!state.localMode) return;
    const prevRunId = state.agentStatus ? state.agentStatus.last_run_id : null;
    const resp = await fetch("./api/agent/status", {
      headers: { "X-PaperTrail-Local": "1" },
      cache: "no-store",
    });
    if (!resp.ok) return;
    const data = await resp.json();
    state.agentStatus = data;
    state.openaiConfigured = Boolean(data.openai_configured);
    if (data.openai_model) state.openaiModel = data.openai_model;
    if (data.openai_source) state.openaiSource = data.openai_source;
    if (data.last_run_id && data.last_run_id !== prevRunId) {
      state.selectedRunId = data.last_run_id;
      await Promise.all([refreshLocalRuns(true), refreshLibrary()]);
      renderAll();
    } else {
      renderWorkspace();
    }
    syncAgentPolling();
  }

  function syncAgentPolling() {
    const active = Boolean(
      state.localMode &&
      state.agentStatus &&
      (state.agentStatus.state === "watching" || state.agentStatus.state === "processing")
    );
    if (active && !state.agentPollTimer) {
      state.agentPollTimer = setInterval(refreshAgentStatus, 2500);
    } else if (!active && state.agentPollTimer) {
      clearInterval(state.agentPollTimer);
      state.agentPollTimer = null;
    }
  }

  async function saveSessionOpenAI(ev) {
    ev.preventDefault();
    if (!state.localMode || state.busy) return;
    const keyVal = state.apiKeyDraft.trim();
    const modelVal = state.modelDraft.trim() || state.openaiModel || "gpt-4o-mini";
    if (!keyVal && !state.openaiConfigured) {
      state.actionError = "Please enter an OpenAI API key.";
      updateBanner();
      return;
    }
    state.busy = true;
    state.actionError = null;
    state.actionMessage = null;
    renderWorkspace();
    updateBanner();
    try {
      const payload = { model: modelVal };
      if (keyVal) payload.api_key = keyVal;
      const resp = await fetch("./api/settings/openai", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-PaperTrail-Local": "1" },
        body: JSON.stringify(payload),
      });
      const data = await resp.json();
      state.apiKeyDraft = "";
      if (!resp.ok) {
        state.actionError = "Settings rejected: " + (data.error || resp.status);
      } else {
        state.openaiConfigured = Boolean(data.openai_configured);
        state.openaiModel = data.openai_model || modelVal;
        state.modelDraft = state.openaiModel;
        state.openaiSource = data.openai_source || "session";
        if (state.openaiConfigured) state.extractionMode = "model_assisted";
        state.actionMessage = "OpenAI settings updated in RAM (" + state.openaiModel + ").";
      }
    } finally {
      state.busy = false;
      renderAll();
    }
  }

  async function clearSessionOpenAI() {
    if (!state.localMode || state.busy) return;
    state.busy = true;
    state.actionError = null;
    try {
      const resp = await fetch("./api/settings/openai/clear", {
        method: "POST",
        headers: { "X-PaperTrail-Local": "1" },
      });
      const data = await resp.json();
      if (resp.ok) {
        state.apiKeyDraft = "";
        state.openaiConfigured = Boolean(data.openai_configured);
        state.openaiModel = data.openai_model || "gpt-4o-mini";
        state.modelDraft = state.openaiModel;
        state.openaiSource = data.openai_source || "none";
        if (!state.openaiConfigured) state.extractionMode = "deterministic";
        state.actionMessage = "Session OpenAI key cleared from RAM.";
      }
    } finally {
      state.busy = false;
      renderAll();
    }
  }

  async function testOpenAIConnection() {
    if (!state.localMode || state.busy || state.testingKey || !state.openaiConfigured) return;
    state.testingKey = true;
    state.actionError = null;
    state.actionMessage = null;
    renderWorkspace();
    updateBanner();
    try {
      const resp = await fetch("./api/settings/openai/test", {
        method: "POST",
        headers: { "X-PaperTrail-Local": "1" },
      });
      const data = await resp.json();
      if (resp.ok && data.ok) {
        state.actionMessage = "OpenAI connection OK (HTTP " + data.status_code + " · " + (data.model || state.openaiModel) + ")";
      } else if (data.status_code) {
        state.actionError = "OpenAI connection failed: HTTP " + data.status_code + " (" + (data.code || "error") + ")";
      } else {
        state.actionError = "OpenAI connection failed: " + (data.code || resp.status);
      }
    } catch (_) {
      state.actionError = "Network or server error while testing OpenAI connection.";
    } finally {
      state.testingKey = false;
      renderAll();
    }
  }

  async function startAgent() {
    if (!state.localMode || state.busy) return;
    state.busy = true;
    state.actionError = null;
    renderWorkspace();
    try {
      const resp = await fetch("./api/agent/start", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-PaperTrail-Local": "1" },
        body: JSON.stringify({ extraction_mode: state.extractionMode, interval_seconds: state.agentInterval }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        state.actionError = "Agent error: " + (data.error || resp.status);
      } else {
        state.agentStatus = data;
        state.actionMessage = "Autonomous inbox agent started (" + state.extractionMode + ").";
        syncAgentPolling();
      }
    } finally {
      state.busy = false;
      renderAll();
    }
  }

  async function stopAgent() {
    if (!state.localMode) return;
    state.actionError = null;
    const resp = await fetch("./api/agent/stop", {
      method: "POST",
      headers: { "X-PaperTrail-Local": "1" },
    });
    if (resp.ok) {
      state.agentStatus = await resp.json();
      state.actionMessage = "Agent stopped by Kill Switch.";
      syncAgentPolling();
      await Promise.all([refreshLocalRuns(true), refreshLibrary()]);
      renderAll();
    }
  }

  async function readBrowserFiles(fileList) {
    const incoming = Array.from(fileList || []);
    if (incoming.length === 0) return;
    if (incoming.length > MAX_UPLOAD_FILES) {
      state.actionError = "Error: upload_file_limit (> " + MAX_UPLOAD_FILES + " files)";
      updateBanner();
      return;
    }
    const loaded = [];
    for (const file of incoming) {
      const text = await file.text();
      loaded.push({ name: file.name, content: text });
    }
    await stageFilesToInbox(loaded);
  }

  async function stageFilesToInbox(filesPayload) {
    if (!state.localMode || state.busy || filesPayload.length === 0) return;
    const bodyStr = JSON.stringify({
      files: filesPayload,
      extraction_mode: state.extractionMode,
      interval_seconds: state.agentInterval,
    });
    if (new TextEncoder().encode(bodyStr).length > MAX_UPLOAD_BYTES) {
      state.actionError = "Error: upload_byte_limit (> 2,000,000 bytes)";
      updateBanner();
      return;
    }
    state.busy = true;
    state.actionError = null;
    state.actionMessage = null;
    renderWorkspace();
    updateBanner();
    try {
      const resp = await fetch("./api/agent/inbox", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-PaperTrail-Local": "1" },
        body: bodyStr,
      });
      const data = await resp.json();
      if (!resp.ok) {
        state.actionError = "Inbox stage rejected: " + (data.error || resp.status);
      } else {
        state.selectedFiles = [];
        state.agentStatus = data.agent || state.agentStatus;
        syncAgentPolling();
        state.actionMessage = "Staged " + data.staged_count + " file(s) into inbox/ — Autonomous Agent is processing (" + state.extractionMode + ")...";
        setTimeout(refreshAgentStatus, 800);
      }
    } catch (_) {
      state.actionError = "Network or server error while staging files into inbox/.";
    } finally {
      state.busy = false;
      renderAll();
    }
  }

  async function submitUploadPayload(filesPayload) {
    if (!state.localMode || state.busy) return;
    const bodyStr = JSON.stringify({ files: filesPayload, extraction_mode: state.extractionMode });
    if (new TextEncoder().encode(bodyStr).length > MAX_UPLOAD_BYTES) {
      state.actionError = "Error: upload_byte_limit (> 2,000,000 bytes)";
      updateBanner();
      return;
    }
    state.busy = true;
    state.actionError = null;
    state.actionMessage = null;
    renderWorkspace();
    updateBanner();
    try {
      const resp = await fetch("./api/runs/upload", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-PaperTrail-Local": "1" },
        body: bodyStr,
      });
      const data = await resp.json();
      if (!resp.ok) {
        state.actionError = "Upload rejected: " + (data.error || resp.status);
      } else {
        state.selectedRunId = data.summary.run_id;
        state.selectedRunDetail = data;
        state.actionMessage = "Run " + data.summary.run_id.slice(0, 12) + "... finished: " + data.summary.state + " (" + data.summary.extraction_mode + ")";
        await Promise.all([refreshLocalRuns(false), refreshLibrary()]);
      }
    } catch (_) {
      state.actionError = "Network or server error while uploading.";
    } finally {
      state.busy = false;
      renderAll();
    }
  }

  async function handlePasteSubmit(ev) {
    ev.preventDefault();
    const title = state.pasteForm.title.trim();
    const body = state.pasteForm.body.trim();
    if (!title || !body) {
      state.actionError = "Title and Abstract / Notes are required.";
      updateBanner();
      return;
    }
    const record = { title: title, abstract: body };
    if (state.pasteForm.doi.trim()) record.doi = state.pasteForm.doi.trim();
    if (state.pasteForm.authors.trim()) {
      record.authors = state.pasteForm.authors.split(",").map((s) => s.trim()).filter(Boolean);
    }
    if (state.pasteForm.year.trim()) record.published_date = state.pasteForm.year.trim();
    await submitUploadPayload([{ name: "quick_paste.json", content: JSON.stringify([record]) }]);
  }

  async function triggerLocalReplay() {
    if (!state.localMode || state.busy) return;
    state.busy = true;
    state.actionError = null;
    state.actionMessage = null;
    renderWorkspace();
    updateBanner();
    try {
      const resp = await fetch("./api/runs/replay", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-PaperTrail-Local": "1" },
        body: JSON.stringify({ extraction_mode: state.extractionMode }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        state.actionError = "Replay error: " + (data.error || resp.status);
      } else {
        state.selectedRunId = data.summary.run_id;
        state.selectedRunDetail = data;
        state.actionMessage = "Demo replay finished: " + data.summary.state + " (" + data.summary.extraction_mode + ")";
        await Promise.all([refreshLocalRuns(false), refreshLibrary()]);
      }
    } finally {
      state.busy = false;
      renderAll();
    }
  }

  async function triggerLocalStop(runId) {
    if (!state.localMode || !runId || state.busy) return;
    state.busy = true;
    renderWorkspace();
    try {
      await fetch("./api/runs/" + encodeURIComponent(runId) + "/stop", {
        method: "POST",
        headers: { "X-PaperTrail-Local": "1" },
      });
      await refreshLocalRuns(true);
    } finally {
      state.busy = false;
      renderAll();
    }
  }

  async function resetLocalWorkspace() {
    if (!state.localMode || state.busy) return;
    if (!window.confirm(t("confirm_reset_workspace"))) return;
    state.busy = true;
    state.actionError = null;
    state.actionMessage = null;
    renderWorkspace();
    updateBanner();
    try {
      const resp = await fetch("./api/workspace/reset", {
        method: "POST",
        headers: { "X-PaperTrail-Local": "1" },
      });
      const data = await resp.json();
      if (!resp.ok) {
        state.actionError = "Reset rejected: " + (data.error || resp.status);
      } else {
        state.localRuns = [];
        state.selectedRunId = null;
        state.selectedRunDetail = null;
        state.libraryPapers = [];
        state.localVersionsTotal = 0;
        if (data.agent) state.agentStatus = data.agent;
        syncAgentPolling();
        state.actionMessage = state.lang === "zh" ? "已清空本機工作區資料與 inbox/。" : "Local workspace data and inbox/ cleared.";
      }
    } catch (_) {
      state.actionError = "Network or server error while resetting local workspace.";
    } finally {
      state.busy = false;
      renderAll();
    }
  }

  async function selectLocalRun(runId) {
    state.selectedRunId = runId;
    if (state.localMode && runId) {
      const resp = await fetch("./api/runs/" + encodeURIComponent(runId), { cache: "no-store" });
      if (resp.ok) state.selectedRunDetail = await resp.json();
    }
    renderWorkspace();
  }

  async function downloadReadingList() {
    if (!state.localMode) return;
    const resp = await fetch("./api/library/export", {
      headers: { "X-PaperTrail-Local": "1" },
      cache: "no-store",
    });
    if (!resp.ok) {
      state.actionError = "reading-list.md is not generated yet.";
      updateBanner();
      return;
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const link = el("a", { href: url, download: "reading-list.md" });
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  }

  function renderWorkspace() {
    const panel = document.getElementById("panel-workspace");
    clearNode(panel);

    const detChip = el("button", {
      type: "button",
      className: "mode-chip" + (state.extractionMode === "deterministic" ? " is-selected" : ""),
      textContent: t("mode_det"),
    });
    detChip.addEventListener("click", () => {
      state.extractionMode = "deterministic";
      renderWorkspace();
    });

    const aiChip = el("button", {
      type: "button",
      className: "mode-chip" + (state.extractionMode === "model_assisted" ? " is-selected" : "") + (!state.openaiConfigured ? " is-disabled" : ""),
      disabled: !state.openaiConfigured,
      textContent: t("mode_ai") + " (" + state.openaiModel + ")",
    });
    aiChip.addEventListener("click", () => {
      if (state.openaiConfigured) {
        state.extractionMode = "model_assisted";
        renderWorkspace();
      }
    });

    const ag = state.agentStatus || { state: "idle", inbox_dir: "inbox", cycles: 0, files_processed: 0, last_run_id: null };
    const agentRunning = ag.state === "watching" || ag.state === "processing";

    const startAgentBtn = el("button", {
      type: "button",
      className: "btn btn-primary",
      disabled: !state.localMode || agentRunning || state.busy,
      textContent: t("btn_agent_start"),
    });
    startAgentBtn.addEventListener("click", startAgent);

    const stopAgentBtn = el("button", {
      type: "button",
      className: "btn btn-danger",
      disabled: !state.localMode || !agentRunning,
      textContent: t("btn_agent_stop"),
    });
    stopAgentBtn.addEventListener("click", stopAgent);

    const intervalSel = el("select", { className: "run-select", style: "min-width:95px" }, [3, 5, 10].map((sec) => {
      const opt = el("option", { value: String(sec), textContent: sec + "s" });
      if (state.agentInterval === sec) opt.selected = true;
      return opt;
    }));
    intervalSel.addEventListener("change", (ev) => { state.agentInterval = Number(ev.target.value) || 3; });

    const keyStatusText = state.openaiSource === "session"
      ? t("key_status_session")
      : (state.openaiSource === "env" ? t("key_status_env") : t("key_status_none"));

    const keyInput = el("input", {
      type: "password",
      className: "text-input key-input",
      autocomplete: "off",
      spellcheck: "false",
      value: state.apiKeyDraft,
      placeholder: "sk-...",
      disabled: !state.localMode || state.busy,
    });
    keyInput.addEventListener("input", (ev) => { state.apiKeyDraft = ev.target.value; });

    const modelOptions = ["gpt-4o-mini", "gpt-4.1-mini", "gpt-4o"];
    if (state.modelDraft && !modelOptions.includes(state.modelDraft)) modelOptions.unshift(state.modelDraft);
    const modelSel = el("select", { className: "run-select", style: "min-width:140px", disabled: !state.localMode || state.busy }, modelOptions.map((m) => {
      const opt = el("option", { value: m, textContent: m });
      if (m === state.modelDraft) opt.selected = true;
      return opt;
    }));
    modelSel.addEventListener("change", (ev) => { state.modelDraft = ev.target.value; });

    const saveKeyBtn = el("button", {
      type: "submit",
      className: "btn btn-primary",
      disabled: !state.localMode || state.busy || state.testingKey,
      textContent: t("btn_save_key"),
    });
    const testKeyBtn = el("button", {
      type: "button",
      className: "btn",
      disabled: !state.localMode || state.busy || state.testingKey || !state.openaiConfigured,
      textContent: state.testingKey ? t("btn_testing") : t("btn_test_key"),
    });
    testKeyBtn.addEventListener("click", testOpenAIConnection);
    const clearKeyBtn = el("button", {
      type: "button",
      className: "btn",
      disabled: !state.localMode || state.busy || state.testingKey || state.openaiSource !== "session",
      textContent: t("btn_clear_key"),
    });
    clearKeyBtn.addEventListener("click", clearSessionOpenAI);

    const keyBar = el("form", { className: "key-bar" }, [
      el("label", { className: "kv-key", textContent: t("lbl_api_key") }),
      keyInput,
      modelSel,
      saveKeyBtn,
      testKeyBtn,
      clearKeyBtn,
      el("span", { className: state.openaiConfigured ? "pill pill-ok" : "pill pill-neutral", textContent: keyStatusText }),
    ]);
    keyBar.addEventListener("submit", saveSessionOpenAI);

    panel.appendChild(el("div", { className: "agent-banner" }, [
      el("div", { className: "card-head" }, [
        el("h2", { className: "card-title", textContent: t("agent_card_title") }),
        el("span", { className: statePillClass(ag.state), textContent: agentStateLabel(ag.state, ag.files_processed) }),
      ]),
      el("p", { className: "muted", style: "margin-top:0", textContent: t("agent_desc") }),
      el("div", { className: "step-bar" }, [
        el("span", { className: "step-pill", textContent: t("step_1") }),
        el("span", { className: "step-pill", textContent: t("step_2") }),
        el("span", { className: "step-pill", textContent: t("step_3") }),
      ]),
      keyBar,
      el("div", { className: "mode-selector" }, [
        el("span", { className: "kv-key", textContent: t("lbl_mode") }),
        detChip,
        aiChip,
      ]),
      !state.openaiConfigured ? el("p", { className: "muted", style: "margin-top:0", textContent: t("ai_key_hint") }) : null,
      el("div", { className: "controls-bar", style: "margin-bottom:0" }, [
        startAgentBtn,
        stopAgentBtn,
        el("label", { className: "kv-key", textContent: t("lbl_interval") }),
        intervalSel,
      ]),
    ]));

    const fileInput = el("input", {
      type: "file",
      className: "file-input-hidden",
      multiple: "multiple",
      accept: ".json,.html,.htm,.md,.txt",
    });
    fileInput.addEventListener("change", (ev) => {
      const files = ev.target.files;
      readBrowserFiles(files);
      ev.target.value = "";
    });

    const dropzone = el("div", { className: "dropzone", tabindex: "0", role: "button" }, [
      el("p", { style: "margin:0 0 8px;font-weight:600", textContent: t("dropzone_hint") }),
      el("button", {
        type: "button",
        className: "btn btn-primary",
        disabled: !state.localMode || state.busy,
        textContent: state.busy ? t("btn_running") : t("btn_select_files"),
      }),
    ]);
    dropzone.addEventListener("click", () => { if (state.localMode && !state.busy) fileInput.click(); });
    dropzone.addEventListener("keydown", (ev) => {
      if ((ev.key === "Enter" || ev.key === " ") && state.localMode && !state.busy) {
        ev.preventDefault();
        fileInput.click();
      }
    });
    dropzone.addEventListener("dragover", (ev) => {
      ev.preventDefault();
      dropzone.classList.add("is-dragover");
    });
    dropzone.addEventListener("dragleave", () => dropzone.classList.remove("is-dragover"));
    dropzone.addEventListener("drop", (ev) => {
      ev.preventDefault();
      dropzone.classList.remove("is-dragover");
      if (state.localMode && !state.busy && ev.dataTransfer) {
        readBrowserFiles(ev.dataTransfer.files);
      }
    });

    const replayBtn = el("button", {
      type: "button",
      className: "btn",
      disabled: !state.localMode || state.busy,
      textContent: t("btn_run_replay"),
    });
    replayBtn.addEventListener("click", triggerLocalReplay);

    const uploadCard = el("div", { className: "card" }, [
      el("div", { className: "card-head" }, [
        el("h2", { className: "card-title", textContent: t("upload_card_title") }),
      ]),
      fileInput,
      dropzone,
      el("div", { className: "controls-bar" }, [replayBtn]),
    ]);

    const titleIn = el("input", { className: "text-input", value: state.pasteForm.title, placeholder: "Paper title" });
    titleIn.addEventListener("input", (ev) => { state.pasteForm.title = ev.target.value; });
    const doiIn = el("input", { className: "text-input", value: state.pasteForm.doi, placeholder: "10.1234/example" });
    doiIn.addEventListener("input", (ev) => { state.pasteForm.doi = ev.target.value; });
    const authIn = el("input", { className: "text-input", value: state.pasteForm.authors, placeholder: "Author One, Author Two" });
    authIn.addEventListener("input", (ev) => { state.pasteForm.authors = ev.target.value; });
    const yearIn = el("input", { className: "text-input", value: state.pasteForm.year, placeholder: "2026" });
    yearIn.addEventListener("input", (ev) => { state.pasteForm.year = ev.target.value; });
    const bodyIn = el("textarea", {
      className: "text-area",
      placeholder: "Paste any paper abstract or notes here...",
    });
    bodyIn.value = state.pasteForm.body;
    bodyIn.addEventListener("input", (ev) => { state.pasteForm.body = ev.target.value; });

    const pasteBtn = el("button", {
      type: "submit",
      className: "btn btn-primary",
      disabled: !state.localMode || state.busy,
      textContent: state.busy ? t("btn_running") : t("btn_extract_paste"),
    });
    const pasteFormEl = el("form", null, [
      el("div", { className: "form-grid" }, [
        el("div", { className: "field-wrap" }, [el("label", { className: "field-label", textContent: t("lbl_title") }), titleIn]),
        el("div", { className: "field-wrap" }, [el("label", { className: "field-label", textContent: t("lbl_doi") }), doiIn]),
        el("div", { className: "field-wrap" }, [el("label", { className: "field-label", textContent: t("lbl_authors") }), authIn]),
        el("div", { className: "field-wrap" }, [el("label", { className: "field-label", textContent: t("lbl_year") }), yearIn]),
      ]),
      el("div", { className: "field-wrap" }, [el("label", { className: "field-label", textContent: t("lbl_body") }), bodyIn]),
      el("p", { className: "muted", textContent: t("paste_tip") }),
      el("div", { className: "controls-bar" }, [pasteBtn]),
    ]);
    pasteFormEl.addEventListener("submit", handlePasteSubmit);

    const pasteCard = el("div", { className: "card" }, [
      el("div", { className: "card-head" }, [
        el("h2", { className: "card-title", textContent: t("paste_card_title") }),
      ]),
      pasteFormEl,
    ]);

    panel.appendChild(el("div", { className: "grid-2" }, [uploadCard, pasteCard]));

    const activeDetail = (state.selectedRunDetail && state.selectedRunDetail.summary && state.selectedRunDetail.summary.run_id === state.selectedRunId)
      ? state.selectedRunDetail
      : null;
    const isRunActive = Boolean(activeDetail && activeDetail.summary && activeDetail.summary.incomplete);

    const stopBtn = el("button", {
      type: "button",
      className: "btn btn-danger",
      disabled: !state.localMode || !isRunActive || state.busy,
      textContent: t("btn_stop"),
    });
    stopBtn.addEventListener("click", () => {
      if (activeDetail && activeDetail.summary) triggerLocalStop(activeDetail.summary.run_id);
    });

    const refreshBtn = el("button", {
      type: "button",
      className: "btn",
      disabled: !state.localMode || state.busy,
      textContent: t("btn_refresh"),
    });
    refreshBtn.addEventListener("click", async () => {
      await Promise.all([refreshLocalRuns(true), refreshLibrary(), refreshAgentStatus()]);
      renderAll();
    });

    const openLibBtn = el("button", {
      type: "button",
      className: "btn btn-primary",
      disabled: state.libraryPapers.length === 0,
      textContent: t("btn_open_library") + " (" + state.libraryPapers.length + ")",
    });
    openLibBtn.addEventListener("click", () => switchTab("library"));

    const resetBtn = el("button", {
      type: "button",
      className: "btn btn-danger",
      disabled: !state.localMode || state.busy,
      textContent: t("btn_reset_workspace"),
    });
    resetBtn.addEventListener("click", resetLocalWorkspace);

    const runControls = [openLibBtn, refreshBtn, resetBtn];
    if (isRunActive) runControls.push(stopBtn);
    if (state.localRuns.length > 0) {
      const sel = el("select", { className: "run-select" });
      for (const item of state.localRuns) {
        const tsLabel = formatShortTime(item.started_at);
        const total = runTotalCount(item.counts);
        const unitLabel = state.lang === "zh" ? (" · " + total + " 筆") : (" · " + total + " items");
        const opt = el("option", {
          value: item.run_id,
          textContent: (tsLabel ? tsLabel + " · " : "") + modeLabel(item.extraction_mode) + unitLabel,
        });
        if (item.run_id === state.selectedRunId) opt.selected = true;
        sel.appendChild(opt);
      }
      sel.addEventListener("change", (ev) => selectLocalRun(ev.target.value));
      runControls.push(el("label", { className: "kv-key", textContent: t("select_run_label") }), sel);
    }

    const runsCardChildren = [
      el("div", { className: "card-head" }, [
        el("h2", { className: "card-title", textContent: t("runs_card_title") }),
        el("span", { className: "pill pill-accent", textContent: state.localVersionsTotal + t("papers_saved_unit") }),
      ]),
      el("div", { className: "controls-bar" }, runControls),
    ];

    if (!activeDetail) {
      runsCardChildren.push(el("p", { className: "muted", textContent: t("no_runs_local") }));
    } else {
      const s = activeDetail.summary;
      const c = s.counts || {};
      const savedCnt = Number(c.added || 0) + Number(c.updated || 0) + Number(c.partial || 0);
      const reviewCnt = Number(c.needs_review || 0);
      const dupCnt = Number(c.duplicate || 0);
      const failCnt = Number(c.failed || 0);

      runsCardChildren.push(el("div", { className: "summary-strip" }, [
        el("div", { className: "summary-stat" + (savedCnt > 0 ? " stat-ok" : "") }, [
          el("div", { className: "summary-stat-val", textContent: String(savedCnt) }),
          el("div", { className: "summary-stat-lbl", textContent: t("stat_saved") }),
        ]),
        el("div", { className: "summary-stat" + (reviewCnt > 0 ? " stat-warn" : "") }, [
          el("div", { className: "summary-stat-val", textContent: String(reviewCnt) }),
          el("div", { className: "summary-stat-lbl", textContent: t("stat_review") }),
        ]),
        el("div", { className: "summary-stat" }, [
          el("div", { className: "summary-stat-val", textContent: String(dupCnt) }),
          el("div", { className: "summary-stat-lbl", textContent: t("stat_dup") }),
        ]),
        el("div", { className: "summary-stat" + (failCnt > 0 ? " stat-err" : "") }, [
          el("div", { className: "summary-stat-val", textContent: String(failCnt) }),
          el("div", { className: "summary-stat-lbl", textContent: t("stat_failed") }),
        ]),
      ]));

      runsCardChildren.push(el("div", { className: "table-wrap", style: "margin-bottom:14px" }, [
        el("table", null, [
          el("thead", null, [
            el("tr", null, [
              el("th", { textContent: t("col_item_num") }),
              el("th", { textContent: t("col_result") }),
              el("th", { textContent: t("col_explanation") }),
            ]),
          ]),
          el("tbody", null, (activeDetail.outcomes || []).map((o, idx) =>
            el("tr", null, [
              el("td", { className: "mono", textContent: "#" + (idx + 1) }),
              el("td", null, [el("span", { className: statePillClass(o.state), textContent: outcomeStateLabel(o.state) })]),
              el("td", { textContent: outcomeExplanation(o) }),
            ])
          )),
        ]),
      ]));

      runsCardChildren.push(el("details", { className: "tech-details" }, [
        el("summary", { textContent: t("tech_details_label") }),
        el("div", { className: "kv-list", style: "margin:12px 0" }, [
          el("div", { className: "kv-key", textContent: "Inbox Agent" }),
          el("div", { className: "mono", textContent: "state=" + ag.state + " · inbox=" + ag.inbox_dir + " · cycles=" + ag.cycles + " · files=" + ag.files_processed }),
          el("div", { className: "kv-key", textContent: "Run ID" }),
          el("div", { className: "mono", textContent: s.run_id }),
          el("div", { className: "kv-key", textContent: "State / Modes" }),
          el("div", null, [
            el("span", { className: statePillClass(s.state), textContent: s.state }),
            " ",
            el("span", { className: "mono", textContent: s.acquisition_mode + " / " + s.extraction_mode }),
          ]),
          el("div", { className: "kv-key", textContent: "Outcome Counts" }),
          el("div", { className: "mono", textContent: JSON.stringify(s.counts) }),
        ]),
        el("div", { className: "table-wrap", style: "margin-bottom:12px" }, [
          el("table", null, [
            el("thead", null, [
              el("tr", null, [
                el("th", { textContent: t("col_record") }),
                el("th", { textContent: t("col_state") }),
                el("th", { textContent: t("col_reason") }),
                el("th", { textContent: t("col_identity") }),
              ]),
            ]),
            el("tbody", null, (activeDetail.outcomes || []).map((o) =>
              el("tr", null, [
                el("td", { className: "mono", textContent: o.record_id }),
                el("td", null, [el("span", { className: statePillClass(o.state), textContent: o.state })]),
                el("td", { className: "mono", textContent: o.reason_code }),
                el("td", { className: "mono", textContent: o.identity_state ? (o.identity_state + " (" + o.identity_reason_code + ")") : "-" }),
              ])
            )),
          ]),
        ]),
        el("ul", { className: "timeline" }, (activeDetail.events || []).map((ev) =>
          el("li", { className: "timeline-item" }, [
            el("div", null, [
              el("span", { className: "pill pill-accent", textContent: "#" + ev.sequence }),
              " ",
              el("span", { className: "mono", textContent: ev.code }),
            ]),
            el("div", { className: "mono muted", textContent: JSON.stringify(ev.metrics) + (ev.timestamp ? " · " + ev.timestamp : "") }),
          ])
        )),
      ]));
    }

    panel.appendChild(el("div", { className: "card" }, runsCardChildren));
  }

  function renderLibrary() {
    const panel = document.getElementById("panel-library");
    clearNode(panel);

    const searchIn = el("input", {
      className: "text-input",
      style: "max-width:320px",
      value: state.libraryFilter,
      placeholder: t("library_search_ph"),
    });
    searchIn.addEventListener("input", (ev) => {
      state.libraryFilter = ev.target.value;
      renderLibraryListOnly();
    });

    const matrixBtn = el("button", {
      type: "button",
      className: "mode-chip" + (state.libraryView === "matrix" ? " is-selected" : ""),
      textContent: t("btn_view_matrix"),
    });
    matrixBtn.addEventListener("click", () => {
      state.libraryView = "matrix";
      renderLibrary();
    });

    const cardsBtn = el("button", {
      type: "button",
      className: "mode-chip" + (state.libraryView === "cards" ? " is-selected" : ""),
      textContent: t("btn_view_cards"),
    });
    cardsBtn.addEventListener("click", () => {
      state.libraryView = "cards";
      renderLibrary();
    });

    const refreshBtn = el("button", {
      type: "button",
      className: "btn",
      disabled: !state.localMode,
      textContent: t("btn_refresh"),
    });
    refreshBtn.addEventListener("click", async () => {
      await refreshLibrary();
      renderLibrary();
    });

    const exportBtn = el("button", {
      type: "button",
      className: "btn btn-primary",
      disabled: !state.localMode || state.libraryPapers.length === 0,
      textContent: t("btn_export_md"),
    });
    exportBtn.addEventListener("click", downloadReadingList);

    panel.appendChild(el("div", { className: "card" }, [
      el("div", { className: "card-head" }, [
        el("h2", { className: "card-title", textContent: t("library_title") }),
        el("span", { className: "mono muted", textContent: state.libraryPapers.length + " papers" }),
      ]),
      el("div", { className: "controls-bar" }, [searchIn, matrixBtn, cardsBtn, refreshBtn, exportBtn]),
    ]));

    panel.appendChild(el("p", { className: "muted", textContent: t("quote_check_note") }));
    const listHost = el("div", { id: "library-list-host" });
    panel.appendChild(listHost);
    renderLibraryListOnly();
  }

  function renderLibraryListOnly() {
    const host = document.getElementById("library-list-host");
    if (!host) return;
    clearNode(host);

    if (!state.localMode) {
      host.appendChild(el("div", { className: "card" }, [
        el("p", { className: "muted", textContent: t("library_offline") }),
      ]));
      return;
    }

    const q = state.libraryFilter.trim().toLowerCase();
    const papers = state.libraryPapers.filter((p) => {
      if (!q) return true;
      return (
        String(p.title || "").toLowerCase().includes(q) ||
        String(p.doi || "").toLowerCase().includes(q) ||
        String(p.source_id || "").toLowerCase().includes(q)
      );
    });

    if (papers.length === 0) {
      host.appendChild(el("div", { className: "card" }, [
        el("p", { className: "muted", textContent: t("library_empty") }),
      ]));
      return;
    }

    if (state.libraryView === "matrix") {
      const zh = state.lang === "zh";
      const matrixRows = papers.map((p) => {
        const cells = [
          el("td", { className: "matrix-cell" }, [
            el("strong", { textContent: shortQuote(p.title, 70) }),
            el("div", { className: "mono muted", style: "margin-top:4px", textContent: p.source_id + (p.doi ? " · " + p.doi : "") }),
            el("div", { style: "margin-top:4px;display:flex;gap:4px;flex-wrap:wrap" }, [
              el("span", { className: "pill pill-accent", title: p.extraction_mode, textContent: modeLabel(p.extraction_mode) }),
              p.fallback_reason ? el("span", { className: "pill pill-warn", title: p.fallback_reason, textContent: fallbackLabel(p.fallback_reason) }) : null,
            ]),
          ]),
        ];
        for (const fname of FIELDS) {
          const fe = p.fields[fname];
          const spans = fe.spans || [];
          if (fe.state === "supported" && spans.length > 0) {
            const sp = spans[0];
            cells.push(el("td", { className: "matrix-cell" }, [
              el("span", {
                className: "pill pill-ok",
                title: sp.locator + " [" + sp.start + ":" + sp.end + "]",
                textContent: zh ? "引文已核對" : "Quote matched",
              }),
              el("p", { className: "matrix-quote", title: sp.quote, textContent: shortQuote(sp.quote, 130) }),
            ]));
          } else {
            cells.push(el("td", { className: "matrix-cell" }, [
              el("span", { className: "cell-empty", textContent: zh ? "— 未抽出佐證" : "— No quote extracted" }),
            ]));
          }
        }
        return el("tr", null, cells);
      });

      host.appendChild(el("div", { className: "card" }, [
        el("div", { className: "table-wrap" }, [
          el("table", null, [
            el("thead", null, [
              el("tr", null, [
                el("th", { textContent: zh ? "論文" : "Paper" }),
                ...FIELDS.map((fname) => el("th", { textContent: fieldLabel(fname) })),
              ]),
            ]),
            el("tbody", null, matrixRows),
          ]),
        ]),
      ]));
      return;
    }

    const zhCards = state.lang === "zh";
    for (const p of papers) {
      const metaParts = [
        p.source_id + " (" + p.source_version + ")",
        p.doi ? "DOI: " + p.doi : null,
        p.published_date ? (zhCards ? "日期: " : "Date: ") + p.published_date : null,
        p.authors && p.authors.length ? (zhCards ? "作者: " : "Authors: ") + p.authors.join(", ") : null,
      ].filter(Boolean);

      const cardChildren = [
        el("div", { className: "card-head" }, [
          el("h3", { className: "card-title", textContent: p.title }),
          el("div", { style: "display:flex;gap:6px;flex-wrap:wrap" }, [
            el("span", { className: "pill pill-warn", title: p.availability, textContent: availabilityLabel(p.availability) }),
            el("span", { className: "pill pill-accent", title: p.extraction_mode + " / " + p.extraction_version, textContent: modeLabel(p.extraction_mode) }),
            p.fallback_reason ? el("span", { className: "pill pill-warn", title: p.fallback_reason, textContent: fallbackLabel(p.fallback_reason) }) : null,
          ]),
        ]),
        el("p", { className: "mono muted", textContent: metaParts.join(" · ") }),
      ];

      if (isSafeHttpsUrl(p.source_url)) {
        cardChildren.push(el("p", { className: "mono", style: "margin-top:0" }, [
          el("a", { href: p.source_url, target: "_blank", rel: "noopener noreferrer", textContent: p.source_url }),
        ]));
      }

      if (p.abstract) {
        cardChildren.push(el("div", { className: "paper-field" }, [
          el("strong", { textContent: t("lbl_abstract") }),
          el("div", { className: "abstract-box", textContent: p.abstract }),
        ]));
      }

      for (const fname of FIELDS) {
        const fe = p.fields[fname];
        const isSup = fe.state === "supported";
        const pillTitle = fe.reason ? (fe.state + " (" + fe.reason + ")") : fe.state;
        const block = el("div", { className: "paper-field" }, [
          el("div", { style: "display:flex;align-items:center;gap:8px;flex-wrap:wrap" }, [
            el("strong", { textContent: fieldLabel(fname) }),
            el("span", {
              className: isSup ? "pill pill-ok" : "pill pill-neutral",
              title: pillTitle,
              textContent: isSup ? (zhCards ? "引文已核對" : "Quote matched") : (zhCards ? "未抽出佐證" : "No quote extracted"),
            }),
          ]),
        ]);
        for (const sp of fe.spans || []) {
          block.appendChild(el("blockquote", { className: "quote-box", textContent: sp.quote }));
          block.appendChild(el("div", {
            className: "mono muted",
            textContent: "Locator: " + sp.locator + " [" + sp.start + ":" + sp.end + "] · " + shortHash(sp.document_digest),
          }));
        }
        cardChildren.push(block);
      }

      host.appendChild(el("div", { className: "card" }, cardChildren));
    }
  }

  function switchTab(tabName) {
    state.activeTab = tabName;
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      const active = btn.getAttribute("data-tab") === tabName;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    ["workspace", "library"].forEach((name) => {
      const panel = document.getElementById("panel-" + name);
      if (panel) panel.classList.toggle("is-hidden", name !== tabName);
    });
  }

  function renderAll() {
    updateStaticTranslations();
    renderWorkspace();
    renderLibrary();
  }

  async function init() {
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.getAttribute("data-tab")));
    });
    document.getElementById("lang-en").addEventListener("click", () => {
      state.lang = "en";
      localStorage.setItem("papertrail_lang", "en");
      renderAll();
    });
    document.getElementById("lang-zh").addEventListener("click", () => {
      state.lang = "zh";
      localStorage.setItem("papertrail_lang", "zh");
      renderAll();
    });

    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 1200);
      const healthResp = await fetch("./api/health", { signal: ctrl.signal, cache: "no-store" });
      clearTimeout(timer);
      if (healthResp.ok) {
        const health = await healthResp.json();
        if (health && health.mode === "local_interactive") {
          state.localMode = true;
          state.openaiConfigured = Boolean(health.openai_configured);
          if (health.openai_model) {
            state.openaiModel = health.openai_model;
            state.modelDraft = health.openai_model;
          }
          if (health.openai_source) state.openaiSource = health.openai_source;
          await Promise.all([refreshLocalRuns(true), refreshLibrary(), refreshAgentStatus()]);
        }
      }
    } catch (_) {
      state.localMode = false;
    }

    renderAll();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
