import json
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from shapely.geometry import shape, Point
from app_logiciel_tta import calculer_modele
from sensibilite_tta import analyse_sensibilite

ROOT = Path(__file__).resolve().parents[1]
WEIGHTS = dict(w_pauv=.2, w_dsante=.2, w_decole=.2, w_analph=.1, w_chomage=.1, w_ncs=.1)

class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = pd.read_csv(ROOT / 'base_communes_tta.csv')
        cls.result = calculer_modele(cls.base, **WEIGHTS, mix_alpha=.5)

    def test_shape_and_range(self):
        self.assertEqual(len(self.result), 46)
        self.assertEqual(self.result.province.nunique(), 8)
        self.assertTrue(self.result.code_hcp.is_unique)
        for c in ('ISEV_Score', 'ISPE_Score', 'ISGPE_Final_Score'):
            self.assertTrue(self.result[c].between(0, 100).all())

    def test_export_reproduction(self):
        ref = pd.read_csv(ROOT / 'resultats_sig_tta.csv').set_index('code_hcp')
        actual = self.result.set_index('code_hcp')
        for c in ('ISEV_Score', 'ISPE_Score', 'ISGPE_Final_Score'):
            np.testing.assert_allclose(actual[c], ref.loc[actual.index, c], atol=1e-8)

    def test_boundary(self):
        feature = json.loads((ROOT / 'region_tta.geojson').read_text())['features'][0]
        polygon = shape(feature['geometry'])
        self.assertTrue(polygon.is_valid)
        self.assertTrue(all(polygon.covers(Point(x,y)) for x,y in zip(self.base.lon,self.base.lat)))

    def test_sensitivity(self):
        result = analyse_sensibilite(self.base, lambda df,p: calculer_modele(df, **p, mix_alpha=.5), WEIGHTS, n=10, amplitude=.5, seed=0)
        self.assertEqual(result['n_scenarios'], 10)
        self.assertTrue(-1 <= result['rho_moyen'] <= 1)
        self.assertEqual(len(result['stabilite']), 46)

if __name__ == '__main__':
    unittest.main()
