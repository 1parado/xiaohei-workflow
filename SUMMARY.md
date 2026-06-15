# 当前状态

`E:\image-generation-workflow` 已调整为后端驱动的固定 IP 图像生成工作流。

## 当前行为

- Web UI 显示 API URL、API Key、Model、图片名称、IP 形象和提示词
- Web UI 提交 `base_url`、`api_key`、`model`、`filename`、`mode`、`ip`、`prompt`
- API 字段只覆盖本次生成请求，不写回 `config.json`
- 后端从 `presets/ip-workflow.json` 的 `backend_task` 补齐结构化生图字段
- `core/prompt_builder.py` 负责最终提示词编排

## 关键文件

```text
templates/sketch.html
webui.py
core/prompt_builder.py
presets/ip-workflow.json
```

## 修改生成内容

编辑：

```text
presets/ip-workflow.json
```

修改 `backend_task`。
