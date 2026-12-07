import unittest, json, re
import range_lab, render_demo
class RenderTests(unittest.TestCase):
    def test_all_scenarios_present(self):
        html=render_demo.render(range_lab.demo())
        raw=re.search(r'<script type="application/json" id="data">(.*?)</script>',html,re.S).group(1)
        self.assertEqual(json.loads(raw),range_lab.demo())
    def test_live_rejected(self):
        d=range_lab.demo();d["mode"]="live"
        with self.assertRaises(ValueError):render_demo.render(d)
    def test_nested_mode_rejected(self):
        d=range_lab.demo();d["scenarios"][0]["mode"]="imported_unverified"
        with self.assertRaises(ValueError):render_demo.render(d)
    def test_synthetic_label(self):
        self.assertIn("SYNTHETIC SCENARIOS",render_demo.render(range_lab.demo()))
    def test_no_external_scripts(self):
        self.assertNotIn("<script src=",render_demo.render(range_lab.demo()))
if __name__=="__main__":unittest.main()
