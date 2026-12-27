import datetime, io, json, os, sys, unittest, urllib.error
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../scripts'))
import build as b, collect as c
PM = {'cpu': {'C1': 20000, 'C2': 40000}, 'gpu': {'G1': 5000}}
def P(i, brand='HP', **k): return {'id': i, 'brand': brand, 'name': i, 'cpu': 'C1', 'gpu': 'G1', 'ram': 16, 'ssd': 512, 'price': 1000, **k}
NOW = datetime.datetime(2026, 12, 26, 12, tzinfo=datetime.timezone.utc)

class Build(unittest.TestCase):
    def test_reference_machine_scores_100(self):
        for use, w in b.WEIGHTS.items(): self.assertAlmostEqual(b.perf(20000, 5000, 16, 512, w), 100, msg=use)
    def test_each_use_has_its_own_rank(self):
        pm = {'cpu': {'C1': 20000}, 'gpu': {'G1': 5000, 'G2': 20000}}
        rows, _ = b.build([P('사무용'), P('게임용', gpu='G2', price=1700), P('점수없음', cpu='새칩')], pm, {}, 'D1')
        self.assertEqual({r['id']: {u: s[1] for u, s in r['scores'].items()} for r in rows},
                         {'게임용': {'기본': 1, '사무·학업': 2, '게임': 1, '영상 편집': 1}, '사무용': {'기본': 2, '사무·학업': 1, '게임': 2, '영상 편집': 2}, '점수없음': {}})
        self.assertEqual([r['id'] for r in rows], ['게임용', '사무용', '점수없음'])
        self.assertEqual(rows[0]['scores']['게임'], [280.0, 1, 100.0])
    def test_rank_and_unscored(self):
        rows, miss = b.build([P('a', price=2000), P('b'), P('c', cpu='새칩'), P('d', ssd=None)], PM, {}, '2026-12-26')
        self.assertEqual([(r['id'], r['scores']['기본']) for r in rows[:2]], [('b', [100.0, 1, 100.0]), ('a', [100.0, 2, 50.0])])
        self.assertEqual({r['id']: r['why'] for r in rows[2:]}, {'c': 'CPU 점수 없음', 'd': '사양 미표시'})
        self.assertEqual(miss['cpu'], ['새칩'])
    def test_new_product_registration(self):
        seen = {}
        self.assertEqual(b.build([P('a')], PM, seen, 'D1')[0][0]['first_seen'], '')
        got = {r['id']: r['first_seen'] for r in b.build([P('a'), P('n')], PM, seen, 'D2')[0]}
        self.assertEqual(got, {'a': '', 'n': 'D2'})
        self.assertEqual({r['id']: r['first_seen'] for r in b.build([P('n')], PM, seen, 'D9')[0]}, {'n': 'D2'})
    def test_new_store_is_not_all_new_products(self):
        got = {r['id']: r['first_seen'] for r in b.build([P('a'), P('n'), P('d', '델')], PM, {'a': ''}, 'D2')[0]}
        self.assertEqual(got, {'a': '', 'n': 'D2', 'd': ''})
    def test_estimated_gpu_score_is_ranked_and_flagged(self):
        pm = {**PM, 'gpu_est': {'M9 GPU': 5000, 'G1': 1}}
        rows, miss = b.build([P('mac', gpu='M9 GPU'), P('pc')], pm, {}, 'D1')
        self.assertEqual({r['id']: (r['gpu_score'], r['gpu_est'], not r['scores']) for r in rows}, {'mac': (5000, True, False), 'pc': (5000, False, False)})
        self.assertEqual(miss['gpu'], [])
    def old(self, days): return {'rows': [P(f'l{i}', 'LG', rank=i, why='') for i in range(10)], 'stores': [{'name': 'LG', 'checked_at': (NOW - datetime.timedelta(days=days)).isoformat()}]}
    def test_failed_store_keeps_old(self):
        for new in ([], [P('l0', 'LG')]):
            out, st = b.merge(new, self.old(1), NOW); self.assertEqual(len(out), 10); self.assertFalse(st[1]['ok']); self.assertNotIn('rank', out[0])
    def test_old_store_data_expires(self):
        self.assertEqual(b.merge([], self.old(8), NOW)[0], [])
        self.assertEqual(len(b.merge([P('l0', 'LG')], self.old(8), NOW)[0]), 1)
    def test_only_failed_items_keep_old_data(self):
        ago = lambda d: (NOW - datetime.timedelta(days=d)).isoformat()
        old = {'rows': [P('a', '델', price=1), P('b', '델'), P('c', '델', kept_since=ago(8)), P('d', '델', kept_since=ago(3)), P('팔림', '델')], 'stores': [{'name': '델', 'checked_at': ago(1)}]}
        out, st = b.merge([P('a', '델', price=2)] + [{'id': i, 'brand': '델', 'failed': True} for i in 'bcdz'], old, NOW)
        self.assertEqual([(r['id'], r['price'], r.get('kept_since')) for r in out], [('a', 2, None), ('b', 1000, ago(1)), ('d', 1000, ago(3))])
        self.assertEqual([(s['ok'], s['count'], s['kept']) for s in st if s['name'] == '델'], [(True, 3, 2)])
        out, st = b.merge([{'id': 'a', 'brand': '델', 'failed': True}], old, NOW)
        self.assertEqual(([r['id'] for r in out], [s['ok'] for s in st if s['name'] == '델']), (['a', 'b', 'd', '팔림'], [False]))

