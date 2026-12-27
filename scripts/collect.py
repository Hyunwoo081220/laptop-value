"""HP/LG/삼성/애플/델/ASUS/레이저 공식몰 노트북 수집 -> products.json. 표준 라이브러리만 사용."""
import re,html,json,os,random,sys,time,urllib.request
import build
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
UA={'User-Agent':'laptop-price-tracker/1.0','Accept-Language':'ko-KR'}
FAIL=Counter();READ=set();MISSED=set()  # 매장별 실패 횟수, 확인한 주소(404 포함), 못 읽은 주소
def get(u,tries=3):
    host=u.split('/')[2]
    if FAIL[host]>=5:MISSED.add(u);return ''  # 막힌 매장에 계속 요청하다 전체 작업이 시간 초과되지 않게
    for i in range(tries):
        try:t=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30).read().decode('utf-8','replace');READ.add(u);return t
        except Exception as e:
            if i==tries-1:
                if getattr(e,'code',0)==404:READ.add(u)
                else:FAIL[host]+=1;MISSED.add(u)
                print('실패',u,e,file=sys.stderr);return ''
            time.sleep(2*(i+1))
def pmap(f,xs,n=3):
    """중간에 막히면 나머지는 못 읽으니, 늘 같은 상품이 밀리지 않게 섞어서 요청한다. 결과는 원래 순서로 돌려준다."""
    xs=list(xs);order=random.sample(range(len(xs)),len(xs))
    with ThreadPoolExecutor(n) as ex:got=dict(zip(order,ex.map(lambda i:f(xs[i]),order)))
    return [got[i] for i in range(len(xs)) if got[i]]
def known(brand):return [r for r in build.load(os.path.join(build.ROOT,'site/data/laptops.json'),{}).get('rows',[]) if r['brand']==brand]
def unread(brand,host,new):
    """못 읽은 페이지가 있는 매장의 직전 상품 가운데 이번에 확인하지 못한 것. build.py가 이 상품만 직전 자료로 남긴다."""
    if not any(u.split('/')[2].endswith(host) for u in MISSED):return []
    ids={r['id'] for r in new};return [{'id':r['id'],'brand':brand,'failed':True} for r in known(brand) if r['id'] not in ids and r['link'] not in READ]
strip=lambda s:re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',s))).strip()
num=lambda s:(lambda m:float(m.group().replace(',','')) if m else None)(re.search(r'\d[\d,]*\.?\d*',s or ''))
def cap(s):
    m=re.search(r'(\d+)\s*(TB|GB)',s or '',re.I)
    return int(m[1])*(1024 if m[2].upper()=='TB' else 1) if m else None
def ram(s):
    """'16GB*2', '32GB ... SO-DIMM x 2', '8GB 온보드 + 8GB SO-DIMM'을 모두 더한다. 최대 용량 표기는 뺀다."""
    return sum(int(a)*int(b or c or 1) for a,b,c in re.findall(r'(\d+)GB(?:\*(\d)|[^,;G]*?SO-DIMM x (\d))?',re.split('최대 용량|Max Capacity',s)[0])) or None
def cpu(s):
    s=re.sub(r'[™®]|\((?:TM|R)\)','',s).replace('라이젠','Ryzen').replace('인텔','Intel').replace('코어','Core').replace('울트라','Ultra').replace('스냅드래곤','Snapdragon').replace('맥스','MAX').replace('플러스','Plus')
    s=re.sub(r'\((?:Series|시리즈) \d\)','',s);s=re.sub(r'Ryzen (\d) AI',r'Ryzen AI \1',s);s=re.sub(r'\bprocessor\b|프로세서|시리즈 \d','',s,flags=re.I);s=re.sub(r'Ultra\s*(?:U(?=\d))?(X?\d)\b',r'Ultra \1',s);s=re.sub(r'\s+',' ',s)
    s=re.sub(r'\b(i\d) (?=\d{4,5})',r'\1-',s).replace('AI MAX','AI Max');s=re.sub(r'(X1\w?) (\d\d) (\d{3})',r'\1-\2-\3',re.sub(r'(Snapdragon[^(]*)\([^)]*\) ',r'\1',s))
    n=re.search(r'\bN1X?\b.*?\b(\d\d?)Core',s)
    if n:return re.search(r'N1X?',s)[0]+' '+n[1]+'코어'
    for p in(r'Ryzen AI Max\+? (?:PRO )?\d{3}',r'Ryzen (?:AI )?(?:MAX\+? )?(?:PRO )?\d+ (?:HX )?(?:PRO )?\d{2,4}[A-Z0-9]{0,4}',r'Ultra X?\d+ \d{3}[A-Z]{0,2}(?: Plus)?',r'Core i\d-\d{4,5}[A-Z]{0,2}',r'i\d-\d{4,5}[A-Z]{0,2}',r'Core \d (?:processor )?\d{3}[A-Z]{0,2}',r'Snapdragon X\d?(?: (?:Elite|Plus))?(?: X[\w-]+)?',r'N\d{3}\b',r'M\d(?: (?:Pro|Max|Ultra))?'):
        m=re.search(p,s,re.I)
        if m:return re.sub(r'^Core (?=i\d)','',m[0]).strip()
    return None
