# GitHub 部署套件：上載 zip = 部署

GitHub **本身唔會解壓** `.zip`，但加咗呢個套件之後就「等於會」：
你把 `deploy.zip` 放上 repo，workflow 自動解壓、校驗、bump 快取、部署到 Pages。

---

## 揀一條路

### 路 A（推薦）：GitHub Actions 部署
**一次性設定**：repo → `Settings` → `Pages` → `Build and deployment` → `Source` 揀 **GitHub Actions**。

**放入 repo 根目錄**（保持路徑）：
```
.github/workflows/deploy-zip.yml
deploy_from_zip.py
deploy.zip
```
之後每次更新網站：只需要上載／覆蓋 `deploy.zip`，commit → 自動部署。唔使解壓、唔使拖三個檔、唔使本機 git。

✅ 唔會 commit 返 repo，所以**冇無限循環**，倉庫只留一個 zip 做部署來源。

### 路 B：維持原本「Deploy from a branch」
如果唔想改 Pages Source，改用 `.github/workflows/deploy-zip-branch.yml`（**同 A 二揀一**，兩個同時開會重複部署）。
佢會解壓 → 覆蓋根目錄同名檔 → commit 返 branch。commit message 有 `[skip ci]` 防止自己觸發自己。

### 路 C：本機一鍵（唔用 CI）
```bash
./deploy.sh ~/dse-vocab      # 你的 git clone 資料夾
```
解壓 → 校驗 → bump `sw.js` → `git commit` → `git push`。

---

## 原有檔案要唔要刪？**唔使，唔好刪**

`deploy.zip` 得 3 個檔，但 repo 原有嘅 `sw.js`、`manifest.json`、圖示、`robots.txt` **全部要留低**：
腳本會自動由 repo 根補入 `dist/`，唔使解壓、唔使人手搬、唔使刪任何嘢。

| 原有檔 | 點處理 |
|---|---|
| `sw.js` | 複製入 `dist` + 自動 bump `CACHE_NAME` 同加 deploy 標記 |
| `manifest.json` / 圖示 / `favicon.ico` / `robots.txt` / `.nojekyll` | 原樣補入 `dist`（zip 有同名檔就唔覆蓋） |
| 舊 `index.html`、兩個 `.js` | 保留喺 repo，但 **Pages 內容完全由 `dist/` 決定**，唔會用到舊檔 |
| `deploy.zip` 本身 | 留喺 repo 做部署來源 |
| 其他雜檔／舊版本備份 | 留低無害，唔影響部署 |

⚠️ **刪咗 `sw.js` 反而會出事**：冇得自動 bump，舊 PWA 用戶會繼續食快取嘅舊版，以為冇部署到。

`DEPLOY_REPORT` 入面嘅 `staticKept` 會列出今次補入咗邊幾個原有檔，方便核對。

---

## `deploy_from_zip.py` 做啲乜

| 步驟 | 說明 |
|---|---|
| 安全解壓 | 拒絕 `../`、絕對路徑、Windows 盤符（zip slip）；只放行白名單副檔名 |
| 補回原有靜態檔 | `copy_static()` 由 repo 根帶入 PWA／圖示檔，**唔覆蓋 zip 已有檔** |
| 校驗 | 冇 `index.html` 就直接失敗，唔會部署一個打唔開嘅網站；缺兩個 `.js` 只警告 |
| 讀版本 | 由 `index.html` 抽 `APP_VERSION`（而家 `V15.2.0`） |
| bump 快取 | 若 repo／zip 有 `sw.js`：改 `CACHE_NAME`/`CACHE_VERSION` 常數 + 加 deploy 標記，令檔案 byte 改變 → 瀏覽器裝新 SW、清舊 cache。**搵唔到就跳過並報告，唔會亂生成** |
| 輸出 | `DEPLOY_REPORT={...}` JSON，Actions 會寫入 Step Summary |

手動跑：
```bash
python3 deploy_from_zip.py --zip deploy.zip --out dist --repo .
python3 deploy_from_zip.py --zip deploy.zip --out dist --no-sw-bump
```

---

## 上載後驗證

1. Actions 頁睇 job 綠燈；Step Summary 有 `DEPLOY_REPORT` 同版本號
2. 開 `https://alex0219-create.github.io/dse-vocab/` 用**無痕／強制重新整理**
3. 標題應該係 `DSE Vocab V15.2.0`（舊站係 V15.0.0）
4. 撳 `Ctrl/⌘+K` 搜 `erode`，見到寫作片語 + 詞彙兩邊結果即代表新版生效
5. 手機 PWA 要關掉再開一次（舊 SW 交棒需要一次重啟）

---

## 「冇反應」排查

多數係 **workflow 冇跑**，唔係部署失敗。依次檢查：

1. `Actions` 頁左邊見唔見 **Deploy from deploy.zip** 呢個名？
   - **見到 → 直接撳 `Run workflow`**（`workflow_dispatch` 已開），最快解法。
   - **見唔到** → `.github/workflows/deploy-zip.yml` 路徑錯，或者帳號／repo 嘅 Actions 被停用。
2. `Settings → Pages → Source` 係咪揀咗 **GitHub Actions**？如果仲係 branch，Actions 部署咗都唔會生效。
3. 紅燈就撳入去睇邊個 step；綠燈但網站冇變 → 用無痕視窗，手機 PWA 要關掉再開一次（舊 SW 交棒）。

⚠️ GitHub 已知限制：**第一次把 workflow 檔同 `deploy.zip` 放喺同一個 commit 上載，嗰個 commit 唔會觸發新 workflow**。所以第一次要手動 `Run workflow`，或者任意再 commit 一次（例如改 README）就會自動跑。

---

## 注意

- **唔好刪 repo 原有檔**（尤其 `sw.js`、`manifest.json`）；腳本會自動補入 `dist/`，見上面一節。
- Pages 用 Actions 來源時，`dist/` 係 CI 臨時產物，**唔需要入庫**。
- 路 A 而家係**任何 push 都跑**（唔限 paths），冇副作用、唔會 commit 返 repo，所以冇無限循環；想手動重跑用 `workflow_dispatch`。
- 唔好同時放兩個 workflow 檔案啟用，揀一個就得（另一個可以留低但改副檔名做 `.yml.bak`）。
