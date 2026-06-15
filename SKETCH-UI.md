# Web UI

根路径 `http://localhost:5000` 是唯一 Web UI 入口。

## 前端字段

- API URL
- API Key
- Model
- 图片名称
- IP 形象
- 提示词

前端不会暴露结构类型、主题、核心意思、画面动作/构图、建议元素或中文标注。API 字段只覆盖本次生成请求，不写回 `config.json`。

## 后端字段

这些内容统一从这里读取：

```text
presets/ip-workflow.json
```

修改 `backend_task` 即可改变 Web UI 生成时使用的主题、构图、元素和标注。