def brand_cpu(c):
    if not c:return ''
    return 'AMD' if 'Ryzen' in c else 'Qualcomm' if 'Snap' in c else 'NVIDIA' if re.match(r'N1X? ',c) else 'Apple' if re.match(r'[MA]\d',c) else 'Intel'
def gpu(s):
    s=re.sub(r'[™®]|\((?:TM|R)\)','',s or '').replace('라데온','Radeon').replace('지포스','GeForce').replace('인텔','Intel').replace('아크','Arc').replace('그래픽스','Graphics').replace('그래픽','Graphics')
    m=re.search(r'RTX\s*(?:PRO\s*)?(?:Spark|\d{4}(?!\d|코어)(?:\s*Ti)?)',s,re.I)
    s=re.sub(r'해당 없음,?|up to|\([^)]*\)|NVIDIA|GPU|AMD (?=Radeon)','',s,flags=re.I);s=re.sub(r'ARC','Arc',s);s=re.sub(r'(\d{3}[MTV]|B\d{3}|\d{4}S) Graphics',r'\1',s)
    return re.sub(r'\s+',' ',re.sub(r'\s*TI$',' Ti',m[0].upper().replace('SPARK','Spark')) if m else s).strip()
# 이름이 뭉뚱그려진 내장 그래픽은 CPU로 정확한 이름을 정함
IGPU=[(r'Ultra X\d \d+H','Intel Arc B390'),(r'Ultra 5 338H','Intel Arc B370'),(r'Ultra 7 (255|265)H','Intel Arc 140T'),(r'Ultra 5 2\d5H','Intel Arc 130T'),(r'Ultra 7 2[56]\dV','Intel Arc 140V'),(r'Ultra 5 2[23]\dV','Intel Arc 130V'),(r'Ryzen 5 (PRO )?220$','Radeon 740M'),(r'Ryzen 5 (PRO )?230$','Radeon 760M'),(r'Ryzen 7 (PRO )?2[56]0$','Radeon 780M'),(r'Ryzen AI \d (PRO )?(340|345|430|435|440|445)$','Radeon 840M'),(r'Ryzen AI 7 (PRO )?(350|450)$','Radeon 860M'),(r'Ryzen AI 9 .*(370|470)$','Radeon 890M'),(r'^N1X','RTX Spark N1X'),(r'X1-26','Adreno X1-45'),(r'X2E88100','Adreno X2-90')]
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
            u=re.search(r'product-item-link"[^>]*?href="([^"]+)"',b,re.S)
            if 'out-stock-messaging' in b:READ.update(u.groups() if u else ());continue
            pr=re.search(r'data-price-amount="(\d+)',b);n=re.search(r'<h2[^>]*>(.*?)</h2>',b,re.S)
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
# (제품, 인치, 칩): (kg, Wh). 상품 페이지에 없어 apple.com/kr 사양 페이지에서 옮김. 새 칩은 여기 넣기 전까지 빈칸으로 나온다.
MAC={('에어','13','M5'):(1.23,53.8),('에어','15','M5'):(1.51,66.5),('네오','13','A18 Pro'):(1.23,36.5),('프로','14','M6'):(1.55,72.4),('프로','14','M5 Pro'):(1.6,72.4),('프로','14','M5 Max'):(1.62,72.4),('프로','16','M5 Pro'):(2.14,100),('프로','16','M5 Max'):(2.15,100)}
def neo_title(s,spec):
    """네오는 상품명에 색상과 용량만 있어 칩과 메모리를 사양 페이지에서 채운다."""
    m=re.search(r'Apple ((?:A\d\d|M\d)(?: Pro)?) 칩 (\d+)코어 CPU.*?(\d+)코어 GPU.*?(\d+)GB 통합 메모리',spec)
    return f"MacBook Neo, 13, {m[1]} 칩, {m[2]}코어 CPU, {m[3]}코어 GPU, {m[4]}GB 메모리, {s.rsplit(', ',1)[-1]} 저장 장치" if m else s
