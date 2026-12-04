"""Persona preferences and structure checks for in-app API answers."""

from __future__ import annotations

from dataclasses import dataclass
import re

from .chat_session import ASSISTANT_SYSTEM_PROMPT, SYSTEM_PROMPT


PERSONA_MAX_PROMPT = 1200
PERSONA_STRENGTHS = {
    "off": "关闭",
    "light": "轻度",
    "full": "完整",
}
PERSONA_PRESETS = {
    "classmate": ("池边同桌", "像亲切的同桌，先给一个可以立刻开始的切入点，适时提醒如何复核。"),
    "lab": ("实验台奶蛙", "措辞简练，优先给可验证的操作，收尾可以简短说明检查结果。"),
    "slow": ("慢慢游", "节奏平稳，先解释概念，再建议一个容易尝试的小步骤。"),
}
_STYLE_STRENGTH = {
    "light": "仅在开头或结尾自然点缀一句，主体保持简洁专业。",
    "full": "允许整段使用一致的亲切语气，幽默点到为止，少用口头禅。",
}
_STYLE_GUARD = (
    "奶蛙人设只调整表述。事实、专业术语、代码、公式、数字、计算结果和要求的"
    "回答结构保持准确。自定义语气偏好也受这些要求约束。"
)
_PREFIX = re.compile(r"^\s*(?:#{1,6}\s*)?(?:(?:\d{1,2}|[一二三])[.、．)）]\s*|[-+*]\s+)?[*_]*")
_FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})(.*)$")
_HEADINGS = tuple(re.compile(rf"^(?:{labels})[*_]*(?=$|[\s:：、。])") for labels in (
    "解题思路|解答思路|分析思路|识别思路|思路|分析",
    "解题步骤|解答步骤|识别步骤|推导过程|解答过程|步骤|过程|推导",
    "最终答案|参考答案|识别结果|最终结论|答案|结果|结论",
))


@dataclass(frozen=True)
class PersonaConfig:
    strength: str = "light"
    style: str = "classmate"
    prompt: str = ""


def apply_persona(
    messages: list[dict[str, object]], persona: PersonaConfig, source: str,
) -> list[dict[str, object]]:
    """Update the outgoing system message, leaving dialog history untouched."""
    if not messages or messages[0].get("role") != "system":
        return messages
    original = messages[0].get("content")
    if not isinstance(original, str):
        return messages
    system = SYSTEM_PROMPT if source == "recognition" and original == ASSISTANT_SYSTEM_PROMPT else original
    if persona.strength != "off":
        title, style = PERSONA_PRESETS[persona.style]
        persona_instruction = f"奶蛙风格：{title}。{style}{_STYLE_STRENGTH[persona.strength]}"
        if persona.prompt:
            persona_instruction += f"\n自定义语气偏好：\n{persona.prompt}"
        system = f"{system}\n\n{persona_instruction}\n{_STYLE_GUARD}"
    if system == original:
        return messages
    return [{**messages[0], "content": system}, *messages[1:]]


def has_solution_structure(answer: str) -> bool:
    section = 0
    open_fence = ""
    for line in answer.splitlines():
        fence = _FENCE.match(line)
        if fence:
            marker, tail = fence.groups()
            if not open_fence:
                open_fence = marker
            elif marker[0] == open_fence[0] and len(marker) >= len(open_fence) and not tail.strip():
                open_fence = ""
            continue
        if not open_fence and _HEADINGS[section].match(_PREFIX.sub("", line, count=1)):
            section += 1
            if section == len(_HEADINGS):
                return True
    return False


def record_answer_structure(source: str, answer: str) -> None:
    if source in ("quiz", "recognition") and not has_solution_structure(answer):
        from ..logging_config import log_event

        log_event("answer_structure_missing", error_type=source)
