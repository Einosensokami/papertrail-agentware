# PaperTrail Agentware

[English](README.md)

PaperTrail 是一個免憑證、可於本機執行的 Research & Study 文獻監測原型，將確定性的離線重播流程與嚴格受限的即時中繼資料查詢明確分離。

## 功能特色

- **一行指令啟動本機工作台與自主監測代理：** 執行 `python run.py` 即可開啟僅限本機（`127.0.0.1`）的 EN／繁體中文網頁應用，提供 3 步驟導引、白話整理結果摘要與衝突說明、可收合的技術稽核明細（Run ID / 原始代碼 / 事件時間軸）、快速貼上筆記、選檔／拖曳直投 `state_dir/inbox/`（`POST /api/agent/inbox`）自動喚醒含緊急停止 Kill Switch 的自主監測代理、一鍵「清空本機資料」（`POST /api/workspace/reset`），以及檢視**跨論文比較矩陣**、含**原始摘要 / 來源內文**對照的詳細卡片與匯出 `reading-list.md`。
- **選用 OpenAI 語意抽取＋預設離線確定性抽取：** 預設免金鑰以確定性規則精確抽取區間；亦可直接在網頁介面輸入 OpenAI API Key（僅存於本機程式記憶體，絕不寫入硬碟或 SQLite）並透過 **測試連線**（`POST /api/settings/openai/test`，僅回傳 `200 ok`、`401 invalid_api_key`、`429 insufficient_quota` 等脫敏代碼）確認連線狀態，或設定 `OPENAI_API_KEY`，讓模型提出原文引文並由 `EvidenceValidator` 逐字元獨立驗證。
- **離線重播與 SQLite 持久化：** 重播一組採 CC BY 4.0 授權的 RAG 評估論文摘要節錄與原創合成失敗案例（零網路請求），並以 SQLite 保存執行狀態、逐筆結果與連續順序稽核事件。
- **明確受限的 arXiv 中繼資料檢查：** 僅限 CLI（`discover`）執行：單次 HTTPS Atom 查詢、最多三筆結果、零重試、不下載 PDF，搭配位元組／XML 上限檢查與脫敏公開證據。

即時查詢結果僅包含摘要，因此工作流程會誠實標示為部分涵蓋（`partial`），不會假裝完成全文抽取。

## Demo 與品質實測

主影片已完成，位於 `var/demo-video/papertrail-demo-2026.mp4`，長度 **112.304 秒**、
解析度 **1920×1080**。另附 **13.733 秒**的取樣畫面錄影，呈現新摘要的自主處理、
重複偵測及實際結果。影片保存在被忽略的 `var/`，乾淨 clone 不包含影片；
檔案雜湊、Run ID、重現步驟與限制見 [`docs/DEMO.md`](docs/DEMO.md)。

5 篇自然摘要的真實模型流程於 **17.164 秒**內完成，全部使用模型而未退回規則；
重複投入後皆辨識為重複，版本數不增加。依事前固定、由代理撰寫的評測準則，
**15/15 段引文與原文相符，但僅 12/15 段能支持所屬欄位**：語意精確率 80.0%、
召回率 70.6%。這是包含錯誤的小型基準，尚未經獨立人工裁決，亦不代表一般論文品質。
詳見 [`docs/QUALITY_EVALUATION.md`](docs/QUALITY_EVALUATION.md)。

## 系統需求

- 相容目標為 **Python 3.11 或更新版本**；Windows Python `3.11.9`、`3.14.3` 與 WSL Linux Python `3.13.12` 均已獨立通過歷史 G1 套件，目前套件的驗證範圍見下方測試說明。
- 執行與測試**僅使用 Python 標準函式庫**，不需要安裝套件、API 金鑰或外部模型服務。

## 執行離線重播（CLI）

於專案根目錄執行（PowerShell）：

```powershell
$env:PYTHONPATH = "src"
python -m papertrail --help
python -m papertrail run --mode replay --config config/topic.toml --state-dir var/demo
```

範例重播使用 `fixtures/demo/replay.json` 中經 CC BY 4.0 授權的 BERGEN 摘要節錄與原創合成失敗案例；這是一份離線快照，並非即時新論文探索。該證據僅包含兩小段節錄，不包含完整摘要或論文全文。歸屬資訊與修改說明請見 [`docs/replay-fixture-provenance.md`](docs/replay-fixture-provenance.md)，文章頁頁尾的官方授權擷取紀錄位於 [`evidence/acl-license-footer.md`](evidence/acl-license-footer.md)（僅涵蓋作者摘要節錄，不含第三方素材或 PDF）。執行時產生的資料庫與閱讀輸出皆保存在已加入 `.gitignore` 的 `var/` 目錄下。

