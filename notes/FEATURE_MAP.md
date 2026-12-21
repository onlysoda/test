# 기능 · 코드 · 테스트 매핑 (FEATURE_MAP)

- 읽는 법: 한 행 = 기능 하나. 왼쪽에서 오른쪽으로 「기능 → 그 기능이 지나는 코드 → 그 기능을 지키는 테스트」를 읽는다.
- 선별 규칙: 파일을 고치면 그 파일이 나오는 행의 테스트만 먼저 돌린다. 고친 파일이 이 표에 없거나 「공용 코드」면 전부 돌린다. 끝에는 늘 `check.py all`. (`CLAUDE.md` 「공통 규칙」)
- ID 규칙: `CLAUDE.md` 「이름 규칙」의 고유 ID. 기능 `F-{DOMAIN}-{NNN}`, 테스트 `T-{DOMAIN}-{NNN}-{TYPE}-{NNN}`. 테스트 ID → 테스트 함수 이름으로 적는다.
- 쓰는 사람: 담당은 직접 쓰지 않는다. 담당의 보고를 받아 메인 대화가 적는다. 수정이 생길 때마다 이 표를 고쳐 유지한다.
- 검사: `catalog/tests/test_2_ids.py` · `reservations/tests/test_3_ids.py`가 이 표의 `| F-…` 행을 읽어 ID 형식 · 중복 · 어긋남을 본다. 행의 칸 구분은 `|`이므로 칸 안에는 `|`를 쓰지 않는다.
- 문제 1의 테스트는 베이스라인 뒤라 주석에 ID가 없다. 검사는 함수 이름이 같은지만 본다.

## 공용 코드

아래 파일은 모든 화면이 실행한다. 바뀌면 영향 범위가 전체이므로 테스트를 전부 돌린다. (코드 칸에는 `(공용)`으로 표시한다.)

- `templates/base.html` · `templates/partials/header_extra.html` · `templates/partials/nav_extra.html`
- `catalog/context_processors.py` · `bakery/settings.py` · `bakery/urls.py` · `bakery/diagnostics.py`
- `catalog/models.py` (Product · Store · Category를 목록 · 상세 · 장바구니 · 주문 · 예약이 모두 쓴다)

## 문제 1 — 상품 목록 (`catalog/tests/test_1_features.py` · `test_1_problem.py`)

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | catalog/views.py:product_list · templates/catalog/product_list.html:17 | T-CATALOG-001-FUNC-001 → test_r1_only_active_products_listed | R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | catalog/views.py:product_list · templates/catalog/product_list.html:17 | T-CATALOG-002-FUNC-001 → test_r2_category_order_then_name_order | R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | catalog/models.py:Product.ingredient_names (공용) · templates/catalog/product_list.html:23 | T-CATALOG-003-FUNC-001 → test_r3_ingredient_limit_boundary · T-CATALOG-003-FUNC-002 → test_r3_ingredients_sorted_and_more_count | R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | catalog/models.py:Product.stock_total (공용) · templates/catalog/product_list.html:24 | T-CATALOG-004-FUNC-001 → test_r4_sums_open_stores_only · T-CATALOG-004-FUNC-002 → test_r4_closed_store_only_is_soldout · T-CATALOG-004-FUNC-003 → test_r4_soldout_boundary | R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | catalog/models.py:Product.rating_summary (공용) · templates/catalog/product_list.html:27 | T-CATALOG-005-FUNC-001 → test_r5_hidden_excluded_and_half_up_rounding · T-CATALOG-005-FUNC-002 → test_r5_rounding_down_side · T-CATALOG-005-FUNC-003 → test_r5_no_visible_reviews · T-CATALOG-005-FUNC-004 → test_r5_single_review_shows_one_decimal | R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | templates/catalog/product_list.html:19 | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail | R6 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | catalog/views.py:product_list · catalog/models.py:Product.stock_total · Product.rating_summary (공용) | T-CATALOG-007-FUNC-001 → test_r7_stock_change_visible_on_next_request · T-CATALOG-007-FUNC-002 → test_r7_review_change_visible_on_next_request | R7 |
| F-CATALOG-008 | 상품 상세의 별점도 목록과 같게 보인다 | catalog/models.py:Product.rating_summary (공용) · templates/catalog/product_detail.html:21 | T-CATALOG-008-FUNC-001 → test_r8_detail_rating_matches_list | R8 |
| F-CATALOG-009 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | catalog/views.py:product_list · catalog/models.py:Product.ingredient_names · Product.stock_total · Product.rating_summary (공용) · templates/catalog/product_list.html:19 | T-CATALOG-009-REG-001 → test_g1_query_count_does_not_grow_with_products | G1 |

## 문제 2 — 골드 회원 금액 (담당 보고 뒤 메인 대화가 적는다)

