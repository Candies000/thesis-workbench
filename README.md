# 毕业论文全流程工作台

北华航天工业学院 · 经济管理学院 · 电子商务 · 2027 届

覆盖 **开题报告 → 文献综述 → 文献翻译 → 中期检查 → 润色降重 → 最终修订** 六个环节的本地工作台，
并内置 **AI 写作**（输入题目与大纲 → 规划章节 → 逐章写正文 → 润色 + 中英文摘要 →
导出 Word 与 LaTeX）与 **提示词库**（17 条电商定制提示词，覆盖翻译、润色、
去 AI 味、图表、审稿）。

规则全部来自教务处与经管学院官网公开文件，每条都标注出处。

## 快速开始

| 场景 | 做法 |
|---|---|
| 启动工作台 | 运行 `python server/run.py`，再打开 `http://127.0.0.1:8765/` |
| 要用 AI 写作 | 启动同一个本地服务即可，页面和 API 共用 `http://127.0.0.1:8765/` |
| 要改代码 | 修改 `src/` 后运行本地服务预览 |
| 改完出包 | `npm run build` |
| 跑测试 | `npm test`（前端 149 项）· `npm run test:server`（后端 56 项） |
| 重新生成 Word 模板 | `npm run templates`（需 `pip install python-docx`） |

前端零依赖：不需要 `npm install`，只用 Node 内置模块与浏览器原生能力。
AI 写作服务需要 Python 3.10+。依赖可用 `pip install -r server/requirements.txt` 安装。缺少 `python-docx` 时，工作台和文献库仍可启动，但 Word 导出会提示安装该依赖。

## 提示词库

