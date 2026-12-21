# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

- 근거 자료: `docs/request-2.md` · `docs/rules-2.md` · `notes/problems.md` 「요청 2」 · `harness/CONTRACT-2.md` 「문제 기록」 · `notes/keep-2.md`
- 분석 담당: 문제 2 서브에이전트(`analyze-cause` 절차). 담당은 파일을 쓰지 못해 보고를 메인 대화가 옮겨 적었다. 줄 번호 중 `shop_views.py:70,92` · `header_extra.html:11`은 메인 대화가 직접 열어 다시 확인했다.
- 내가 본 것: 호두 깜빠뉴가 상세에서는 3,910원인데 장바구니 단가는 3,920원이다.

## 1. 코드 경로 (요청 주소 → 뷰 → 템플릿)

`[디버그]` 줄의 뷰는 `catalog.shop_views`다.

| 화면 | 주소 | 뷰 / 필터 | 금액 계산 | 템플릿 출력 |
|---|---|---|---|---|
| 목록 | `/products/` (`catalog/urls.py:9`) | `catalog/views.py:product_list` → 템플릿 필터 `catalog/templatetags/member.py:14 member_price` | `member.py:16-18` 설정 `MEMBER_DISCOUNT_RATES[tier]`를 읽고 `price*(100-rate)//100`, `d - d%10` | `templates/catalog/product_list.html:22` |
| 상세 | `/products/<slug>/` (`urls.py:10`) | `catalog/shop_views.py:14 product_detail` | `shop_views.py:17-19` 설정을 읽고 같은 식 | `templates/catalog/product_detail.html:9` |
| 장바구니 | `/cart/` (`urls.py:12`) | `shop_views.py:59 cart_view` | **`shop_views.py:68-70`** `Decimal(product.price * 0.9).quantize(Decimal("1E1"), rounding=ROUND_HALF_UP)` — 설정을 안 읽고 0.9가 박혀 있고 10원 단위로 **반올림** | `templates/catalog/cart.html:13,15` |
| 주문 | `/order/` POST → `/order/<번호>/` (`urls.py:15-16`) | `shop_views.py:79 order_create` → `OrderLine.unit_price` 저장 → `order_complete` | **`shop_views.py:91-92`** `int(product.price * 0.9) // 10 * 10` — 설정을 안 읽고 **버림** | `templates/catalog/order_complete.html:12,14` |
| 헤더 배너 | 모든 화면(`templates/base.html:57` → include) | 컨텍스트 프로세서 `catalog/context_processors.py:6`(`bakery/settings.py:43` 등록)은 `member_tier`만 넘긴다 | 할인율 값 없음 | **`templates/partials/header_extra.html:11`** 문구 `골드 회원 10% 할인`이 박혀 있다 |

## 2. 후보와 계산 대조

입력값: 정가 4,350원(`catalog/seeding.py:35` 호두 깜빠뉴, `harness/problems/p2_member_price.py:3`), 설정 `bakery/settings.py:69` `{"basic": 0, "gold": 10}`.

- 후보 A(채택): 장바구니는 설정을 안 읽고 float 0.9를 곱해 10원 단위 반올림, 주문은 float 0.9를 곱해 10원 단위 버림, 목록 · 상세는 설정을 읽고 정수로 계산해 버림.
- 후보 B(버림): 장바구니가 `Decimal(float)`의 표현 오차 때문에 틀린다 → `4350*0.9`는 `3915.0`으로 오차가 없어 3,920이 나오지 않는다.
- 후보 C(버림): 장바구니와 주문 중 한 곳만 잘못됐다 → 두 곳 모두 설정을 읽지 않으므로 15% 측정에서 둘 다 따라가지 않는 것과 맞지 않는다.

