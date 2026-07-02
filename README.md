# Search Skill

轻量级 Python 搜索与网页提炼工具，基于 DuckDuckGo HTML API。

## 功能

| 功能 | 说明 |
|------|------|
| **搜索** | 调用 DuckDuckGo 搜索关键词，返回标题、摘要、链接 |
| **静态提取** | 抓取纯 HTML 网页正文并转为 Markdown 保存 |
| **动态提取** | 使用 Playwright 渲染 JavaScript 页面后提取正文（SPA 支持） |

## 环境要求

- Python 3.8+
- 静态模式：`requests`、`beautifulsoup4`、`lxml`
- 动态模式：额外需要 `playwright` 及 Chromium 浏览器

## 安装依赖

`bash
pip install -r requirements.txt
`

### 动态网页提取（可选）

如需使用 `extract-dynamic` 命令，还需安装 Playwright 浏览器：

`bash
playwright install chromium
`

## 使用方法

### 搜索关键词

`bash
python scripts/search.py search Python编程
`

输出示例：

`
找到 5 条结果

  [1] Python 教程
      Python 是一种广泛使用的编程语言...
      https://www.python.org/

  [2] ...
`

### 静态网页提取

`bash
python scripts/search.py extract https://example.com
`

适用于普通 HTML 页面（非 JavaScript 渲染）。

### 动态网页提取

`bash
python scripts/search.py extract-dynamic https://example.com
`

适用于 JavaScript 渲染的 SPA 页面（如百度、知乎、微博等）。
使用 Playwright 控制无头 Chromium 浏览器，等待页面加载完成后再提取正文。

### 作为模块导入

`python
from scripts.search import search_web, extract_url

# 搜索
results = search_web("OpenAI")
for r in results:
    print(r["title"], r["url"])

# 提取（默认静态模式）
filepath = extract_url("https://example.com")
print(f"Saved to: {filepath}")

# 动态模式提取
filepath = extract_url("https://example.com", mode="dynamic")
print(f"Saved to: {filepath}")
`

### 自测诊断

`bash
python scripts/search.py
`

运行输入验证、URL 校验、搜索和提取的内联测试。

## 输出位置

提取的 Markdown 文件保存在 `output/` 目录下，文件名格式：

`
output/<域名>_<url_hash>_<时间戳>.md
`

## 安全特性

- **SSRF 防护**：仅允许 http/https 协议，拦截内网/私有/回环 IP 地址
- **动态模式路由拦截**：Playwright 模式下对每个请求进行 DNS 解析检查
- **重定向限制**：最多 3 次重定向
- **超时保护**：搜索 15s / 静态提取 20s / 动态提取 30s

## 项目结构

`
Search Skill/
├── scripts/
│   └── search.py      # 核心逻辑 + CLI 入口（15 个函数）
├── output/            # 运行时输出目录
├── requirements.txt   # Python 依赖
├── SKILL.md           # Skill 文档
└── README.md          # 本文件
`

## License

MIT
