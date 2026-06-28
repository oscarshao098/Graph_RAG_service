# service_test

`service_test` 是一個 Django 5 專案，用來匯入本機 PDF、抽取頁面文字、以 Azure OpenAI 產生摘要與關鍵字，並透過 MongoDB 保存文件、分頁片段、分析結果與人工整理的 keyword label。專案同時提供 Django REST Framework API 和簡單的 HTML 管理頁面。

## 功能概覽

- PDF 匯入：以本機 PDF 路徑建立匯入任務，使用 Celery 非同步抽取每頁文字。
- 文件儲存：文件 metadata 存在 MongoDB `files` collection，頁面文字存在 `segments` collection。
- AI 分析：對 PDF page segment 產生繁體中文摘要與 3 到 8 個關鍵字。
- Keyword curation：彙整分析出的關鍵字，手動為每個 keyword 維護最多 3 個 labels。
- Search：支援依 keyword、label、內文或摘要搜尋 segment。
- Web UI：提供 PDF 匯入、文件列表、文件明細、keyword 整理、label 整理與搜尋頁面。

## 專案結構

```text
service_test/
├── manage.py
├── service/                 # Django project settings, URLs, Celery app
│   ├── settings.py
│   ├── urls.py
│   ├── celery.py
│   └── shared/              # MongoDB, AI, external API helper
├── curation/                # PDF import, analysis, keyword/label curation
│   ├── views.py
│   ├── tasks.py
│   ├── repository.py
│   └── templates/
├── search/                  # Keyword, label, content search API/UI
│   ├── views.py
│   ├── repository.py
│   └── urls.py
└── db.sqlite3               # Django default SQLite database for built-in apps
```

## 技術棧

- Python 3.12+
- Django 5.2
- Django REST Framework
- Celery
- Redis：Celery broker/result backend
- MongoDB：主要文件與分析資料儲存
- PyMongo / BSON
- pypdf：PDF 文字抽取
- Azure OpenAI：摘要與關鍵字分析

目前專案沒有 dependency manifest，建議補上 `requirements.txt` 或 `pyproject.toml`。可先依現有 import 安裝：

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install "Django==5.2.3" djangorestframework celery redis pymongo pypdf openai
```

## 本機服務需求

啟動 Django 前，請先準備 MongoDB 和 Redis：

```bash
brew services start mongodb-community
brew services start redis
```

專案預設連線設定在 `service/settings.py`：

```python
MONGO_URI = "mongodb://localhost:27017"
MONGO_DB_NAME = "service_dev"
CELERY_BROKER_URL = "redis://127.0.0.1:6379/0"
CELERY_RESULT_BACKEND = "redis://127.0.0.1:6379/1"
```

## Azure OpenAI 設定

`service/settings.py` 目前有下列預設值：

```python
AZURE_OPENAI_API_KEY = "your-key"
AZURE_OPENAI_ENDPOINT = "https://your-resource-name.openai.azure.com"
AZURE_OPENAI_API_VERSION = "2024-10-21"
AZURE_OPENAI_CHAT_DEPLOYMENT = "your-deployment-name"
```

正式使用時不建議把真實金鑰提交到 repository。建議改成從環境變數或本機設定檔讀取。

注意：`service/shared/ai_service.py` 內的 `AzureOpenAI` import 與 `get_azure_client()` 目前被註解，`analyze_file_segments_task` 實際執行時需要先補回 client 建立邏輯。

## 初始化

安裝依賴後執行 Django migration：

```bash
python manage.py migrate
```

初始化 MongoDB indexes：

```bash
python -m service.shared.init_indexes
```

## 啟動

啟動 Django：

```bash
python manage.py runserver
```

啟動 Celery worker：

```bash
celery -A service worker -l info -Q default,heavy
```

## Web UI

- PDF 匯入：`http://127.0.0.1:8000/curation/ui/import/`
- 已匯入文件列表：`http://127.0.0.1:8000/curation/ui/files/`
- Keyword curation：`http://127.0.0.1:8000/curation/ui/keywords/`
- Label curation：`http://127.0.0.1:8000/curation/ui/labels/`
- Search UI：`http://127.0.0.1:8000/search/ui`

