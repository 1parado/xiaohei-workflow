#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
API 客户端 - 封装 OpenAI 兼容 API 调用
"""

import base64
import requests
from typing import Tuple


class APIClient:
    """OpenAI 兼容 API 客户端"""

    def __init__(self, base_url: str, api_key: str, model: str, timeout: int = 120):
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def generate_image(self, prompt: str, size: str = "1792x1024", quality: str = "hd") -> Tuple[str, str]:
        """
        生成图片

        Args:
            prompt: 提示词
            size: 图片尺寸
            quality: 图片质量

        Returns:
            (format_type, data): 格式类型和数据（base64 或 URL）
        """
        url = f"{self.base_url}/images/generations"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        data = {
            "model": self.model,
            "prompt": prompt,
            "n": 1,
        }

        # This project's current OpenAI-compatible image endpoint closes the
        # connection when gpt-image-2 receives optional image parameters.
        if self.model != "gpt-image-2":
            data.update({
                "size": size,
                "quality": quality,
                "response_format": "b64_json"
            })

        proxies = {'http': None, 'https': None}

        response = requests.post(
            url,
            headers=headers,
            json=data,
            timeout=self.timeout,
            proxies=proxies,
            verify=True
        )

        if response.status_code != 200:
            raise Exception(f"API 调用失败: {response.status_code} - {response.text}")

        result = response.json()

        if 'data' not in result:
            raise Exception(f"API 响应格式错误: {result}")

        image_data = result['data'][0]

        if 'b64_json' in image_data:
            return ('b64_json', image_data['b64_json'])
        elif 'url' in image_data:
            return ('url', image_data['url'])
        else:
            raise Exception("API 响应中没有图片数据")

    def save_image(self, image_result: Tuple[str, str], filepath: str):
        """
        保存图片到本地

        Args:
            image_result: (format_type, data)
            filepath: 保存路径
        """
        format_type, data = image_result

        if format_type == 'b64_json':
            image_bytes = base64.b64decode(data)
            with open(filepath, 'wb') as f:
                f.write(image_bytes)
        elif format_type == 'url':
            proxies = {'http': None, 'https': None}
            response = requests.get(data, timeout=60, proxies=proxies, verify=True)

            if response.status_code != 200:
                raise Exception(f"下载图片失败: {response.status_code}")

            with open(filepath, 'wb') as f:
                f.write(response.content)
        else:
            raise Exception(f"未知的图片格式: {format_type}")
