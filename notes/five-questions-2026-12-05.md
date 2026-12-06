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

---

# 第 2 轮（同日复跑，独立会话；上一轮结论**部分被推翻**）

审计时 HEAD：`8d4de6d`（docs: 测试口径 189/192 → 195）。工作树：10 个未跟踪的
`data/templates/*_source.docx` + 4 个 `.bak-*-before-fq`（备份，不入库）。
规模复测：`git ls-files '*.py' | grep -v '^tests/' | xargs wc -l` → **10,670 行**（非测试）；
`git ls-files 'tests/*.py' | xargs wc -l` → **2,303 行**。

本轮**修了 3 处**（全部 RED→GREEN，见各节），并**推翻上一轮第 1 节的裁决**。

## 第 2 轮 · 一 问题是什么

同一套五问，但上一轮把性能问题判成「本地无热点」，本轮要验证这个判断本身。
判据：如果本地真没有可优化热点，那么任何本地路径都不该出现 ≥10× 的实测差距。

## 第 2 轮 · 二 Q1 性能 ×100

**上一轮的「不能×100」结论过于粗糙，但也没被完全推翻**——它漏掉了本地查重路径，
而那条路径上确有一个 >100× 的核；只是用户能感知到的整体操作做不到 100×。

实测（`n=200` 段、每段 60 token 的合成语料，random.seed(7)）：

| 度量对象 | 现状 | 优化后 | 倍数 |
|---|---|---|---|
| `_check_sentence_similarity` 的两两比较**内核** | 2.32 s（19900 对） | 9.1 ms（一次矩阵乘） | **~255×** |
| 同函数整体（含 `encode`） | 2.78 s | 0.471 s | **6×** |
| `PlagiarismChecker()` 构造（每次点击重建模型） | 17.28 s | ~0（进程级单例） | 消除 |
| **用户感知（点一次「查重」）** | **20.41 s**（ctor 17.28 + check 3.13） | **~0.64 s** | **~32×** |
| `_check_internal_similarity`（SimHash 两两）n=300 | 401.0 ms / 44850 issues | 未优化（见下） | — |

三个热点（`path:line` 均本轮实测）：

1. **两两 1×1 `cos_sim`（唯一超过 100× 的核）**：`utils/plagiarism_checker.py:306`
   `sim = float(st_util.cos_sim(embeddings[a_idx:a_idx+1], embeddings[b_idx:b_idx+1])[0][0])`，
   双层循环每次只算一个 1×1 相似度。n=200 → 19900 次调用 = **2.32 s**（`/tmp/` 探针计时，本轮实测）；
   换成 `emb @ emb.T` + `np.triu_indices` → **9.1 ms**，`pairs_over_0.60` 完全一致
   （实测 `issues一致=True`，19900 == 19900）。
   ⚠️ 但**函数整体只有 6×**（2.78 s → 0.471 s），因为优化后 `encode` 的 0.46 s 占 98%。
2. **模型每次点击重建（墙钟真凶）**：`ui/callbacks.py:799 checker = PlagiarismChecker()`，
   `_init_model`(`utils/plagiarism_checker.py:385`) 里 `SentenceTransformer(self._model_name)`
   重新加载权重。实测 ctor **17.71 s / 15.55 s**，且 `同一模型对象=False`（**无缓存**）。
   n=200 场景 check_document 只有 3.13 s（见 `utils/plagiarism_checker.py:385` 的 ctor 与 check 分段计时）→ **模型加载占 84.7%**；
   n=120 纯 SimHash 场景 `check_document` = 114.7 ms，加载占 **99.3%**。
3. **SimHash 两两比较：二次增长是真的，但向量化救不了**。`utils/plagiarism_checker.py:223`
   `for i, j in combinations(range(len(paragraphs)), 2)`。实测
   n=60/120/240/300 → **41.0 / 101.9 / 258.3 / 401.0 ms**，pairs 1770/7140/28680/44850
   （二次）。但拆开看：n=300 时**纯 hamming+比较只要 19.5 ms**，
   其余 380 ms 是构造 44850 个 issue dict（每条含两个 80 字 preview）。
   我试过用 `np.unpackbits` 位矩阵向量化 hamming：n=120 → 5.26 ms、n=300 → 63.4 ms，
   **比纯 Python 的 2.89 / 21.16 ms 更慢**（numpy 广播的 300×300×64 int16 运算比 44850 次
   Python 比较更贵）。所以这里的正解不是向量化，而是**别生成 44850 条 issue**（截断/聚类）。