def apple():
    out={};spec=strip(get('https://www.apple.com/kr/macbook-neo/specs/'))
    for fam,nm in(('macbook-air','맥북 에어'),('macbook-pro','맥북 프로'),('macbook-neo','맥북 네오')):
        t=html.unescape(get('https://www.apple.com/kr/shop/buy-mac/'+fam))
        base={}
        for k,p in re.findall(r'"(\d\dinch[a-z0-9_-]+)":\{"comparativeDisplayPrice":[^{]*?"amount":([\d.]+)',t):base[k]=int(float(p))
        for href,s in re.findall(r'<a href="\s*(https://www\.apple\.com/kr/shop/buy-mac/[^"\s]+)\s*"[^>]*>\s*<div class="details">\s*([^<]+)',t):
            s=neo_title(s.replace('\xa0',' ').strip(),spec) if fam=='macbook-neo' else s.replace('\xa0',' ')
            m=re.search(r'(\d\d)(?: 모델)?, (?:Apple )?(M\d(?: Pro| Max)?|A\d\d(?: Pro)?) 칩, (\d+)코어 CPU, (\d+)코어 GPU',s);r=re.search(r'(\d+)GB 메모리',s);d=re.search(r'(\d+)(GB|TB) 저장',s)
            if not(m and r and d):continue
            if 'Nano' in s:continue
            key=(fam,m[1],m[2],m[3],m[4],r[1],d[0])
            out.setdefault(key,(nm,m,int(r[1]),cap(d[1]+d[2]),href,base))
    def one(a):
        nm,m,r,s,href,base=a;t=html.unescape(get(href));p=re.search(r'"@type"\s*:\s*"Offer"[^}]*?"price"\s*:\s*"?([\d.]+)',t) or re.search(r'"price"\s*:\s*"?([\d.]{7,})"?[^}]*"priceCurrency"',t)
        if not p:return
        c=f'{m[2]} {m[3]}코어';kg,wh=MAC.get((nm.split()[1],m[1],m[2]),(None,None))
        return rec(id='AP-'+re.sub(r'\W+','',f'{nm}{m[0]}')[:0]+f'{"air" if "에어" in nm else "pro" if "프로" in nm else "neo"}{m[1]}-{m[2].replace(" ","")}-{m[3]}-{m[4]}-{r}-{s}',brand='애플',name=f'애플 {nm} {m[1]} {m[2]} ({m[3]}C/{m[4]}C) {r}GB',cpu_raw=c,cpu=c,gpu_raw=f'{m[2]} {m[4]}코어 GPU',gpu=f'{m[2]} {m[4]}코어 GPU',ram=r,ssd=s,inch=float(m[1]),panel='LCD',hz=120 if '프로' in nm else 60,touch='',screen='',wh=wh,kg=kg,os='macOS',price=int(float(p[1])),channel='애플 공식몰',link=href)
    return pmap(one,out.values())
# ---------- 델
def dell_item(url):
    time.sleep(1);t=html.unescape(get(url));ul=re.search(r'<ul class="specs.*?</ul>',t,re.S);o=re.search(r'"@type":\s*"Offer"[^}]*?"price":\s*"(\d+)[^}]*?InStock[^}]*',t)
    if not ul or not o or not int(o[1]):return
    d={strip(k).split(' *')[0]:strip(v) for k,v in re.findall(r'<div class="h5 fw-bold mb-0">(.*?)</div>.*?<p>(.*?)</p>',ul[0],re.S)}
    has=lambda k:' '.join(v for n,v in d.items() if re.search(k,n))  # 제품군마다 항목 이름이 조금씩 다르다
    disp=d.get('디스플레이','');inch=re.search(r'(\d\d(?:\.\d)?)\s*(?:인치|형)|(?<!\d)(1\d\.\d)(?!\d)',disp);hz=re.search(r'(\d{2,3})\s*Hz',disp);kg=re.search(r'([\d.]+)\s*kg',has('무게|중량'));wh=re.search(r'([\d.]+)\s*Wh',has('배터리$'),re.I)
    nm=re.sub(r'새로운|게이밍|노트북|투인원|Series|시리즈|\([^)]*\)','',json.loads('"'+re.search(r'"@type":\s*"Product",\s*"name":\s*"((?:[^"\\]|\\.)+)',t)[1]+'"'));model=re.search(r'모델:\s*([\w-]+)',strip(t))
    c=cpu(d.get('프로세서',''));g=d.get('그래픽 카드') or ('Intel Graphics' if brand_cpu(c)=='Intel' else '')  # 항목이 없으면 내장 그래픽
    return rec(id='DL-'+url.split('/spd/')[1].replace('/','-'),brand='델',name=strip(re.sub(r'^\s*(?!\s|Dell|Alienware)','Dell ',nm)+' '+(model[1] if model else '')),cpu_raw=d.get('프로세서',''),cpu=c,gpu_raw=d.get('그래픽 카드',''),gpu=gpu(g),ram=cap(d.get('메모리')),ssd=cap(d.get('스토리지')),inch=float(inch[1] or inch[2]) if inch else None,panel='OLED' if 'OLED' in disp else 'LCD' if disp else '',hz=int(hz[1]) if hz else None,touch='터치' if '터치' in disp and '터치 미지원' not in disp else '',screen='',wh=float(wh[1]) if wh else None,kg=float(kg[1]) if kg else None,os='윈도우 11' if 'Windows' in d.get('운영 체제','') else '미포함',price=int(o[1]),channel='델 공식몰',link=url)
