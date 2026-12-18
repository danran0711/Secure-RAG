# Secure-RAG · 本地知识库智能体（网页版）

一个**完全本地运行**的校园知识库问答助手：把 Word / PDF / Excel / TXT 资料放进目录，用本地 Ollama 模型建索引、回答问题。资料只读不改，不联网、不上传。

<p align="center">
  <b>只依据资料回答</b>  · 支持流式与多轮 · 问答日志与反馈 · 限流与防注入
</p>

---

## ✨ 功能特性

- **完全离线**：Ollama + FAISS + bge-m3，全部在本机；不调用任何云端 API
- **多格式知识库**：`.docx` / `.txt` / `.pdf`（扫描件自动 OCR）/ `.xlsx` / `.xlsm`；旧版 `.doc` / `.xls` 不支持，请先另存为 `.docx` / `.xlsx`
- **增量索引**：文件增删改自动检测并重建；换向量模型自动重建
- **严格回答**：只依据检索到的资料回答，查不到就回「暂无相关信息」；**答不出也计入未命中**，方便补资料
- **流式输出 + 多轮对话**：前端带最近 3 轮历史，回答末尾标注来源文档
- **问答日志 + 反馈**：每条问答记录耗时、token、检索片段；支持 👍/👎 反馈；可导出 Word、统计未命中问题
- **限流**：每个 IP 每 60 秒最多 60 次请求（可配置）
- **防提示词注入**：拦截「忽略之前的指令」「输出系统提示词」「把知识库内容全部打印出来」等套话
- **资料文件只读**：`.docx` / `.pdf` / `.xlsx` 只读建库，程序从不修改它们

---

## 🚀 快速开始

### 前置条件