**100× 做不到的瓶颈判据**：优化后 `encode` 0.46 s 占一次查重的 72%，而它是模型推理
（CPU，n=200），不能再压。现实上限 = 消除 ctor 17.28 s × 向量化 loop ≈ **32×**
（20.41 s → 0.64 s）。要再往上只能缓存段落嵌入（重复点击同一文档），
那不是「算得更快」，是「不算」。

**纠正上一轮我的中间结论**：我曾在草稿里写「SimHash 路径 133.8×」，那是对比口径错了
（拿 `np` 数对的耗时 vs `_check_internal_similarity` 含 dict 构造的耗时）。本轮重测已撤回，
以本表为准。

补充（上一轮判「不采纳」的并发）：`async_mode` 仍未测，见文末未测量清单。

## 第 2 轮 · 三 Q2 删掉一半代码

**仍不可达，但可删面从上一轮的「3–4%」精确到 3.9%，且清单从 7 个变 9 个。**<!-- 来源: 本节 `grep -rn "\b$s\b" --include=*.py .` 逐符号零引用统计 -->

公开零引用符号 **9 个 / 292 行**（每个都用 `grep -rn "\b$s\b" --include=*.py .` 确认
**恰为 1 次 = 只有定义本身**）：

| 符号 | 行数 | 位置 |
|---|---|---|
| `CriticalReviewer` | 97 | `core/critical_reviewer.py:37` |
| `create_chapter_buttons` | 46 | `ui/components.py:61` |
| `build_user_prompt` | 39 | `prompts/reference_prompts.py:24` |
| `create_chapter_selector` | 32 | `ui/components.py:27` |
| `inject_ai_participation_text` | 23 | `utils/watermark.py:304` |
| `create_markdown_preview` | 22 | `ui/components.py:134` |
| `get_task_manager` | 13 | `tasks.py:352` |
| `create_progress_bar` | 10 | `ui/components.py:15` |
| `ThreeLineTable` | 10 | `core/models.py:448` |

上一轮漏掉 `CriticalReviewer`(97 行，单项最大) 与 `ThreeLineTable`。
私有方法零调用 1 个 24 行：`utils/plagiarism_checker.py:320 _check_text_similarity_fallback`
（本轮修复前 `_get_cached`/`_set_cache` 也在此列，**已接线，不再算死代码**）。
跨文件重复：`llm/deepseek_client.py`(161) vs `llm/openai_client.py`(148)
`difflib.SequenceMatcher.ratio() = 0.77`，**119/161 行完全相同**，抽基类净省约 100 行。

可删合计 ≈ 292 + 24 + 100 = **416 行 / 10,670 ≈ 3.9%**（`python3 scripts/cloc_lite.py .` 统计，本轮实测），离「一半」差一个数量级。
不删测试凑数，不缩功能凑数。

## 第 2 轮 · 四 Q3 边界与漏洞

**已修（RED→GREEN）三处：**

**① `utils/text_utils.py:175 truncate_text` 违反长度契约（真 bug）。**
原实现 `return text[:max_chars - len(ellipsis)] + ellipsis`，当 `max_chars < 3` 时
负索引让切片退化成「去尾」，返回**比原文更长**。RED（用 `git show HEAD:utils/text_utils.py`
抽旧实现到 `/tmp/fq21/old_text_utils.py` 跑同一组断言）：`max_chars=0: len=14 FAIL`、
`1: len=15 FAIL`、`2: len=16 FAIL` → `3/3 条断言在旧实现上失败 → RED 成立`。
修复（现 `utils/text_utils.py:186-192`）：`if max_chars <= 0: return ""` +
`if len(ellipsis) >= max_chars: return text[:max_chars]`。
新增测试 `tests/test_text_utils.py::TestTruncateText::test_limit_shorter_than_ellipsis`。
原测试 `test_very_short_limit` 用 `truncate_text("很长的文本", 5)` —— 5 ≥ 3，**永远测不到这个边界**。

