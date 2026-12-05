# LCC 특가 알리미 (폰용)

인천 출발 직항 LCC 편도 최저가를 하루 한 번 자동으로 가져와 보여주고, 목표가 이하가 나오면 텔레그램으로 알려줘요.

## 파일 설명
- `index.html`, `manifest.webmanifest`, `*.png` : 폰에서 보는 화면 (홈 화면에 추가 가능)
- `config.json` : 노선, 목표가, 항공사, 조회할 날짜 (여기만 고치면 돼요)
- `collector.py` : 가격을 가져오는 프로그램
- `.github/workflows/update.yml` : 자동 실행 설정 (기본: 매일 한국시간 09:00)
- `data.json` : 자동 실행 후 생기는 가격 데이터 (직접 만들 필요 없어요)

## GitHub 설정 순서 (계정이 열린 뒤)
1. 새 저장소(Repository)를 만들고 공개(Public)로 설정해요.
2. 이 폴더의 파일을 전부 저장소에 올려요. `.github` 폴더도 꼭 포함해요.
3. Settings > Secrets and variables > Actions > New repository secret 에서 `IGNAV_KEY` 를 만들고 Ignav 키를 넣어요.
4. (선택) 텔레그램 알림: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` 도 같은 방식으로 넣어요.
5. Settings > Pages 에서 Source 를 "Deploy from a branch", Branch 를 main / (root) 로 저장해요.
6. Actions 탭 > 가격 업데이트 > Run workflow 로 한 번 수동 실행해요. 끝나면 data.json 이 생겨요.
7. Pages 주소를 아이폰 사파리에서 열고 공유 버튼 > 홈 화면에 추가를 눌러요.

## 비용
노선 5개 x 날짜 8개 = 실행 1회당 API 호출 40번. 하루 한 번이면 한 달 약 1,200번이에요.
Ignav 무료 1,000번이 지나면 1,000번당 약 $2 (한 달 약 $2.4). 노선이나 날짜를 줄이면 비용도 줄어요.
