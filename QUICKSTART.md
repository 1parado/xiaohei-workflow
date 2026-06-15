# 快速开始

## 1. 安装依赖

```bash
cd E:\image-generation-workflow
pip install -r requirements.txt
```

## 2. 配置 API

```bash
copy config.template.json config.json
```

编辑 `config.json`，填写默认的 `base_url`、`api_key`、`model`。也可以在 Web UI 里为单次生成直接输入 API URL、API Key 和 Model。

## 3. 启动 Web UI

```bash
python webui.py
```

打开：

```text
http://localhost:5000
```

## 4. 前端可改项

Web UI 支持修改：

- API URL
- API Key
- Model
- 图片名称
- IP 形象
- 提示词
- 批量提示词
- 批量图片名称
- 批量并发数

批量生成时，先选定一个 IP 形象，再在“批量提示词”里一行写一个提示词。“批量图片名称”可一行写一个文件名；不写的行会按图片名称前缀自动追加 `-01`、`-02` 等序号。

## 5. 后端生成内容

编辑：

```text
presets/ip-workflow.json
```

修改 `backend_task` 中的结构、主题、构图、元素和中文标注。