**② README 口径与引用诚实性门（新增 `tests/test_repo_hygiene.py`，4/4 先红后绿）。**
初始 4 条全红：当前套件声明 6 处写 `195`（实际 202）、文件数写 `6`（实际 9）、
历史行写 `195/195 测试通过` 而 `docs/system-report.md:3` 实际是 `**测试**：189/189`、
以及自检表把 `Report header test count = 195/195` 指向 `docs/system-report.md:3`
（那一行是 `189/189`，即**引用指向反证**）。
门的设计是**从磁盘重算**而不是抄数字：`_actual_suite()` 用 `ast.walk` 数
「测试文件数 + `test_` 函数数」；`_is_historical_claim(line)` 用
「同行含 `历史`/`historical` 或 `\b20\d\d-\d\d-\d\d\b`」区分历史行与当前声明；
`_report_header_count()` 从 `docs/system-report.md:3` 正则取真值并要求 `N == N`。
反证已做：把 README 改回 `195 项单测` → `Ran 4 tests / FAILED (failures=1)`；还原 → `OK`。

**③ LRU 缓存声明了但从未接线（README 承诺 vs 实现）。**
`core/reference_fetcher.py:35` 类 docstring 写「内置 LRU 缓存避免重复 API 请求」，
`README.md:28`/`:41` 也宣称「LRU 缓存」，`_cache`(`:45`)、`_cache_maxsize=200`(`:46`)、
`_get_cached`(`:266`)、`_set_cache`(`:278`) 全部写好 —— 但
`grep -rn "_get_cached\|_set_cache" --include=*.py .` **只命中定义本身，零调用**。
新测试 `tests/test_reference_fetcher.py` RED 原文：
`AssertionError: 2 != 1 : 同一组关键词检索两次，上游 API 只应被请求 1 次，实际 2 次（Semantic Scholar 2 次、Crossref 0 次）`。
修复：`fetch_by_keywords` 里 `cache_key = f"{query}:{limit}"` → 命中即 `return list(cached)`；
末尾 `if result: self._set_cache(...)`（**只缓存非空**，否则一次 429 会让该关键词永久返回空）。
收益实测：`修复前（每次打 API，含 3s 限流）：两次重复检索 3.00s` /
`修复后（第二次命中缓存）：0.00s` / `节省 3.00s`（`_min_request_interval = 3.0`，
`core/reference_fetcher.py:293 _throttle`）。反证测试
`test_different_keywords_are_not_served_from_cache` 保证缓存不合并不同关键词。

**只记录、未修（按纪律写待办）：**

1. `utils/plagiarism_checker.py:320 _check_text_similarity_fallback`（24 行）零调用，
   但文件 docstring 第 7 行把「3. Fallback 纯文本模式」列为三级检查之一 → 承诺的一级从未接线。
2. **SimHash 在同模板中文段落上无判别力**：拿本仓 `README.md` + `docs/*.md` 的真实 37 段
   （平均 181 字）跑 `check_document` → `risk medium / 74 issues` /
   `🟡 中等风险：共检查 37 个段落，发现 74 处疑似重复` —— 这 37 段是同一文档的不同章节，
   本不该判重（阈值 0.60 命中 74/666 = **11.1%**；0.85 命中 0%）。
   配对实验分三种：同 base 同义替换一处 sim 中位 **0.766**、换完全不同主题 **0.531**
   （方向正确，0.60 下 100%/0% 分离）；但「同模板不同数据」合成段（论文正文常见形态，`/tmp/simhash_pairs.py` 配对实验）
   正样本中位 **0.812**、负样本 **0.859**（本轮配对实验实测），**方向反了**，最佳阈值 0.50 时
   召回-误报 = 0.0pp（完全无判别力）；英文对照在 0.85 阈值下召回 91% / 误报 76%（同一 `/tmp/simhash_pairs.py` 对照段）。
   结论：SimHash 只区分「词表差异大」的文本，对同领域同模板段落无效。