## API

### PDF 匯入與分析

| Method | Path | 說明 |
| --- | --- | --- |
| `POST` | `/curation/import/pdf/` | 建立 PDF 匯入任務，body 需包含 `file_path` |
| `GET` | `/curation/import/status/?task_id=...` | 查詢 PDF 匯入任務狀態 |
| `GET` | `/curation/files/<file_id>/segments/` | 取得指定文件的所有 page segments |
| `POST` | `/curation/analyze/file/` | 建立文件分析任務，body 需包含 `file_id` |
| `GET` | `/curation/analyze/status/?task_id=...` | 查詢分析任務狀態 |

範例：

```bash
curl -X POST http://127.0.0.1:8000/curation/import/pdf/ \
  -H "Content-Type: application/json" \
  -d '{"file_path": "/absolute/path/to/file.pdf"}'
```

```bash
curl -X POST http://127.0.0.1:8000/curation/analyze/file/ \
  -H "Content-Type: application/json" \
  -d '{"file_id": "MongoObjectId"}'
```

### Keyword / Label curation

| Method | Path | 說明 |
| --- | --- | --- |
| `GET` | `/curation/keywords/` | 彙整所有分析結果中的 keywords |
| `GET` | `/curation/keywords/?file_id=...` | 彙整指定文件的 keywords |
| `GET` | `/curation/keywords/with-labels/` | 取得 keyword 統計與已設定 labels |
| `POST` | `/curation/keywords/<keyword>/labels/` | 為 keyword 設定 labels，最多 3 個 |
| `GET` | `/curation/labels/` | 列出所有 labels 與 keyword 數量 |
| `GET` | `/curation/labels/<label>/keywords/` | 列出指定 label 對應的 keywords |

### Search

| Method | Path | 說明 |
| --- | --- | --- |
| `GET` | `/search/keyword/?keyword=...&limit=50` | 依分析 keyword 搜尋 |
| `GET` | `/search/label/?label=...&limit=50` | 依人工 label 搜尋 |
| `GET` | `/search/content/?q=...&limit=50` | 依 segment 文字或摘要搜尋 |

## MongoDB Collections

### `files`

保存文件 metadata，使用 `sha256` 去重。

主要欄位：

- `source.type`, `source.path`
- `filename`
- `file_type`
- `sha256`
- `size_bytes`
- `num_pages`
- `status`
- `created_at`, `updated_at`

### `segments`

一頁 PDF 對應一筆 `pdf_page` segment。

主要欄位：

- `file_id`
- `segment_type`
- `page_no`
- `text`
- `char_count`
- `extract`
- `status`
- `analysis.status`
- `analysis.summary`
- `analysis.keywords`
- `analysis.updated_at`

### `keyword_labels`

保存人工整理的 keyword labels。

主要欄位：

- `keyword`
- `labels`
- `created_at`, `updated_at`

## 開發注意事項

- `db.sqlite3`、`.DS_Store`、`__pycache__/` 目前已存在於 repository，更新 `.gitignore` 只會避免之後新增同類檔案被追蹤；若要從 Git 移除已追蹤檔案，需另外執行 `git rm --cached`。
- `curation.tasks.analyze_file_segments_task` 目前只分析前 2 個 segments：`list_segments_for_analysis(file_id)[:2]`，看起來像開發測試限制。
- `search_by_content()` 目前回傳結果沒有補 `filename` / `file_type`，而 `search_by_keyword()` 已補檔案資訊。
- `curation/urls.py` 中 `labels/<str:label>/keywords/` 路由出現兩次，功能相同但可整理。
- `curation/templates/curation/search/search.html` 與 `curation/templates/search/search.html` 內容高度相似，實際 Search UI 使用的是 `search/search.html`。

## 測試

目前 `curation/tests.py` 尚未包含實際測試。可先用 Django check 驗證專案載入：

```bash
python manage.py check
```

如果出現 `ModuleNotFoundError: No module named 'celery'`，代表尚未安裝本專案所需依賴。
