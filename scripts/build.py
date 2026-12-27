"""수집 결과 + PassMark 점수 -> site/data/laptops.json

사용법: python3 scripts/build.py products.json
- 처음 보는 상품은 data/seen.json 에 등록일을 남기고 '신상품'으로 표시한다.
- 점수가 없는 부품을 쓴 상품도 목록에는 올리고 순위만 비워 둔다.
- 어떤 매장이 실패하거나 상품이 절반 미만으로 줄면, 최대 7일 동안 직전 자료를 유지한다.
"""
import datetime, json, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
RAM = {8: .5, 12: .75, 16: 1, 24: 1.25, 32: 1.5, 48: 1.65, 64: 1.75, 96: 1.9, 128: 2}
SSD = {128: .5, 256: .7, 512: 1, 1024: 1.25, 2048: 1.5, 4096: 1.7}
CPU_REF, GPU_REF = 20000, 5000
# 용도별 비중(%): CPU, 그래픽, 램, SSD. 어느 탭이 어떤 비중을 쓰는지는 site/app.js의 VIEWS에 있다
WEIGHTS = {'기본': (50, 25, 15, 10), '사무·학업': (40, 5, 35, 20), '게임': (25, 60, 10, 5), '영상 편집': (35, 35, 20, 10)}
STORES = ['HP', 'LG', '삼성', '애플', '델', 'ASUS', '레이저']
KEEP_DAYS = 7
COMPUTED = {'cpu_score', 'gpu_score', 'gpu_est', 'perf', 'rank', 'value_pct', 'scores', 'why', 'first_seen'}


def step(table, v):
    k = [x for x in table if x <= v]
    return table[max(k)] if k else min(table.values()) / 2


def perf(cpu, gpu, ram, ssd, w):
    return w[0] * cpu / CPU_REF + w[1] * gpu / GPU_REF + w[2] * step(RAM, ram) + w[3] * step(SSD, ssd)


def merge(products, old, now):
    """매장별로 새 자료를 쓸지 직전 자료를 유지할지 정한다. failed는 이번에 확인하지 못한 상품이라 그 상품만 직전 자료를 쓴다."""
    prev = {s['name']: s for s in old.get('stores', [])}
    out, stores = [], []
    for name in STORES:
        got = [p for p in products if p['brand'] == name]
        new, failed = [p for p in got if not p.get('failed')], {p['id'] for p in got if p.get('failed')}
        last = prev.get(name, {}).get('checked_at')
        # kept_since: 마지막으로 제대로 읽은 시각. 유지 기간을 상품마다 여기서부터 센다
        kept = [{**{k: v for k, v in r.items() if k not in COMPUTED}, 'kept_since': r.get('kept_since') or last} for r in old.get('rows', []) if r['brand'] == name]
        kept = [r for r in kept if r['kept_since'] and now - datetime.datetime.fromisoformat(r['kept_since']) < datetime.timedelta(days=KEEP_DAYS)]
        held = [r for r in kept if r['id'] in failed]
        ok = bool(new) and len(new) + len(held) >= len(kept) / 2
        rows = new + held if ok else kept
        out += rows
        stores.append({'name': name, 'count': len(rows), 'kept': len(held) if ok else 0, 'ok': ok, 'checked_at': now.isoformat(timespec='minutes') if ok else last})
    return out, stores


