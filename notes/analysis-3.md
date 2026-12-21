# 문제 3 원인 분석 — 받으면 안 되는 픽업 예약

- 근거 자료: `docs/request-3.md` · `docs/rules-3.md`(RP1~RP6 · 제약 1~3 · E1~E9) · `notes/problems.md` 「요청 3」 · `harness/CONTRACT-3.md` 「문제 기록」 · `notes/keep-3.md`
- 분석 담당: 문제 3 서브에이전트(`analyze-cause` 절차). 담당은 파일을 쓰지 못해 보고를 메인 대화가 옮겨 적었다. `views.py:51,65-68`은 메인 대화가 직접 열어 다시 확인했다.
- 이 분석은 코드를 읽고 계산한 것이다. 화면은 돌리지 못했다(`check.py 3`은 테스트 파일이 없어 근거로 쓰지 못한다). 확인하지 못한 것은 「추측」이라고 적는다.
- 내가 본 것: 본점은 월요일 휴무인데 월요일 예약이 받아지고, 일요일은 「월요일 휴무」로 거절된다. 하루 한도 12개인 호두 깜빠뉴도 시각만 바꾸면 20개까지 받아졌다.

## 1. 코드 경로 (파일:줄)

1. 주소: `bakery/urls.py:5` `reservations/` → `reservations/urls.py:8` `new/` → `views.reservation_new`.
2. 화면 열기(GET): `reservations/views.py:23-27` — `daily_status()`만 부르고 판단하지 않는다(`status.py:3`).
3. 입력 해석: `views.py:30-39` — `pickup_date` · `pickup_time` · `quantity` · `store` · `product`.
4. 규칙 판단: `views.py:47-70` — 확인 순서가 안내 우선순위다.
   - 47: RP5 수량 · 49: RP4 날짜 범위
   - **51: RP1 휴무 요일** ← 원인 1 · 52: 휴무 안내 문구
   - 54-59: RP2 영업시간 · 60: RP3 2시간
   - 63-64: 한도(DailyCapacity 없으면 기본 20) · **65-68: 같은 날 예약 합계** ← 원인 2 · 69-70: RP6 안내
5. 저장과 알림: `views.py:78-84`(거절이면 72-75에서 먼저 돌려보내 아무것도 저장하지 않는다).
6. 「예약 현황」 표: `views.py:74,84` → `status.py:15-40`(저장된 예약을 서울 날짜 · 매장 · 상품별로 더하고 `over = total > limit`) → `templates/reservations/_status.html`.
7. 데이터: `seeding.py:13` 본점 `closed=0`(월요일) · `seeding.py:23` 본점 호두 깜빠뉴 한도 12. `models.py:14,18` 0=월 … 6=일, 라벨 `'월화수목금토일'[closed_weekday]` — 설정의 번호 체계는 `date.weekday()`와 같다.

## 2. 원인 후보와 세 결과 대조

- **원인 1 후보:** `views.py:51` `int(pickup_date.strftime("%w")) == setting.closed_weekday`. `%w`는 일=0 · 월=1, 설정은 월=0. 비교하는 두 수의 번호 체계가 다르다.
- **원인 2 후보:** `views.py:66` `Reservation.objects.filter(store=store, product=product, pickup_at=pickup_at)`. `pickup_at`은 날짜+시각이 완전히 같은 예약만 합친다. 같은 날 다른 시각 예약은 `already`에 들어가지 않는다.

표 1 — 입력과 코드 한 줄씩 따라가기(지금 = 2026-12-01(화) 14:00, 본점 08:00~20:00 · 월요일 휴무 `closed_weekday=0`, 호두 깜빠뉴 한도 12)

| 결과(내가 본 것) | 입력 | 47줄 | 49줄 | 51줄 | 이후 | 코드가 내는 결과 | 맞나 |
|---|---|---|---|---|---|---|---|
| ① 월요일인데 받아진다 | 12-07(월) 11:00, 2개 | 통과 | 통과 | `%w`="1" → 1 == 0 거짓 → 거절 안 함 | 54-59 11:00은 영업시간 안, 60 2시간 뒤 통과, 한도 0+2 ≤ 12 | 예약 완료 | 일치 |
| ② 일요일이 「월요일 휴무」 | 12-06(일) 11:00, 2개 | 통과 | 통과 | `%w`="0" → 0 == 0 참 → 52줄 `WEEKDAYS[0]`=「월」 | (51에서 걸려 끝) | 「선택한 날(월요일)은 본점 휴무일입니다.」 | 일치 |
| ③ 시각만 바꾸면 한도 초과 | 12-02(수) 11:00에 10개가 이미 있고 12:00에 10개 더(합 20개) | 통과 | 통과 | 12-02 `%w`="3" ≠ 0 → 통과 | 66줄 `pickup_at`=12-02 12:00과 같은 예약 0건 → already=0, 0+10 ≤ 12 | 예약 완료 | 일치 |

