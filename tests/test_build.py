import datetime, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../scripts'))
import build as b, collect as c
PM = {'cpu': {'C1': 20000, 'C2': 40000}, 'gpu': {'G1': 5000}}
def P(i, brand='HP', **k): return {'id': i, 'brand': brand, 'name': i, 'cpu': 'C1', 'gpu': 'G1', 'ram': 16, 'ssd': 512, 'price': 1000, **k}
NOW = datetime.datetime(2026, 12, 26, 12, tzinfo=datetime.timezone.utc)

class Build(unittest.TestCase):
    def test_reference_machine_scores_100(self): self.assertAlmostEqual(b.perf(20000, 5000, 16, 512), 100)
    def test_rank_and_unscored(self):
        rows, miss = b.build([P('a', price=2000), P('b'), P('c', cpu='새칩'), P('d', ssd=None)], PM, {}, '2026-12-26')
        self.assertEqual([(r['id'], r['rank'], r['value_pct']) for r in rows[:2]], [('b', 1, 100.0), ('a', 2, 50.0)])
        self.assertEqual({r['id']: r['why'] for r in rows[2:]}, {'c': 'CPU 점수 없음', 'd': '사양 미표시'})
        self.assertEqual(miss['cpu'], ['새칩'])
    def test_new_product_registration(self):
        seen = {}
        self.assertEqual(b.build([P('a')], PM, seen, 'D1')[0][0]['first_seen'], '')
        got = {r['id']: r['first_seen'] for r in b.build([P('a'), P('n')], PM, seen, 'D2')[0]}
        self.assertEqual(got, {'a': '', 'n': 'D2'})
        self.assertEqual({r['id']: r['first_seen'] for r in b.build([P('n')], PM, seen, 'D9')[0]}, {'n': 'D2'})
    def old(self, days): return {'rows': [P(f'l{i}', 'LG', rank=i, why='') for i in range(10)], 'stores': [{'name': 'LG', 'checked_at': (NOW - datetime.timedelta(days=days)).isoformat()}]}
    def test_failed_store_keeps_old(self):
        for new in ([], [P('l0', 'LG')]):
            out, st = b.merge(new, self.old(1), NOW); self.assertEqual(len(out), 10); self.assertFalse(st[1]['ok']); self.assertNotIn('rank', out[0])
    def test_old_store_data_expires(self):
        self.assertEqual(b.merge([], self.old(8), NOW)[0], [])
        self.assertEqual(len(b.merge([P('l0', 'LG')], self.old(8), NOW)[0]), 1)

class Names(unittest.TestCase):
    def test_cpu(self):
        for raw, want in {'인텔® 코어™ Ultra 7 270HX Plus(최대 5.3GHz)': 'Ultra 7 270HX Plus', '인텔® 코어™ Ultra5 프로세서 125H': 'Ultra 5 125H', 'Ultra U5 프로세서 338H': 'Ultra 5 338H',
                          'AMD 라이젠™ AI Max+ PRO 495(최대 5.2GHz)': 'Ryzen AI Max+ PRO 495', 'NVIDIA RTX Spark™ N1X · 20코어 Grace CPU': 'N1X 20코어', '인텔® 코어™ 5 120U(최대': 'Core 5 120U',
                          'up to AMD Ryzen™ AI 9 HX PRO 470 (up': 'Ryzen AI 9 HX PRO 470', '인텔 코어 i7-14650HX': 'i7-14650HX', '인텔® 코어™ Ultra X7 358H 시리즈 3': 'Ultra X7 358H'}.items():
            self.assertEqual(c.cpu(raw), want, raw)
    def test_gpu(self):
        f = lambda cpu, raw: (lambda r: (r['gpu'], r['gpu_type']))(c.rec(cpu=cpu, gpu=c.gpu(raw)))
        self.assertEqual(f('Ultra 7 270HX Plus', 'NVIDIA® GeForce RTX™ 5070Ti 노트북 GPU(12GB)'), ('RTX 5070 Ti', '외장'))
        self.assertEqual(f('Ultra 5 338H', 'Intel® Arc™ Graphics (14인치-4)'), ('Intel Arc B370', '내장'))
        self.assertEqual(f('N1X 20코어', 'NVIDIA Blackwell RTX · 6,144코어 GPU'), ('RTX Spark N1X', '내장'))
        self.assertEqual(f('Ultra 7 355', 'Intel® Graphics (NT760VJG-KD72G)'), ('Intel Graphics', '내장'))
        self.assertEqual(f('Ryzen AI Max+ PRO 495', 'AMD 라데온™ 8065S 그래픽'), ('Radeon 8065S', '내장'))
if __name__ == '__main__': unittest.main()