| 측정 지점 | 코드에서 읽은 대로 손으로 계산 | 잰 값 (`CONTRACT-2.md` 재현) | 일치 |
|---|---|---|---|
| 상세 회원가 | 4,350×(100−10)//100 = 3,915 → 3,915−5 = **3,910** | 3,910원 | O |
| 목록 회원가 | `member.py:17-18` 같은 식 → **3,910** | 3,910원 | O |
| 장바구니 단가 | 4,350×0.9 = 3915.0 → 10원 단위 반올림 391.5 → 392 → **3,920** | 3,920원 | O |
| 장바구니 합계 | 3,920 × 2 = **7,840** | 7,840원 | O |
| 주문 단가 / 금액 | `int(3915.0)` = 3915 → 3915//10*10 = 3,910 → ×2 = **7,820** | 7,820원 | O |
| 배너 | 문자열 고정 | 「골드 회원 10% 할인」 | O |
| (15% 덮어쓰기) 목록 · 상세 | 4,350×85//100 = 3,697 → **3,690** | 따라감 | O |
| (15% 덮어쓰기) 장바구니 | 설정 미참조 → **3,920** | 따라가지 않음 | O |
| (15% 덮어쓰기) 주문 | 설정 미참조 → **3,910** | 따라가지 않음 | O |
| (15% 덮어쓰기) 배너 | 고정 문구 | 따라가지 않음 | O |

모든 측정 지점에서 계산값과 잰 값이 맞는다. 직접 실행한 것은 `4350*0.9 = 3915.0`, `ROUND_HALF_UP` 결과 3920, `int(p*0.9)//10*10` 결과 3910, 같은 식을 정수로 계산한 결과 3910이다.

**일반 원인**: 장바구니(`shop_views.py:70`)는 반올림이라 할인가의 일의 자리가 5 이상이면 규칙(버림)보다 10원 높게 나온다(예: 3,915 → 3,920). 일의 자리가 0~4면 우연히 같다. 5,000원 → 4,500원, 2,990원 → 2,690원은 세 방식 모두 같다.

## 3. 고칠 방법 두 가지 비교

