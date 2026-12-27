# 노트북 가성비 순위

HP, LG, 삼성, 애플, 델, ASUS, 레이저 공식몰에서 지금 살 수 있는 노트북을 PassMark 점수와 가격으로 비교하는 사이트입니다.
GitHub Actions가 6시간마다 상품을 다시 모으고 GitHub Pages에 올립니다. 서버도 API 키도 필요 없습니다.

## 처음 한 번 할 일

1. 저장소의 **Settings → Pages → Build and deployment → Source**를 **GitHub Actions**로 바꿉니다.
   무료 계정은 공개 저장소에서만 Pages를 쓸 수 있습니다.
2. **Actions → 노트북 자료 갱신 → Run workflow**를 한 번 누릅니다.

끝나면 `https://<계정>.github.io/<저장소>/`에서 열립니다.

## 동작 방식

| 파일 | 하는 일 |
|---|---|
| `scripts/collect.py` | 공식몰 일곱 곳에서 재고 있는 노트북의 가격과 사양을 모음 |
| `scripts/build.py` | 점수와 순위를 계산해 `site/data/laptops.json`을 만듦 |
| `data/passmark.json` | 부품별 PassMark CPU Mark, G3D Mark. `gpu_est`는 맥 그래픽 추정 점수 |
| `data/seen.json` | 상품별 등록일. 처음 보는 상품은 7일 동안 신상품으로 표시 |
| `site/` | 화면 |

- 매장 한 곳이 실패하거나 상품이 갑자기 절반 밑으로 줄면 그 매장은 직전 자료를 최대 7일 유지합니다.
- 일부 페이지만 막히면 이번에 확인하지 못한 상품만 직전 자료를 상품별로 최대 7일 유지합니다. 품절이나 삭제가 확인된 상품은 바로 뺍니다.
- 델은 자주 막혀서 1초 간격으로 하나씩 요청합니다.
- 한 매장에서 요청이 다섯 번 막히면 그 매장은 더 요청하지 않고 넘어갑니다.
- 하루 넘게 수집되지 않은 매장이나 사흘 넘게 확인하지 못한 상품이 있으면 실행이 실패로 끝나 GitHub이 메일로 알립니다.

## 새 부품 점수 넣기

새 상품은 자동으로 목록에 올라오지만, 처음 보는 CPU나 그래픽을 쓴 상품은 점수가 없어 순위가 비어 있습니다.
PassMark는 자동 수집을 막고 있어서 점수는 직접 넣어야 합니다. 필요한 부품 이름은 Actions 실행 결과의 "점수를 추가할 부품"에 나옵니다.
[CPU](https://www.cpubenchmark.net/)와 [그래픽](https://www.videocardbenchmark.net/) 점수를 찾아 `data/passmark.json`에 한 줄 추가하고 `checked` 날짜를 고치면 바로 다시 계산됩니다.

PassMark에는 맥 그래픽 점수가 없습니다. 새 맥 칩은 [Notebookcheck](https://www.notebookcheck.net/Mobile-Graphics-Cards-Benchmark-List.844.0.html)의
3DMark Steel Nomad Light 점수를 `22 × 점수^0.713`으로 바꿔 `gpu_est`에 넣습니다. 노트북 그래픽 16종의 두 점수를 맞춘 식이고(R² 0.97),
하나씩 빼고 예측했을 때 평균 오차는 11%, 최대 21%입니다. 새 맥의 무게와 배터리는 `scripts/collect.py`의 `MAC`에 넣습니다.

## 계산

성능 = CPU 비중 × CPU Mark / 20,000 + 그래픽 비중 × G3D Mark / 5,000 + 램 비중 × 램 계수 + SSD 비중 × SSD 계수

| 비중(%) | CPU | 그래픽 | 램 | SSD | 쓰는 탭 |
|---|---|---|---|---|---|
| 기본 | 50 | 25 | 15 | 10 | 전체, 200만 원 이하, 맥북, 신상품 |
| 사무·학업 | 40 | 5 | 35 | 20 | 사무·학업, 들고 다니기 |
| 게임 | 25 | 60 | 10 | 5 | 게임 |
| 영상 편집 | 35 | 35 | 20 | 10 | 영상 편집 |

램 16GB와 SSD 512GB의 계수가 1입니다. 가성비는 성능을 가격으로 나눠 1위를 100%로 놓은 값입니다.
비중은 임의로 정한 값이며 `scripts/build.py`의 `WEIGHTS`에서 바꿀 수 있습니다. 탭이 쓰는 비중은 `site/app.js`의 `VIEWS`에 있습니다.

## 내 컴퓨터에서 실행

```bash
python3 scripts/collect.py products.json && python3 scripts/build.py products.json
```

```bash
python3 -m http.server -d site
```

글꼴: [Inter](https://rsms.me/inter/) (SIL Open Font License, `site/inter-LICENSE.txt`)
