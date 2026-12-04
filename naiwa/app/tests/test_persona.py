"""Persona preferences affect the request only and preserve answer contracts."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ai_quiz_overlay.config import AppConfig, ConfigError, load_config, save_config
from ai_quiz_overlay.services.chat_session import ASSISTANT_SYSTEM_PROMPT, SYSTEM_PROMPT
from ai_quiz_overlay.services.persona import (
    PERSONA_PRESETS,
    PersonaConfig,
    apply_persona,
    has_solution_structure,
    record_answer_structure,
)


class PersonaTests(unittest.TestCase):
    def test_old_config_defaults_and_preserves_unknown_fields_on_save(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text('{"schema_version": 2, "future_setting": true}', encoding="utf-8")
            self.assertEqual(load_config(path).persona, PersonaConfig("light", "classmate", ""))
            persona = PersonaConfig("full", "lab", "先给出复核方式。\n末尾用一句简短提示。")
            save_config(AppConfig(persona=persona), path)
            self.assertEqual(load_config(path).persona, persona)
            self.assertTrue(json.loads(path.read_text(encoding="utf-8"))["future_setting"])

    def test_invalid_persona_data_cannot_disable_the_base_prompt(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            for invalid in ({"strength": []}, {"style": "unknown"}, {"prompt": "x" * 1201}):
                with self.subTest(invalid_type=next(iter(invalid))):
                    path.write_text(json.dumps({"schema_version": 2, "persona": invalid}), encoding="utf-8")
                    with self.assertRaises(ConfigError):
                        load_config(path)

    def test_persona_changes_only_the_system_message(self):
        user = {"role": "user", "content": [{"type": "text", "text": "合成提问"}]}
        messages = [{"role": "system", "content": SYSTEM_PROMPT}, user]
        for style in PERSONA_PRESETS:
            with self.subTest(style=style):
                light = apply_persona(messages, PersonaConfig("light", style, "少用感叹号"), "quiz")
                full = apply_persona(messages, PersonaConfig("full", style, "少用感叹号"), "quiz")
                self.assertNotEqual(light[0], full[0])
                self.assertTrue(light[0]["content"].startswith(SYSTEM_PROMPT))
                self.assertIn("少用感叹号", light[0]["content"])
                self.assertEqual(light[1], user)
        self.assertEqual(messages[0]["content"], SYSTEM_PROMPT)
        self.assertIs(apply_persona(messages, PersonaConfig("off"), "quiz"), messages)

    def test_assistant_screen_recognition_keeps_the_learning_structure_with_persona_off(self):
        messages = [{"role": "system", "content": ASSISTANT_SYSTEM_PROMPT}]
        self.assertEqual(apply_persona(messages, PersonaConfig("off"), "assistant"), messages)
        result = apply_persona(messages, PersonaConfig("off"), "recognition")
        self.assertEqual(result[0]["content"], SYSTEM_PROMPT)
        self.assertEqual(messages[0]["content"], ASSISTANT_SYSTEM_PROMPT)

    def test_solution_structure_recognizes_markdown_and_ignores_code_headings(self):
        self.assertTrue(has_solution_structure("## 解题思路\n先做 A\n**步骤：**做 B\n三、最终答案：C"))
        self.assertFalse(has_solution_structure("**答案**：C\n思路：A\n步骤：B"))
        self.assertFalse(has_solution_structure("```text\n思路\n步骤\n答案\n```\n正文"))
        self.assertFalse(has_solution_structure("整理思路后直接给答案。"))

    def test_missing_structure_records_only_a_fixed_event_and_source(self):
        with patch("ai_quiz_overlay.logging_config.log_event") as log:
            record_answer_structure("assistant", "合成回答")
            record_answer_structure("quick", "合成回答")
            record_answer_structure("quiz", "思路\n步骤\n答案")
            log.assert_not_called()
            record_answer_structure("recognition", "合成回答，无结构")
            log.assert_called_once_with("answer_structure_missing", error_type="recognition")
