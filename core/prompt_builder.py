#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
IP 工作流提示词编排器。
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional


STRUCTURED_FIELDS = {
    "theme",
    "core_idea",
    "composition",
    "elements",
    "labels",
    "texts",
    "structure_type",
    "ip",
    "ip_character",
    "custom_ip_name",
    "custom_ip_prompt",
    "custom_ip_avoid",
}


class PromptBuilder:
    """把结构化输入编排成稳定的 IP 形象生图提示词。"""

    def __init__(
        self,
        preset_path: Optional[str] = None,
        default_ip: Optional[str] = None,
        default_mode: str = "ip_workflow",
    ):
        self.preset_path = Path(preset_path) if preset_path else self._default_preset_path()
        self.preset = self._load_preset(self.preset_path)
        self.default_ip = default_ip or self.preset.get("default_ip", "xiaohei")
        self.default_mode = default_mode or "ip_workflow"

    @staticmethod
    def _default_preset_path() -> Path:
        return Path(__file__).resolve().parent.parent / "presets" / "ip-workflow.json"

    @staticmethod
    def _load_preset(path: Path) -> Dict[str, Any]:
        if not path.exists():
            raise FileNotFoundError(f"找不到 IP 工作流预设: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def available_ips(self) -> Dict[str, Dict[str, Any]]:
        return self.preset.get("ip_characters", {})

    def structure_types(self) -> List[Dict[str, str]]:
        return self.preset.get("structure_types", [])

    def build(self, config: Dict[str, Any]) -> str:
        """根据任务配置返回最终发送给生图 API 的提示词。"""
        mode = (config.get("mode") or config.get("prompt_mode") or self.default_mode).strip()
        if mode == "raw":
            prompt = (config.get("prompt") or "").strip()
            if not prompt:
                raise ValueError("原始提示词模式需要填写 prompt")
            return prompt

        return self._build_ip_workflow_prompt(config)

    def _build_ip_workflow_prompt(self, config: Dict[str, Any]) -> str:
        config = self._merge_backend_task(config)
        prompt = (config.get("prompt") or "").strip()
        theme = (config.get("theme") or prompt).strip()
        core_idea = (config.get("core_idea") or config.get("idea") or prompt).strip()
        composition = (config.get("composition") or config.get("scene") or prompt).strip()

        if not any([theme, core_idea, composition]):
            raise ValueError("IP 工作流模式至少需要填写 theme、core_idea、composition 或 prompt")

        structure_type = self._structure_label(
            config.get("structure_type") or self.preset.get("default_structure_type", "concept-metaphor")
        )
        ip_key = config.get("ip") or config.get("ip_character") or self.default_ip
        ip = self._ip_profile(ip_key, config)

        elements = self._normalize_list(config.get("elements") or config.get("suggested_elements"))
        labels = self._normalize_list(config.get("labels") or config.get("texts") or config.get("chinese_labels"))
        style_notes = self._normalize_list(config.get("style_notes"))
        avoid_notes = self._normalize_list(config.get("avoid"))

        if prompt and prompt not in [theme, core_idea, composition]:
            style_notes.append(f"User extra notes: {prompt}")

        sections = [
            "Generate one standalone 16:9 horizontal Chinese article illustration.",
            "",
            "Visual DNA:",
            self._join_sentences(self.preset["style"]["visual_dna"]),
            "",
            "Recurring IP character required:",
            ip["prompt"],
            "",
            "Theme:",
            theme or "Use the core idea as the theme.",
            "",
            "Structure type:",
            structure_type,
            "",
            "Core idea:",
            core_idea or theme,
            "",
            "Composition:",
            composition or self._fallback_composition(ip["name"], theme or core_idea),
            "",
            "Suggested elements:",
            self._slash_join(elements) or "Keep props minimal and directly tied to the core idea.",
            "",
            "Chinese handwritten labels:",
            self._slash_join(labels) or "Use only 2-5 short Chinese handwritten labels if useful.",
            "",
            "Color use:",
            self._join_sentences(self.preset["style"]["color_rules"]),
            "",
            "Constraints:",
            self._join_sentences(self.preset["style"]["constraints"]),
        ]

        if style_notes:
            sections.extend(["", "Additional user notes:", self._join_sentences(style_notes)])

        avoid_all = list(ip.get("avoid", [])) + avoid_notes
        if avoid_all:
            sections.extend(["", "Character-specific avoid list:", self._join_sentences(avoid_all)])

        return "\n".join(sections).strip()

    def _ip_profile(self, key: str, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        config = config or {}
        custom_prompt = (
            config.get("custom_ip_prompt")
            or config.get("custom_ip_description")
            or config.get("ip_prompt")
            or ""
        )
        custom_prompt = str(custom_prompt).strip()

        if key == "custom" or custom_prompt:
            if not custom_prompt:
                raise ValueError("自定义 IP 形象需要填写 custom_ip_prompt")

            custom_name = str(config.get("custom_ip_name") or "自定义IP").strip()
            custom_avoid = self._normalize_list(config.get("custom_ip_avoid"))
            return {
                "name": custom_name,
                "prompt": custom_prompt,
                "avoid": custom_avoid,
            }

        profiles = self.available_ips()
        if key not in profiles:
            options = ", ".join(list(profiles.keys()) + ["custom"])
            raise ValueError(f"未知 IP 形象: {key}。可用选项: {options}")
        return profiles[key]

    def _structure_label(self, value: str) -> str:
        for item in self.structure_types():
            if value == item.get("id") or value == item.get("label"):
                return item.get("label", value)
        return value

    @staticmethod
    def _normalize_list(value: Any) -> List[str]:
        if value is None:
            return []
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str):
            parts = re.split(r"[\n,/，、|]+", value)
            return [part.strip() for part in parts if part.strip()]
        return [str(value).strip()] if str(value).strip() else []

    @staticmethod
    def _slash_join(items: List[str]) -> str:
        return " / ".join(items)

    @staticmethod
    def _join_sentences(items: List[str]) -> str:
        return " ".join(item.strip().rstrip(".。") + "." for item in items if item.strip())

    @staticmethod
    def _fallback_composition(ip_name: str, idea: str) -> str:
        return f"{ip_name} is actively performing the core action that explains: {idea}. Keep the scene sparse and metaphorical."

    def _merge_backend_task(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """用后端预设补齐前端不再暴露的结构化字段。"""
        backend_task = self.preset.get("backend_task", {})
        if not backend_task:
            return dict(config)

        merged = dict(backend_task)
        for key, value in config.items():
            if value is not None and value != "":
                merged[key] = value
        return merged