def dell():
    urls={r['link'] for r in known('델')}  # 목록이 막히거나 팔고 있는 상품이 목록에서 빠질 때가 있다
    for p in range(1,10):
        time.sleep(1);new=set(re.findall(r'https://www\.dell\.com/ko-kr/shop/[\w-]+/spd/[\w-]+(?:/[\w-]+)?',get(f'https://www.dell.com/ko-kr/shop/dell-laptops/scr/laptop?page={p}')));urls|=new
        if len(new)<12:break  # 마지막 쪽. 그다음 쪽은 500 오류를 낸다
    got=[r for r in pmap(dell_item,sorted(urls),1) if re.sub(r'(/spd/[^/]+)/.*',r'\1',r['link']) not in MISSED]  # 기본 주소가 막혔으면 같은 상품인 하위 주소도 쓰지 않는다
    return list({(r['name'],r['price'],r['cpu'],r['gpu'],r['ram'],r['ssd']):r for r in reversed(got)}.values())  # 같은 구성이 주소만 달리 두 번 나온다
# ---------- ASUS
ODIN='https://odinapi.asus.com/recent-data/apiv2/'
def odin(path):return json.loads(get(ODIN+path) or '{}').get('Result') or {}
def asus_rec(id,name,q,price,link):
    d={k.strip():strip(v) for k,v in q.items()};disp=d.get('디스플레이','');inch=re.search(r'(\d\d(?:\.\d)?)\s*(?:인치|-inch|")',disp);hz=re.search(r'(?:Refresh Rate|재생률)\D{0,4}(\d{2,3})\s*Hz',disp);kg=re.search(r'([\d.]+)\s*kg',d.get('무게',''),re.I)
    return rec(id='AS-'+id,brand='ASUS',name=re.sub(r'\b(\w+) (?=\1\w)','',strip(re.sub(r'\([^)]*\)|;.*?PC|(?<=ASUS )ASUS ','','ASUS '+name))),cpu_raw=d.get('프로세서',''),cpu=cpu(d.get('프로세서','')),gpu_raw=d.get('그래픽',''),gpu=gpu(d.get('그래픽','')),ram=ram(d.get('메모리','')),ssd=cap(d.get('저장장치')),inch=float(inch[1]) if inch else None,panel='OLED' if 'OLED' in disp else 'LCD' if disp else '',hz=int(hz[1]) if hz else None,touch='터치' if re.search(r'(?<!Non-)(?<!Non )touch screen|(?<!비)터치 ?스크린',disp,re.I) else '',screen='',wh=num(d.get('배터리')),kg=float(kg[1]) if kg else None,os='윈도우 11' if 'Windows 11' in d.get('운영체제','') else '미포함',price=price,channel='ASUS 공식몰',link=link)
def rog(url):
    t=get(url+'spec/');sku=dict(re.findall(r'data-productid="([^"]+)"[^>]*data-sku="([^"]+)"',t));out=[]
    for ld in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>',t,re.S):
        j=json.loads(ld)
        for g in j if isinstance(j,list) else [j]:
            for v in g.get('hasVariant',[]):
                o=v.get('offers',{})
                if 'InStock' in o.get('availability',''):out.append(asus_rec(v['sku'],g['name']+' '+sku.get(v['sku'],v['sku']),{p['name']:p['value'] for p in v['additionalProperty']},int(float(o['price'])),url+'spec/'))
    return out
