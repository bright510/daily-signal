# 매일 자산 시그널

DBC 카나리아 · TIP 1·3·6·12개월 모멘텀 · 비트코인 목표가(7,300만 원)를 한 화면에서 보는 공개 대시보드입니다.
휴대폰에서 열면 홈 화면에 앱처럼 설치(PWA)할 수 있습니다.

- 사이트: <https://bright510.github.io/daily-signal/>
- 시세 데이터: <https://bright510.github.io/daily-signal/data.json>

## 구성

| 파일 | 역할 |
| --- | --- |
| `index.html` | 대시보드 화면 (다크 모드 자동, PWA 설치 버튼) |
| `data.json` | 최신 시세 — 매일 자동 갱신되는 유일한 데이터 파일 |
| `manifest.webmanifest` | PWA 매니페스트(이름·아이콘·standalone 표시) |
| `sw.js` | 서비스 워커(셸 캐시, `data.json`은 네트워크 우선) |
| `icon-192.png`, `icon-512.png`, `icon-maskable-512.png` | 앱 아이콘 |
| `scripts/update_data.py` | Yahoo Finance(DBC·TIP) + 업비트(KRW-BTC) 조회 후 `data.json` 작성 |
| `.github/workflows/update-data.yml` | 매일 UTC 22:35(한국 07:35) + 수동 실행 자동 커밋 |

## 시세 갱신

- 페이지는 열릴 때 `./data.json`을 읽어 렌더링하고, 실패하면 내장 기본값을 씁니다.
- 비트코인은 열 때마다 업비트 공개 API(`api.upbit.com`)를 한 번 더 조회해 실시간 값을 보여 줍니다(실패 시 `data.json` 값 유지).
- GitHub Actions가 매일 한국시간 07:35경 `data.json`을 갱신해 커밋합니다. 저장소 Actions 탭에서 **Run workflow**로 직접 실행할 수 있습니다.
  - 참고: GitHub는 60일 동안 저장소 활동이 없으면 예약 실행을 자동으로 꺼 둡니다. 그때는 Actions 탭에서 다시 켜 주세요.

## 판정 기준

- **DBC 카나리아**: DBC 1년 상승률이 +15% 이하이면 "투자 재개", 초과면 "현금 대피".
- **TIP 모멘텀**: 1·3·6개월 등락률이 모두 플러스면 충족.
- **비트코인**: 7,300만 원 도달 여부.

## 면책

정보 제공용이며 투자 권유가 아닙니다. 시세는 지연·오류가 있을 수 있고, 투자 판단과 책임은 본인에게 있습니다.
