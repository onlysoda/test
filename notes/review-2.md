# 문제 2 코드 리뷰 (review-diff)

- 리뷰 방식: `review-diff` 스킬(대화를 모르는 눈으로 `git diff baseline-2` · 파일 직접 읽기 · 검사 재실행). 고친 쪽 설명은 믿지 않고 확인하게 했다.
- 기준: `harness/CONTRACT-2.md` 「원인 분석 추천안」 · 「영향 범위」, `docs/rules-2.md`(제약 사항), `docs/request-2.md`(완료 조건)

**결론: 필수 수정 없음. 참고 2건.**

## 확인한 결과

| 구분 | 항목 | 결과 | 근거 |
|---|---|---|---|
| 범위 | 바뀐 앱 파일이 승인한 「수정 파일」 안에 있는가 | 통과 | `git status`: `catalog/context_processors.py` · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `templates/partials/header_extra.html` · 새 파일 `catalog/pricing.py` = 승인 목록 5개와 같다. `notes/FEATURE_MAP.md`는 참여자 변경이라 판단에서 뺐다 |
| 범위 | 테스트 · 검증 도구 · 제공 테스트 도구 · seed · 디버그 바 · 업무 문서 · `settings.py`가 그대로인가 | 통과 | 위 `git status` 목록에 없다 |
| 범위 | 수정 파일 안에서 원인과 관계없는 코드를 고쳤는가 | 없음 | diff의 모든 줄이 회원가 계산 · 할인율 읽기 · 배너 문구 중 하나다. 안 쓰게 된 `Decimal` · `ROUND_HALF_UP` · `settings` import만 지웠다 |
| 제약 | 제약 1 · 2: 할인율은 설정 한 곳에서 읽고, 화면 코드에 숫자와 끝자리 식을 적지 않는다 | 통과 | `catalog` · `templates`에서 `0.9` · `10%` · `MEMBER_DISCOUNT_RATES`를 찾으면 `catalog/pricing.py`만 나온다. 설정 참조는 `pricing.py:11` 한 곳이다 |
| 제약 | 제약 3 · 4: 설정값과 금액 표시 형식은 그대로다 | 통과 | `settings.py`는 그대로, 템플릿은 `header_extra.html` 한 줄만 바뀌었다 |
| 기능 | 「영향 범위」 표의 기능 | 통과 | `[영향 범위] 바꿀 코드 6곳 → 영향을 받는 기능 9개 · 그중 테스트가 없는 기능 0개` · `[회귀 테스트] 6개 중 6개 통과` |
| 기능 | 테스트가 못 보는 영향 | 없음 | `member_unit_price` · `member_price` 필터를 쓰는 곳은 목록(`product_list.html:22`) · 상세 · 장바구니 · 주문뿐이고 모두 표와 테스트가 있다. `member_discount_rate`를 쓰는 곳은 배너뿐이다 |
| 요청 | 완료 조건 1: 모든 화면의 금액이 P1~P4대로 같다 | 충족 | `[재현 테스트] 3개 중 3개 통과`. C1 통과, 장바구니의 `ROUND_HALF_UP` 반올림은 사라졌다(`shop_views.py:63`) |
| 요청 | 완료 조건 2: 설정 한 곳만 바꾸면 다섯 화면이 따라간다 | 충족 | G1 · G2 통과. 목록 · 상세 · 장바구니 · 주문은 `member_unit_price`(`pricing.py:15`), 배너는 `discount_rate`(`pricing.py:10`)를 쓴다 |
| 요청 | 값에 맞춘 분기나 상수가 없는가 | 없음 | `pricing.py`는 어떤 가격 · 할인율에도 맞는 일반 식이다 |
| 검사 | `check.py 2` 재실행 | 요약 줄 그대로 | `[회귀 테스트] 6개 중 6개 통과` · `[재현 테스트] 3개 중 3개 통과` · `[그 밖의 테스트] test_2_ids.py — 9개 중 9개 통과` |
| 검사 | `[범위]` 줄 | 리뷰어는 재현 못 함 | `--label after`를 돌리지 않았다. 메인 대화의 출력: `[범위] 통과 — baseline-2 뒤 수정 파일 5개 중 5개 바뀜 · 범위 밖 0개 · 테스트와 검증 도구 그대로`. 리뷰어가 본 `git status`와 일치한다 |

## 지적

필수 수정: 없음

| 구분 | 파일:줄 | 무엇이 문제인가 | 고칠 방법 |
|---|---|---|---|
| 참고 | `catalog/pricing.py:15-18` | 할인율이 0이면 정가를 그대로 돌려준다. 예전 목록 · 상세 식은 일반 등급에도 10원 미만 버림을 적용했다. 일반 등급의 회원가 칸은 화면에 없어 눈에 보이는 변화는 없고, P1(일반 등급은 정가)에는 더 맞다 | 조치 불필요. 설정에 0%인 등급이 생기면 이 동작이 달라진다는 점만 알아 둔다 |
| 참고 | `catalog/shop_views.py:63,82` | 장바구니 · 주문이 세션의 등급을 바로 읽어, 설정에 없는 등급이면 `KeyError`가 난다. 예전에는 `tier == "gold"` 비교라 정가로 처리됐다. 리뷰어는 등급 저장 검사 줄을 읽지 못했다(추측) | **메인 대화가 확인함**: 등급은 `set_tier`의 `if tier in TIERS:`(`shop_views.py` 약 30줄)를 거쳐서만 세션에 저장되므로 정상 사용에서는 설정에 없는 값이 들어오지 않는다. 조치 불필요 |