内置 [awesome-ai-research-writing](https://github.com/Leey21/awesome-ai-research-writing)
的 17 条提示词，已按「电子商务 · AI+电商（本科毕业论文，Word 为主）」定制。
侧栏进「提示词库」，复制后把末尾 `[在此处粘贴…]` 换成自己的内容即可。

| 分组 | 条数 | 用途 |
|---|---|---|
| 翻译与重组 | 4 | 中英互译、把零散想法重组成规范段落 |
| 表达润色 | 2 | 只改语言不改观点 |
| 篇幅微调 | 2 | 缩写 / 扩写 5%～12%，卡字数用 |
| 检查与去 AI 味 | 3 | 定稿前红线审查、降低 AIGC 痕迹 |
| 图表与标题 | 4 | 选图表、画架构图、出中英图表题 |
| 数据分析 | 1 | 把回归结果写成分析正文 |
| 整体审稿 | 1 | 以评阅教师视角审视全文 |

**接入时原文一字未改**，只做了两件事：

1. 在每条的输入段之前插入「工作台护栏」——学校规范要点 + 防编造约束，
   优先级高于原文 Constraints。启动自检会强制校验每条都带护栏且位置正确，
   防止外部提示词绕过工作台「不代写、不编造」的既有约定。
2. 补充元数据：分组、适用环节、输入输出形态、与学校规范的衔接说明。

**与 AI 写作页互补**：提示词库处理你已经写好的文字，AI 写作页负责从大纲生成初稿。

## 自定义模板与规则版本

「模板与资料」页支持上传 `.docx` / `.dotx` 自定义 Word 模板。上传后可以设为当前模板，Word 导出会以该文件的样式和页面设置为基底。模板文件保存在本机 `server/user_templates/`。

同一页面支持上传学校规范或通知原件，并登记届次、生效日期、适用说明和已经人工核对过的关键指标。激活规则版本后，前端自查工具会采用其中的指标。原件只作为证据保存，系统不会直接从 PDF 自动改写硬性规则，避免 OCR 或文本解析误读学校要求。规则原件保存在 `server/rule_sources/`。

## 文献库与引用同步

每个论文项目都有独立文献库。先在「文献库」页面录入自己真实阅读过的文献，复制系统提供的 `[@文献ID]` 标记放入正文，完成章节后点击「同步全文引用编号」。系统按全文首次出现顺序改为 `[1]`、`[2]` 等顺序编码，并在 Word / LaTeX 导出时生成参考文献表。已有的 `[1]` 数字引用无法自动判断对应文献，首次同步后必须人工复核。

## AI 写作

### 启动

```bash
python server/run.py            # 默认 http://127.0.0.1:8765
python server/run.py --port 9000
```

模型密钥按下面的顺序查找，先到先得：

1. 进程环境变量
2. `server/.env`（复制 `server/.env.example` 后填写）
3. 项目根 `.env`
4. `D:\AIWrite\.env` —— 装了 AIWrite 就直接复用，不必重复填

启动后打开 `http://127.0.0.1:8765/`，侧栏进「AI 写作」。页面和 API 都由本地服务提供。

### 链路

```
题目 + 大纲  →  思考模型规划章节  →  写作模型逐章写正文  →  润色  →  中英文摘要  →  导出
```

- **大纲可以先让 AI 生成再人工改**：只写章标题，点「AI 规划小节」，模型补齐小节、字数与写作要点。
- **断点续写**：已有草稿的章自动跳过，中断后重跑只补没写的。
- **单章重跑**：章节表里每章的「重跑」只重写这一章。
- **跳过润色**：一键把草稿直接定为终稿。
- **导出**：Word 按 2022 撰写规范排版（含封面/声明/目录/成绩单），LaTeX 用 XeLaTeX + ctex 编译。

### 防编造护栏

AI **不会**编造参考文献条目、数据或案例：

- 正文里的 `[1]` 只是引用位置占位，每章末尾会列出该章需要你补哪些真实材料；
- 导出时参考文献区按章列出待补清单，并提醒定稿时重新连续编号；
- 图表以 `【待补】` 占位，图题按章编号（图2-3 / 表2-3）。

## 目录结构

```
论文工作台/
├── dist/index.html            构建产物：仅用于构建回归，不作为启动入口
├── src/                       源码（可直接打开，也可被构建）
│   ├── index.html             入口。资源加载顺序的唯一清单
│   ├── styles/                5 个样式表
│   │   ├── tokens.css           设计令牌：颜色/圆角/字体/尺寸
│   │   ├── base.css             重置与基础排版
│   │   ├── layout.css           顶栏/侧栏/栅格
│   │   ├── components.css       卡片/按钮/表单/清单/表格/时间轴
│   │   └── responsive.css       自查工具样式 + 窄屏适配
│   └── scripts/
│       ├── core/                内核
│       │   ├── namespace.js       命名空间 TW 与容器
│       │   ├── api.js             AI 写作服务的 HTTP 客户端
│       │   ├── config.js          路径与目标值配置
│       │   ├── dom.js             转义/选择器/提示/剪贴板
│       │   ├── store.js           状态与 localStorage 持久化（含 v1 迁移）
│       │   ├── progress.js        进度计算
│       │   └── io.js              导入/导出/清空
│       ├── data/                纯数据，不含任何渲染逻辑
│       │   ├── sources.js         规则出处常量
│       │   ├── stages/            六个环节，文件名即流程顺序
│       │   │   ├── 01-proposal.js … 06-final.js
│       │   │   └── index.js         结构自检 validate()
│       │   ├── timeline.js        时间轴与风险提示
│       │   ├── rules-content.js   规则库 13 组
│       │   ├── overview.js        待确认事项、硬指标速查
│       │   ├── files.js           模板与资料清单
│       │   └── promptlib.js       提示词库 17 条 + 自检
│       ├── checker/             文本自查
│       │   ├── rules.js            21 条规则（纯函数）
│       │   └── engine.js           上下文构建、类型筛选、汇总
│       ├── pages/               渲染层：输入数据，输出 HTML 字符串
│       │   ├── components.js       可复用片段
│       │   └── stage/overview/timeline/checker/rules/files/aiwrite/promptlib.js
│       └── app/                 应用层
│           ├── nav.js             页面清单与侧栏
│           ├── router.js          路由与事件绑定
│           └── boot.js            启动与致命错误兜底
├── assets/templates/          7 套 Word 模板（由 tools 生成）
├── server/                    AI 写作服务（FastAPI）
│   ├── run.py                 启动入口
│   ├── app.py                 接口：项目/大纲/写作/润色/摘要/导出
│   ├── config.py              模型配置与环境变量查找
│   ├── llm.py                 OpenAI 兼容模型客户端（httpx）
│   ├── models.py              论文与章节模型
│   ├── outline.py             大纲解析、编号重排、字数分配
│   ├── prompts.py             提示词（学校规范 + 防编造护栏）
│   ├── pipeline.py            规划/写作/润色/摘要，断点续写
│   ├── markup.py              轻量标记解析（Word 与 LaTeX 共用）
│   ├── render_docx.py         按规范导出 Word（复用 docx_kit）
│   ├── render_latex.py        导出 LaTeX
│   ├── store.py               项目 JSON 持久化
│   └── tests/                 56 项离线测试（不调真实模型）
├── tools/
│   ├── build.mjs              内联构建 + 产物一致性校验
│   ├── docx_kit.py            Word 排版内核（模板与 AI 导出共用）
│   └── build_templates.py     Word 模板生成（python-docx）
├── tests/
│   ├── harness.js             Node 内加载浏览器脚本的最小 DOM 桩
│   ├── data.test.js           数据结构与文件清单
│   ├── checker.test.js        每条规则的正反向用例
│   ├── render.test.js         渲染、转义、交互回调
│   ├── aiwrite.test.js        AI 写作页与 API 客户端（含假服务交互）
│   ├── promptlib.test.js      提示词库结构、护栏不变量、筛选
│   ├── store.test.js          持久化、迁移、导入导出
│   ├── build.test.js          产物自包含与路径可解析
│   └── e2e/smoke.py           真实浏览器冒烟 + 新旧等价性比对
├── docs/
│   ├── RULES.md               规则出处与判定口径说明
│   └── CHANGELOG.md           重构改动记录
├── _legacy/index.html         重构前的单文件快照，仅用于回归比对
├── package.json
├── .gitignore
└── .editorconfig
```

## 分层约定

```
数据 (data)  →  规则 (checker)  →  渲染 (pages)  →  应用 (app)
```

- **data** 只放数据，不含任何函数逻辑（`stages/index.js` 的自检除外）。
- **checker/rules.js** 里每条规则都是纯函数：只读上下文，不碰 DOM，可在 Node 里单测。
- **pages** 只把数据拼成 HTML 字符串，不直接操作 DOM；用户输入一律经 `TW.dom.esc` 转义。
- **app** 负责导航、路由、事件绑定与启动。

跨层调用只允许「上层调下层」。`pages` 不得反向写 `data`。

## 前端启动方式

前端现在由 FastAPI 以多文件形式提供。运行 `python server/run.py` 后访问根地址即可，开发时直接修改 `src/` 下的 HTML、CSS 和 JavaScript 文件，刷新浏览器就能看到变化。`dist/index.html` 只保留为构建回归产物，不作为工作台入口。

## 常用命令

```bash
npm run build        # 生成 dist/index.html
npm test             # 前端 149 项单元测试
npm run test:server  # 后端 56 项单元测试（不调真实模型）
npm run check:dist   # 校验 dist 是否与源码一致
npm run verify       # 构建 + 前端测试 + 产物校验 + 后端测试
npm run templates    # 重新生成 Word 模板
npm run server       # 启动 AI 写作服务
npm run test:e2e     # 真实浏览器冒烟（需 playwright）
```

## 数据与隐私

- 所有状态存在浏览器 `localStorage` 的 `nciae_thesis_v2` 键下，不联网、不上传。
- 文本自查在本地执行，粘贴的论文内容不会离开本机。
- **AI 写作会把题目、大纲与正文发给所配置的模型服务商**（默认 DeepSeek）。
  服务只监听 `127.0.0.1`，项目与导出文件都存在本机 `server/projects/`、`server/exports/`。工作台通过 FastAPI 提供 `src/index.html` 和 `src/styles`、`src/scripts` 多文件资源，不再把单文件 `dist/index.html` 作为启动入口。
- 模型密钥只存在 `.env` 里，`/api/health` 只回传密钥长度，不回传明文。
- 换电脑或清缓存前，用右上角「导出进度」备份 JSON。
- 从单文件版本升级时，`nciae_thesis_v1` 的旧数据会自动迁移并清理。

## 已知边界

- AI 写作产出的正文必须自己核对：模型不会编造文献与数据，但论述是否成立需要你判断。
- 提示词库里的「去 AI 味」只是降低机器痕迹，不等于通过学校 AIGC 检测；阈值以学院通知为准。
- 各章的 `[n]` 引用占位是章内编号，定稿时要合并成全文连续编号。
- 文字复制比**无法**在本地测算，只能在维普系统检测。
- AIGC 检测阈值学校公开通知未给数值，须以学院/导师通知为准。
- 官方公开页面没有现行可编辑的 Word 论文模板，本项目的模板是按规范参数生成的，
  正式封面仍以教务处/学院下发为准。
