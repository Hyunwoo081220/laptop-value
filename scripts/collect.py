"""HP/LG/삼성/애플 공식몰 노트북 수집 -> products.json. 표준 라이브러리만 사용."""
import re,html,json,sys,time,urllib.request
from concurrent.futures import ThreadPoolExecutor
UA={'User-Agent':'laptop-price-tracker/1.0','Accept-Language':'ko-KR'}
def get(u,tries=3):
    for i in range(tries):
        try:return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30).read().decode('utf-8','replace')
        except Exception as e:
            if i==tries-1:print('실패',u,e,file=sys.stderr);return ''
            time.sleep(2*(i+1))
def pmap(f,xs):
    with ThreadPoolExecutor(8) as ex:return [r for r in ex.map(f,xs) if r]
strip=lambda s:re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',s))).strip()
num=lambda s:(lambda m:float(m.group().replace(',','')) if m else None)(re.search(r'\d[\d,]*\.?\d*',s or ''))
def cap(s):
    m=re.search(r'(\d+)\s*(TB|GB)',s or '',re.I)
    return int(m[1])*(1024 if m[2].upper()=='TB' else 1) if m else None
def cpu(s):
    s=re.sub(r'[™®]|\((?:TM|R)\)','',s).replace('라이젠','Ryzen').replace('인텔','Intel').replace('코어','Core').replace('울트라','Ultra').replace('스냅드래곤','Snapdragon').replace('맥스','MAX')
    s=re.sub(r'\bprocessor\b|프로세서|시리즈 \d','',s,flags=re.I);s=re.sub(r'Ultra\s*(?:U(?=\d))?(X?\d)\b',r'Ultra \1',s);s=re.sub(r'\s+',' ',s)
    n=re.search(r'\bN1X?\b.*?(\d+)Core',s)
    if n:return re.search(r'N1X?',s)[0]+' '+n[1]+'코어'
    for p in(r'Ryzen AI Max\+? (?:PRO )?\d{3}',r'Ryzen (?:AI )?(?:MAX\+? )?(?:PRO )?\d+ (?:HX )?(?:PRO )?\d{2,4}[A-Z0-9]{0,3}',r'Ultra X?\d+ \d{3}[A-Z]{0,2}(?: Plus)?',r'Core i\d-\d{4,5}[A-Z]{0,2}',r'i\d-\d{4,5}[A-Z]{0,2}',r'Core \d (?:processor )?\d{3}[A-Z]{0,2}',r'Snapdragon X\d?(?: (?:Elite|Plus))?(?: X[\w-]+)?',r'N\d{3}\b',r'M\d(?: (?:Pro|Max|Ultra))?'):
        m=re.search(p,s,re.I)
        if m:return re.sub(r'^Core (?=i\d)','',m[0]).strip()
    return None
def brand_cpu(c):
    if not c:return ''
    return 'AMD' if 'Ryzen' in c else 'Qualcomm' if 'Snap' in c else 'NVIDIA' if re.match(r'N1X? ',c) else 'Apple' if re.match(r'M\d',c) else 'Intel'
def gpu(s):
    s=re.sub(r'[™®]|\((?:TM|R)\)','',s or '').replace('라데온','Radeon').replace('지포스','GeForce').replace('인텔','Intel').replace('아크','Arc').replace('그래픽스','Graphics').replace('그래픽','Graphics')
    m=re.search(r'RTX\s*(?:PRO\s*)?(?:Spark|\d{4}(?:\s*Ti)?)',s,re.I)
    s=re.sub(r'up to|\([^)]*\)|NVIDIA|GPU|AMD (?=Radeon)','',s,flags=re.I);s=re.sub(r'ARC','Arc',s);s=re.sub(r'(\d{3}[MTV]|B\d{3}|\d{4}S) Graphics',r'\1',s)
    return re.sub(r'\s+',' ',re.sub(r'\s*TI$',' Ti',m[0].upper().replace('SPARK','Spark')) if m else s).strip()