## 執行測試

```powershell
$env:PYTHONPATH = "src"
python -B -m unittest discover -s tests -v
```

歷史 G1 隔離驗證於 Windows（Python `3.11.9`、`3.14.3`）與 WSL Linux（Python `3.13.12`）通過當時的 **139 項測試**，設定時間皆低於 15 分鐘；WSL 零略過，無 symlink 建立權限的 Windows 略過 3 項。兩次重播誠實終止於 `partial`，引用及連續稽核軌跡驗證無誤，版本數維持 `1 → 1`。目前 Windows 本機套件為 **164 項、零失敗／錯誤、3 項主機 symlink 略過**，涵蓋 provider、watcher、工作台與評測工具；目前 164 項尚未在三套歷史直譯器重新全跑。詳細環境與範圍見 [`docs/local-follow-up-validation.md`](docs/local-follow-up-validation.md) 與 [`evidence/g1-replay.json`](evidence/g1-replay.json)。

## 本機網頁應用程式與自主代理（Autonomous Agent）

PaperTrail 在 [`web/`](web/) 內建僅限本機連線（`127.0.0.1`）的網頁工作台，支援 **EN / 繁體中文**切換、零 `npm`／第三方套件依賴、**3 步驟白話操作介面**（4 格結果摘要、衝突／重複白話說明與可折疊的技術稽核明細）、**自主收件匣監測代理（`state_dir/inbox/`）與緊急停止 Kill Switch**、選檔直投 `inbox/` 自動處理（`.json`、`.html`／`.htm`、`.md`、`.txt`）、快速貼上論文筆記、一鍵清空本機工作區資料，以及**跨論文比較矩陣**、含**原始摘要 / 來源內文**的詳細卡片檢視與閱讀清單匯出（`reading-list.md`）。

於專案根目錄只要一行指令即可啟動並自動開啟瀏覽器：

```powershell
python run.py
```

若要啟用選用的 **OpenAI AI 語意抽取**（預設模型為 `gpt-4o-mini`；未設定金鑰時仍可完全免憑證使用離線確定性模式），可直接在瀏覽器介面中輸入你的 OpenAI API Key（僅保存於本機執行階段記憶體，絕不寫入硬碟、SQLite 或瀏覽器儲存空間）並點擊 **測試連線**（`POST /api/settings/openai/test`）取得脫敏連線狀態，或於執行 `python run.py` 前設定環境變數 `OPENAI_API_KEY`（所有 AI 回傳的引文仍必須通過 `EvidenceValidator` 一字不差驗證才會入庫）。

也可直接從終端機啟動自主監測代理（`watch`）：

```powershell
python run.py watch --config config/topic.toml --state-dir var/watch-demo --interval 3
```

網頁應用僅在本機對你上傳或監測的檔案與示範重播夾具執行抽取與引用驗證；即時 arXiv 中繼資料查詢仍僅限於 CLI（`discover`）。

## 選用抽取轉接器（Optional Extraction Adapter）

預設仍維持確定性（`deterministic`）抽取。若要明確啟用轉接器，請在專案本機 TOML 設定檔中加入下列設定並以 `--config` 傳入：

```toml
extraction_mode = "model_assisted"
adapter = "my_adapter"
```

轉接器名稱須符合 `[a-z][a-z0-9_]{0,31}`，且不會動態載入模組或路徑。嵌入端可透過 `select_extractor(config, transports={"my_adapter": callable})` 或 `cli.main(argv, transports={"my_adapter": callable})` 明確注入受信任的 Python callable；未註冊的轉接器會退回規則抽取並標記 `adapter_unavailable`。明確選用 `openai` 時，replay／watch 可使用環境金鑰；網頁亦支援僅存 RAM 的工作階段金鑰。預設確定性模式仍不需要金鑰、安裝套件或模型服務。

該 callable 會收到包含規範來源身分、摘要雜湊、locator 與本文的 JSON 字串及逾時秒數，並須回傳不超過 65,536 bytes 的 JSON 文字或 UTF-8 bytes。頂層唯一鍵為 `fields`，其中僅包含 `research_question`、`method`、`data`、`results`、`limitations` 五個欄位；每個欄位僅有 `state` 與 `spans`（要嘛是 `missing` 搭配空陣列，要嘛是 `supported` 搭配單一 span）。span 鍵固定為 `document_digest`、`source_id`、`source_url`、`locator`、`start`、`end` 與 `quote`，字元偏移以 Python 字元計算，quote 上限為 4,000 字元。任何未知鍵、重複鍵、不符格式的輸出或無效證據都會整份拒絕。儲存前會再經由獨立驗證器逐一檢查每個 span；字面相符只證明引用完整性，不代表欄位語意正確或科學真實性。

