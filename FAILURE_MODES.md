# 失败方式

本文件说明这个工具会在哪里失败，以及哪些旧说法没有仓库内的证据。`make check` 不把下面的历史数字当作结果。

## A/B/C 标记没有接到输出

`utils/watermark.py` 定义了 `AIParticipationTracker` 和 `inject_ai_participation_text`。全仓库没有别的文件调用它们。因此不能说生成的 DOCX 带有 A/B/C 三级参与度标记。水印文字和文末免责声明是接到输出上的；`tests/test_e2e_mock.py` 会检查文中出现「免责声明」。

## 输出不是学位论文

生成的 DOCX 带水印，文末有免责声明。声明包含「严禁将生成内容直接作为学位论文提交」，并写明本系统不能防止编造数据，也不能防止抄袭。查重预检、文献检索和盲审都不是学术诚信保证。把文件交给学校，不能解释成系统已经审过。

## 编造数据

`prompts/chapter_prompts.py` 要求对比数据和测试结果写成具体表格，并注明来源。没有任何代码把这些数字和一份数据集核对。模型仍然可以写出像实验结果的句子。不能防止编造数据。

## 抄袭与查重

`utils/plagiarism_checker.py` 比较的是本文段落；调用方如果另外传入参考文本，才会做外部比较。装了 `sentence-transformers` 时，第一次构造检查器还可能下载模型权重。`make check` 不构造这个检查器，也不下载模型。界面上的查重报告会重复「不能防止抄袭」。未发现内部重复不是原创证明，也不是学校查重报告。

## 文献

`core/reference_fetcher.py` 会请求 Semantic Scholar 和 Crossref。`make check` 不调用它们。三次历史运行没有把参考文献列表提交进仓库。检索失败时代码可以退回空列表或另一个 API，正文里的编号引用仍可能是模型写的。所以不能称这些运行「使用了真实文献」。

## 费用

仓库里没有 token 账本。`run_e2e_v3.py` 不计算人民币，也不记录输入输出 token。`docs/system-report.md` 写过单篇约 ¥0.05 到 ¥0.06、总 token 约 32,000–34,000、以及对照 GPT-4o 的 ¥1.50。这些是叙述里的单价假设，不是从日志复算出来的，不能当成一般成本。

## 盲审分数

`docs/system-report.md` 第 5.2 节写了创新性 16/10、判定 reject，方法 32/10、规范性 27/10，判定都是 major_revision。仓库里没有这份盲审的 JSON 或 Markdown 原文。`run_e2e_v3.py` 不跑盲审。分数写成「x/10」时，16 和 32 都大于 10，原文没有解释这个刻度。因此不能说评审代理稳定地区分工程报告和学术研究。

## 历史三次生成

同一份报告的表格写过三次同一主题（码头船只出行管理）的结果，其中包括总字数 17,056、17,486、18,809，耗时 201s、207s、256s，DOCX 表格数 0、1、6，参考文献 16、15、12。`data/output/` 在 `.gitignore` 里，git 没有跟踪这些输出。`run_e2e_v3.py` 把上一轮的 `17,486` 和 `207s` 写死在打印语句里，而不是从日志读出来。报告里的示例输出还写过「表格: 4」，和表中的 6 张表不是同一个数。这些数字已从 README 撤回。

## 验收题库

`eval/cases.jsonl` 的 `TPL-02` 读取 `data/templates/20261112_094756_source.docx`。该文件不在树里。直接执行这道题的代码时，解析器发现文件不存在，退回默认样式，得到的字符串是 `默认模板|31.7|黑体`，和题目里写的期望值相同。所以缺这个文件并不会让这一题变红；题目正文说的「12 字节占位 docx」也没有被真正打开。

`eval/run-report.json` 是以前一次运行留下的记录。`make check` 不跑这套题，也不安装 scipy、networkx 或 openai。本页不把那份记录当成刚刚复算的结果。

## 离线检查本身的限度

`make check` 只核对 README 表里的计数：单元测试是否通过、测试函数有多少、有没有被跟踪的 `data/output/` 文件、`.log`、`data/` 下带 review 的文件、免责声明里的三句伦理边界，以及 `config.py` 的 `APP_VERSION`。测试使用预制的模型响应。通过不等于成稿质量。

`python check_env.py` 会在缺少 `.env` 时从示例复制一份，并按 `requirements.txt` 检查一长串依赖，其中包含可选包。它不是 `make check`，也不证明生成结果。

## 版本曾经不一致

启动横幅曾经写 v2.0，参数说明写 v2.1，文档写 v2.2。现在界面和 `app.py` 都引用 `config.py` 的 `APP_VERSION`。历史报告里的 v2.0 / v2.1 列是当时的叙述标签，不是当前版本。

## 密钥与路径

`.env` 被 git 忽略。`.env.example` 里的 key 是空的。测试使用假的 `sk-test` 字符串。没有发现写死的本机用户目录。`data/templates/` 里的 docx 是样式来源，不是上面三次生成的产物，本检查没有把它们的正文当成结果。

[历史使用说明与结果（非当前验收数据）](https://github.com/aidless/thesis_auto_generator/blob/4052449747a68f4ca090fd5da3775baea92457e2/README.md)
