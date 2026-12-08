import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest

class AppTests(unittest.TestCase):
    def test_default_and_controls(self):
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'streamlit_app.py'),default_timeout=30).run()
        self.assertEqual(len(app.exception),0)
        self.assertEqual(len(app.metric),7)
        expected = [600.,300.,100.,10.,1.,0.5,75000.,0.5,50.,101.33,10000.]
        self.assertEqual([n.value for n in app.number_input],expected)
        self.assertEqual(len(app.expander),10)
        self.assertEqual(app.tabs[2].label,'Step-by-step model guide')
        app.radio[0].set_value('Regulated, constant pressure').run()
        self.assertEqual(len(app.exception),0)
        app.slider[1].set_value(0).run()
        self.assertEqual(len(app.exception),0)
        self.assertEqual(app.metric[0].value,'0.0000 mm')
    def test_invalid_geometry(self):
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'streamlit_app.py'),default_timeout=30).run()
        app.number_input[2].set_value(350.).run()
        self.assertEqual(len(app.exception),0)
        self.assertGreater(len(app.error),0)