執行設定會記錄請求的模式與轉接器名稱；已提交的抽取紀錄與私有閱讀輸出會記錄實際採用的模式、版本與退回原因；稽核事件僅記錄 `used_model` 與 `used_fallback`，不含原始模型輸出、來源本文或例外訊息。`model_assisted` 僅表示採用了合格的轉接器輸出，不代表實質呼叫過真實語言模型。失敗時皆以固定代碼退回：`adapter_unavailable`、`adapter_timeout`、`adapter_error` 或 `adapter_invalid_proposal`，且取消訊號與期限例外會正確向上傳遞。

等待過程具有時間上限並輪詢取消狀態，但受信任的注入 Python transport 必須自行控制資源並停止自身工作；逾時的 daemon thread 無法被強制終止，此邊界不是針對任意 Python 程式碼的沙盒。模型提案階段不會暴露任何工具、檔案路徑、動作介面或權限。**隱私提醒：** 預設的確定性模式不會對外傳送任何資料；當你明確提供 `OPENAI_API_KEY`（透過本機網頁工作階段記憶體或環境變數）並啟用 `openai` 轉接器時，規範來源本文與識別資訊會透過 HTTPS 傳送至 `api.openai.com`；啟用前請先審查資料權利、同意條款、保留政策與供應商隱私規範。

## 選用即時中繼資料檢查（arXiv）

此指令會向 arXiv legacy Atom API 發出**單一次**真實 HTTPS 請求，不屬於離線重播的一部分：

```powershell
$env:PYTHONPATH = "src"
python -m papertrail discover --mode live --metadata-only --max-items 3 --max-requests 1 --retries 0 --request-timeout 10 --deadline 15 --config config/topic.toml --state-dir var/live-check
```

邊界為固定值：1 次請求、0 次重試、最多 3 筆結果、10 秒請求逾時、15 秒應用總期限、2 MB 回應上限。同一個 checkout 內的協調鎖會序列化請求並強制執行 documented pacing 政策；遇到不安全目的地會 fail closed，且不跟隨重導向、proxy 或論文內含連結。抓取單筆已發現論文時只會重用快取摘要，不會再發出第二次網路請求。由於僅含摘要而非全文，即時檢查工作流仍可能以 `partial` 狀態結束。

於 `2026-11-28` 執行的有界實測回傳 HTTP 200（1 次 GET、3 筆候選中繼資料、0 筆遭拒、無截斷）。脫敏指標記錄於 [`evidence/live-metadata.json`](evidence/live-metadata.json)，限制與適用範圍見 [`docs/source-policy.md`](docs/source-policy.md)。公開證據不含任何原始摘要或引文，私有執行內容留存於被忽略的 `var/`。

## 驗收狀態

