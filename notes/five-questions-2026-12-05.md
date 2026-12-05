# thesis_auto_generator 五问审视（2026-12-05）

审计时 HEAD：`ab066db`（fix(stats): t 检验 p<0.05 分支不再输出「无显著组间差异」）。工作树只有 10 个未跟踪的 `data/templates/*_source.docx`（模板缓存）。
规模：`git ls-files '*.py'` = 48 个文件 **12,919 行**；最大文件 `ui/callbacks.py` 1,003、`core/docx_formatter.py` 791、`tests/test_models.py` 637。

本轮不是纯只审：第 3 节第 1 条已修（配置空值崩溃），其余只记录。

## 0. 证据基线

| 项 | 命令 | 结果 |
|---|---|---|
| 单测（本仓口径） | `python3 -m unittest discover -s tests` | **Ran 195 tests, OK**（0.81 s；修复前 192 tests / **9 errors**） |
| 单测（pytest 限定目录） | `python3 -m pytest tests -q` | **195 passed, 1 warning in 2.85 s** |
| 单测（pytest 仓根） | `python3 -m pytest -q` | **INTERNALERROR**：收集到 `app.py` → `gradio/oauth.py:13 from huggingface_hub import HfFolder` → `ImportError`（本机 hub ≥1.0；CI 已 pin `huggingface_hub<1.0`，见 `.github/workflows/ci.yml:38-39` 与 mutation-control 作业） |
| 验收题 | `python3 eval/run_cases.py` | **20/20 cases passed** |
| e2e mock | `python3 -m unittest tests.test_e2e_mock` | real **1.06 s**（Mock LLM，无网络） |
| 真实生成 | 需 `DEEPSEEK_API_KEY` + 3–4 分钟/篇 | **未测量**（无密钥，未跑） |

## 1. 性能：能不能快 100 倍

**不能。本地计算不是瓶颈，墙钟由 LLM API 决定。**

- 全量单测 195 条 0.81 s；e2e mock 全链路（大纲→章节→盲审→DOCX）1.06 s。
- 真实生成按 `docs/system-report.md` 记录为 3–4 分钟/篇、约 ¥0.06/篇——时间几乎全在 LLM 往返；本机没有可优化 100 倍的 CPU 热点。
- 可测的优化只有并发：配置已有 `async_mode`（`config.py:79`，`ASYNC_MODE` 环境变量），章节生成是否真并行需 `ASYNC_MODE=1` + 真实密钥实测，**本轮未测**。
裁决：**不采纳「性能 ×100」**；把 `async_mode` 的真实收益列为待测（判据：同一主题 3 章串行 vs 并发墙钟、API 计费不变）。

## 2. 删掉一半代码保留功能

**不采纳。** 对 146 个顶层 `def/class` 做整词扫描，41 个出现次数等于定义本身；剔除 `tests/` 里的 TestCase 类后，**7 个公开符号确认零引用**：

| 符号 | 位置 |
|---|---|
| `get_task_manager` | `tasks.py` |
| `create_progress_bar` / `create_chapter_selector` / `create_chapter_buttons` / `create_markdown_preview` | `ui/components.py` |
| `build_user_prompt` | `prompts/reference_prompts.py` |
| `CriticalReviewer` | `core/critical_reviewer.py` |
| `ThreeLineTable` | `core/models.py` |
| `inject_ai_participation_text` | `utils/watermark.py` |

这 7 处 + 测试辅助类合计估计 **400–500 行 / 12,919 ≈ 3–4%**，离「一半」差一个数量级；`ui/callbacks.py` 1,003 行是 Gradio 事件绑定，删了功能就少。
裁决：**不采纳「删一半」**；采纳「删 7 个零引用符号」为低风险清理（判据：`grep -rn '\b符号\b'` 只剩定义；改后 195 tests + eval 20/20 不变）。

## 3. 找出所有边界与漏洞