2단계(원인 분석) 초안이다. ID 순서는 검증 기준 「지킬 기능」 표 → 「재현 테스트」 표 순서(P1~P4 → C1 · G1 · G2)로 가정했다. 테스트 칸은 3단계에 채운다. 수정(방법 ①)으로 `catalog/pricing.py`가 생기면 코드 칸에 `catalog/pricing.py:<함수>`를 더한다.

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | catalog/pricing.py:member_unit_price · catalog/templatetags/member.py:member_price · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · templates/catalog/product_list.html:22 | T-PRICING-001-FUNC-001 → test_p1_basic_sees_list_price_everywhere | P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | catalog/pricing.py:member_unit_price · catalog/templatetags/member.py:member_price · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · templates/catalog/product_list.html:22 · templates/catalog/product_detail.html:9 | T-PRICING-002-FUNC-001 → test_p2_gold_price_drops_under_ten | P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | catalog/pricing.py:member_unit_price · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · templates/catalog/cart.html:13 · templates/catalog/order_complete.html:12 | T-PRICING-003-FUNC-001 → test_p3_order_amount_is_line_amounts_summed · T-PRICING-003-FUNC-002 → test_p3_cart_line_and_total_follow_quantity | P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | catalog/pricing.py:discount_rate · catalog/context_processors.py:member (공용) · templates/partials/header_extra.html (공용) | T-PRICING-004-FUNC-001 → test_p4_banner_shows_applied_rate | P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | catalog/pricing.py:member_unit_price · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create | T-PRICING-005-REG-001 → test_c1_cart_unit_matches_detail_price | C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | catalog/pricing.py:member_unit_price · catalog/pricing.py:discount_rate · catalog/templatetags/member.py:member_price · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · catalog/context_processors.py:member (공용) · templates/partials/header_extra.html (공용) | T-PRICING-006-REG-001 → test_g1_all_five_screens_follow_rate_setting | G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | catalog/pricing.py · catalog/shop_views.py · catalog/templatetags/member.py · catalog/context_processors.py (공용) · templates/partials/header_extra.html (공용) | T-PRICING-007-REG-001 → test_g2_rate_read_from_one_setting_without_literals | G2 |
| F-PRICING-008 | 주문하면 주문 1건이 저장되고 장바구니가 비워진다 | catalog/pricing.py:member_unit_price · catalog/shop_views.py:order_create · catalog/models.py:Order · catalog/models.py:OrderLine · catalog/shop_views.py:cart_view | T-PRICING-008-INT-001 → test_p5_order_saves_one_order_and_empties_cart | P5 |
| F-PRICING-009 | 헤더 배너가 모든 화면에 나온다 | templates/base.html:57 (공용) · templates/partials/header_extra.html (공용) · catalog/context_processors.py:member (공용) | T-PRICING-009-FUNC-001 → test_p6_banner_on_every_screen | P6 |

## 문제 3 — 픽업 예약 (담당 보고 뒤 메인 대화가 적는다)

2단계(원인 분석) 초안이다. ID 순서는 검증 기준 「지킬 기능」 표(OK · RP2 · RP3 · RP4 · RP5 · RP6 · PRIO) → 「재현 테스트」 표(C1 · C2)로 가정했다(`notes/keep-3.md` 예시의 F-PICKUP-002 = RP2와 맞는다). 줄 번호는 지금 코드 기준이다. 테스트 칸은 3단계에 채운다.

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | reservations/views.py:reservation_new(78-84) · reservations/models.py:Reservation · reservations/models.py:Notification · templates/reservations/done.html | T-PICKUP-001-FUNC-001 → test_ok_accepted_reservation_saves_one_reservation_and_one_notification · T-PICKUP-001-FUNC-002 → test_ok_rejected_reservation_saves_nothing | OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | reservations/views.py:reservation_new(54-59) | T-PICKUP-002-FUNC-001 → test_rp2_pickup_time_within_business_hours_until_30_minutes_before_closing | RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | reservations/views.py:reservation_new(60-61) | T-PICKUP-003-FUNC-001 → test_rp3_pickup_starts_two_hours_from_now | RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | reservations/views.py:reservation_new(49-50) | T-PICKUP-004-FUNC-001 → test_rp4_pickup_date_within_seven_days | RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | reservations/views.py:reservation_new(47-48) | T-PICKUP-005-FUNC-001 → test_rp5_quantity_one_to_ten | RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | reservations/views.py:reservation_new(63-70) · reservations/models.py:DailyCapacity | T-PICKUP-006-FUNC-001 → test_rp6_over_daily_limit_rejected_with_remaining_quantity | RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | reservations/views.py:reservation_new(47-70) | T-PICKUP-007-FUNC-001 → test_prio_only_highest_priority_message_shown | PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고 휴무가 아닌 요일에는 받는다 | reservations/views.py:reservation_new(51-52) · reservations/models.py:PickupSetting | T-PICKUP-008-REG-001 → test_c1_closed_weekday_rejected_and_other_days_accepted | C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | reservations/views.py:reservation_new(65-70) | T-PICKUP-009-REG-001 → test_c2_daily_limit_counts_all_times_of_the_day | C2 |
| F-PICKUP-010 | 「예약 현황」 표는 예약한 날짜 · 매장 · 상품별 합계와 하루 한도를 보여 준다 | reservations/status.py:daily_status · templates/reservations/_status.html · reservations/views.py:reservation_new(74,84 — 표 데이터 전달) | T-PICKUP-010-INT-001 → test_st_status_table_shows_reserved_totals_and_limit | ST |
