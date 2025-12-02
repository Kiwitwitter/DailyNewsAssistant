# Daily News Assistant

个人每日自动化情报机器人 (Personal Daily Intelligence Bot)

自动从 Bing Search API 获取新闻数据，利用 LLM (Google Gemini) 进行主编级别的清洗、去重和摘要，最终输出高信噪比的简报。支持通过 Firebase Cloud Messaging 向 iOS/Android 设备推送通知。

## 功能特性

- **自动化新闻抓取**: 基于配置的多路并行抓取，支持 Bing News Search API
- **智能预处理**: 黑名单过滤、时间窗校验、URL 去重
- **AI 摘要引擎**: 使用 Google Gemini 进行事件聚合、优先级分级、摘要生成
- **定时任务**: 支持 Unix cron 表达式，灵活配置执行时间
- **推送通知**: 支持 iOS 和 Android 设备推送 (FCM)
- **RESTful API**: 提供完整的 API 接口供移动应用调用

## 技术栈

- **Python 3.11+**
- **FastAPI** - Web 框架
- **SQLAlchemy** - ORM (SQLite)
- **APScheduler** - 定时任务 (支持 cron 表达式)
- **Google Gemini** - LLM 摘要引擎
- **Firebase Admin SDK** - 推送通知
- **Docker** - 容器化部署

## 快速开始

### 1. 环境准备

```bash
# 克隆项目
git clone <repository-url>
cd DailyNewsAssistant

# 创建虚拟环境
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# 或 .venv\Scripts\activate  # Windows

# 安装依赖 (开发模式)
pip install -e ".[dev]"
```

### 2. 配置

复制并编辑环境变量文件：

```bash
cp .env.example .env
```

编辑 `.env` 文件，填入你的 API 密钥：

```env
BING_API_KEY=your_bing_api_key
GEMINI_API_KEY=your_gemini_api_key

# Cron 表达式 (可选，默认每天早8点)
SCHEDULER_CRON="0 8 * * *"
```

### 3. 运行

#### 本地运行

```bash
# 使用入口命令
daily-news

# 或直接运行
python -m daily_news_assistant.main

# 或使用 uvicorn
uvicorn daily_news_assistant.main:app --reload
```

#### Docker 运行

```bash
# 构建并启动
docker-compose up -d

# 查看日志
docker-compose logs -f

# 停止
docker-compose down
```

### 4. 访问

- API 文档: http://localhost:8000/docs
- 健康检查: http://localhost:8000/health
- 调度器状态: http://localhost:8000/scheduler

## Cron 表达式

支持标准 Unix cron 格式: `minute hour day month day_of_week`

```bash
# 示例
"0 8 * * *"      # 每天早上 8:00
"0 8,20 * * *"   # 每天 8:00 和 20:00
"*/30 * * * *"   # 每 30 分钟
"0 9 * * 1-5"    # 工作日 9:00
"0 */4 * * *"    # 每 4 小时
```

## API 接口

### 报告 API

| Method | Endpoint | 描述 |
|--------|----------|------|
| GET | `/api/v1/reports` | 获取报告列表 |
| GET | `/api/v1/reports/latest` | 获取最新报告 |
| GET | `/api/v1/reports/date/{date}` | 获取指定日期报告 |
| POST | `/api/v1/reports/generate` | 手动触发生成 |
| GET | `/api/v1/reports/config/feeds` | 获取 Feed 配置 |

### 设备 API

| Method | Endpoint | 描述 |
|--------|----------|------|
| POST | `/api/v1/devices/register` | 注册设备 |
| GET | `/api/v1/devices/{id}` | 获取设备信息 |
| PUT | `/api/v1/devices/{id}` | 更新设备 |
| DELETE | `/api/v1/devices/{id}` | 注销设备 |

### 系统 API

| Method | Endpoint | 描述 |
|--------|----------|------|
| GET | `/health` | 健康检查 |
| GET | `/scheduler` | 调度器状态 |

## Feed 配置

编辑 `config/feeds.yaml` 自定义新闻源：

```yaml
feeds:
  - id: "tech_ai"
    title: "AI & Tech"
    bing_query: "LLM OR 'AI Agent' OR 'GPT'"
    market: "en-US"
    freshness: "Day"
    count: 30
    priority: "high"
```

## 开发

```bash
# 安装开发依赖
pip install -e ".[dev]"

# 运行测试
pytest

# 带覆盖率
pytest --cov=src/daily_news_assistant

# 代码检查
ruff check src tests
ruff format src tests

# 类型检查
mypy src
```

## 项目结构

```
DailyNewsAssistant/
├── src/
│   └── daily_news_assistant/
│       ├── __init__.py
│       ├── main.py             # FastAPI 入口
│       ├── config.py           # 配置管理
│       ├── py.typed            # PEP 561 类型标记
│       ├── models/             # 数据模型
│       ├── services/           # 核心服务
│       ├── api/                # API 路由
│       ├── tasks/              # 定时任务
│       └── utils/              # 工具函数
├── tests/                      # 测试
├── config/
│   └── feeds.yaml              # Feed 配置
├── data/                       # 数据目录 (运行时生成)
├── pyproject.toml              # 项目配置
├── Dockerfile
├── docker-compose.yml
└── README.md
```

## License

MIT
