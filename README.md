# 智能体中台 (Smart Agent Middleware)

这是一个基于 FastAPI 和 Vue.js 构建的轻量级智能体中台系统。它提供了一个统一的界面来管理、展示和访问各种 AI 智能体（如 Dify 上的应用），支持智能体的分类、搜索、访问统计以及一键集成。

## 📋 项目简介

该项目旨在解决企业或团队内部多智能体分散、难以管理和查找的问题。通过统一的中台，用户可以快速找到所需的智能体工具，管理员可以方便地通过配置文件（YAML）快速发布和管理智能体。

### ✨ 核心功能

*   **智能体超市**：直观的卡片式布局展示所有智能体，支持按分类（Tags）筛选。
*   **快速搜索**：支持通过名称、描述或分类快速检索智能体。
*   **无缝集成**：通过 iFrame 嵌入方式，无缝运行 Dify 等平台的 Web App。
*   **最近使用**：自动记录并展示用户最近访问的智能体，方便快速直达。
*   **后台管理**：
    *   **快速发布**：支持直接粘贴 Dify 导出的 YAML 配置文件来创建智能体。
    *   **访问日志**：记录详细的访问日志（用户 IP、时间、访问的智能体），便于审计和分析。
    *   **权限控制**：基于简单 Token 的管理员权限验证。

## 🛠️ 技术栈

*   **后端**：Python (FastAPI), SQLAlchemy, PyMySQL
*   **前端**：原生 HTML/JS, Vue.js 3 (CDN), TailwindCSS (CDN), Lucide Icons
*   **数据库**：MySQL
*   **部署**：Uvicorn

## 🚀 快速开始

### 1. 环境准备

确保你的服务器已安装：
*   Python 3.8+
*   MySQL 5.7+

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 数据库配置

1.  创建一个 MySQL 数据库（例如 `agent_platform`）。
2.  导入 `schema.sql` 初始化表结构（或者直接运行程序，ORM 会自动建表）。
3.  复制 `.env.example` (如果有) 或直接创建 `.env` 文件，配置数据库连接：

```ini
# .env 文件
# 注意：正式环境请修改默认密码
DB_URL=mysql+pymysql://root:your_strong_password@localhost/agent_platform
ADMIN_TOKEN=your_secure_admin_token
```

### 4. 运行服务

```bash
python main.py
```

服务默认运行在 `http://0.0.0.0:8000`。

## 📖 使用指南

### 访问必读

*   **普通用户**：直接访问首页，浏览或搜索智能体，点击即可开始对话。
*   **管理员**：点击右上角的设置图标 ⚙️，输入 `.env` 中配置的 `ADMIN_TOKEN` 即可解锁管理功能。

### 添加智能体 (管理员)

1.  登录管理员权限。
2.  点击右上角的 **+ 添加** 按钮。
3.  在弹出的框中粘贴智能体的配置 YAML。该系统特别优化了对 Dify 导出配置的支持。

**YAML 示例格式：**

```yaml
app:
  name: "周报生成器"
  description: "根据简单的输入生成专业的周报内容。"
  icon: "memo"
  icon_background: "#FFEAD5"
data:
  class: "办公效率"
  src: "http://dify.example.com/chatbot/xxx-xxx-xxx" # 智能体的 Web App URL
```

### 查看日志 (管理员)

登录管理员后，点击右上角的 **📋 日志** 图标，即可查看最近 100 条访问记录，包含访问时间、智能体名称和访客 IP。

### ⚙️ 配置大模型 (管理员) (新增)

在管理员登录界面（或点击设置），你可以配置大模型接入参数：
1.  **DeepSeek API Key**: 必填，用于调用大模型。
2.  **Base URL**: 默认为 `https://api.deepseek.com`，也可配置为本地模型或者其他兼容 OpenAI 接口的大模型服务地址。
3.  **Model Name**: 默认为 `deepseek-chat`。

点击 **保存配置** 后，系统即可使用大模型能力。

### 🤖 智能生成配置 (管理员) (新增)

在 **添加智能体** 的弹窗中，你可以使用 AI 辅助快速生成配置：
1.  在 **智能生成配置** 输入框中，输入一段自然语言描述，包含应用的 URL 和功能说明。
    *   例如：`http://localhost/chat/abc 这是一个请假助手`
2.  点击 **生成** 按钮。
3.  系统将自动提取 URL 并生成符合要求的 YAML 配置填入下方文本框，你可以直接提交或继续微调。


## 📂 项目结构

```
.
├── main.py              # 后端主程序 (FastAPI)
├── requirements.txt     # Python 依赖
├── schema.sql           # 数据库 SQL 脚本
├── server.log           # 运行日志
├── static/              # 前端静态资源
│   ├── index.html       # 首页 (智能体列表)
│   └── chat.html        # 对话页 (iFrame 容器)
└── .env                 # 环境变量配置文件
```

## ⚠️ 注意事项

*   本系统主要设计为内网或受控环境使用，鉴权机制较为简单（单一 Token）。
*   若部署在公网，建议在 Nginx 层增加 HTTPS 和更严格的安全防护。
*   请确保 `DB_URL` 配置正确且数据库服务可访问。

## 🤝 贡献指南

欢迎贡献代码！请阅读 [CONTRIBUTING.md](CONTRIBUTING.md) 了解如何参与本项目。

## 📄 开源协议

MIT License