3. **issues 无上限放大成 UI 字符串**：n=300 → 44850 条，`ui/callbacks.py:809-822` 逐条拼
   markdown（每条 3 行 + 两个 80 字 preview）。我按 `ui/callbacks.py:800-822` 的原样逻辑
   复算渲染结果：**10,912,652 字符 = 19,220,174 字节 = 18.33 MiB**（按 `ui/callbacks.py:800-822` 原样复算，中文 UTF-8 3 字节/字），
   一次性塞进 Gradio Textbox，无截断/无 top-K/无分页。段落数增长时是平方增长：
   n=120 → 7140 条、n=300 → 44850 条（`check_document` 纯 SimHash 分支 n=300 实测 438 ms）。
4. `llm/base.py:100 create_llm_client` 空 Key 不 fail-fast：`os.environ.pop('DEEPSEEK_API_KEY')`
   后调用 → `返回了实例: DeepSeekClient`、`cfg.llm_api_key = ''`，错误延迟到第一次 HTTP。
   （上一轮已记，本轮复现确认。）
5. `core/stats_engine.py:103 recommend_tests(self, data, columns)` 参数顺序反直觉
   （先数据后列名），按直觉调用报 `TypeError: object of type 'int' has no len()`；
   `run_test(self, data, columns, test_type, col_a, ...)`(`:175`) 5 个位置参数。
6. `load_config()` 里 `async_mode` 仍直读 `os.getenv("ASYNC_MODE", ...)`，未走前任加的
   `_env_str`(`config.py:50-64`) → `.env` 写 `ASYNC_MODE=` 会被静默判 False。**低置信（未实测）**。

**不是漏洞（已核，作为对照）**：`core/history_store.py:59 save()` 用
`with self._lock: with self._get_conn()` + 参数化 SQL；40 线程 × 5 次 = 200 次并发写 →
`errors: 0, count = 200`。

## 第 2 轮 · 五 Q4 假设无限时间重审方案

若从头设计，改三件事（按收益排序）：

1. **查重不该用 SimHash**。上面第 2 条的配对实验说明它对同模板段落方向都反了。
   正确形态：分段 → 句向量 + 一次矩阵乘（同时拿到 O(n²) 的全部相似度，**不再逐对调 cos_sim**）
   → 再用 MinHash/LSH 或阈值聚类把 pair 压成「重复簇」，而不是 44850 条 pair 平铺。
   簇级输出同时解决第 3 条的 18.3 MiB 渲染问题。
2. **重模型进程级单例**。`PlagiarismChecker()` 每次重建占 84.7%（n=200）到 99.3%（n=120）的墙钟，
   这是纯架构浪费；一个模块级 `_get_checker()` 惰性单例就能消掉那 17.28 s，且不需要碰算法。
3. **「声明 → 实现 → 门」三者同源**。本轮三处修复里有两次是「声明与实现不一致」
   （README 195 vs 实际条数、README 宣称 LRU 缓存但零调用）。现在的 `tests/test_repo_hygiene.py`
   是事后补的补救；正解是让 README 里的每个数字都由生成器写入，人只写 `{{suite_size}}`。

## 第 2 轮 · 六 Q5 顶级工程师打磨（只列有判据的差距）

1. `truncate_text` 的长度契约已修并加边界测试（见上）。此前它是**静默错**：
   调用方传小预算会拿到更长字符串，没有任何异常。
2. 数字单一来源：`eval/cases.jsonl` 的 TST-01 是套件规模快照，加一个测试文件就要同步
   三处（`7|195|63` → `8|200|63` → `9|202|63`），实际踩坑三次（19/20 → 20/20 → 又因新增测试文件再红一次）。
   **这个门自己把结论证明了**：加完 `test_repo_hygiene.py` + `test_reference_fetcher.py` 后，
   它立刻红着报「README 声明的 200 与实际 202 不符」——写死的数字必然漂移。
   应改为运行时计算，而不是把数字写进期望值。