반대 경우도 코드가 재현 표와 같다: 12-02 12:00에 2개면 0+2 ≤ 12로 받는다(규칙대로 받아야 해서 버그가 가려진다).

표 2 — 버린 후보

| 후보 | 이유 |
|---|---|
| `closed_weekday` 데이터가 틀렸다 | `seeding.py:13`은 0=월, `models.py:18` 라벨도 「월요일 휴무」. 데이터 가설로는 ③이 나오지 않는다 → 버림 |
| 한도 값이 틀렸다(12가 아니다) | `seeding.py:23` 본점 호두 깜빠뉴 12. 데이터가 12여도 66줄이 시각이 다르면 0으로 세므로 ③이 나온다. 한도 값은 증상과 무관 → 버림 |
| 시간대(UTC/서울) 변환으로 하루가 어긋난다 | `settings.py:59,61` `Asia/Seoul` · `USE_TZ=True`, `views.py:42` `make_aware`. 51줄의 `pickup_date`는 서울 날짜 그대로라 변환이 개입하지 않는다 → ①② 설명 못 함 → 버림 |
| 52줄의 요일 글자 인덱스가 틀렸다 | `WEEKDAYS[setting.closed_weekday]`는 설정 번호(0=월)로 「월」을 정확히 읽는다. 틀린 것은 51줄의 비교 쪽이다 |

## 3. 두 증상은 한 원인인가 — 서로 다른 두 원인

| 가릴 것 | 증상 ①② (휴무 요일) | 증상 ③ (한도) |
|---|---|---|
| 코드 줄 | `views.py:51` | `views.py:65-68` |
| 입력 | 날짜(요일) | 날짜+시각 완전 일치 |
| 함수 | `reservation_new` | `reservation_new` (같은 함수) |
| 한쪽만 고치면 | 51줄만 고치면 월요일은 거절되고 일요일은 받아지지만, 한도는 그대로 시각만 바꾸면 20개 | 66줄만 고치면 한도는 그날 합계로 거절되지만 월요일 예약은 그대로 받아진다 |

**판정: 서로 다른 두 원인이다.** 같은 파일 · 같은 함수 안이지만 줄도 로직도 다르고(51줄은 요일 번호 체계, 66줄은 필터 조건), 한쪽 수정이 다른 쪽을 풀지 못한다. 수정은 같은 파일의 두 군데를 고친다.

## 4. 고칠 방법 두 가지 비교

| 항목 | 방법 A: `views.py`의 두 줄만 고친다 | 방법 B: 규칙 판단을 새 파일(`reservations/rules.py` 등)로 꺼내 정리한다 |
|---|---|---|
| 내용 | 51줄을 `pickup_date.weekday() == setting.closed_weekday`(0=월 체계)로. 66줄은 `pickup_at` 완전 일치를 「서울 기준 같은 날」 범위로 바꾼다(`pickup_at__date=pickup_date` 또는 그날 00:00 이상 · 다음날 00:00 미만) | 판단 로직을 함수로 옮기고 views가 호출 + A와 같은 수정 |
| 바꿀 파일 | `reservations/views.py` 1개 | `reservations/views.py` + 새 파일 → 2개 이상 |
| 화면 값이 그대로일 위험 | 낮다. 문구 · 순서 · 저장 코드는 건드리지 않는다 | 높다. 순서(제약 1)를 옮기다 바뀔 수 있다 |
| 제약 사항 | 제약 1(순서) · 2(저장) · 3(문구 · 숫자) 모두 지킨다 | 옮기는 과정에서 제약 1을 어길 위험(순서가 곧 우선순위) |
| 판정 | **추천** | 이번 요청 범위를 넘는다. 제외 |

