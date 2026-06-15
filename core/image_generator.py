#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
图像生成器 - 核心业务逻辑
"""

import os
from typing import List, Dict, Optional
from .api_client import APIClient
from .prompt_builder import PromptBuilder


class ImageGenerator:
    """图像生成器"""

    def __init__(
        self,
        api_client: APIClient,
        output_dir: str = "./output",
        prompt_builder: Optional[PromptBuilder] = None,
        default_size: str = "1792x1024",
        image_quality: str = "hd",
    ):
        self.api_client = api_client
        self.output_dir = output_dir
        self.prompt_builder = prompt_builder or PromptBuilder()
        self.default_size = default_size
        self.image_quality = image_quality
        os.makedirs(output_dir, exist_ok=True)

    def generate_single(self, config: Dict) -> Dict:
        """
        生成单张图片

        Args:
            config: 包含 filename, prompt 等配置

        Returns:
            结果字典
        """
        filename = config['filename']

        try:
            prompt = self.prompt_builder.build(config)
            size = config.get("size", self.default_size)
            quality = config.get("quality", self.image_quality)

            # 调用 API 生成
            image_result = self.api_client.generate_image(prompt, size=size, quality=quality)

            # 保存图片
            filepath = os.path.join(self.output_dir, filename)
            self.api_client.save_image(image_result, filepath)

            return {
                "filename": filename,
                "status": "success",
                "path": filepath,
                "mode": config.get("mode", config.get("prompt_mode", self.prompt_builder.default_mode)),
                "ip": config.get("ip", config.get("ip_character", self.prompt_builder.default_ip))
            }

        except Exception as e:
            return {
                "filename": filename,
                "status": "failed",
                "error": str(e)
            }

    def generate_batch(self, configs: List[Dict]) -> List[Dict]:
        """
        批量生成图片

        Args:
            configs: 配置列表

        Returns:
            结果列表
        """
        results = []

        for i, config in enumerate(configs, 1):
            print(f"[{i}/{len(configs)}] 正在生成: {config['filename']}")
            result = self.generate_single(config)
            results.append(result)

            if result['status'] == 'success':
                print(f"  ✓ 成功")
            else:
                print(f"  ✗ 失败: {result['error']}")

        return results
