# 知语教室 · simulateClass

国际中文教育微格教学试讲 Demo。用浏览器打开 index.html，默认无需账号和模型。选择 Jack，依次试“追问关键词”“门开着”“门锁了”“换个说法”，再退回一轮重讲。可选浏览器朗读，取决于系统中文语音支持。点课堂复盘可以导出 JSON。刷新页面清除记录。

首听固定展示四种可能反应。规则模式使用关键词与脚本，适合试走流程，不能当作模型评测数据。卡片显示各角色最近一次反应。未做麦克风输入、自动评分和正式持久化。

## 可选本地模型

先自行启动国产或开源模型的本地推理服务。需要兼容 POST /v1/chat/completions 的非流式文本接口。用 Python 3.10+ 启动本地页面，例子中的模型 ID 和端口替换为实际值。

```bash
CLASS_MODEL=your-model-id MODEL_PORT=11434 python server.py
```

Windows PowerShell 可用以下命令。

```powershell
$env:CLASS_MODEL="your-model-id"
$env:MODEL_PORT="11434"
python server.py
```

打开 http://127.0.0.1:8080 ，在输入框上方切换本地模型。仅向本机接口发送虚构学生简介、场景、对应学生最近六轮及当前问题。全班模式串行调用四次。若要独立测评，切换后请重新上课，首轮示例仍固定，禁止将含脚本的课堂记录当作盲评答卷。只供单机开发使用。

## 验证

Node.js 18+ 运行 node check.cjs 检查规则状态。可在安装 Playwright 和对应 Chromium 后运行 python smoke.py 测试网页交互。
