产品需求文档：个人每日自动化情报机器人 (Personal Daily Intelligence Bot)
1. 项目概述 (Executive Summary)
本系统旨在构建一个高度定制化的“无头”新闻聚合与简报生成服务。它通过自动化脚本每日从 Bing Search API 获取原始数据，利用 LLM 进行主编级别的清洗、去重和摘要，最终输出一份高信噪比的 Markdown 简报。

核心痛点：解决手动浏览多个新闻源带来的时间浪费和信息过载。

目标用户：高级软件工程师 / 个人投资者。

关键指标：

相关性 (Relevancy)：内容必须严格匹配预设的关注领域（Tech/Finance）。

去噪比 (Signal-to-Noise)：有效剔除营销软文、重复报道和无关八卦。

2. 系统架构 (System Architecture)
系统采用 ETL (Extract, Transform, Load) 模式设计，无前端界面，纯后端运行。

Extract (数据摄入): Bing News Search API (Azure)。

Transform (智能处理): Python (逻辑层) + LLM (语义层)。

Load (分发交付): Markdown Report -> IM/Email。

3. 详细功能需求 (Functional Requirements)
3.1 数据源配置与摄入 (Data Ingestion)
系统需支持基于配置文件的多路并行抓取。

源接口: 强制使用 Bing News Search API v7。

配置粒度: 支持定义多个 Topic，每个 Topic 独立配置以下参数：

Query: 支持 Bing 高级搜索语法（如 site:, OR, AND, -）。

Market: 区分 en-US (科技/金融) 和 zh-CN (本地/时政)。

Freshness: 限制时间窗口（如 Day, Week）。

Count: 单次请求返回条目上限。

3.2 预处理与清洗 (Pre-processing)
在将数据送入 LLM 之前，必须进行确定性的逻辑清洗以节省 Token 和提高质量。

黑名单过滤: 支持基于 provider (媒体源) 和 title (关键词) 的黑名单机制（例如：屏蔽 PRNewswire 或包含 “Best Deals” 的标题）。

元数据提取: 从 API 响应中仅保留 name (标题), description (摘要), url, datePublished, provider 字段。

时间窗校验: 再次校验 datePublished，丢弃超过 24 小时的数据（防止 API 返回旧闻）。

3.3 智能摘要引擎 (Intelligence Engine)
这是系统的核心，通过 LLM (GPT-4o/Claude 3.5) 执行“主编”职能。

输入: 清洗后的 JSON 列表。

处理逻辑 (Prompt Requirements):

事件聚合 (Event Clustering): 识别同一事件的不同来源报道，将其合并为一个条目。

权重分级 (Priority Scoring):

P0 (Critical): 全球重大突发、OpenAI/Google 等核心科技公司的重大发布、美联储决议。

P1 (Important): 行业趋势、股市大幅波动。

P2 (Ignore): 甚至在 Prompt 层级再次过滤掉非实质性新闻。

摘要生成:

科技类：保留英文专业术语（LLM, Agent, Zero-shot）。

金融类：关注数字变化和直接因果。

字数限制：每条聚合新闻不超过 100 字。

格式规范: 必须输出标准 Markdown，链接格式为 [Source Name](URL)。

3.4 交付格式 (Output & Delivery)
系统需生成结构化的 Markdown 文本，包含以下板块：

💡 TL;DR (Executive Summary)

一句话概括今日最重要的单一事件（如有）。

🌍 全球 / 宏观 (Global & Macro)

覆盖地缘政治、美联储动态、全球市场大势。

🤖 硬核科技 (Tech & AI)

针对 SWE 优化的技术新闻，过滤掉大众消费数码（如手机壳评测）。

💰 市场动态 (Markets)

个股异动（NVDA, TSLA 等）或加密货币关键点位。

4. 逻辑策略规范 (Logic Specifications)
4.1 错误处理与降级 (Error Handling)
API 失败: 若 Bing API 返回非 200，记录错误日志并发送简短报警，不阻断其他 Topic 的抓取。

内容为空: 若经过清洗后无新闻（周末或假期），Bot 应输出“今日无重大关注事件”，而不是强行生成空内容或编造内容。

LLM 幻觉控制: 在 Prompt 中明确约束——“仅基于提供的 Context 总结，若信息不足以支撑摘要，直接列出标题和链接。”

4.2 隐私与合规 (Privacy & Compliance)
不存储原始新闻的正文数据。

API Key 与 LLM Key 必须通过环境变量注入，严禁硬编码。

5. 配置示例 (Configuration Schema)
系统行为应完全由一份配置文件（如 config.yaml）驱动：

YAML

# 逻辑层配置定义
system:
  cron: "0 8 * * *"  # 每天早8点运行
  deduplication_threshold: 0.8 # 相似度阈值

# 关注源定义 (核心业务逻辑)
feeds:
  - id: "tech_core"
    title: "AI & Tech"
    bing_query: "LLM OR 'AI Agent' OR 'Transformer' site:techcrunch.com OR site:arxiv.org"
    market: "en-US"
    priority: "high"

  - id: "finance_macro"
    title: "Market Moves"
    bing_query: "Fed Rate OR 'Nvidia' OR 'Crypto' category:Business"
    market: "en-US"
    priority: "medium"

  - id: "global_top"
    title: "Global Headlines"
    bing_query: "top stories"
    market: "zh-CN"
    priority: "low"
