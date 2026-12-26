# 知语教室 · simulateClass v0.4

面向汉语国际教育微格教学的单机原型。四名虚拟学生的国籍、语言经历与课堂反应均为模拟。双击 index.html 仍可离线体验规则课堂，离线文件不保存历史。使用下面的方式运行后端才能续课及调用模型。

## 启动

使用 Python 3.12，在工程目录运行。建议用独立虚拟环境。

```bash
python -m pip install -r requirements.txt
python server.py
```

打开 http://127.0.0.1:8080 。点名 Jack，依次点击“门开着”“门锁了”“换个说法”。打开课堂复盘，查看每个学生的发言证据。刷新或重启后点“历史课堂”继续。每次另开课堂会保留旧记录，删除后不可恢复。只在可信个人电脑运行，未实现用户登录、多班权限或自动清理。默认数据库是启动目录的 classroom.sqlite3，可通过 CLASS_DB 指定持久路径。数据未加密，仅用虚构材料。应用不保存原始录音。浏览器语音输入可能使用联网服务，开启前有提示，语音转写核对后手动发言。

## 本机模型及可选云服务

先启动支持非流式 chat/completions 的国产或开源模型服务。模型需另行安装，示例中的模型 ID 换成实际值。Windows PowerShell 示例：

```powershell
$env:CLASS_MODEL="实际模型ID"
$env:MODEL_PORT="11434"
python server.py
```

macOS 或 Linux 示例：

```bash
CLASS_MODEL=实际模型ID MODEL_PORT=11434 python server.py
```

本机请求发送到 127.0.0.1 的指定端口，路径 /v1/chat/completions。需要云端时由操作者在服务器本地配置 CLASS_CLOUD_URL（获准的完整 HTTPS 地址）、CLASS_CLOUD_MODEL 和 CLASS_CLOUD_KEY。三项齐全才显示云端选项，服务端使用 Bearer 密钥。禁止提交凭据或公开端口。选择云服务可能产生费用并发送所选学生的档案、场景、问题和近六次个人问答。切换引擎会另开课堂。配置变化后原模型课堂仅在同名引擎可用时允许继续。

## 后端约定

- FastAPI 的 /docs 可查看接口。POST /rooms 创建档案快照，GET /rooms 列表，GET 或 DELETE /rooms/{id} 读取或删除。POST /rooms/{id}/turn 提交 q、target、policy、version，POST /rooms/{id}/undo?version=N 撤销最后一轮。版本冲突返回 409，重新载入。原 /reply 已由课堂接口替代。所有写操作要求同源 Origin。
- SQLite 按课存储 JSON 快照，每个完整轮次才落库。单进程串行处理生成。模型失败整轮不入库，不排除部分上游请求已经计费。退回会移除最近一次记录及其记忆，未保留分支。仅适合短课。
- StudentAgent 使用本人档案、待澄清片段和本人最近六次问答。全员对比按顺序调用最多四次，举手轮答最多一次，等待点名者不主动发言。学生不会读取同伴的私有对话。出现目标结构或跟读提示后，后续尝试按可能受提示处理，限本节课。规则与复盘采用关键词，只生成需要教师确认的观察，不证明掌握或遗忘。未自动跨课继承。
- GET /config 返回可用模型名称。POST /test 独立于课堂，不保存到课堂库。双轮测评导入私有 questions.jsonl，每次执行一道题。未配置模型可预览。第一轮不发送追问，第二轮附上原答。

## 批量测评

将 questions.jsonl 放在工程根目录，勿提交。每行需包含 id、system、role、scene、first、follow。以下命令针对本机模型。check 仅一题，pilot 为 12 题各三次，extended 为余下 88 题各一次。每段两次调用，明确核算费用后再使用云端。脚本直连指定 URL；如果配置 CLASS_EVAL_KEY，会发送到指定地址，切换服务前先清除。盲卷不包含来源字段，自报品牌需人工遮盖。映射单独保管。

```bash
python dry_test.py
python collect.py --stage check --model MODEL_ID --url http://127.0.0.1:11434/v1/chat/completions --notes "填写版本和推理设置" --out first.jsonl
python blind.py --stage check --out review01 first.jsonl
```

## 开发验证

运行 node check.cjs 验证离线规则。另装 httpx、playwright 与 Chromium 后运行 python -m unittest 和 python smoke.py。可用 CHROME_BIN 指定 Chromium。浏览器测试用模拟识别和模型回包，不调用真实计费服务。dry_test.py 需要私有题库，仅验证测评流程。
