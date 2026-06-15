#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Web UI - Flask 应用
"""

import json
import hashlib
import os
import re
from pathlib import Path
from urllib.parse import urlparse
from flask import Flask, render_template, request, jsonify, send_from_directory
from core.api_client import APIClient
from core.image_generator import ImageGenerator
from core.prompt_builder import PromptBuilder

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max
BASE_DIR = Path(__file__).parent
OUTPUT_DIR = BASE_DIR / "output"

API_OVERRIDE_ALIASES = {
    "base_url": ("base_url", "api_url", "url"),
    "api_key": ("api_key", "apikey", "key"),
    "model": ("model",),
}
API_OVERRIDE_KEYS = {
    key
    for aliases in API_OVERRIDE_ALIASES.values()
    for key in aliases
}


def load_config():
    """加载配置"""
    config_file = Path(__file__).parent / "config.json"
    if not config_file.exists():
        raise Exception("找不到 config.json，请先配置")

    with open(config_file, 'r', encoding='utf-8') as f:
        return json.load(f)


def build_prompt_builder(config):
    """创建 IP 工作流提示词编排器"""
    preset_path = config.get("ip_workflow_preset")
    if preset_path:
        preset_path = BASE_DIR / preset_path

    return PromptBuilder(
        preset_path=str(preset_path) if preset_path else None,
        default_ip=config.get("default_ip"),
        default_mode=config.get("prompt_mode", "ip_workflow")
    )


def resolve_preset_path(config):
    """返回当前 IP 工作流预设路径。"""
    preset_path = config.get("ip_workflow_preset")
    if preset_path:
        return BASE_DIR / preset_path
    return BASE_DIR / "presets" / "ip-workflow.json"


def load_preset_data(config):
    preset_path = resolve_preset_path(config)
    with open(preset_path, 'r', encoding='utf-8') as f:
        return preset_path, json.load(f)


def save_preset_data(path, preset):
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with open(tmp_path, 'w', encoding='utf-8') as f:
        json.dump(preset, f, ensure_ascii=False, indent=2)
        f.write("\n")
    tmp_path.replace(path)


def sanitize_output_filename(value, default="output.png"):
    """清理用户输入的输出文件名，避免路径片段和 Windows 非法字符。"""
    raw = str(value or default).strip() or default
    name = re.split(r"[\\/]+", raw)[-1].strip()
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "-", name).strip().lstrip(".")
    if not name:
        name = default
    if not name.lower().endswith(".png"):
        name += ".png"
    return name


def normalize_avoid_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    parts = re.split(r"[\n;；|]+", str(value))
    return [part.strip() for part in parts if part.strip()]


def make_custom_ip_key(name):
    ascii_slug = re.sub(r"[^a-z0-9_]+", "_", name.lower()).strip("_")
    ascii_slug = ascii_slug[:24] or "custom"
    digest = hashlib.sha1(name.encode("utf-8")).hexdigest()[:8]
    return f"custom_{ascii_slug}_{digest}"


def create_generator(config):
    """创建图片生成器"""
    api_client = APIClient(
        base_url=config['base_url'],
        api_key=config['api_key'],
        model=config['model'],
        timeout=config.get('timeout', 120)
    )

    return ImageGenerator(
        api_client,
        str(OUTPUT_DIR),
        prompt_builder=build_prompt_builder(config),
        default_size=config.get("default_size", "1792x1024"),
        image_quality=config.get("image_quality", "hd")
    )


def _read_api_override(data, config_key):
    """读取本次请求里的 API 覆盖字段。支持顶层字段和 api/api_config 对象。"""
    sources = []
    for container_key in ("api_config", "api"):
        value = data.get(container_key)
        if isinstance(value, dict):
            sources.append(value)
    sources.append(data)

    for source in sources:
        for alias in API_OVERRIDE_ALIASES[config_key]:
            value = source.get(alias)
            if value is not None and str(value).strip():
                return str(value).strip()
    return None


def apply_api_overrides(config, data):
    """用 Web UI 本次提交的 URL/API Key/Model 覆盖本地配置。"""
    merged = dict(config)
    for key in API_OVERRIDE_ALIASES:
        value = _read_api_override(data, key)
        if value:
            merged[key] = value

    base_url = str(merged.get("base_url") or "").strip()
    parsed = urlparse(base_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("API URL 必须是完整的 http(s) 地址，例如 https://api.example.com/v1")

    missing = [
        label
        for key, label in (("api_key", "API Key"), ("model", "Model"))
        if not str(merged.get(key) or "").strip()
    ]
    if missing:
        raise ValueError("缺少 API 配置：" + "、".join(missing))

    return merged


def strip_api_override_fields(data):
    """生成任务中不继续携带 API 密钥等连接配置。"""
    return {
        key: value
        for key, value in data.items()
        if key not in API_OVERRIDE_KEYS and key not in ("api", "api_config")
    }


def normalize_generation_task(data):
    """把 Web UI 的自由提示词转换成 IP 工作流可控字段。"""
    task = dict(data)
    prompt = str(task.get('prompt') or '').strip()
    mode = str(task.get('mode') or 'ip_workflow').strip() or 'ip_workflow'
    task['mode'] = mode

    if prompt:
        task['prompt'] = prompt
        if mode != 'raw':
            ip_name = task.get('custom_ip_name') or '所选 IP 形象'
            if task.get('ip') == 'xiaohei':
                ip_name = '小黑'

            task.setdefault('theme', prompt)
            task.setdefault('core_idea', prompt)
            task.setdefault(
                'composition',
                f"{ip_name}作为画面中心角色，主动表现这个提示词：{prompt}。保持白底手绘正文配图风格。"
            )
            task.setdefault('elements', f"围绕提示词出现的关键元素：{prompt}")
            task.setdefault('labels', '使用 2-5 个与提示词直接相关的短中文手写标签')

    return task


@app.route('/')
def index():
    """首页 - 手绘风格"""
    return render_template('sketch.html')


@app.route('/api/generate', methods=['POST'])
def generate():
    """生成图片 API"""
    try:
        data = request.json or {}
        task = strip_api_override_fields(data)
        filename = sanitize_output_filename(task.get('filename'), 'output.png')
        task['filename'] = filename
        task = normalize_generation_task(task)

        config = apply_api_overrides(load_config(), data)
        generator = create_generator(config)

        # 生成
        result = generator.generate_single(task)

        if result['status'] == 'success':
            return jsonify({
                'success': True,
                'filename': filename,
                'url': f'/output/{filename}'
            })
        else:
            return jsonify({
                'success': False,
                'error': result['error']
            }), 500

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/batch', methods=['POST'])
def batch_generate():
    """批量生成 API"""
    try:
        data = request.json or {}
        tasks = data.get('tasks', [])

        if not tasks:
            return jsonify({'success': False, 'error': '没有任务'}), 400

        config = apply_api_overrides(load_config(), data)
        generator = create_generator(config)

        # 生成
        normalized_tasks = []
        for index, task in enumerate(tasks, 1):
            normalized_task = strip_api_override_fields(task)
            normalized_task['filename'] = sanitize_output_filename(
                normalized_task.get('filename'),
                f"batch-{index:02d}.png"
            )
            normalized_tasks.append(normalize_generation_task(normalized_task))

        results = generator.generate_batch(normalized_tasks)

        success_count = sum(1 for r in results if r['status'] == 'success')
        failed_count = len(results) - success_count

        return jsonify({
            'success': True,
            'total': len(results),
            'success_count': success_count,
            'failed_count': failed_count,
            'results': results
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/output/<filename>')
def output_file(filename):
    """返回生成的图片"""
    return send_from_directory(str(OUTPUT_DIR), filename)


@app.route('/api/presets', methods=['GET'])
def presets():
    """获取 IP 工作流预设"""
    try:
        config = load_config()
        builder = build_prompt_builder(config)
        return jsonify({
            'default_ip': builder.default_ip,
            'default_mode': builder.default_mode,
            'ip_characters': builder.available_ips(),
            'structure_types': builder.structure_types()
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/ips', methods=['POST'])
def save_ip():
    """保存或更新 Web UI 自定义 IP 形象。"""
    try:
        data = request.json or {}
        name = str(data.get('name') or data.get('custom_ip_name') or '').strip()
        prompt = str(data.get('prompt') or data.get('custom_ip_prompt') or '').strip()
        avoid = normalize_avoid_list(data.get('avoid') or data.get('custom_ip_avoid'))

        if not name:
            return jsonify({'success': False, 'error': '请填写 IP 名称'}), 400
        if not prompt:
            return jsonify({'success': False, 'error': '请填写 IP 形象描述'}), 400

        key = str(data.get('key') or data.get('ip') or '').strip()
        if not key or key == 'custom':
            key = make_custom_ip_key(name)
        if key == 'xiaohei':
            return jsonify({'success': False, 'error': '内置小黑不能被覆盖'}), 400

        config = load_config()
        preset_path, preset = load_preset_data(config)
        ip_characters = preset.setdefault('ip_characters', {})

        existing = ip_characters.get(key, {})
        if existing and not existing.get('custom'):
            return jsonify({'success': False, 'error': '内置 IP 不能被覆盖'}), 400

        ip_characters[key] = {
            'name': name,
            'role': str(data.get('role') or existing.get('role') or f'Web UI 保存的自定义 IP：{name}').strip(),
            'prompt': prompt,
            'avoid': avoid,
            'custom': True
        }
        save_preset_data(preset_path, preset)

        return jsonify({
            'success': True,
            'key': key,
            'ip_character': ip_characters[key]
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/ips/<key>', methods=['PUT'])
def update_ip(key):
    """更新 IP 形象。"""
    try:
        if not key or key == 'custom':
            return jsonify({'success': False, 'error': '无效的 IP key'}), 400
        if key == 'xiaohei':
            return jsonify({'success': False, 'error': '内置小黑不能被修改'}), 400

        data = request.json or {}
        name = str(data.get('name') or data.get('custom_ip_name') or '').strip()
        prompt = str(data.get('prompt') or data.get('custom_ip_prompt') or '').strip()
        avoid = normalize_avoid_list(data.get('avoid') or data.get('custom_ip_avoid'))

        if not name:
            return jsonify({'success': False, 'error': '请填写 IP 名称'}), 400
        if not prompt:
            return jsonify({'success': False, 'error': '请填写 IP 形象描述'}), 400

        config = load_config()
        preset_path, preset = load_preset_data(config)
        ip_characters = preset.setdefault('ip_characters', {})

        existing = ip_characters.get(key, {})
        if not existing:
            return jsonify({'success': False, 'error': 'IP 形象不存在'}), 404
        if not existing.get('custom'):
            return jsonify({'success': False, 'error': '内置 IP 不能被修改'}), 400

        ip_characters[key] = {
            'name': name,
            'role': str(data.get('role') or existing.get('role') or f'Web UI 保存的自定义 IP：{name}').strip(),
            'prompt': prompt,
            'avoid': avoid,
            'custom': True
        }
        save_preset_data(preset_path, preset)

        return jsonify({
            'success': True,
            'key': key,
            'ip_character': ip_characters[key]
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/ips/<key>', methods=['DELETE'])
def delete_ip(key):
    """删除自定义 IP 形象。"""
    try:
        if not key or key == 'custom':
            return jsonify({'success': False, 'error': '无效的 IP key'}), 400
        if key == 'xiaohei':
            return jsonify({'success': False, 'error': '内置小黑不能被删除'}), 400

        config = load_config()
        preset_path, preset = load_preset_data(config)
        ip_characters = preset.setdefault('ip_characters', {})

        existing = ip_characters.get(key, {})
        if not existing:
            return jsonify({'success': False, 'error': 'IP 形象不存在'}), 404
        if not existing.get('custom'):
            return jsonify({'success': False, 'error': '内置 IP 不能被删除'}), 400

        deleted_name = existing.get('name', key)
        del ip_characters[key]
        save_preset_data(preset_path, preset)

        return jsonify({
            'success': True,
            'key': key,
            'name': deleted_name
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/prompt/preview', methods=['POST'])
def prompt_preview():
    """预览最终提示词"""
    try:
        data = request.json or {}
        config = load_config()
        builder = build_prompt_builder(config)
        return jsonify({
            'success': True,
            'prompt': builder.build(normalize_generation_task(strip_api_override_fields(data)))
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@app.route('/api/config', methods=['GET'])
def get_config():
    """获取配置信息（隐藏敏感信息）"""
    try:
        config = load_config()
        return jsonify({
            'model': config.get('model', 'N/A'),
            'base_url': config.get('base_url', 'N/A'),
            'has_api_key': bool(str(config.get('api_key') or '').strip()),
            'prompt_mode': config.get('prompt_mode', 'ip_workflow'),
            'default_ip': config.get('default_ip', 'xiaohei')
        })
    except:
        return jsonify({'model': 'N/A', 'base_url': 'N/A', 'has_api_key': False})


if __name__ == '__main__':
    print("\n" + "="*60)
    print("图像生成工作流 - Web UI")
    print("="*60)
    print("\n访问: http://localhost:5000\n")

    app.run(host='0.0.0.0', port=5000, debug=True, threaded=True)
