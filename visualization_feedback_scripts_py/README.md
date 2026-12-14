# TeachCL lesson-plan co-design assistant

TeachCL 是一个 Streamlit 原型，帮助教师与 AI 共同设计 lesson plan。聊天使用 OpenAI Responses API（默认模型 `gpt-5.4`）。完成协作后，应用生成互动编码、互动模式分析、反思反馈和百分比环形图，并提供包含完整实验记录的本地下载包。百分比图按教师对话轮次统计各互动编码类别的分布。聊天记录和分析结果不会上传到 Drive 或 Google Sheets。

## 本地运行

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

在侧边栏输入 OpenAI API key。密钥只用于当前 Streamlit 会话。聊天与分析内容会发送给 OpenAI API 以提供 AI 功能；应用不会将记录归档到 Drive 或 Google Sheets。PostgreSQL 是会话、消息和分析的持久化存储；完成后仍可下载本地记录包。

## 实验记录下载

- 独立运行时，文件名使用应用生成的数字被试 ID。通过 SoSci 链接运行时，文件名使用 SoSci 元数据生成的阶段前缀，例如 `P_12345_C2_S1_RUN1_data.zip`；内部 XLSX、JSON、TXT 也使用同一前缀。
- ZIP 中有 `<前缀>_data/` 文件夹，内含 `<前缀>.xlsx`、`<前缀>.json`、`<前缀>.txt` 三个文件。将 ZIP 解压到桌面即可得到该文件夹。
- 浏览器安全机制不允许网页未经用户选择就直接在桌面创建文件夹；下载位置由浏览器设置决定。
- `.xlsx` 是现代 Excel 工作簿格式。`实验记录` 工作表每条对话消息占一行；另有 `百分比图统计` 工作表，逐类别记录计数、百分比和有效编码总数。SoSci 模式还写入组别、组别码、实验阶段、组合编号和 Session run ID。
- JSON 和 TXT 保存完整对话、角色、时间戳、编码、互动模式、反馈文本、SoSci 阶段元数据，以及 `percentage_chart` 类别计数/百分比字段；无需保存图像即可保留图表数据。
- SoSci 嵌入链接需传入 `participant_code`、`arm_code`、`study_phase`、`session_run_id`、`scenario_id` 五个 query 参数。应用按 `arm_code` 和 `study_phase` 校验 `session_run_id`，并将文件前缀生成为与 SoSci `NX01_01` 一致的 `<participant_code>_C<arm_code>_<phase_code>`，再附加 `_RUN1`。
- 普通聊天期间不创建下载文件；完成后由浏览器下载 ZIP。若配置 PostgreSQL，数据另存到数据库，应用不会写本地参与者记录文件。

## 会话流程

- 普通聊天期间不创建下载文件；配置 PostgreSQL 后，每轮消息会同步保存为进行中的会话记录。
- 点击 **Finish collaboration and generate reflection** 后运行编码、互动模式识别和反馈生成；全部成功后生成三种格式的记录包。
- 百分比环形图在内存中生成并显示给参与者；图表展示互动编码分布，不代表教师能力评分。若没有识别到可统计的编码，则不生成图表。

## PostgreSQL 持久化存储

- `postgres_store.py` 负责创建表并保存会话、消息和分析结果。表会在第一次数据库写入时自动创建：`teachcl_sessions` 保存 SoSci 组别/阶段元数据与分析 JSON，`teachcl_messages` 按消息顺序保存完整对话。
- 配置环境变量 `DATABASE_URL`，或在 `.streamlit/secrets.toml` 中设置 `[postgres]` 下的 `url` 和可选 `sslmode`。LMU PostgreSQL 部署需要由数据库管理员提供主机名、端口、数据库名、专用用户名、密码、TLS/SSL 模式及证书要求，并允许应用服务器的出口 IP 访问数据库端口。云数据库默认使用 `sslmode=require`；本地 PostgreSQL 可按需设置 `sslmode="disable"`。不要把真实连接串提交到 Git。
- 应用在每次用户消息、AI 回复后保存一次进度；生成分析后更新为 completed。数据库不可用时聊天和 ZIP 下载仍可继续，完成页会显示状态并提供重试按钮。
- 数据库应由课题组选择并控制访问权限。部署到 Streamlit Community Cloud 时，将连接配置放在应用 Secrets 中，不要写入仓库。

## Run with Docker

```bash
git clone https://github.com/Joe-Zhou-0713/TeachCL-v2.git
cd TeachCL-v2
cp .env.example .env
```

Edit `.env` and set `DATABASE_URL` to the connection string supplied by the LMU PostgreSQL administrator. The database user needs permission to create and update the `teachcl_sessions` and `teachcl_messages` tables. Then start the app:

```bash
docker compose up -d --build
```

The app listens on `127.0.0.1:8501` by default, for an external HTTPS reverse proxy to reach on the host. Docker does not store participant exports on disk; completed exports download in the browser. The OpenAI API key is still entered by each participant in the sidebar and is not stored in PostgreSQL.

For Streamlit Community Cloud, select `visualization_feedback_scripts_py/app.py` and configure `DATABASE_URL` in the app Secrets. The same PostgreSQL tables are used there.

## 依赖

`requirements.txt` 列出 Streamlit、OpenAI Python SDK、Matplotlib、NumPy、Requests、OpenPyXL 和 psycopg。