1. **`.env` 空值让配置加载崩（已修，RED→GREEN）。** `config.py:71,73,74` 以前直接 `int(os.getenv(...))`/`float(...)`；`.env` 里 `MAX_TOKENS_PER_CHAPTER=`、`LLM_PROVIDER=`、`LLM_MODEL=` 这类空值让 `load_config()` 抛 `ValueError: invalid literal for int() with base 10: ''`。实测：修复前 `python3 -m unittest discover -s tests` = 192 tests / **9 errors**（`test_config.TestLoadConfig` 全红）。
   修复：新增 `_env_str/_env_int/_env_float`（`config.py:50-64`），空串按未设置回落默认值；provider 解析一次后复用。新增 `tests/test_config.py::TestBlankEnvValues` 3 条（空 `MAX_TOKENS_PER_CHAPTER`/`DEFAULT_WORD_COUNT`/`DEFAULT_TEMPERATURE`）。修复后 **195 tests OK**。
2. **仓根 `python -m pytest` 会收集 `app.py`。** 无 `pytest.ini`/`pyproject` 的 `testpaths`，pytest 从根收集 → 导入 `app.py` → `gradio`。本机因 `huggingface_hub>=1.0` 直接 INTERNALERROR；CI 靠 `huggingface_hub<1.0` 的 pin 绕过（`.github/workflows/ci.yml:38-39`），但代价是所有 CI 都在为一个测试入口导入 GUI。建议 `pytest.ini` 加 `testpaths = tests`（两行，不改测试语义）。
3. **两个测试入口并存**：`ci.yml:41` 用 `python -m pytest -q`，`checks.yml:17` 与 `Makefile` 用 `python -m unittest discover -s tests -v`。同一套 195 条，两条命令；本轮实测两者都绿，但任何一边的收集规则变化都不会被另一边发现。
4. **缺 API Key 不在入口 fail-fast**：`llm/base.py:118` `api_key = config.llm_api_key or _env_or_default("DEEPSEEK_API_KEY", "")`，`create_llm()` 仍返回客户端，错误要等第一次请求才出现（可能是 30 秒后的 401）。建议 `create_llm()` 在 key 为空时抛带指引的 `ValueError`（“设置 DEEPSEEK_API_KEY 或 .env”）。
5. 已核无问题：`core/reference_fetcher.py:338,419` 的 `requests.get` 均带 `timeout=self.timeout`；输出文件名用固定前缀（`ui/callbacks.py:462,476,482` 只传 `"thesis"/"outline"/"references"`），无路径穿越面；e2e 全链路 mock 下 1.06 s 可跑。

## 4. 假设无限时间：重新设计会改什么

- **配置层**：dataclass + 显式校验（类型、范围、空值），启动时一次报全部错误，而不是散落的 `int()` 崩。
- **测试入口**：统一到 pytest（`testpaths=tests`），unittest 兼容类保留但 CI 只跑一条命令；`app.py` 的导入副作用移进 `create_app()`。
- **生成管线**：章节级并发 + 每章 checkpoint（现在若第 7 章 API 失败，前 6 章是否保留需看 `ui/callbacks.py` 的异常处理，本轮未逐行核）。
- **证据分层**：`docs/system-report.md` 的历史生成记录与当前 HEAD 应绑定 commit（现在只写日期），否则复现口径会漂。

## 5. 顶级工程师打磨（只列有判据的差距）

1. `config.py` 已修空值；再补 `pytest.ini` 的 `testpaths = tests`，让仓根 `pytest -q` 与本机/CI 一致。
2. `llm/base.py:118` 空 key 入口校验 + 一条反证测试（无 key 时 `create_llm` 必须抛）。
3. 删 7 个零引用符号（第 2 节表），逐个 `grep` 复核。
4. 统一 CI 到一条测试命令；`huggingface_hub<1.0` 的 pin 保留但加注释说明它只服务 `app.py` 导入。
5. `docs/system-report.md` 的「189/189」更新为 195，并注明 commit。

## 待办

1. [已修] `.env` 空值崩溃 → `_env_str/_env_int/_env_float` + 3 条测试（195 OK）。
2. [测试入口] `pytest.ini: testpaths = tests`；CI 二选一。
3. [入口校验] `create_llm()` 空 API Key fail-fast + 反证测试。
4. [清理] 删 7 个零引用符号。
5. [文档] system-report 的测试数 189 → 195，绑定 commit。

未测量：真实生成（无密钥）；`async_mode` 并发收益；第 7 章失败时的 checkpoint 行为。