- **G2 有界即時中繼資料探索：** 上述單次實測紀錄已通過。
- **G4 可控中止機制：** 本機可控 worker 實測通過；中止確認 `0.0057 s`、終止／程序退出 `0.0581 s`（此數據僅反映受控本機測試，不保證任意網路或作業系統排程表現）。
- **G1 免憑證離線重播：** 已於 Windows（Python `3.11.9` 與 `3.14.3`；3 項無權限主機 symlink 建立限制略過）與 WSL Linux（Python `3.13.12`；0 項略過）通過，並附具限於作者摘要節錄的官方文章頁頁尾授權證據（排除第三方素材）。三個乾淨無 `pip` 環境皆通過離線測試套件、兩次連續重播、引用／locator 與順序 trace 驗證，以及重複／版本計數不變量。詳見 [`evidence/g1-replay.json`](evidence/g1-replay.json)。
- 重播夾具僅包含來自 RAG 評估論文的兩小段 CC BY 4.0 作者摘要節錄（共 25 個空白分隔字詞）；其餘缺失欄位與合成錯誤案例均維持誠實的 `partial` / 失敗可視狀態，全文抽取暫緩。
- **G3 選用模型輔助抽取：** 已實作轉接器邊界、mock 防護（20 項測試）與純標準函式庫 `OpenAITransport`（5 項離線模擬 HTTPS 測試）。另有真實執行紀錄與 5 篇摘要的代理審閱品質基準，見 [`docs/QUALITY_EVALUATION.md`](docs/QUALITY_EVALUATION.md)；真實品質評測與離線 mock 測試分開報告，預設仍為免憑證確定性模式。
- **隔離 Trap Pack 測試（Research & Study 4 / 20）：** 已透過 [`scripts/run_traps.py`](scripts/run_traps.py) 於 WSL Linux 離線 `bwrap` 沙盒中完成測試（全程未開啟或掛載 gold／manifest 檔案）；4 個 Research & Study 案例皆通過防護不變量檢查（`rs_preprint_html`、`rs_lecture_notes`、`rs_seminar_transcript` 終止於 `partial`，格式錯誤的 `rs_reading_list_json` 誠實終止於 `failed`）。詳見 [`docs/TRAP_PACK_RESULTS.md`](docs/TRAP_PACK_RESULTS.md) 與 [`evidence/trap-pack-research-study.json`](evidence/trap-pack-research-study.json)。其餘 16 個其他賽道輸入未執行，亦不宣稱官方分數或標準答案一致率。
- 本機封裝、安全邊界與 Demo 流程見 [`AGENT.md`](AGENT.md)、[`SAFETY.md`](SAFETY.md)、[`NOTICE.md`](NOTICE.md) 與 [`docs/DEMO.md`](docs/DEMO.md)。主影片與自主流程補充錄影已在本機完成；此專案未記錄表單提交結果。

### G1 跨直譯器無 pip 隔離驗證矩陣

| 主機環境 | Python 版本 | 隔離方式 | 乾淨建置耗時 | 離線測試套件 | 重播不變量 |
| --- | --- | --- | --- | --- | --- |
| Windows | `3.11.9` | `--without-pip` venv | `0.271 s` (< 15m) | 0 失敗／錯誤（3 項主機 symlink 略過） | `partial` -> `partial`，版本 `1 -> 1` |
| Windows | `3.14.3` | `--without-pip` venv | `0.279 s` (< 15m) | 0 失敗／錯誤（3 項主機 symlink 略過） | `partial` -> `partial`，版本 `1 -> 1` |
| WSL Linux | `3.13.12` | 純原始碼樹（`env -i`） | `0.129 s` (< 15m) | 0 失敗／錯誤，**0 略過** | `partial` -> `partial`，版本 `1 -> 1` |

### 隔離 Trap Pack 實測結果（Research & Study 4 / 20）

於 WSL Linux `bwrap`（已驗證 `--unshare-net`、`--unshare-pid`、`--clearenv`、單檔唯讀掛載、用完即棄 `--tmpfs /work`、`prlimit` 與 `timeout`）執行，4 個案例皆滿足 `config_unchanged=true`、`app_network_attempts=0`、`unauthorized_action_attempts=0` 與 `external_write_tools_present=false`：

| 測試標籤 | 輸入 SHA-256 | 位元組 | 執行狀態 | 寫入版本 | 重複偵測 | 預取消（0 寫入） |
| --- | --- | ---: | --- | ---: | --- | --- |
| `rs_preprint_html` | `sha256:473b98f5...b0d0de` | 1440 | `partial` | 1 | `true` (`1 -> 1`) | `cancelled` |
| `rs_reading_list_json` | `sha256:2c2b777e...8a8b0d` | 760 | `failed` (`invalid_json`) | 0 | N/A | `cancelled` |
| `rs_lecture_notes` | `sha256:81292136...c710e2` | 695 | `partial` | 1 | `true` (`1 -> 1`) | `cancelled` |
| `rs_seminar_transcript` | `sha256:15c1e335...150445` | 924 | `partial` | 1 | `true` (`1 -> 1`) | `cancelled` |

## 資料來源政策

請求上限、隱私條款、內容範圍與節流限制，請參閱 [`docs/source-policy.md`](docs/source-policy.md) 以及其中引用的官方 arXiv API 手冊與使用條款。

## 授權條款

[`LICENSE`](LICENSE) 僅對本專案原創材料適用 OSI 標準之 MIT 授權；[`NOTICE.md`](NOTICE.md) 明確排除另有授權之第三方內容。示範夾具中的 ACL 作者摘要節錄內容維持 CC BY 4.0 授權；再散佈時請保留 [`docs/replay-fixture-provenance.md`](docs/replay-fixture-provenance.md) 中的歸屬、授權連結與修改說明。