방법 A 안의 선택지: 51줄은 `weekday()`가 가장 짧고 설정의 의미(0=월)와 같다. `(closed_weekday + 1) % 7`로 `%w`에 맞추는 방법도 있으나 더 읽기 어렵다. 66줄은 `__date`가 짧다. SQLite에서 `__date`가 서울 날짜로 나오는지는 돌려 보지 못했다(추측). 확실히 하려면 서울 00:00 ~ 다음날 00:00 범위로 거는 쪽이 `status.py:25`의 「서울 날짜 기준」과 같아 안전하다. 수정 단계에서 테스트로 확인한다.

## 5. 영향 범위와 검색 근거

바꿀 코드는 `reservations/views.py:reservation_new`의 두 줄(51 · 65-68)이다.

| 검색어 | 결과(파일:줄) | 뜻 |
|---|---|---|
| `reservation_new` | `reservations/urls.py:8` · `reservations/views.py:18` | 화면 하나(`/reservations/new/`)만 쓴다 |
| `closed_weekday` | `views.py:51,52` · `models.py:14,18` · `seeding.py:34` · `tests/flow.py:5,40` · `migrations/0001_initial.py:31` | 판정은 `views.py:51` 한 곳. 다른 곳은 읽기 라벨 · 데이터 |
| `daily_limit` / `DailyCapacity` / `RESERVATION_DEFAULT_DAILY_LIMIT` | `views.py:63-64,69-70` · `status.py:21,34` · `models.py:21-26` · `seeding.py` | 한도 판단은 `views.py` 한 곳. `status.py`는 표시용 |
| `pickup_at` | `views.py:42,60,66,78,82` · `status.py:23,25` · `models.py:36` · `done.html:8` | `status.py:25`는 서울 날짜로 묶는다 — 66줄의 새 기준(그날)과 같다 |
| `daily_status` | `views.py:13,26,38,74,84` · `status.py:15` | 표시만 한다. 수정 영향 없음 |
| `RESERVATION_` | `settings.py:72-76` · `views.py:47-64` · `status.py:34` | 숫자는 그대로 둔다(제약 3) |

- **수정 파일**: `reservations/views.py`
- **건드리지 않을 파일**: `reservations/status.py` · `reservations/models.py` · `reservations/seeding.py` · `reservations/migrations/0001_initial.py` · `templates/reservations/*` · `bakery/settings.py` · `bakery/urls.py` · `catalog/**` · 테스트 · `harness/**` · `docs/**`
- **함께 영향받는 화면**: 같은 `reservation_new`를 쓰는 `/reservations/new/`의 예약하기 결과(`done.html`)와 「예약 현황」 표(코드는 그대로지만 수정 뒤 한도 초과 행이 생기지 않는다)
- 51줄은 `elif` 체인의 한 칸이라 RP5 → RP4 → RP1 → RP2 → RP3 → RP6 순서는 그대로다. 단 RP2 · RP3 · RP6 테스트는 월 · 일요일 날짜를 피해 화~토로 잡아야 한다(`CONTRACT-3.md` 「지킬 기능」 머리말).

## 6. 지킬 기능 후보 (ID는 「지킬 기능」 표 → 「재현 테스트」 표 순서로 가정)

| 기능 ID | 기능 | `keep-3.md`에 있나 |
|---|---|---|
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) | **없음** → 추가 필요 |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) | 있음(예시) |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) | **없음** |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) | **없음** |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 (RP5) | **없음** |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) | **없음** — 66줄을 바꾸므로 ★ |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) | **없음** — 51줄이 RP4 뒤 RP2 앞 칸이므로 ★ |
| F-PICKUP-008 | 휴무 요일에는 거절하고 휴무가 아닌 요일에는 받는다 (C1) | 재현 테스트가 맡음 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) | 재현 테스트가 맡음 |
| (ID 없음) | 예약 현황 표: 날짜 · 매장 · 상품별 합계와 하루 한도, 한도 초과 표시 | **없음** · 「새 기능」 — 코드(`status.py`)는 안 바뀌지만 값이 달라질 수 있어 지킬지 사람이 정한다 |
| 별도 후보 | 거절하면 예약 · 알림 0건 저장(제약 2) | OK 기능 데이터셋에 넣을 수 있다 |

`keep-3.md`에 없는 영향 기능: OK · RP3 · RP4 · RP5 · RP6 · PRIO, 예약 현황 표. 정답 데이터셋 후보는 `docs/rules-3.md` 결정 테이블 E1 · E4 · E5 · E6 · E7 · E8 · E9로 규칙에서 계산한다.