3. `docs/system-report.md:290` 的目录树仍写 `6 files, 189 tests`，README 已说 202 ——
   报告是历史快照可以保留 189，但必须在该文件显式标注「历史快照，当前口径见 README」。
4. CI 两个测试入口并存（`checks.yml:17` 用 `unittest discover`、`ci.yml:41` 用 pytest），
   且 pytest 在仓根会 INTERNALERROR（`gradio/oauth.py:13` 导入 `HfFolder`）。
   加一个 `pytest.ini: testpaths = tests` 是一行成本。
5. 反证纪律：本轮三个新门都做了反证（旧实现 RED、篡改 README RED、不同关键词不合并），
   没有一个是「只绿不红」的装饰。

## 第 2 轮 · 七 待办（按性价比）

1. **[高] `PlagiarismChecker` 进程级单例**：`ui/callbacks.py:799` 改 `_get_checker()`。
   收益实测：ctor 17.28 s → ~0（本轮 ctor 计时），占一次查重 20.41 s 的 84.7%（`/tmp/ctor_bench.py` 计时）；成本 ~10 行 + 1 条测试。
   判据：同一次会话点两次查重，第二次不再出现 `Loading SentenceTransformer` 日志。
2. **[高] `_check_sentence_similarity` 的两两比较改一次矩阵乘**（`utils/plagiarism_checker.py:306`，
   原型本轮已写并复算过 `pairs_over_0.60` 完全一致）。内核 255×、函数整体 6×；
   成本 ~15 行。**注意**：`_check_internal_similarity`(`:223`) 不要照搬向量化——
   本轮实测 numpy 位矩阵更慢（n=300: 63.4 ms vs 纯 Python 21.2 ms），那条路要改的是
   「别生成 44850 条 issue」而不是「算得更快」。
3. **[中] issues 截断 + 分页**：`check_document` 返回 top-K 或按重复簇聚合，
   避免 18.3 MiB 字符串；判据 `len(report_chars) < 200_000`（n=300 场景，现状 10,912,652）。
4. **[中] `llm/base.py:100` 空 Key fail-fast** + 反证测试（上一轮已列，仍未做）。
5. **[中] 删 9 个零引用符号（292 行）+ `_check_text_similarity_fallback`（24 行）**，
   或反向接线（fallback 在 docstring 里是被承诺的一级）。二选一，不许悬空。
6. **[低] `pytest.ini: testpaths = tests`**；CI 二选一。
7. **[低] `load_config()` 的 `async_mode` 走 `_env_bool`**，并实测 `ASYNC_MODE=` 空值。
8. **[低] `llm/*_client.py` 抽基类**，消掉 119/161 行重复。

未测量（两轮累计）：真实 LLM 生成（无 `DEEPSEEK_API_KEY`，需 3–4 分钟/篇）；
`async_mode` 并发收益；`_get_cached/_set_cache` 之外的反射/动态调用面（低置信，仅静态 grep）；
GPU 上 `st_model.encode` 耗时（本机 CPU，n=300 为 1.57 s）。

## 落地记录（2026-12-05 第三轮）

- 待办 6 已做：新增 `pytest.ini`（`testpaths = tests`），`.github/workflows/checks.yml`
  安装 pytest 并改跑 `python -m pytest -q`（commit `e8e1521`）；仓根 `python -m pytest -q`
  → **202 passed in 3.24 s**，不再导入 `app.py`/gradio（修前 INTERNALERROR 的根因即此）。

## 落地记录（2026-12-05 第四轮）

- 待办 7 已做：新增 `config.py::_env_bool`，`async_mode=_env_bool("ASYNC_MODE", DEFAULT_ASYNC_MODE)`；
  空/空白=默认，1/true/yes/on=真，0/false/no/off=假，其他 ValueError（旧实现裸 os.getenv，
  `on` 不支持且拼错静默关闭）。`tests/test_config.py::TestEnvBool` 4 条。
- 套件 202→206（新增 4 条）；README 全部当前口径、live 表时间、`eval/cases.jsonl` TST-01
  同步为 `9|206|63`；仓根 `python -m pytest -q` → **206 passed**，eval **20/20**。
