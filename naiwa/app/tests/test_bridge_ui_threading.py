"""Static guard: bridge code must reach WinForms only through the UI thread."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = PROJECT_ROOT.parent / "pet-src" / "源码" / "NaiwaDesktop"
BRIDGE = SOURCE_DIR / "BridgeServer.cs"
PET = SOURCE_DIR / "PetWindow.cs"
PROGRAM = SOURCE_DIR / "Program.cs"

IPET_HOST_METHODS = {
    "QueryPet",
    "ApplyPetSet",
    "ReloadSettings",
    "SetAiState",
    "ShowBubble",
    "AppendBubble",
    "HideBubble",
    "HideForCapture",
    "RestoreAfterCapture",
    "BubbleText",
    "BubbleExport",
    "SetBubbleDimmed",
    "SetBubbleTheme",
    "UpdateBubbleStream",
}


def _body_after(source: str, start: int) -> str:
    """Return the balanced brace body starting at the first '{' after start."""
    open_at = source.find("{", start)
    if open_at < 0:
        return ""
    depth = 0
    for index in range(open_at, len(source)):
        char = source[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[open_at : index + 1]
    return source[open_at:]


def _method_body(source: str, name: str) -> str:
    pattern = re.compile(
        r"(?:public|private|internal|protected)\s+[^\n;{}]*\b" + re.escape(name) + r"\s*\("
    )
    match = pattern.search(source)
    if not match:
        return ""
    return _body_after(source, match.end())


def host_calls(source: str) -> list[str]:
    return re.findall(r"\bhost\.([A-Za-z_]\w*)\b", source)


@unittest.skipUnless(BRIDGE.exists() and PET.exists(), "C# sources not present")
class UiThreadingGuardTests(unittest.TestCase):
    def test_bridge_only_calls_ipet_host_methods(self) -> None:
        calls = host_calls(BRIDGE.read_text(encoding="utf-8"))
        self.assertTrue(calls, "expected host calls in BridgeServer")
        unexpected = sorted(set(calls) - IPET_HOST_METHODS)
        self.assertEqual(unexpected, [], f"BridgeServer touches non-interface members: {unexpected}")

    def test_every_host_method_marshals_to_ui_thread(self) -> None:
        source = PET.read_text(encoding="utf-8")
        missing = []
        for name in sorted(IPET_HOST_METHODS):
            body = _method_body(source, name)
            if not body:
                missing.append(f"{name}: method not found")
                continue
            if not any(token in body for token in ("UiPost(", "UiRun(", "UiCall(")):
                missing.append(f"{name}: no Ui* dispatch")
        self.assertEqual(missing, [], f"IPetHost methods bypass the UI thread: {missing}")

    def test_window_handle_exists_before_bridge_starts(self) -> None:
        source = PROGRAM.read_text(encoding="utf-8")
        handle_at = source.find("mainForm.Handle")
        start_at = source.find("created.Start()")
        self.assertGreater(handle_at, 0, "program must force the window handle")
        self.assertLess(handle_at, start_at, "handle must be created before the bridge starts")

    def test_checker_detects_a_violation(self) -> None:
        sample = "void A() { host.SomeControl.Visible = true; host.Hide(); }"
        calls = host_calls(sample)
        self.assertIn("SomeControl", calls)
        self.assertTrue(set(calls) - IPET_HOST_METHODS)


if __name__ == "__main__":
    unittest.main()