# 이름이 뭉뚱그려진 내장 그래픽은 CPU로 정확한 이름을 정함
IGPU=[(r'Ultra X\d \d+H','Intel Arc B390'),(r'Ultra 5 338H','Intel Arc B370'),(r'Ultra 7 (255|265)H','Intel Arc 140T'),(r'Ultra 5 2\d5H','Intel Arc 130T'),(r'Ultra 7 25\dV','Intel Arc 140V'),(r'Ultra 5 22\dV','Intel Arc 130V'),(r'Ryzen AI \d (PRO )?(340|430|435|440|445)$','Radeon 840M'),(r'Ryzen AI 7 (PRO )?(350|450)$','Radeon 860M'),(r'Ryzen AI 9 .*(370|470)$','Radeon 890M'),(r'^N1X','RTX Spark N1X')]
def rec(**k):
    if not re.match('RTX|M\\d|A\\d',k['gpu'] or ''):
        k['gpu']=next((g for p,g in IGPU if re.search(p,k['cpu'] or '')),k['gpu'])
    k['gpu_type']='외장' if re.match(r'RTX (?!Spark)|MX',k['gpu'] or '') else '내장';k['cpu_brand']=brand_cpu(k['cpu'])
    k['arm']='ARM' if k['cpu_brand'] in('Qualcomm','NVIDIA','Apple') else '';return k
# ---------- HP
def hp_item(a):
    url,price,name=a;t=get(url);d={html.unescape(k):strip(v) for k,v in re.findall(r'<dd data-th="([^"]+)">(.*?)</dd>',t,re.S)}
    if not d.get('프로세서'):return
    sku=d.get('SKU') or url.split('-')[-1][:-5];disp=d.get('디스플레이','');osn=d.get('운영 체제','')
    w=d.get('무게','');kg=num(w[w.find('최소')+2:] if '최소' in w else w)
    if kg and re.search(r'\d\s*g',w) and not re.search(r'kg',w,re.I):kg/=1000
    inch=re.search(r'\((\d+(?:\.\d)?)',d.get('화면 크기','')+disp);b=re.search(r'([\d.]+)\s*Wh',d.get('배터리 유형','')+d.get('배터리',''))
    hz=re.search(r'(\d{2,3})\s*Hz',disp);nit=re.search(r'(\d{3,4})\s*nit',disp)
    return rec(id='HP-'+sku,brand='HP',name='HP '+re.sub(r'^HP\s+|\s*노트북$','',name.split(' + ')[0]),bundle='묶음' if ' + ' in name else '',cpu_raw=d['프로세서'],cpu=cpu(d['프로세서']),gpu_raw=d.get('그래픽',''),gpu=gpu(d.get('그래픽','')),ram=cap(d.get('메모리')),ssd=cap(d.get('내부 저장소')),inch=float(inch[1]) if inch else None,panel='OLED' if 'OLED' in disp+d.get('디스플레이 유형','') else 'LCD',hz=int(hz[1]) if hz else None,touch='터치' if d.get('터치스크린','No').lower() not in('no','') else '',screen=' '.join(x for x in[re.match(r'\w+',d.get('해상도','') or ' ') and d.get('해상도','').split('(')[0],'OLED' if 'OLED' in disp else 'IPS' if 'IPS' in disp else 'LCD',hz and hz[1]+'Hz',nit and nit[1]+'nit'] if x),wh=float(b[1]) if b else None,kg=kg and round(kg,2),os='윈도우 11' if 'Windows' in osn else '미포함',price=price,channel='HP 공식몰',link=url)
def hp():
    out={}
    for p in range(1,10):
        t=get(f'https://www.hp.com/kr-ko/shop/laptops-tablets.html?p={p}');bl=re.split(r'<li class="item product',t)[1:];new=0
        for b in bl:
            if 'out-stock-messaging' in b:continue
            u=re.search(r'product-item-link"[^>]*?href="([^"]+)"',b,re.S);pr=re.search(r'data-price-amount="(\d+)',b);n=re.search(r'<h2[^>]*>(.*?)</h2>',b,re.S)
            if u and pr and n and u[1] not in out and 'data-category' in b and '/desktops/' not in b.split('data-category="')[1][:80]:out[u[1]]=(u[1],int(pr[1]),strip(n[1]));new+=1
        if not new:break
    best={}  # 같은 제품이 단품/묶음으로 여러 번 나오면 싼 쪽 하나만
    for r in pmap(hp_item,out.values()):
        if r['id'] not in best or r['price']<best[r['id']]['price']:best[r['id']]=r
    return list(best.values())
