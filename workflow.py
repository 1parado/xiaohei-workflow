#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
命令行工作流
"""

import sys
import io
import json
import argparse
from pathlib import Path
from core.api_client import APIClient
from core.image_generator import ImageGenerator
from core.prompt_builder import PromptBuilder

# Windows 编码设置
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


def load_config():
    """加载配置"""
    config_file = Path(__file__).parent / "config.json"

    if not config_file.exists():
        print("[错误] 找不到 config.json")
        print("请复制 config.template.json 为 config.json 并填写 API 信息")
        sys.exit(1)

    with open(config_file, 'r', encoding='utf-8') as f:
        return json.load(f)


def build_prompt_builder(config):
    """创建 IP 工作流提示词编排器"""
    preset_path = config.get("ip_workflow_preset")
    if preset_path:
        preset_path = Path(__file__).parent / preset_path

    return PromptBuilder(
        preset_path=str(preset_path) if preset_path else None,
        default_ip=config.get("default_ip"),
        default_mode=config.get("prompt_mode", "ip_workflow")
    )


def create_generator(config, output_dir):
    """创建图片生成器"""
    api_client = APIClient(
        base_url=config['base_url'],
        api_key=config['api_key'],
        model=config['model'],
        timeout=config.get('timeout', 120)
    )

    return ImageGenerator(
        api_client,
        output_dir,
        prompt_builder=build_prompt_builder(config),
        default_size=config.get("default_size", "1792x1024"),
        image_quality=config.get("image_quality", "hd")
    )


def input_list(label):
    """读取逗号、顿号或换行分隔的短列表"""
    value = input(label).strip()
    return value


def interactive_mode():
    """交互式模式"""
    print("\n" + "="*60)
    print("图像生成工作流 - 交互式模式")
    print("="*60 + "\n")

    config = load_config()
    prompt_builder = build_prompt_builder(config)

    output_dir = input("输出目录 [默认: ./output]: ").strip() or "./output"
    generator = create_generator(config, output_dir)

    # 收集图片配置
    num = int(input("要生成几张图? [默认: 1]: ").strip() or "1")

    tasks = []
    for i in range(num):
        print(f"\n--- 第 {i+1} 张图 ---")
        filename = input(f"文件名 [默认: image-{i+1}.png]: ").strip() or f"image-{i+1}.png"
        if not filename.endswith('.png'):
            filename += '.png'

        mode_input = input("生成模式 [默认: IP工作流；输入 raw 使用原始提示词]: ").strip().lower()
        mode = "raw" if mode_input == "raw" else "ip_workflow"

        if mode == "raw":
            prompt = input("原始提示词: ").strip()
            if not prompt:
                print("提示词不能为空，跳过")
                continue
            tasks.append({
                "filename": filename,
                "mode": "raw",
                "prompt": prompt
            })
            continue

        ip_options = ", ".join(prompt_builder.available_ips().keys())
        print(f"可用 IP: {ip_options}")
        ip = input(f"IP 形象 [默认: {prompt_builder.default_ip}]: ").strip() or prompt_builder.default_ip
        structure_type = input("结构类型 [默认: 概念隐喻]: ").strip() or "concept-metaphor"
        theme = input("主题: ").strip()
        core_idea = input("核心意思: ").strip()
        composition = input("画面动作/构图: ").strip()
        elements = input_list("建议元素（用逗号或顿号分隔，可空）: ")
        labels = input_list("中文手写标注（用逗号或顿号分隔，可空）: ")
        prompt = input("补充说明（可空）: ").strip()

        if not any([theme, core_idea, composition, prompt]):
            print("IP 工作流至少需要主题、核心意思、构图或补充说明，跳过")
            continue

        tasks.append({
            "filename": filename,
            "mode": "ip_workflow",
            "ip": ip,
            "structure_type": structure_type,
            "theme": theme,
            "core_idea": core_idea,
            "composition": composition,
            "elements": elements,
            "labels": labels,
            "prompt": prompt
        })

    if not tasks:
        print("没有要生成的图片")
        return

    # 确认
    print("\n" + "="*60)
    print("即将生成:")
    for task in tasks:
        print(f"  - {task['filename']}")
    print(f"输出目录: {output_dir}")

    confirm = input("\n确认生成? [Y/n]: ").strip().lower()
    if confirm and confirm != 'y':
        print("已取消")
        return

    # 生成
    print("\n开始生成...\n")
    results = generator.generate_batch(tasks)

    # 统计
    success = [r for r in results if r['status'] == 'success']
    failed = [r for r in results if r['status'] == 'failed']

    print(f"\n{'='*60}")
    print(f"完成: 成功 {len(success)} 张，失败 {len(failed)} 张")
    print(f"{'='*60}")


def batch_mode(batch_file: str):
    """批量模式"""
    print("\n批量模式\n")

    # 加载批量配置
    with open(batch_file, 'r', encoding='utf-8') as f:
        batch_config = json.load(f)

    config = load_config()

    output_dir = batch_config.get('output_dir', './output')
    tasks = batch_config.get('tasks', [])

    if not tasks:
        print("批量配置中没有任务")
        return

    generator = create_generator(config, output_dir)

    print(f"任务数量: {len(tasks)}")
    print(f"输出目录: {output_dir}\n")

    results = generator.generate_batch(tasks)

    # 统计
    success = [r for r in results if r['status'] == 'success']
    failed = [r for r in results if r['status'] == 'failed']

    print(f"\n{'='*60}")
    print(f"完成: 成功 {len(success)} 张，失败 {len(failed)} 张")
    print(f"{'='*60}")


def main():
    parser = argparse.ArgumentParser(description='图像生成工作流')
    parser.add_argument('--batch', help='批量模式：指定配置文件')

    args = parser.parse_args()

    if args.batch:
        batch_mode(args.batch)
    else:
        interactive_mode()


if __name__ == "__main__":
    main()