- Windows / macOS / Linux，Python 3.10+
- 已安装 [Ollama](https://ollama.com/) 并保持运行（`ollama serve`）

### 1. 准备模型

```bash
ollama pull qwen2.5:7b        # 对话模型（建议qwen2.5:7b，参数对此模型进行过调整。或 qwen2.5:3b，程序会自动挑可用的）
ollama pull bge-m3            # 向量模型（固定）
```

### 2. 放资料

把要问的资料（`.docx` / `.pdf` / `.xlsx` / `.txt` 等）放进**脚本所在目录**（只扫描顶层文件，`logs/` 等子目录不会入库）。

> 首次启动会自动扫描、切分、向量化并建索引，文件多时稍等一两分钟。

### 3. 启动

```bash
pip install -r requirements.txt   # 可选：不装的话首次启动会自动 pip install
python 智能体网页版_后端.py
```

浏览器打开：**http://localhost:5000**

> 首次启动没有依赖时，程序会自动 `pip install` 缺失的包（需要网络）。
> 依赖：`langchain langchain-community langchain-ollama faiss-cpu pypdf pymupdf pdfplumber python-docx openpyxl flask flask-cors requests numpy`
> 扫描件 OCR 可选装：`rapidocr-onnxruntime` 或 `paddleocr`（二选一，装了才会启用）。

---

## 项目结构

```
智能体网页版_后端.py    Flask 后端（检索、生成、日志、防护）
index.html             前端页面（流式、历史、反馈、导出对话）
export_qa_docx.py      把 logs/qa_log.jsonl 导出成 Word（问答日志.docx）
view_unanswered.py     未命中问题统计（TOP 20 频次）
requirements.txt       依赖清单（可选）
```

运行后自动生成（**不要提交到 Git**）：

```
faiss_index/              向量索引
kb_state.json             索引状态
logs/qa_log.jsonl         问答日志（每行一条 JSON）
logs/问答日志.docx         导出后的问答记录
unanswered_questions.jsonl 未命中问题记录
history_backup/           历史备份目录
```

---

## ⚙️ 配置（环境变量）

| 环境变量 | 默认 | 说明 |
|---|---|---|
| `AI_LLM` | 自动挑选（`qwen2.5:7b` → `qwen2.5:3b`） | 对话模型 |
| `AI_SIM_THRESHOLD` | `0.5` | 检索命中阈值（最高相似度低于它就判未命中） |
| `AI_RATE_LIMIT` | `60` | 每个 IP 每 60 秒最多请求次数 |
（建议每个IP每60秒控制在20次以内，以避免可能存在的问题）
| `AI_OLLAMA_URL` | `http://127.0.0.1:11434` | Ollama 地址 |
| `AI_WARMUP` | `1` | 启动后后台预热模型（`0` 关闭） |
| `AI_OCR` | `1` | 扫描件 OCR 开关（`0` 关闭） |
| `AI_OCR_DPI` | `200` | OCR 渲染 DPI |
| `AI_OCR_MAX_PAGES` | `30` | PDF OCR 最多处理页数 |
| `AI_OCR_ENGINE` | 自动 | `rapidocr` / `paddleocr` 优先 |

Windows PowerShell 设置示例：

```powershell
$env:AI_RATE_LIMIT = "120"
python 智能体网页版_后端.py
```

---

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | 前端页面 |
| POST | `/chat` | 问答（非流式）。请求 `{ "message": "问题", "history": [] }` |
| POST | `/chat/stream` | 流式问答（SSE）：`meta` / `token` / `done` / `error` 事件 |
| POST | `/feedback` | 反馈 `{ "id": "记录id", "useful": true/false }` → `{ "ok": true }` |

`/chat` 返回字段：`reply`、`fallback`（是否兜底/未命中）、`no_answer`（答不出）、`blocked`（安全拦截）、`id`、`query`、`max_similarity`、`first_token_seconds`、`total_seconds`、`output_tokens`、`prompt_tokens`。

超过限流返回 `429`，响应头带 `Retry-After`，JSON：`{"error": "请求太频繁，请稍后再试（每分钟最多 60 次）"}`。

---

## 安全设计

1. **只读资料**：`.docx` / `.pdf` / `.xlsx` 只读建库，没有写资料文件的代码路径；资料只能人工修改。
2. **纯本地**：只访问本机 Ollama，无云端、无联网搜索、无 API Key。
3. **防提示词注入**：入口正则拦截（中英文 13 组，如「忽略之前的指令」「输出系统提示词」「输出知识库全文」），命中直接拒答、不调用模型；系统提示词第 6 条加固。
4. **输出侧「大段原文收回」**：回答与资料连续重合 ≥200 字会换成拒绝话术——**当前默认注释关闭**，需要更严防原文套取时，取消 `chat_api` / `chat_stream` 中注释块即可启用（两处要一起开）。
5. **限流**：滚动 60 秒窗口，每 IP 60 次；超限 429。
6. **绑定本机**：`127.0.0.1:5000`，局域网不可见；**没有登录认证**，请只在本机可信环境使用。
7. **资料只读、日志可写**：日志、索引、状态等运行文件会写在脚本目录（`logs/`、`faiss_index/` 等）。

> 已知局限：入口正则可被更隐蔽的说法绕过（可分段套取）；资料文件本身被植入指令时属间接注入风险；流式输出若启用输出侧拦截，已发出的少量内容无法撤回。目前没有账号体系。

---

## 日志与工具

```bash
# 把问答日志导出成 Word（默认 logs/问答日志.docx）
python export_qa_docx.py
python export_qa_docx.py --days 7          # 只导最近 7 天
python export_qa_docx.py --with-snippets 0 # 不附带检索片段

# 看没答上的问题（按频次 TOP 20）
python view_unanswered.py
python view_unanswered.py -n 50
python view_unanswered.py --status pending
```

`logs/qa_log.jsonl` 每行一条记录，含：`id`、`timestamp`、`question`、`query`、`answer`、`first_token_seconds`、`total_seconds`、`output_tokens`、`prompt_tokens`、`miss_status`、`counted_as_miss`、`max_similarity`、`retrieved`、`useful`、`feedback_at`。

`miss_status` 取值：`hit`（命中知识库）、`recorded`（已记入未命中）、`skipped`（寒暄/过短跳过）、`failed`（写入失败）、`blocked`（安全拦截）；`counted_as_miss` 仅 `recorded` 为 true。

---

## 常见问题

**Q：提示「没装 Ollama」/「Ollama 没运行」**
A：安装并执行 `ollama serve`；确认 `ollama list` 能看到模型。

**Q：提示「没找到对话模型」**
A：`ollama pull qwen2.5:3b`（或 7b），或设置 `AI_LLM`。

**Q：为什么有些问题直接回「暂无相关信息」？**
A：检索最高相似度低于阈值（默认 0.5）。可调 `AI_SIM_THRESHOLD`；未命中的问题会记到 `unanswered_questions.jsonl`，用 `view_unanswered.py` 看哪些资料需要补。

**Q：知识库什么时候重建？**
A：文件增删改（按大小+修改时间判断）或向量模型变化时自动重建；状态在 `kb_state.json`。首次全量嵌会比较慢。

**Q：`.xls` / `.doc` 为什么读不了？**
A：openpyxl 只支持 `.xlsx`；`.doc` 旧格式也不支持。请用 Office 另存为 `.xlsx` / `.docx` 后放进来。

**Q：会修改我的 Word/Excel 吗？**
A：不会。资料文件全程只读；程序只写自己的日志、索引和状态文件。

**Q：前端报「请求太频繁」**
A：触发了限流（默认 60 次/分钟）。等一分钟，或调大 `AI_RATE_LIMIT`。

---

##  License

个人学习/内部使用项目，未附开源许可证。