# ---------- LG
def lg_item(url):
    t=get(url);i=t.find('PdpPcSpecs_specs_summary')
    if i<0:return
    d={strip(a):strip(b) for a,b in re.findall(r'<dt[^>]*>(.*?)</dt><dd[^>]*>(.*?)</dd>',t[i:])}
    q=t.replace('\\"','"');pay=re.search(r'"payPrice":\{"title":"[^"]*","desc":"([\d,]+)원',q);sale=re.search(r'"discountedPrice":"(\d+)"',q)
    price=int(num(pay[1])) if pay else int(sale[1]) if sale else 0
    nm=re.search(r'"@type":"Product","name":"([^"]+)"',q) or re.search(r'<title>([^|<]+)',t);model=url.rsplit('/',1)[1].upper()
    pan=d.get('패널형태','');hz=re.search(r'(\d{2,3})\s*Hz',pan);cm=num(d.get('화면크기 (cm)'));g=num(d.get('무게 (g)'));osn=d.get('OS','')
    if not d.get('CPU') or not price or 'InStock' not in ''.join(re.findall(r'"availability":"([^"]+)',q)):return
    return rec(id='LG-'+model,brand='LG',name='LG '+re.sub(r'^LG |,.*$','',strip(nm[1]) if nm else '')+' '+model,cpu_raw=d['CPU'],cpu=cpu(d['CPU']),gpu_raw=d.get('그래픽',''),gpu=gpu(d.get('그래픽','')),ram=int(num(d.get('메모리 용량 (GB)')) or 0),ssd=cap(d.get('SSD')),inch=round(cm/2.54,1) if cm else None,panel='OLED' if 'OLED' in pan else 'LCD' if pan else '',hz=int(hz[1]) if hz else None,touch='터치' if '터치' in pan or 'touch' in pan.lower() else '',screen=' '.join(x for x in[d.get('해상도','').split(' ')[0],'OLED' if 'OLED' in pan else 'IPS' if 'IPS' in pan else '',hz and hz[1]+'Hz'] if x),wh=num(d.get('배터리 (Wh)')),kg=round(g/1000,2) if g else None,os='윈도우 11' if 'Windows' in osn else '미포함',price=price,channel='LG 공식몰',link=url)
def lg():
    u=set(re.findall(r'https://www\.lge\.co\.kr/product/notebook/[\w-]+',get('https://www.lge.co.kr/sitemap_product-detail-list.xml')))
    t=get('https://www.lge.co.kr/category/notebook').replace('\\"','"');u|={'https://www.lge.co.kr/product/notebook/'+m.lower() for m in re.findall(r'"modelUrlPath":"/notebook/([\w-]+)"',t)}
    return pmap(lg_item,sorted(u))
# ---------- 삼성
def samsung():
    t=get('https://www.samsung.com/sec/galaxybook/all-galaxybook/');urls=sorted(set(re.findall(r'"url":"(https://www\.samsung\.com/sec/galaxybook/[^"]+)"',t)));items={}
    done=set()
    for u in urls:
        mdl=u.rstrip('/').split('/')[-1]
        if mdl in items or mdl in done:continue
        done.add(mdl)
        for ld in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>',get(u),re.S):
            try:j=json.loads(ld)
            except ValueError:continue
            for v in (x for o in (j if isinstance(j,list) else [j]) if isinstance(o,dict) for x in o.get('hasVariant',[])):items.setdefault(v['sku'],v)
    out=[]
    for sku,v in items.items():
        P=[html.unescape(x).strip() for x in v['name'].split('|')];f=lambda r:next((x for x in P if re.search(r,x,re.I)),'')
        if 'InStock' not in v['offers'].get('availability',''):continue
        caps=[x for x in P if re.fullmatch(r'\d+\s*[GT]B',x)];ram=min((cap(x) for x in caps),default=None);ssd=max((cap(x) for x in caps),default=None)
        g=f(r'Graphics|RTX|Radeon|Adreno');cm=num(f(r'^[\d.]+\s*cm$'));c=f(r'Core|Ryzen|Snapdragon')
        out.append(rec(id='SS-'+sku,brand='삼성',name='삼성 '+(f('갤럭시') or '갤럭시 북')+' '+sku,cpu_raw=c,cpu=cpu(c),gpu_raw=g,gpu=gpu(g),ram=ram,ssd=ssd,inch=round(cm/2.54,1) if cm else None,panel='',hz=None,touch='',screen='',wh=None,kg=None,os='윈도우 11' if f('Windows') else '미포함',price=int(float(v['offers']['price'])),channel='삼성닷컴',link=v['offers']['url']))
    return out