def asus():
    L=odin('ShopAPI/ShopFilterResult?PageIndex=1&PageSize=200&ProductLevel1Code=laptops&Sort=Newsest&SystemCode=asus&WebsiteCode=kr&siteID=www').get('ProductList',[])
    best={}  # 색만 다른 같은 구성은 싼 쪽 하나만
    for r in sorted(sum(pmap(rog,sorted({x['ProductURL'] for x in L if x['PartNo']})),[]),key=lambda r:(r['price'],r['id'])):best.setdefault((r['link'],r['cpu'],r['gpu'],r['ram'],r['ssd'],r['screen'],r['os']),r)
    rest={str(x['ProductID']):x for x in L if not x['PartNo']}
    P={p['ProductID']:p for p in odin('GetPrice?SystemCode=asus&WebsiteCode=kr&ecStatus=true&ProductId='+'%2C'.join(rest)+'&PartNoPage=1&siteID=www').get('ProductList',[])}
    def one(a):
        x,p=a;m=odin(f"PDTechSpecM2List?SystemCode=asus&WebSiteCode=kr&ProductWebPath={x['ProductURL'].rstrip('/').rsplit('/',1)[1]}&particular=3w&siteID=www").get('TechSpec') or []
        # 가격이 '최저가' 하나뿐이라 구성이 여러 개면 어느 사양의 값인지 알 수 없다
        if len(m)==1 and not any('</p><p>' in m[0]['SpecList'].get(k,'') for k in('프로세서','그래픽','메모리','저장장치')):return asus_rec(str(x['ProductID']),strip(x['Name'])+' '+m[0]['Name'],m[0]['SpecList'],int(float(p['Mapping_Price'])),x['ProductURL'])
    return list(best.values())+pmap(one,[(x,P[i]) for i,x in rest.items() if P.get(i,{}).get('BuyCode')=='buy' and P[i].get('Mapping_Price')])
# ---------- 레이저
def razer():
    def one(sku):
        j=json.loads(get('https://api-p1.phoenix.razer.com/rest/v2/razerKr/products/'+sku) or '{}');p=j.get('discountedPrice') or j.get('price')
        if not p or j.get('stock',{}).get('stockLevelStatus')=='outOfStock':return
        d={c['parentCategoryName']:c['name'] for b in j['baseOptions'] for o in b['options'] if o['code']==sku for c in o['categories'] if 'parentCategoryName' in c};disp=d.get('디스플레이','');hz=re.search(r'(\d+)\s*Hz',disp);nm=j['name'].split(' - ')[0]
        return rec(id='RZ-'+sku,brand='레이저',name=nm+' '+sku,cpu_raw=d.get('프로세서',''),cpu=cpu(d.get('프로세서','')),gpu_raw=d.get('그래픽 카드',''),gpu=gpu(d.get('그래픽 카드','')),ram=cap(d.get('메모리')),ssd=cap(d.get('저장 공간')),inch=num(nm),panel='OLED' if 'OLED' in disp else 'LCD' if disp else '',hz=int(hz[1]) if hz else None,touch='',screen=disp,wh=None,kg=None,os='윈도우 11' if 'Windows' in d.get('OS','') else '미포함',price=int(p['value']),channel='레이저 공식몰',link='https://www.razer.com/kr-kr'+j['url'])
    return pmap(one,sorted(set(re.findall(r'RZ09-\w+-\w+',get('https://www.razer.com/kr-kr/shop/pc/gaming-laptops')))))
if __name__=='__main__':
    res={};
    with ThreadPoolExecutor(7) as ex:
        fs=[(n,h,ex.submit(f)) for n,h,f in(('HP','hp.com',hp),('LG','lge.co.kr',lg),('삼성','samsung.com',samsung),('애플','apple.com',apple),('델','dell.com',dell),('ASUS','asus.com',asus),('레이저','razer.com',razer))]
        for n,h,f in fs:
            try:res[n]=f.result()
            except Exception as e:print('오류',n,repr(e),file=sys.stderr);res[n]=[]
            res[n]+=unread(n,h,res[n])
    print({k:sum(not r.get('failed') for r in v) for k,v in res.items()});json.dump(sum(res.values(),[]),open(sys.argv[1],'w',encoding='utf-8'),ensure_ascii=False,indent=0)
