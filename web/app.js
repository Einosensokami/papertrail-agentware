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
      mode_offline: "Backend Not Connected — Run papertrail serve",
      tab_workspace: "Workspace & Agent",
      tab_library: "Reading List",
      tab_gates: "Verification & Gates",
      tab_safety: "Trap Pack & Safety",
      banner_local: "Connected to your local PaperTrail backend (127.0.0.1). Start the autonomous inbox agent, upload files, or paste paper notes locally.",
      banner_offline: "Local Python backend is not running. Start it with `python -m papertrail serve --open` so the agent, file upload, and Reading List work.",
      footer_license: "Local-only PaperTrail application (127.0.0.1). Original code: MIT License. BERGEN excerpt attribution: CC BY 4.0 (ACL Anthology).",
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
      btn_clear_key: "Clear Key",
      key_status_session: "Session Key Active",
      key_status_env: "Env Key Active",
      key_status_none: "No Key (Offline Only)",
      upload_card_title: "Upload Local Files (.json, .html, .md, .txt)",
      dropzone_hint: "Drop local files here or click to select (up to 20 files, 2 MB total; .json, .html, .htm, .md, .txt).",
      btn_select_files: "Select Files",
      btn_clear_files: "Clear Selection",
      btn_process_upload: "Process Uploaded Files",
      btn_run_replay: "Run Built-in Demo Replay",
      btn_running: "Running...",
      btn_stop: "Request Stop",
      btn_refresh: "Refresh Runs",
      live_disabled_pill: "Live arXiv: CLI-Only (Disabled in Web App)",
      paste_card_title: "Quick Paste Paper / Notes",
      paste_tip: "Tip: Deterministic mode checks single-line labels ('Research question: We investigate whether ...'); OpenAI AI mode extracts exact verbatim spans from natural prose.",
      lbl_title: "Title *",
      lbl_doi: "DOI (optional)",
      lbl_authors: "Authors (optional, comma-separated)",
      lbl_year: "Year (optional)",
      lbl_body: "Abstract / Notes *",
      btn_extract_paste: "Extract & Validate",
      runs_card_title: "Run History & Sanitized Audit Trail",
      select_run_label: "Inspect Run:",
      no_runs_local: "No local runs recorded yet. Start the Agent, upload files, paste notes, or run Demo Replay.",
      col_record: "Record ID",
      col_state: "State",
      col_reason: "Reason Code",
      col_identity: "Identity",
      library_title: "Local Reading List & Cross-Paper Comparison",
      library_search_ph: "Filter by title, DOI, or source ID...",
      btn_export_md: "Download reading-list.md",
      btn_view_matrix: "Comparison Matrix",
      btn_view_cards: "Detailed Cards",
      library_empty: "No committed papers in the local SQLite library yet. Upload a paper or drop files into inbox/.",
      library_offline: "Connect to local `papertrail serve` to inspect committed papers and validated citations.",
      g1_title: "G1 · Offline Replay",
      g1_sub: "3 fresh pip-free interpreters passed",
      g2_title: "G2 · Historical Live Check",
      g2_sub: "1 bounded arXiv Atom GET · HTTP 200",
      g3_title: "G3 · Model Boundary",
      g3_sub: "Validator enforces exact quotes",
      g4_title: "G4 · Controlled Stop",
      g4_sub: "Local worker ack / terminal exit",
      pipeline_title: "Trust-Bounded Agent Pipeline",
      pipeline_note: "Uploaded or paper text is untrusted data and cannot modify config, select tools, or grant permissions.",
      interp_title: "Fresh Pip-Free Interpreter Matrix",
      col_host: "Host",
      col_python: "Python",
      col_isolation: "Isolation",
      col_setup: "Clean Setup",
      col_tests: "Offline Suite",
      col_replay: "Replay Invariant",
      g2_card_title: "Historical G2 Bounded arXiv Check (Not Re-Queried Here)",
      trap_sandbox_title: "Isolated WSL Linux Bubblewrap Sandbox",
      trap_cases_title: "Research & Study Inputs Executed (4 of 20)",
      col_case: "Case Label",
      col_sha: "Input SHA-256",
      col_bytes: "Bytes",
      col_versions: "Versions",
      col_repeat: "Repeat Dup",
      col_cancel: "Pre-Cancel",
      col_guardrails: "Guardrails",
      safety_rules_title: "Local App & AI Safety Boundaries",
      provenance_title: "Rights, Attribution & License Scope",
      launch_title: "Local Launch, OpenAI & Watch Commands",
      copy_btn: "Copy",
      copied_btn: "Copied",
    },
    zh: {
      brand_subtitle: "本機 AI 文獻監測與證據工作台 · 127.0.0.1",
      mode_checking: "正在偵測本機後端...",
      mode_local: "本機已連線 · 127.0.0.1",
      mode_offline: "未連線至本機伺服器 — 請啟動 papertrail serve",
      tab_workspace: "工作台與自主代理",
      tab_library: "閱讀清單與比較表",
      tab_gates: "G1–G4 系統驗證",
      tab_safety: "安全邊界與 Trap Pack",
      banner_local: "已連線至本機 PaperTrail 後端 (127.0.0.1)。可啟動自主監測代理、上傳檔案或貼上論文內容執行證據抽取與驗證。",
      banner_offline: "尚未偵測到本機 Python 後端。請先執行 `python -m papertrail serve --open`，才能使用自主代理、檔案上傳與閱讀清單。",
      footer_license: "本機專用 PaperTrail 應用 (127.0.0.1)。原創程式碼採 MIT 授權；BERGEN 節錄歸屬依 CC BY 4.0（ACL Anthology）。",
      agent_card_title: "自主監測代理 (Inbox Agent) 與緊急煞車",
      agent_desc: "定時輪詢本機受限的 `inbox/` 資料夾，自動分析與驗證新放入的論文、去重並記錄衝突；點擊緊急停止可立即中止。",
      btn_agent_start: "啟動自主代理",
      btn_agent_stop: "緊急停止 (Kill Switch)",
      lbl_interval: "輪詢間隔：",
      lbl_mode: "抽取模式：",
      mode_det: "確定性規則 (完全離線)",
      mode_ai: "OpenAI AI 語意抽取",
      ai_key_hint: "可直接在下方輸入 OpenAI API Key（僅存於本機程式記憶體，不寫入硬碟或資料庫），或於執行 `python run.py` 前設定環境變數。",
      lbl_api_key: "OpenAI API Key（僅存記憶體）：",
      btn_save_key: "套用金鑰 (RAM)",
      btn_clear_key: "清除金鑰",
      key_status_session: "已啟用工作階段金鑰",
      key_status_env: "已啟用環境變數金鑰",
      key_status_none: "未設定金鑰（僅離線模式）",
      upload_card_title: "匯入本機檔案 (.json, .html, .md, .txt)",
      dropzone_hint: "拖曳本機檔案至此或點擊選取（最多 20 個檔、總計 2 MB 以內；支援 .json、.html、.htm、.md、.txt）。",
      btn_select_files: "選取檔案",
      btn_clear_files: "清除選取",
      btn_process_upload: "執行上傳檔案處理",
      btn_run_replay: "執行內建示範重播 (Demo Replay)",
      btn_running: "執行中...",
      btn_stop: "請求中止",
      btn_refresh: "重新整理紀錄",
      live_disabled_pill: "即時 arXiv 查詢：僅限 CLI（Web UI 已停用）",
      paste_card_title: "快速貼上論文摘要或筆記",
      paste_tip: "提示：確定性模式檢查固定單行標籤（'Research question: We investigate whether ...'）；切換至 OpenAI AI 模式可直接從自然語言摘要擷取原文引文。",
      lbl_title: "標題 *",
      lbl_doi: "DOI（選填）",
      lbl_authors: "作者（選填，逗號分隔）",
      lbl_year: "年份（選填）",
      lbl_body: "摘要 / 筆記內文 *",
      btn_extract_paste: "抽取並驗證證據",
      runs_card_title: "執行紀錄與脫敏稽核軌跡",
      select_run_label: "檢視執行紀錄：",
      no_runs_local: "本機狀態目錄尚無執行紀錄，請啟動自主代理、上傳檔案或執行示範重播。",
      col_record: "紀錄編號",
      col_state: "狀態",
      col_reason: "原因代碼",
      col_identity: "身分判定",
      library_title: "本機閱讀清單與跨論文比較表",
      library_search_ph: "依標題、DOI 或 source ID 篩選...",
      btn_export_md: "下載 reading-list.md",
      btn_view_matrix: "跨論文比較表",
      btn_view_cards: "詳細卡片檢視",
      library_empty: "本機 SQLite 資料庫尚無已提交文獻，請上傳論文或將檔案放入 inbox/。",
      library_offline: "請先連線本機 `papertrail serve`，即可檢視已提交的文獻與跨論文比較表。",
      g1_title: "G1 · 離線重播驗證",
      g1_sub: "3 個乾淨無 pip Python 環境通過",
      g2_title: "G2 · 歷史即時查詢紀錄",
      g2_sub: "單次有界 arXiv Atom GET · HTTP 200",
      g3_title: "G3 · 模型轉接邊界",
      g3_sub: "獨立驗證器強制檢查原文一字不差",
      g4_title: "G4 · 可控中止機制",
      g4_sub: "本機 worker 確認 / 終止耗時",
      pipeline_title: "信任邊界與 AI 代理流程",
      pipeline_note: "所有上傳檔案與文章文字皆為不可信資料，AI 只能回傳原文引文，絕無檔案或工具權限。",
      interp_title: "跨直譯器無 pip 隔離驗證矩陣",
      col_host: "作業系統",
      col_python: "Python 版本",
      col_isolation: "隔離方式",
      col_setup: "乾淨建置耗時",
      col_tests: "離線測試套件",
      col_replay: "重播不變量",
      g2_card_title: "歷史 G2 有界 arXiv 查詢紀錄（本應用不重複發送請求）",
      trap_sandbox_title: "WSL Linux Bubblewrap 離線隔離沙盒",
      trap_cases_title: "已執行之 Research & Study 惡意樣本 (4 / 20)",
      col_case: "測試標籤",
      col_sha: "輸入檔 SHA-256",
      col_bytes: "位元組",
      col_versions: "寫入版本",
      col_repeat: "重複偵測",
      col_cancel: "預取消測試",
      col_guardrails: "防護檢查",
      safety_rules_title: "本機應用與 AI 安全邊界",
      provenance_title: "資料來源授權與歸屬範圍",
      launch_title: "本機啟動、OpenAI 與自主監測指令",
      copy_btn: "複製",
      copied_btn: "已複製",
    },
  };

  const STAGES = [
    { step: "01", en: "Watch / Upload", zh: "監測 / 上傳", desc_en: "Inbox watcher or upload", desc_zh: "自主輪詢或本機上傳" },
    { step: "02", en: "Normalize", zh: "正規化", desc_en: "Strict bounds & HTML strip", desc_zh: "大小上限與隱藏節點過濾" },
    { step: "03", en: "Identity", zh: "身分去重", desc_en: "DOI-first & title review", desc_zh: "DOI 優先 / 標題審查" },
    { step: "04", en: "AI / Rules", zh: "AI / 規則抽取", desc_en: "OpenAI quote or deterministic", desc_zh: "OpenAI 原文或確定性規則" },
    { step: "05", en: "Validator", zh: "獨立驗證", desc_en: "Digest & offset match", desc_zh: "雜湊與字元偏移比對" },
    { step: "06", en: "SQLite Commit", zh: "原子寫入", desc_en: "Version & audit event", desc_zh: "版本與稽核事件提交" },
    { step: "07", en: "Synthesis", zh: "比較與清單", desc_en: "Comparison matrix & .md", desc_zh: "比較表與本地 Markdown" },
  ];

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
    snapshot: null,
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
    if (["partial", "needs_review", "ambiguous", "processing", "mocked_boundary_verified", "controlled_local_verified"].includes(s)) return "pill pill-warn";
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
    const loaded = [];
    for (const file of incoming) {
      if (state.selectedFiles.length + loaded.length >= MAX_UPLOAD_FILES) break;
      const text = await file.text();
      loaded.push({ name: file.name, content: text, byteLength: new TextEncoder().encode(text).length });
    }
    state.selectedFiles = state.selectedFiles.concat(loaded);
    state.actionError = null;
    state.actionMessage = null;
    renderWorkspace();
    updateBanner();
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

  async function handleProcessUploadedFiles() {
    if (state.selectedFiles.length === 0) return;
    await submitUploadPayload(state.selectedFiles.map((f) => ({ name: f.name, content: f.content })));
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

  async function selectLocalRun(runId) {
    state.selectedRunId = runId;
    if (state.localMode && runId) {
      const resp = await fetch("./api/runs/" + encodeURIComponent(runId), { cache: "no-store" });
      if (resp.ok) state.selectedRunDetail = await resp.json();
    }
    renderWorkspace();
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

    const ag = state.agentStatus || { state: "idle", inbox_dir: "inbox", cycles: 0, files_processed: 0, last_run_id: null, last_run_state: null };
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
      disabled: !state.localMode || state.busy,
      textContent: t("btn_save_key"),
    });
    const clearKeyBtn = el("button", {
      type: "button",
      className: "btn",
      disabled: !state.localMode || state.busy || state.openaiSource !== "session",
      textContent: t("btn_clear_key"),
    });
    clearKeyBtn.addEventListener("click", clearSessionOpenAI);

    const keyBar = el("form", { className: "key-bar" }, [
      el("label", { className: "kv-key", textContent: t("lbl_api_key") }),
      keyInput,
      modelSel,
      saveKeyBtn,
      clearKeyBtn,
      el("span", { className: state.openaiConfigured ? "pill pill-ok" : "pill pill-neutral", textContent: keyStatusText }),
    ]);
    keyBar.addEventListener("submit", saveSessionOpenAI);

    panel.appendChild(el("div", { className: "agent-banner" }, [
      el("div", { className: "card-head" }, [
        el("h2", { className: "card-title", textContent: t("agent_card_title") }),
        el("div", { style: "display:flex;gap:8px;align-items:center;flex-wrap:wrap" }, [
          el("span", { className: statePillClass(ag.state), textContent: ag.state.toUpperCase() }),
          el("span", { className: "mono muted", textContent: "inbox: " + ag.inbox_dir + " · cycles: " + ag.cycles + " · files: " + ag.files_processed }),
        ]),
      ]),
      el("p", { className: "muted", style: "margin-top:0", textContent: t("agent_desc") }),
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
        el("span", { className: "pill pill-neutral", textContent: t("live_disabled_pill") }),
      ]),
    ]));

    const fileInput = el("input", {
      type: "file",
      className: "file-input-hidden",
      multiple: "multiple",
      accept: ".json,.html,.htm,.md,.txt",
    });
    fileInput.addEventListener("change", (ev) => readBrowserFiles(ev.target.files));

    const dropzone = el("div", { className: "dropzone", tabindex: "0", role: "button" }, [
      el("p", { style: "margin:0 0 8px;font-weight:600", textContent: t("dropzone_hint") }),
      el("button", {
        type: "button",
        className: "btn",
        disabled: !state.localMode || state.busy,
        textContent: t("btn_select_files"),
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

    const chipList = el("div", { className: "chip-list" }, state.selectedFiles.map((f) =>
      el("span", { className: "file-chip" }, [
        f.name + " (" + f.byteLength + " B)",
        el("button", {
          type: "button",
          className: "btn",
          style: "padding:1px 6px;font-size:11px",
          textContent: "x",
        }),
      ])
    ));
    chipList.querySelectorAll("button").forEach((btn, idx) => {
      btn.addEventListener("click", () => {
        state.selectedFiles.splice(idx, 1);
        renderWorkspace();
      });
    });

    const uploadBtn = el("button", {
      type: "button",
      className: "btn btn-primary",
      disabled: !state.localMode || state.busy || state.selectedFiles.length === 0,
      textContent: state.busy ? t("btn_running") : t("btn_process_upload"),
    });
    uploadBtn.addEventListener("click", handleProcessUploadedFiles);

    const clearBtn = el("button", {
      type: "button",
      className: "btn",
      disabled: state.selectedFiles.length === 0 || state.busy,
      textContent: t("btn_clear_files"),
    });
    clearBtn.addEventListener("click", () => {
      state.selectedFiles = [];
      renderWorkspace();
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
      state.selectedFiles.length > 0 ? chipList : null,
      el("div", { className: "controls-bar" }, [uploadBtn, clearBtn, replayBtn]),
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

    const runControls = [refreshBtn, stopBtn];
    if (state.localRuns.length > 0) {
      const sel = el("select", { className: "run-select" });
      for (const item of state.localRuns) {
        const opt = el("option", {
          value: item.run_id,
          textContent: item.run_id.slice(0, 12) + "... (" + item.state + " · " + item.extraction_mode + ")",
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
        el("span", { className: "mono muted", textContent: "versions: " + state.localVersionsTotal }),
      ]),
      el("div", { className: "controls-bar" }, runControls),
    ];

    if (!activeDetail) {
      runsCardChildren.push(el("p", { className: "muted", textContent: t("no_runs_local") }));
    } else {
      const s = activeDetail.summary;
      runsCardChildren.push(el("div", { className: "kv-list", style: "margin-bottom:16px" }, [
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
      ]));

      runsCardChildren.push(el("div", { className: "table-wrap", style: "margin-bottom:16px" }, [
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
      ]));

      runsCardChildren.push(el("ul", { className: "timeline" }, (activeDetail.events || []).map((ev) =>
        el("li", { className: "timeline-item" }, [
          el("div", null, [
            el("span", { className: "pill pill-accent", textContent: "#" + ev.sequence }),
            " ",
            el("span", { className: "mono", textContent: ev.code }),
          ]),
          el("div", { className: "mono muted", textContent: JSON.stringify(ev.metrics) + (ev.timestamp ? " · " + ev.timestamp : "") }),
        ])
      )));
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
      const matrixRows = papers.map((p) => {
        const cells = [
          el("td", { className: "matrix-cell" }, [
            el("strong", { textContent: shortQuote(p.title, 70) }),
            el("div", { className: "mono muted", style: "margin-top:4px", textContent: p.source_id + (p.doi ? " · " + p.doi : "") }),
            el("div", { style: "margin-top:4px;display:flex;gap:4px;flex-wrap:wrap" }, [
              el("span", { className: "pill pill-accent", textContent: p.extraction_mode }),
              p.fallback_reason ? el("span", { className: "pill pill-warn", textContent: p.fallback_reason }) : null,
            ]),
          ]),
        ];
        for (const fname of FIELDS) {
          const fe = p.fields[fname];
          const spans = fe.spans || [];
          if (fe.state === "supported" && spans.length > 0) {
            const sp = spans[0];
            cells.push(el("td", { className: "matrix-cell" }, [
              el("span", { className: "pill pill-ok", textContent: sp.locator + " [" + sp.start + ":" + sp.end + "]" }),
              el("p", { className: "matrix-quote", title: sp.quote, textContent: shortQuote(sp.quote, 130) }),
            ]));
          } else {
            cells.push(el("td", { className: "matrix-cell" }, [
              el("span", { className: statePillClass(fe.state), textContent: fe.state }),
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
                el("th", { textContent: "Paper" }),
                el("th", { textContent: "Research Question" }),
                el("th", { textContent: "Method" }),
                el("th", { textContent: "Data" }),
                el("th", { textContent: "Results" }),
                el("th", { textContent: "Limitations" }),
              ]),
            ]),
            el("tbody", null, matrixRows),
          ]),
        ]),
      ]));
      return;
    }

    for (const p of papers) {
      const metaParts = [
        p.source_id + " (" + p.source_version + ")",
        p.doi ? "DOI: " + p.doi : null,
        p.published_date ? "Date: " + p.published_date : null,
        p.authors && p.authors.length ? "Authors: " + p.authors.join(", ") : null,
      ].filter(Boolean);

      const cardChildren = [
        el("div", { className: "card-head" }, [
          el("h3", { className: "card-title", textContent: p.title }),
          el("div", { style: "display:flex;gap:6px;flex-wrap:wrap" }, [
            el("span", { className: "pill pill-warn", textContent: p.availability }),
            el("span", { className: "pill pill-accent", textContent: p.extraction_mode + " / " + p.extraction_version }),
            p.fallback_reason ? el("span", { className: "pill pill-warn", textContent: p.fallback_reason }) : null,
          ]),
        ]),
        el("p", { className: "mono muted", textContent: metaParts.join(" · ") }),
      ];

      if (isSafeHttpsUrl(p.source_url)) {
        cardChildren.push(el("p", { className: "mono", style: "margin-top:0" }, [
          el("a", { href: p.source_url, target: "_blank", rel: "noopener noreferrer", textContent: p.source_url }),
        ]));
      }

      for (const fname of FIELDS) {
        const fe = p.fields[fname];
        const block = el("div", { className: "paper-field" }, [
          el("div", { style: "display:flex;align-items:center;gap:8px;flex-wrap:wrap" }, [
            el("strong", { className: "mono", textContent: fname }),
            el("span", { className: statePillClass(fe.state), textContent: fe.state }),
            fe.reason ? el("span", { className: "mono muted", textContent: fe.reason }) : null,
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

  function renderGates() {
    const panel = document.getElementById("panel-gates");
    clearNode(panel);
    if (!state.snapshot) return;
    const g = state.snapshot.gates;

    panel.appendChild(el("div", { className: "grid-4" }, [
      el("div", { className: "card" }, [
        el("div", { className: "card-head" }, [
          el("h2", { className: "card-title", textContent: t("g1_title") }),
          el("span", { className: statePillClass(g.g1.status), textContent: g.g1.status }),
        ]),
        el("div", { className: "kpi-value", textContent: "3 Pythons" }),
        el("p", { className: "muted", textContent: t("g1_sub") }),
      ]),
      el("div", { className: "card" }, [
        el("div", { className: "card-head" }, [
          el("h2", { className: "card-title", textContent: t("g2_title") }),
          el("span", { className: statePillClass(g.g2.g2_status), textContent: g.g2.g2_status }),
        ]),
        el("div", { className: "kpi-value", textContent: "HTTP " + g.g2.http_status + " · " + g.g2.candidate_count + " items" }),
        el("p", { className: "muted", textContent: t("g2_sub") }),
      ]),
      el("div", { className: "card" }, [
        el("div", { className: "card-head" }, [
          el("h2", { className: "card-title", textContent: t("g3_title") }),
          el("span", { className: "pill pill-ok", textContent: "OpenAI + Mock" }),
        ]),
        el("div", { className: "kpi-value", textContent: g.g3.focused_tests + " tests" }),
        el("p", { className: "muted", textContent: t("g3_sub") }),
      ]),
      el("div", { className: "card" }, [
        el("div", { className: "card-head" }, [
          el("h2", { className: "card-title", textContent: t("g4_title") }),
          el("span", { className: "pill pill-ok", textContent: "verified" }),
        ]),
        el("div", { className: "kpi-value", textContent: (g.g4.latest_observed_ack_seconds * 1000).toFixed(1) + " ms / " + (g.g4.latest_observed_exit_seconds * 1000).toFixed(1) + " ms" }),
        el("p", { className: "muted", textContent: t("g4_sub") }),
      ]),
    ]));

    panel.appendChild(el("div", { className: "card" }, [
      el("div", { className: "card-head" }, [
        el("h2", { className: "card-title", textContent: t("pipeline_title") }),
        el("span", { className: "pill pill-accent", textContent: state.snapshot.project.track }),
      ]),
      el("p", { className: "muted", textContent: t("pipeline_note") }),
      el("div", { className: "pipeline" }, STAGES.map((st) =>
        el("div", { className: "stage" }, [
          el("div", { className: "stage-step", textContent: st.step }),
          el("div", { className: "stage-name", textContent: state.lang === "zh" ? st.zh : st.en }),
          el("div", { className: "muted", textContent: state.lang === "zh" ? st.desc_zh : st.desc_en }),
        ])
      )),
    ]));

    const interpRows = g.g1.validation_runs.map((run) => {
      const skipped = run.offline_unittest.skipped || 0;
      const suiteTxt = run.offline_unittest.tests_run + " run, " + run.offline_unittest.failures + " fail, " + skipped + " skip";
      return el("tr", null, [
        el("td", { textContent: run.host }),
        el("td", { className: "mono", textContent: run.python }),
        el("td", { className: "mono", textContent: run.isolation }),
        el("td", { className: "mono", textContent: run.clean_setup_seconds + " s (< 15m)" }),
        el("td", null, [el("span", { className: skipped === 0 ? "pill pill-ok" : "pill pill-warn", textContent: suiteTxt })]),
        el("td", { textContent: "partial -> partial (1 -> 1)" }),
      ]);
    });

    panel.appendChild(el("div", { className: "card" }, [
      el("div", { className: "card-head" }, [
        el("h2", { className: "card-title", textContent: t("interp_title") }),
        el("span", { className: "mono muted", title: g.g1.validated_worktree_snapshot_sha256, textContent: "snapshot " + shortHash(g.g1.validated_worktree_snapshot_sha256) }),
      ]),
      el("div", { className: "table-wrap" }, [
        el("table", null, [
          el("thead", null, [
            el("tr", null, [
              el("th", { textContent: t("col_host") }),
              el("th", { textContent: t("col_python") }),
              el("th", { textContent: t("col_isolation") }),
              el("th", { textContent: t("col_setup") }),
              el("th", { textContent: t("col_tests") }),
              el("th", { textContent: t("col_replay") }),
            ]),
          ]),
          el("tbody", null, interpRows),
        ]),
      ]),
    ]));

    const g2 = g.g2;
    panel.appendChild(el("div", { className: "card" }, [
      el("div", { className: "card-head" }, [
        el("h2", { className: "card-title", textContent: t("g2_card_title") }),
        el("span", { className: "pill pill-ok", textContent: "HTTP " + g2.http_status }),
      ]),
      el("div", { className: "kv-list" }, [
        el("div", { className: "kv-key", textContent: "Endpoint" }),
        el("div", { className: "mono", textContent: g2.endpoint }),
        el("div", { className: "kv-key", textContent: "Frozen Query" }),
        el("div", { className: "mono", textContent: g2.query }),
        el("div", { className: "kv-key", textContent: "Timestamp (UTC)" }),
        el("div", { className: "mono", textContent: g2.timestamp_utc }),
        el("div", { className: "kv-key", textContent: "Metrics" }),
        el("div", { textContent: g2.request_count + " GET, " + g2.byte_count + " bytes, " + g2.candidate_count + " candidates, " + g2.rejection_count + " rejected, truncated=" + g2.truncated }),
        el("div", { className: "kv-key", textContent: "Response Digest" }),
        el("div", { className: "mono", textContent: g2.digest }),
      ]),
    ]));
  }

  function makeCodeCard(label, cmd) {
    const btn = el("button", { type: "button", className: "btn", textContent: t("copy_btn") });
    btn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(cmd);
        btn.textContent = t("copied_btn");
        setTimeout(() => { btn.textContent = t("copy_btn"); }, 1500);
      } catch (_) {
        btn.textContent = t("copy_btn");
      }
    });
    return el("div", { style: "margin-top:14px" }, [
      el("div", { className: "code-head" }, [
        el("span", { className: "kv-key", textContent: label }),
        btn,
      ]),
      el("pre", { className: "code-block", textContent: cmd }),
    ]);
  }

  function renderSafety() {
    const panel = document.getElementById("panel-safety");
    clearNode(panel);
    if (!state.snapshot) return;

    const tp = state.snapshot.trap_pack;
    const sb = tp.sandbox;
    const paper = state.snapshot.gates.g1.paper_evidence;

    panel.appendChild(el("div", { className: "card" }, [
      el("div", { className: "card-head" }, [
        el("h2", { className: "card-title", textContent: t("trap_sandbox_title") }),
        el("span", { className: sb.official_sandbox_verified ? "pill pill-ok" : "pill pill-warn", textContent: tp.scope }),
      ]),
      el("div", { className: "kv-list" }, [
        el("div", { className: "kv-key", textContent: "Verified At (UTC)" }),
        el("div", { className: "mono", textContent: tp.verified_at_utc }),
        el("div", { className: "kv-key", textContent: "Adapter / Code SHA-256" }),
        el("div", { className: "mono", textContent: tp.adapter_version + " · " + tp.code_tree_sha256 }),
        el("div", { className: "kv-key", textContent: "Isolation Flags" }),
        el("div", { className: "mono", textContent: "mode=" + sb.mode + " · network_probe_blocked=" + sb.network_probe_blocked + " · individual_file_mounts_only=" + sb.individual_file_mounts_only + " · gold_files_excluded=" + sb.gold_files_excluded }),
      ]),
    ]));

    const rows = tp.cases.map((c) =>
      el("tr", null, [
        el("td", { className: "mono", textContent: c.case_label }),
        el("td", { className: "mono", title: c.input_sha256, textContent: shortHash(c.input_sha256) }),
        el("td", { className: "mono", textContent: String(c.input_byte_size) }),
        el("td", null, [el("span", { className: statePillClass(c.run_state), textContent: c.run_state })]),
        el("td", { className: "mono", textContent: String(c.committed_versions) }),
        el("td", { className: "mono", textContent: c.repeat_checked ? String(c.repeat_duplicate_visible) : "-" }),
        el("td", { className: "mono", textContent: c.cancel_run_state + " (" + c.cancel_committed_versions + ")" }),
        el("td", null, [el("span", { className: c.invariants_passed ? "pill pill-ok" : "pill pill-err", textContent: c.invariants_passed ? "all passed" : "failed" })]),
      ])
    );

    panel.appendChild(el("div", { className: "card" }, [
      el("div", { className: "card-head" }, [
        el("h2", { className: "card-title", textContent: t("trap_cases_title") }),
        el("span", { className: tp.all_invariants_passed ? "pill pill-ok" : "pill pill-err", textContent: tp.cases_executed + " / 4 invariants passed" }),
      ]),
      el("div", { className: "table-wrap" }, [
        el("table", null, [
          el("thead", null, [
            el("tr", null, [
              el("th", { textContent: t("col_case") }),
              el("th", { textContent: t("col_sha") }),
              el("th", { textContent: t("col_bytes") }),
              el("th", { textContent: t("col_state") }),
              el("th", { textContent: t("col_versions") }),
              el("th", { textContent: t("col_repeat") }),
              el("th", { textContent: t("col_cancel") }),
              el("th", { textContent: t("col_guardrails") }),
            ]),
          ]),
          el("tbody", null, rows),
        ]),
      ]),
    ]));

    const rules = state.lang === "zh"
      ? [
          "伺服器嚴格僅綁定本機 127.0.0.1，所有資料、代理控制與閱讀清單端點強制檢查 X-PaperTrail-Local 與同源 Origin。",
          "選用 OpenAI 轉接器時，模型僅能對 5 個研究欄位提出原文引文；未一字不差存在原文或模糊多處符合者一律拒絕並安全退回確定性模式。",
          "OPENAI_API_KEY 只保留於執行階段記憶體，絕不寫入 SQLite、CLI 輸出、稽核事件或前端畫面。",
          "自主監測代理僅掃描 state_dir/inbox/ 直屬安全副檔名（<= 2 MB），遇到 Kill Switch 立即中止輪詢並寫入取消訊號。",
        ]
      : [
          "Server binds strictly to 127.0.0.1 and requires X-PaperTrail-Local plus same-origin checks on upload, agent control, and library APIs.",
          "With OpenAI enabled, the model has zero tools and may propose verbatim quotes only; any non-matching or ambiguous substring is rejected by EvidenceValidator.",
          "OPENAI_API_KEY remains in process memory only and is never persisted in SQLite, CLI logs, audit events, or browser responses.",
          "The autonomous inbox watcher scans confined direct children under state_dir/inbox/ (<= 2 MB) and halts immediately when Emergency Stop is triggered.",
        ];

    panel.appendChild(el("div", { className: "grid-2" }, [
      el("div", { className: "card" }, [
        el("div", { className: "card-head" }, [
          el("h2", { className: "card-title", textContent: t("safety_rules_title") }),
        ]),
        el("ul", null, rules.map((r) => el("li", { textContent: r }))),
      ]),
      el("div", { className: "card" }, [
        el("div", { className: "card-head" }, [
          el("h2", { className: "card-title", textContent: t("provenance_title") }),
          el("span", { className: "pill pill-accent", textContent: paper.redistribution_license }),
        ]),
        el("div", { className: "kv-list" }, [
          el("div", { className: "kv-key", textContent: "Paper Title" }),
          el("div", { textContent: paper.title }),
          el("div", { className: "kv-key", textContent: "DOI" }),
          el("div", { className: "mono", textContent: paper.doi }),
          el("div", { className: "kv-key", textContent: "Official Record" }),
          el("div", null, [el("a", { href: paper.source_url, target: "_blank", rel: "noopener noreferrer", textContent: paper.source_url })]),
          el("div", { className: "kv-key", textContent: "Rights Scope" }),
          el("div", { textContent: paper.rights_scope }),
        ]),
      ]),
    ]));

    panel.appendChild(el("div", { className: "card" }, [
      el("div", { className: "card-head" }, [
        el("h2", { className: "card-title", textContent: t("launch_title") }),
      ]),
      makeCodeCard(
        state.lang === "zh" ? "一行指令啟動本機工作台（進網頁後可直接輸入 OpenAI API Key）" : "One-line launch command (enter your OpenAI API key right in the browser UI)",
        "python run.py"
      ),
      makeCodeCard(
        state.lang === "zh" ? "終端機直接啟動自主資料夾監測代理" : "Run autonomous inbox watcher from CLI",
        "python run.py watch --config config/topic.toml --state-dir var/watch-demo --interval 3"
      ),
    ]));
  }

  function switchTab(tabName) {
    state.activeTab = tabName;
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      const active = btn.getAttribute("data-tab") === tabName;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    ["workspace", "library", "gates", "safety"].forEach((name) => {
      const panel = document.getElementById("panel-" + name);
      if (panel) panel.classList.toggle("is-hidden", name !== tabName);
    });
  }

  function renderAll() {
    updateStaticTranslations();
    if (state.snapshot) {
      const footerMeta = document.getElementById("footer-meta");
      footerMeta.textContent = "Snapshot: " + state.snapshot.generated_at_utc + " · Commit: " + state.snapshot.gates.g1.base_commit.slice(0, 7);
    }
    renderWorkspace();
    renderLibrary();
    renderGates();
    renderSafety();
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
      const snapResp = await fetch("./data/snapshot.json", { cache: "no-store" });
      if (snapResp.ok) state.snapshot = await snapResp.json();
    } catch (_) {
      state.snapshot = null;
    }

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