# ---------- 애플
def apple():
    out={}
    for fam,nm in(('macbook-air','맥북 에어'),('macbook-pro','맥북 프로'),('macbook-neo','맥북 네오')):
        t=html.unescape(get('https://www.apple.com/kr/shop/buy-mac/'+fam))
        base={}
        for k,p in re.findall(r'"(\d\dinch[a-z0-9_-]+)":\{"comparativeDisplayPrice":[^{]*?"amount":([\d.]+)',t):base[k]=int(float(p))
        for href,s in re.findall(r'<a href="\s*(https://www\.apple\.com/kr/shop/buy-mac/[^"\s]+)\s*"[^>]*>\s*<div class="details">\s*([^<]+)',t):
            s=s.replace('\xa0',' ')
            m=re.search(r'(\d\d)(?: 모델)?, (?:Apple )?(M\d(?: Pro| Max)?|A\d\d(?: Pro)?) 칩, (\d+)코어 CPU, (\d+)코어 GPU',s);r=re.search(r'(\d+)GB 메모리',s);d=re.search(r'(\d+)(GB|TB) 저장',s)
            if not(m and r and d):continue
            if 'Nano' in s:continue
            key=(fam,m[1],m[2],m[3],m[4],r[1],d[0])
            out.setdefault(key,(nm,m,int(r[1]),cap(d[1]+d[2]),href,base))
    def one(a):
        nm,m,r,s,href,base=a;t=html.unescape(get(href));p=re.search(r'"@type"\s*:\s*"Offer"[^}]*?"price"\s*:\s*"?([\d.]+)',t) or re.search(r'"price"\s*:\s*"?([\d.]{7,})"?[^}]*"priceCurrency"',t)
        if not p:return
        c=f'{m[2]} {m[3]}코어'
        return rec(id='AP-'+re.sub(r'\W+','',f'{nm}{m[0]}')[:0]+f'{"air" if "에어" in nm else "pro" if "프로" in nm else "neo"}{m[1]}-{m[2].replace(" ","")}-{m[3]}-{m[4]}-{r}-{s}',brand='애플',name=f'애플 {nm} {m[1]} {m[2]} ({m[3]}C/{m[4]}C) {r}GB',cpu_raw=c,cpu=c,gpu_raw=f'{m[2]} {m[4]}코어 GPU',gpu=f'{m[2]} {m[4]}코어 GPU',ram=r,ssd=s,inch=float(m[1]),panel='LCD',hz=120 if '프로' in nm else 60,touch='',screen='',wh=None,kg=None,os='macOS',price=int(float(p[1])),channel='애플 공식몰',link=href)
    return pmap(one,out.values())
if __name__=='__main__':
    res={};
    with ThreadPoolExecutor(4) as ex:
        fs={n:ex.submit(f) for n,f in(('HP',hp),('LG',lg),('삼성',samsung),('애플',apple))}
        for n,f in fs.items():
            try:res[n]=f.result()
            except Exception as e:print('오류',n,repr(e),file=sys.stderr);res[n]=[]
    print({k:len(v) for k,v in res.items()});json.dump(sum(res.values(),[]),open(sys.argv[1],'w'),ensure_ascii=False,indent=0)
