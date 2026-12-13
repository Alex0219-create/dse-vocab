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

## `deploy_from_zip.py` 做啲乜

| 步驟 | 說明 |
|---|---|
| 安全解壓 | 拒絕 `../`、絕對路徑、Windows 盤符（zip slip）；只放行白名單副檔名 |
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

## 注意

- **`deploy.zip` 入面得 3 個檔**，冇 `sw.js`。腳本會去 repo 根搵現有 `sw.js` 複製入 `dist` 再 bump；若線上根本冇註冊 SW，就跳過，唔影響部署。
- Pages 用 Actions 來源時，`dist/` 係 CI 臨時產物，**唔需要入庫**。
- 路 A 觸發條件係 `paths: ['deploy.zip']`，所以改其他檔唔會觸發部署；想手動重跑用 `workflow_dispatch`（Actions 頁撳 Run workflow）。
- 唔好同時放兩個 workflow 檔案啟用，揀一個就得（另一個可以留低但改副檔名做 `.yml.bak`）。
