import unittest
from dataclasses import replace
from pathlib import Path
import numpy as np
from bag_model import BagParameters,response,corrected_test
from streamlit.testing.v1 import AppTest

class BagTests(unittest.TestCase):
    def test_limits_and_continuity(self):
        p=BagParameters()
        self.assertEqual(response(p,[0])['force_N'][0],0)
        no=replace(p,bag_thickness=0)
        q=response(no,np.array([1e-8]))['stress_Pa'][0]
        self.assertAlmostEqual(q/1e-8,p.soil_E,delta=1)
        e=np.array([p.peak_strain-1e-9,p.peak_strain+1e-9])
        self.assertLess(np.ptp(response(no,e)['stress_Pa']),.1)
        er=p.bag_strength/(p.bag_E*p.lateral_ratio)
        self.assertLess(np.ptp(response(p,[er-1e-10,er+1e-10])['bag_stress_Pa']),1)
        self.assertGreaterEqual(response(p,[.05])['force_N'][0],response(no,[.05])['force_N'][0])
    def test_units_and_invalid(self):
        x,f=corrected_test([2,3],[0,1000],contact_mm=1,compliance_mm_kN=2)
        np.testing.assert_allclose(x,[-1,25.4-1-2*4.4482216152605])
        self.assertAlmostEqual(f[1],4448.2216152605)
        for p in [replace(BagParameters(),width=0),replace(BagParameters(),residual_ratio=2)]:
            with self.assertRaises(ValueError):response(p,[.1])
        with self.assertRaises(ValueError):response(BagParameters(),[1])
    def test_wrap(self):
        p=BagParameters(tape_stiffness=10000.)
        out=response(p,[.1])
        self.assertAlmostEqual(out['tape_pressure_Pa'][0],.8*10000*.03/.127)
        bare=response(replace(p,tape_rings=0),[.1])
        self.assertAlmostEqual(out['force_N'][0]-bare['force_N'][0],.254**2*3*.8*10000*.03/.127)
        np.testing.assert_allclose(bare['force_N'],response(BagParameters(),[.1])['force_N'])

    def test_page_controls(self):
        path=Path(__file__).resolve().parents[1]/'pages/2_Soil_Bag_Tests.py'
        a=AppTest.from_file(str(path),default_timeout=30).run()
        self.assertEqual(len(a.exception),0)
        self.assertEqual(a.number_input(key='bag_H').value,254.)
        self.assertEqual(a.number_input(key='rings_Paper').value,4)
        self.assertIn('Dried sand',a.multiselect[0].options[3])
        a.number_input(key='bag_tape_K').set_value(10.).run()
        self.assertFalse(a.warning)
        self.assertEqual(a.number_input(key='water3').value,0.)
        self.assertTrue(a.button(key='apply_water').disabled)
        presets=a.selectbox(key='preset').options
        a.selectbox(key='preset').set_value(presets[3]).run()
        self.assertAlmostEqual(a.number_input(key='bag_ep').value,23.773)
        a.number_input(key='water0').set_value(10.)
        a.number_input(key='target').set_value(5.).run()
        a.button(key='apply_water').click().run()
        self.assertAlmostEqual(a.number_input(key='bag_ep').value,18.102)
        a.number_input(key='bag_soft').set_value(20.).run()
        self.assertEqual(len(a.exception),0)
        a.selectbox(key='bag_material').set_value('Membrane').run()
        self.assertEqual(len(a.exception),0)
        a.checkbox[1].set_value(True).run()
        self.assertEqual(len(a.exception),0)
        a.number_input(key='bag_maxe').set_value(100.).run()
        self.assertEqual(len(a.exception),0)
        self.assertGreater(len(a.error),0)
