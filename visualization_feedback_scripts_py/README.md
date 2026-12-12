# TeachCL lesson-plan co-design assistant

TeachCL 是一个 Streamlit 原型，帮助教师与 AI 共同设计 lesson plan。聊天使用 OpenAI Responses API（默认模型 `gpt-5.4`）。完成协作后，应用生成互动编码、互动模式分析、反思反馈和百分比环形图，并提供包含完整实验记录的本地下载包。百分比图按教师对话轮次统计各互动编码类别的分布。聊天记录和分析结果不会上传到 Drive 或 Google Sheets。

## 本地运行

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

在侧边栏输入 OpenAI API key。密钥只用于当前 Streamlit 会话。聊天与分析内容会发送给 OpenAI API 以提供 AI 功能；应用不会将记录归档到 Drive 或 Google Sheets，也不会把完成记录保存为服务器文件。

## 实验记录下载

- 独立运行时，文件名使用应用生成的数字被试 ID。通过 SoSci 链接运行时，文件名使用 SoSci 元数据生成的阶段前缀，例如 `P_12345_C2_S1_RUN1_data.zip`；内部 XLSX、JSON、TXT 也使用同一前缀。
- ZIP 中有 `<前缀>_data/` 文件夹，内含 `<前缀>.xlsx`、`<前缀>.json`、`<前缀>.txt` 三个文件。将 ZIP 解压到桌面即可得到该文件夹。
- 浏览器安全机制不允许网页未经用户选择就直接在桌面创建文件夹；下载位置由浏览器设置决定。
- `.xlsx` 是现代 Excel 工作簿格式。表格每条对话消息占一行；除对话与分析结果外，SoSci 模式还写入组别、组别码、实验阶段、组合编号和 Session run ID。会话级 pattern 与 feedback 在每行重复；code 对应教师消息，AI 消息的 code 留空。
- JSON 和 TXT 保存完整对话、角色、时间戳、编码、互动模式、反馈文本、图表频次数据和 SoSci 阶段元数据。
- SoSci 嵌入链接需传入 `participant_code`、`arm_code`、`study_phase`、`session_run_id`、`scenario_id` 五个 query 参数。应用按 `arm_code` 和 `study_phase` 校验 `session_run_id`，并将文件前缀生成为与 SoSci `NX01_01` 一致的 `<participant_code>_C<arm_code>_<phase_code>`，再附加 `_RUN1`。
- 普通聊天期间不创建记录文件。完成记录在浏览器中下载，不会在 Streamlit 服务器上保存为参与者记录。

## 会话流程

- 普通聊天期间不创建记录文件。
- 点击 **Finish collaboration and generate reflection** 后运行编码、互动模式识别和反馈生成；全部成功后生成三种格式的记录包。
- 百分比环形图在内存中生成并显示给参与者；图表展示互动编码分布，不代表教师能力评分。若没有识别到可统计的编码，则不生成图表。

## GitHub Codespaces

`.devcontainer/devcontainer.json` 配置开发容器并转发 Streamlit 的 8501 端口。部署到 Streamlit Community Cloud 时，应选择仓库中的 `app.py` 入口和 `requirements.txt`。

## 依赖

`requirements.txt` 列出 Streamlit、OpenAI Python SDK、Matplotlib、NumPy、Requests 和 OpenPyXL。
