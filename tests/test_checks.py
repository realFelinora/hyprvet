import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from hyprvet import lua, scan, stubs  # noqa: E402

HERE = os.path.dirname(__file__)
API = stubs.load(os.path.join(HERE, "fixtures", "mini.meta.lua"))


def problems_for(code, suffix=".lua"):
    with tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False) as f:
        f.write(code)
    try:
        return scan.check_file(f.name, API)
    finally:
        os.unlink(f.name)


def messages(code, suffix=".lua"):
    return [p.message for p in problems_for(code, suffix)]


class TokenizerTest(unittest.TestCase):
    def test_comments_and_strings_are_not_code(self):
        toks = lua.tokenize('-- hl.x\n--[[ hl.y ]] a = "hl.z" .. [[hl.w]]')
        self.assertEqual([t.value for t in toks if t.kind == "name"], ["a"])

    def test_line_numbers(self):
        toks = lua.tokenize("a\n--[[\n\n]]\nb")
        self.assertEqual([(t.value, t.line) for t in toks], [("a", 1), ("b", 5)])


class ApiTest(unittest.TestCase):
    def test_good_calls_pass(self):
        self.assertEqual(messages('hl.bind("SUPER + Q", hl.dsp.window.close())'), [])

    def test_missing_function(self):
        self.assertEqual(messages("hl.dsp.window.closee()"), ["hl.dsp.window.closee doesn't exist"])

    def test_alias(self):
        self.assertEqual(messages("local d = hl.dsp\nd.windoww.close()"), ["hl.dsp.windoww doesn't exist"])

    def test_open_namespace(self):
        self.assertEqual(messages("hl.plugin.anything.goes()"), [])

    def test_bind_options(self):
        msgs = messages('hl.bind("A", hl.dsp.focus(), { lockd = true, mouse = true })')
        self.assertEqual(msgs, ["hl.bind() doesn't take 'lockd'"])

    def test_events(self):
        self.assertEqual(messages('hl.on("window.opened", f)'), ["unknown event 'window.opened'"])


class ConfigTest(unittest.TestCase):
    def test_nested(self):
        msgs = messages("hl.config({ decoration = { rounding = 1, blur = { sise = 2 } } })")
        self.assertEqual(msgs, ["unknown option decoration.blur.sise"])

    def test_table_value_is_fine(self):
        code = 'hl.config({ general = { col = { active_border = { colors = {"x"}, angle = 1 } } } })'
        self.assertEqual(messages(code), [])

    def test_moved_option_hint(self):
        p = problems_for("hl.config({ misc = { vfr = true } })")
        self.assertEqual(p[0].hint, "moved to debug.vfr in 0.55")

    def test_unknown_section(self):
        msgs = messages("hl.config({ decoraton = { rounding = 1 } })")
        self.assertEqual(msgs, ["unknown section decoraton"])

    def test_get_config(self):
        self.assertEqual(messages('hl.get_config("general.gap_in")'), ["unknown option general.gap_in"])


class ScriptTest(unittest.TestCase):
    def test_old_dispatch(self):
        p = problems_for("hyprctl dispatch workspace 3\n", ".sh")
        self.assertIn("old hyprctl dispatch syntax", p[0].message)
        self.assertIn("hl.dsp.focus({ workspace = 3 })", p[0].hint)

    def test_new_dispatch_is_checked(self):
        self.assertEqual(messages("hyprctl dispatch 'hl.dsp.focus({ workspace = 3 })'\n", ".sh"), [])
        self.assertEqual(messages("hyprctl dispatch 'hl.dsp.nope()'\n", ".sh"), ["hl.dsp.nope doesn't exist"])

    def test_variables_are_skipped(self):
        self.assertEqual(messages('hyprctl dispatch "$cmd"\n', ".sh"), [])

    def test_keyword(self):
        self.assertIn("keyword", messages("hyprctl keyword general:gaps_in 4\n", ".sh")[0])


if __name__ == "__main__":
    unittest.main()