| 구분 | 방법 ① 회원가 · 할인율 공용 함수 한 곳 신설(`catalog/pricing.py`) | 방법 ② 각 뷰에서 설정을 읽는 식으로 인라인 수정 |
|---|---|---|
| 바꿀 파일 | `catalog/pricing.py`(새 파일) · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html` (5개) | `catalog/shop_views.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html` (3개) |
| 화면 값이 그대로일 위험 | 목록 · 상세가 같은 함수를 쓰게 바뀌므로 식을 옮길 때 값이 달라지지 않는지 P2 테스트로 확인 필요 | 낮음 |
| 제약 2 · G2 | 설정 참조 1곳(함수 안)이라 만족 | 설정 참조가 여러 곳, 끝자리 식이 뷰에 4벌 → 제약 2(끝자리 규칙을 화면 코드에 직접 적지 않는다)와 G2(설정 참조 1곳)에 걸림 |
| 판단 | **채택** | 제외 |

①의 구성: 함수 `member_unit_price(price, tier)`(정수 식)와 `discount_rate(tier)`가 설정을 한 번만 읽는다. 목록 필터 · 상세 · 장바구니 · 주문이 이 함수를 부르고, 컨텍스트 프로세서가 할인율을 템플릿에 넘겨 배너가 `{{ … }}%`로 적는다. `0.9` · `10%` 리터럴이 0곳이 된다.

사람이 정할 것: 새 파일 `catalog/pricing.py`를 만들어도 되는지. 허용하지 않으면 `member.py`에 함수를 두고 `shop_views`가 import하는 4개 파일 변형이 가능하지만 뷰가 템플릿태그 모듈을 import하게 되어 어색하다(추측).

## 4. 할인율을 15%로 바꾸려면 지금 코드로 몇 곳을 고치나 — 4곳

검색: `.venv` 제외 `bakery · catalog · templates · reservations`의 `*.py` · `*.html`에서 `discount|DISCOUNT|0\.9|10%|할인|\*\s*90|(100 - rate)` 등.

| # | 곳 | 파일:줄 | 15%를 따르려면 |
|---|---|---|---|
| 1 | 운영 설정값 | `bakery/settings.py:69` `{"basic": 0, "gold": 10}` | 15로 바꾼다(운영팀이 바꾸는 값, 제약 3) |
| 2 | 장바구니 단가 계산 | `catalog/shop_views.py:70` `product.price * 0.9` (+ `ROUND_HALF_UP`) | 직접 고쳐야 한다 |
| 3 | 주문 단가 계산 | `catalog/shop_views.py:92` `product.price * 0.9` | 직접 고쳐야 한다 |
| 4 | 헤더 배너 문구 | `templates/partials/header_extra.html:11` `골드 회원 10% 할인` | 직접 고쳐야 한다 |

- 설정만 바꾸면 5화면 중 목록 · 상세 2곳만 따라가고 장바구니 · 주문 · 배너 3곳은 따르지 않는다(재현 표의 15% 측정과 일치).
- 설정을 따르는 곳: 목록 `member.py:16`, 상세 `shop_views.py:17`. 같은 식이 복사된 것이라 방법 ①에서 함수로 묶는다.
- 세지 않은 것: 주석의 옛 문구 `shop_views.py:69` · `:92`(동작과 무관, 계산 코드를 고칠 때 함께 정리됨), `catalog/tests/pricing_flow.py:9`의 docstring(고치지 않는 도구).
- 고친 뒤 목표: 설정 1곳만 바꾸면 되는 상태(`harness/problems/p2_member_price.py:106` 「15%로 바꿀 곳」 = 1).

## 5. 영향 범위 (쓰는 곳 검색)

검색어: `member_price`, `unit_price`, `line_total`, `member_tier`, `header_extra`, `context_processors`, `templatetags`, `shop_views`.

- `catalog/templatetags/member.py:member_price` → `templates/catalog/product_list.html:2,22`뿐이다.
- `catalog/shop_views.py:product_detail` → `catalog/urls.py:10`; 출력 `product_detail.html:9`.
- `shop_views.py:cart_view` → `urls.py:12`; `cart.html:13,15`.
- `shop_views.py:order_create` → `urls.py:15`; `OrderLine`(`catalog/models.py:105-106`) 저장 후 `order_complete`(`urls.py:16`) → `order_complete.html:12,14`.
- `catalog/context_processors.py:member` → `bakery/settings.py:43` 등록, 모든 템플릿 렌더에 적용. `member_tier` · `show_member_price` · `cart_count`를 쓰는 곳: `header_extra.html:6-11`, `product_list.html:14,22`, `product_detail.html:9`, `cart.html:5` 등.
- `templates/partials/header_extra.html` → `templates/base.html:57`에서 include. `base.html`을 상속하는 모든 화면(`templates/reservations/*` 포함)에 배너가 나온다.

정한 것:
- **수정 파일(방법 ①)**: `catalog/pricing.py`(새로 만듦) · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html`
- **건드리지 않을 파일**: `bakery/settings.py`(제약 3) · `catalog/models.py` · `catalog/views.py` · `catalog/urls.py` · `templates/catalog/*.html` · `templates/base.html` · `catalog/tests/*` · `harness/` · `catalog/seeding.py` · `bakery/diagnostics.py` · `reservations/` 전체(문제 3)
- **함께 영향받는 화면**: 상품 목록 · 상세 · 장바구니 · 주문 완료, 그리고 헤더 배너를 보여 주는 모든 화면(홈 · 예약 화면 포함)
- `header_extra.html` · `context_processors.py`는 공용 파일이다. 바뀌면 테스트를 전부 돌린다(`notes/FEATURE_MAP.md` 「공용 코드」).

## 6. 지킬 기능 후보와 `notes/keep-2.md`에 없는 기능

`notes/keep-2.md`에는 F-PRICING-001(P1 일반 등급 정가)만 있다. 영향을 받는데 체크리스트에 **없는** 기능:
1. 장바구니의 단가 · 줄 금액 · 합계(P2 · P3 — 골드와 일반 두 등급)
2. 주문 완료의 단가 · 금액(P2 · P3)과 주문 저장 · 장바구니 비움(새 기능)
3. 목록 회원가 칸(P2)과 상세 회원가(P2) — 같은 함수를 쓰게 바뀌므로 값이 안 변해야 한다. 경계 데이터: 4,350 → 3,910(버릴 끝자리 있음), 5,000 → 4,500(없음), 2,990 → 2,690
4. 헤더 배너가 골드일 때만 보이고 일반에는 없다(P4). 배너는 모든 화면(예약 화면 포함)에 나온다(새 기능)
5. 설정을 15%로 덮어썼을 때 5화면이 따라간다(G1)와 설정 참조 1곳 · 하드코딩 0곳(G2)

## 7. 하지 않은 것 · 추측

- 앱 코드 · 테스트 · 업무 문서 · 검증 도구는 고치지 않았다. 검사 명령(`check.py`)은 돌리지 않았고 계산 확인용 파이썬 한 줄만 썼다.
- 문제 3 파일은 읽지 않았다. 충돌 점검은 두 보고를 맞춘 뒤 메인 대화가 했다.