def build(products, pm, seen, today):
    known = {p['brand'] for p in products if p['id'] in seen}  # 처음 수집한 매장이면 전부 '신상품'이 되지 않게 등록일을 비운다
    ranked, rest, missing = [], [], {'cpu': set(), 'gpu': set()}
    for p in products:
        seen.setdefault(p['id'], today if p['brand'] in known else '')
        c, g = pm['cpu'].get(p.get('cpu')), pm['gpu'].get(p.get('gpu'))
        est = not g and p.get('gpu') in pm.get('gpu_est', {})
        if est: g = pm['gpu_est'][p['gpu']]
        r = {**p, 'cpu_score': c, 'gpu_score': g, 'gpu_est': est, 'first_seen': seen[p['id']], 'scores': {}}
        if not c: missing['cpu'].add(p.get('cpu') or p.get('cpu_raw') or '표시 없음')
        if not g: missing['gpu'].add(p.get('gpu') or '표시 없음')
        why = '사양 미표시' if not (p.get('ram') and p.get('ssd') and p.get('cpu')) else 'CPU 점수 없음' if not c else '그래픽 점수 없음' if not g else ''
        if why:
            rest.append({**r, 'why': why})
            continue
        ranked.append({**r, 'why': ''})
    for use, w in WEIGHTS.items():  # scores[용도] = [성능, 순위, 가성비 %]
        by = sorted(((perf(r['cpu_score'], r['gpu_score'], r['ram'], r['ssd'], w) / r['price'], r) for r in ranked), key=lambda x: (-x[0], x[1]['id']))
        for i, (v, r) in enumerate(by, 1): r['scores'][use] = [round(v * r['price'], 1), i, round(v / by[0][0] * 100, 1)]
    ranked.sort(key=lambda r: r['scores']['기본'][1])
    return ranked + sorted(rest, key=lambda r: (r['price'], r['id'])), {k: sorted(v) for k, v in missing.items()}


def load(path, default):
    try:
        with open(path, encoding='utf-8') as f: return json.load(f)
    except FileNotFoundError: return default


def save(path, value):
    with open(path, 'w', encoding='utf-8') as f: json.dump(value, f, ensure_ascii=False, indent=1, sort_keys=False)


def main(src):
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
    out, seenf = os.path.join(ROOT, 'site/data/laptops.json'), os.path.join(ROOT, 'data/seen.json')
    pm, seen = load(os.path.join(ROOT, 'data/passmark.json'), {}), load(seenf, {})
    before = set(seen)
    products, stores = merge(load(src, []), load(out, {}), now)
    if not any(s['ok'] for s in stores): sys.exit('모든 매장에서 수집에 실패했습니다. 기존 자료를 그대로 둡니다.')
    rows, missing = build(products, pm, seen, now.date().isoformat())
    save(out, {'updated_at': now.isoformat(timespec='minutes'), 'scores_checked': pm['checked'], 'stores': stores, 'missing': missing, 'weights': WEIGHTS, 'rows': rows})
    save(seenf, seen)
    new = [r['name'] for r in rows if r['id'] not in before and r['first_seen']]
    print(f"## 수집 결과\n\n상품 {len(rows)}개, 순위 {sum(bool(r['scores']) for r in rows)}개, 새 상품 {len(new)}개\n")
    for s in stores: print(f"- {s['name']}: {s['count']}개" + (f" (이번 수집 실패, {s['checked_at']} 자료 유지)" if not s['ok'] else f" (그중 {s['kept']}개는 확인하지 못해 직전 자료 유지)" if s['kept'] else ''))
    if new: print('\n새 상품: ' + ', '.join(new))
    if any(missing.values()): print('\n점수를 추가할 부품: ' + json.dumps(missing, ensure_ascii=False))
    for s in stores:
        if not s['ok']: print(f"::warning::{s['name']} 수집 실패", file=sys.stderr)


def check():
    """하루 넘게 수집되지 않은 매장이나 사흘 넘게 확인하지 못한 상품이 있으면 실패로 끝내 GitHub이 메일로 알리게 한다."""
    now = datetime.datetime.now(datetime.timezone.utc)
    d = load(os.path.join(ROOT, 'site/data/laptops.json'), {})
    old = lambda t, days: not t or now - datetime.datetime.fromisoformat(t) > datetime.timedelta(days=days)
    late = [f"{s['name']} (하루 넘게 수집 안 됨)" for s in d['stores'] if old(s['checked_at'], 1)]
    late += [f"{r['brand']} {r['name']} (사흘 넘게 확인 못 함)" for r in d['rows'] if r.get('kept_since') and old(r['kept_since'], 3)]
    if late: sys.exit('확인이 필요한 자료: ' + ', '.join(late))


if __name__ == '__main__': check() if sys.argv[1] == '--check' else main(sys.argv[1])