class Names(unittest.TestCase):
    def test_cpu(self):
        for raw, want in {'인텔® 코어™ Ultra 7 270HX Plus(최대 5.3GHz)': 'Ultra 7 270HX Plus', '인텔® 코어™ Ultra5 프로세서 125H': 'Ultra 5 125H', 'Ultra U5 프로세서 338H': 'Ultra 5 338H',
                          'AMD 라이젠™ AI Max+ PRO 495(최대 5.2GHz)': 'Ryzen AI Max+ PRO 495', 'NVIDIA RTX Spark™ N1X · 20코어 Grace CPU': 'N1X 20코어', '인텔® 코어™ 5 120U(최대': 'Core 5 120U',
                          'up to AMD Ryzen™ AI 9 HX PRO 470 (up': 'Ryzen AI 9 HX PRO 470', '인텔 코어 i7-14650HX': 'i7-14650HX', '인텔® 코어™ Ultra X7 358H 시리즈 3': 'Ultra X7 358H',
                          'Intel® Core™ i7 Processor 14650HX 2.2 GHz': 'i7-14650HX', 'Intel® Core™ Ultra 9 Processor 290HX Plus 2.7 GHz': 'Ultra 9 290HX Plus', 'AMD Ryzen™ AI MAX+ 392 Processor 3.2GHz': 'Ryzen AI Max+ 392',
                          '인텔® 코어 울트라 7 프로세서 270HX 플러스(20코어': 'Ultra 7 270HX Plus', '인텔® 코어 7 프로세서(Series 2) 240H(24MB': 'Core 7 240H', 'AMD Ryzen™ 5 AI PRO 435(6코어': 'Ryzen AI 5 PRO 435', 'NVIDIA RTX Spark N1X, 5120코어 GPU 및 18코어 CPU': 'N1X 18코어',
                          'Snapdragon® X X1 26 100 Processor (30MB': 'Snapdragon X X1-26-100', 'AMD Ryzen™ 9 9955HX3D Processor 2.5GHz': 'Ryzen 9 9955HX3D', 'Snapdragon® X2 Elite (18-core) X2E88100 (53MB': 'Snapdragon X2 Elite X2E88100'}.items():
            self.assertEqual(c.cpu(raw), want, raw)
    def test_gpu(self):
        f = lambda cpu, raw: (lambda r: (r['gpu'], r['gpu_type']))(c.rec(cpu=cpu, gpu=c.gpu(raw)))
        self.assertEqual(f('Ultra 7 270HX Plus', 'NVIDIA® GeForce RTX™ 5070Ti 노트북 GPU(12GB)'), ('RTX 5070 Ti', '외장'))
        self.assertEqual(f('Ultra 5 338H', 'Intel® Arc™ Graphics (14인치-4)'), ('Intel Arc B370', '내장'))
        self.assertEqual(f('N1X 20코어', 'NVIDIA Blackwell RTX · 6,144코어 GPU'), ('RTX Spark N1X', '내장'))
        self.assertEqual(f('Ultra 7 355', 'Intel® Graphics (NT760VJG-KD72G)'), ('Intel Graphics', '내장'))
        self.assertEqual(f('Ryzen AI Max+ PRO 495', 'AMD 라데온™ 8065S 그래픽'), ('Radeon 8065S', '내장'))
        self.assertEqual(f('Ryzen AI Max+ 392', '해당 없음, 해당 없음, AMD Radeon™ 8060S Graphics'), ('Radeon 8060S', '내장'))
        self.assertEqual(f('Ultra 9 386H', 'NVIDIA® GeForce RTX™ 5090 Laptop GPU, ROG Boost: 1647MHz* at 150W'), ('RTX 5090', '외장'))
        self.assertEqual(f('N1X 18코어', 'NVIDIA Blackwell RTX 5120코어 GPU'), ('RTX Spark N1X', '내장'))
        self.assertEqual(f('Ryzen AI 5 PRO 435', ''), ('Radeon 840M', '내장'))
    def test_apple_chips_are_not_intel(self):
        self.assertEqual([c.brand_cpu(x) for x in ('A18 Pro 6코어', 'M6 12코어')], ['Apple', 'Apple'])
    def test_macbook_neo_title_is_filled_from_spec_page(self):
        spec = '칩 Apple A18 Pro 칩 6코어 CPU(성능 코어 2개 및 효율 코어 4개) 5코어 GPU 16코어 Neural Engine 메모리 8GB 8GB 통합 메모리'
        self.assertEqual(c.neo_title('MacBook Neo, 실버, 512GB', spec), 'MacBook Neo, 13, A18 Pro 칩, 6코어 CPU, 5코어 GPU, 8GB 메모리, 512GB 저장 장치')
    def test_ram(self):
        for raw, want in {'16GB LPDDR5X on board 최대 용량16GB': 16, '32GB DDR5-6400 SO-DIMM x 2, The memory speed, - Max Capacity:128GB': 64, '16GB*2 LPDDR5X 7500 on board, - Max Capacity:32GB': 32,
                          '8GB DDR5 on board 8GB DDR5 SO-DIMM 최대 용량16GB': 16, '': None}.items():
            self.assertEqual(c.ram(raw), want, raw)
    def test_blocked_store_stops_requests(self):
        calls = []
        def deny(*a, **k): calls.append(1); raise OSError('403')
        real, c.urllib.request.urlopen = c.urllib.request.urlopen, deny
        try: [c.get(f'https://blocked.example/{i}', tries=1) for i in range(20)]
        finally: c.urllib.request.urlopen = real
        self.assertEqual(len(calls), 5)
    def test_asus_fails_as_a_store_when_one_page_fails(self):
        pages = json.dumps({'Result': {'ProductList': [{'ProductURL': f'https://rog.asus.com/kr/{i}/', 'PartNo': 'x'} for i in 'ab']}})
        def run(bad):
            def fake(req, **k):
                if bad and req.full_url.endswith(bad): raise OSError('504')
                return io.BytesIO((pages if 'ShopFilterResult' in req.full_url else '{}' if 'odinapi' in req.full_url else '').encode())
            with mock.patch.object(c.urllib.request, 'urlopen', fake), mock.patch.object(c.time, 'sleep'), mock.patch.dict(c.FAIL, clear=True): return c.asus()
        self.assertEqual(run(None), [])
        with self.assertRaises(OSError): run('/b/spec/')
    def test_dell_reports_pages_it_could_not_read(self):
        U = 'https://www.dell.com/ko-kr/shop/laptop-computers/spd/'
        item = '<ul class="specs"><div class="h5 fw-bold mb-0">프로세서</div><p>인텔 코어 5 120U</p></ul>{"@type": "Product", "name": "Dell %s"}{"@type": "Offer", "price": "1000", "availability": "InStock"}'
        def run(listing, blocked):
            def fake(req, **k):
                u = req.full_url
                if any(u.endswith(x) for x in blocked): raise urllib.error.HTTPError(u, 403, '', None, None)
                if u.endswith('/gone'): raise urllib.error.HTTPError(u, 404, '', None, None)
                return io.BytesIO((listing if '?page=' in u else item % u.split('/spd/')[1].split('/')[0]).encode())
            with mock.patch.object(c.urllib.request, 'urlopen', fake), mock.patch.object(c.time, 'sleep'), mock.patch.dict(c.FAIL, clear=True), mock.patch.object(c, 'MISSED', set()), \
                 mock.patch.object(c.build, 'load', lambda *a: {'rows': [{'brand': '델', 'link': U + 'known'}, {'brand': 'HP', 'link': 'x'}]}):
                return sorted((r['id'], r.get('failed', False)) for r in c.dell())
        self.assertEqual(run(' '.join(U + x for x in ('a', 'a/v1', 'b', 'b/v1', 'gone')), ['/b']), [('DL-a', False), ('DL-b', True), ('DL-b-v1', True), ('DL-known', False)])
        self.assertEqual(run('', ['?page=1']), [('DL-known', False)])
if __name__ == '__main__': unittest.main()
