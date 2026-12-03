# Data Fusion

Python 與 PostgreSQL 的資料整合專案。

Repository: https://github.com/icsie/datafusion

## 目錄

```text
datafusion/
├── data/                 # 本機資料，不納入 Git
├── sql/
│   └── create_db.sql     # 手動建立 PostgreSQL 資料庫、帳號與授權
├── .env.example          # 環境參數範例
├── .env.local            # 自行複製建立，不納入 Git
├── .gitignore
└── README.md
```

`data/` 已加入 `.gitignore`；Git 不會追蹤此目錄及其中檔案。新複製專案時請自行建立此目錄。

## 本機環境

準備 Python 3、PostgreSQL 與 pgAdmin。可在 PowerShell 建立虛擬環境：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env.local
```

自行修改 `.env.local`，將 `PGPASSWORD` 設為 SQL 建立帳號時使用的密碼。`import_data.py` 會載入專案目錄中的 `.env.local`；已設定的程序環境變數優先。套件依賴列於 `requirements.txt`。

| 參數 | 範例 | 用途 |
| --- | --- | --- |
| `PGHOST` | `localhost` | PostgreSQL 主機 |
| `PGPORT` | `5432` | 連線埠 |
| `PGDATABASE` | `datafusion` | 資料庫名稱 |
| `PGUSER` | `datafusion_app` | 應用程式帳號 |
| `PGPASSWORD` | `replace_with_a_strong_unique_password` | 請更換為自己的密碼 |
| `PGSSLMODE` | `prefer` | 本機連線範例；遠端依伺服器 TLS 設定調整 |

## 在 pgAdmin 手動建立資料庫

`sql/create_db.sql` 僅供手動執行，不會自動執行。這是首次初始化腳本，重複執行會因帳號、資料庫或 schema 已存在而失敗。

1. 以具有建庫、建角色權限的管理帳號連線 PostgreSQL。
2. 開啟 `postgres` 資料庫的 Query Tool，載入 `sql/create_db.sql`。
3. 修改 Block A 的範例密碼。開啟 auto-commit，逐一選取並執行 Block A 的各個 SQL statement；`CREATE DATABASE` 不可包在 transaction 中執行。
4. 重新整理資料庫清單，以同一管理帳號開啟 **datafusion** 資料庫的新 Query Tool。
5. 在此新視窗僅選取並執行 Block B。請勿一次執行整份 SQL。
6. 使用 `.env.local` 中的 `datafusion_app` 帳號測試連線。

資料庫由執行建庫指令的管理帳號擁有；應用程式帳號不具有 superuser、建庫或建角色權限。目前僅使用既有的 `public` schema，預設 `search_path` 為 `public`，不建立新 schema。

Block B 授予 `datafusion_app` 對資料庫內所有現有非系統 schema 的 `USAGE`、`CREATE`，以及其中資料表、sequence 與 routine 的全部可授予權限。系統 schema 不在授權範圍內。授權不會轉移物件所有權；修改或刪除其他角色擁有的物件仍須具備擁有者權限。

預設權限涵蓋執行 Block B 的管理帳號日後在這些 schema 建立的資料表、sequence、function 與型別；其他建物件角色須另行設定預設權限。若日後新增 schema，須重新執行 Block B 的授權區塊。

## Git 忽略規則

忽略本機資料 `/data/`、`.env.local` 等環境檔、Python 虛擬環境、快取、建置產物、PostgreSQL 備份及本機密碼檔。`.env.example` 保留於版本控制，僅放範例值。

## 匯入 CSV

1. 先依上述步驟手動建立資料庫，再於 pgAdmin 的 **datafusion** Query Tool 手動執行 `sql/create_table.sql`，建立 `public.import_history(file, tb, imported_at, rows, cols)`。
2. 建立並修改 `.env.local`，將 CSV 放在專案的 `data/` 目錄。程式只處理此目錄直接包含的 `.csv` 檔案，不遞迴子目錄。
3. 在 VS Code 按 **Ctrl+`** 開啟終端機，執行：

```powershell
.\run.bat
```

首次使用請先在 PowerShell 執行以下指令，再執行 `run.bat`：

```powershell
.\venv.ps1
.\run.bat
```

`venv.ps1` 會建立 `.venv`（若尚未存在）、在目前 PowerShell 啟用虛擬環境，並安裝 `requirements.txt`。需預先安裝 Python 3.10 以上；安裝套件需要網路。日後開啟新終端機可再次執行 `venv.ps1`，或只用 `.\.venv\Scripts\Activate.ps1` 啟用既有環境。

`run.bat` 直接使用 `.venv\Scripts\python.exe` 執行匯入，不建立環境或安裝套件，因此也可在未啟用環境的終端機執行。若 PowerShell 的執行原則阻擋腳本，可在你允許的情況下先執行 `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned`，僅影響目前 PowerShell 工作階段。

每個 CSV 必須有標題列、使用逗號分隔。`CSV_ENCODING=auto` 時先檢查 UTF-8，再偵測其他編碼（含 Big5／CP950），以嚴格解碼避免靜默替換無法辨識的字元。編碼偵測可能有歧義；若結果不正確，請在 `.env.local` 設定 `CSV_ENCODING=cp950` 或 `big5` 等已知編碼。既有 `.env.local` 若仍為 `utf-8-sig`，請自行改為 `auto`。

尚未匯入的 CSV 會先轉為 UTF-8（無 BOM）並寫入 `data/utf8/` 同名副本，再由 pandas 讀取；原始檔保留不變。副本可能在匯入失敗時保留，重試會覆寫。歷史紀錄已存在的檔案仍直接略過，不重新轉碼。子目錄不會被當成新的匯入來源。

pandas 推斷欄位型別，SQLAlchemy 將各檔案寫入 `public` 下獨立資料表。表名使用檔名去掉 `.csv`，例如 `p26a.csv` 匯入為 `public.p26a`，保留大小寫；含大寫或特殊字元的表名在手寫 SQL 中需使用雙引號。表名不得超過 63 個 UTF-8 bytes，且 `import_history` 為保留名稱。CSV 第一列仍視為標題、不匯入為資料；資料表欄位改按 Excel 規則依序命名為 `a`、`b`、…、`z`、`aa`、`ab`，不使用原始標題。

既有資料表不會自動更名，匯入歷史已存在的檔案仍會略過。整個 CSV 會載入記憶體，請確認可用記憶體足夠。新增編碼偵測套件後，請先執行 `.\venv.ps1` 更新依賴。

`import_history.file` 記錄包含副檔名的檔名，`tb` 記錄資料表名稱，`imported_at` 由資料庫記錄匯入時間，`rows`、`cols` 記錄 DataFrame 的列數與欄數。相同檔名已存在時直接略過，即使檔案內容已變更；重新命名則視為新檔案。

每個檔案的建表、寫入及紀錄使用同一筆 transaction，失敗時一起回滾，繼續處理其他檔案；任一失敗會回傳非零結束碼。既有目標資料表不會被覆蓋。若只刪除歷史紀錄而保留目標表，重新匯入會失敗，需自行處理該表後再執行。

以上 SQL、虛擬環境建立、套件安裝及匯入均由你手動執行。
