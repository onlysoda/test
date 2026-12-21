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

---

# 두 번째 리뷰 (requesting-code-review)

- 범위: `baseline-2` ~ `fixed-2`(커밋 `468ddfd` 하나). 첫 리뷰(위)를 읽지 않은 별도 담당이 직접 리뷰했다.
- 명세: `docs/request-2.md` · `docs/rules-2.md` · `harness/CONTRACT-2.md`(「문제 기록」 절 변경은 위반 아님)

**결론: 필수 수정 없음. 참고 3건.** 승인한 수정 파일 5개만 바꿨고, 다섯 화면이 `catalog/pricing.py` 한 곳을 거쳐 계산한다.

## 확인한 결과

| 구분 | 항목 | 결과 | 근거 |
|---|---|---|---|
| 범위 | 승인한 수정 파일 밖을 건드렸는가 | 아니오 | `git diff --name-status baseline-2 fixed-2`에서 `notes/` · `.claude/`를 빼면 `catalog/pricing.py`(A), `shop_views.py` · `templatetags/member.py` · `context_processors.py` · `header_extra.html`(M)뿐이다 |
| 범위 | 테스트 · harness · 제공 도구 · seed · `bakery/diagnostics.py` · `bakery/settings.py` | 그대로 | diff에 해당 경로 없음. 설정값 `settings.py:69`는 `{"basic": 0, "gold": 10}` 그대로(제약 3) |
| 요청 | 장바구니 · 주문이 설정을 읽지 않던 문제(P2 · P3) | 해결 | `shop_views.py:63`(장바구니) · `:82`(주문)가 `member_unit_price`를 쓴다. 상세 `:17`, 목록 필터 `member.py:17`도 같다. `ROUND_HALF_UP` · `*0.9`는 모두 지워졌다 |
| 요청 | 배너 할인율(P4) · 설정 한 곳을 바꾸면 다섯 화면이 따라간다 | 해결 | `context_processors.py:14`가 `discount_rate(tier)`를 넘기고 `header_extra.html:11`이 `{{ member_discount_rate }}%`로 쓴다. 설정 참조는 `pricing.py:11` 한 곳 |
| 제약 | 제약 1 · 2(설정 한 곳, 화면 코드에 숫자 · 끝자리 규칙 없음) | 지켰다 | `MEMBER_DISCOUNT_RATES`는 `pricing.py:11`과 `settings.py:69`뿐. `0.9` · `10%`는 앱 코드에 없고 끝자리 식은 `pricing.py:19` 한 벌 |
| 제약 | 제약 4(표시 형식 · 화면 구성) | 지켰다 | 템플릿 변경은 배너 한 줄뿐, `won` 필터와 화면 구성 그대로 |
| 일반화 | 테스트 값에 맞춘 분기 · 상수 | 없음 | `pricing.py`는 설정값 `rate`로만 계산한다 |
| 사용처 | `pricing.py` 호출처 전부 | 확인 | `context_processors.py:3,14` · `shop_views.py:7,17,63,82` · `templatetags/member.py:9,17`뿐. `reservations/`는 쓰지 않고 순환 import도 없다 |
| 기능 | 영향 범위 표의 기능(P1~P6) | 통과 | `[영향 범위] 바꿀 코드 6곳 → 영향을 받는 기능 9개 · 그중 테스트가 없는 기능 0개` · `[회귀 테스트] 6개 중 6개 통과` · `[재현 테스트] 3개 중 3개 통과` · `[그 밖의 테스트] test_2_ids.py — 9개 중 9개 통과` |
| 엣지 | 일반 등급 정가 | 맞다 | `basic: 0`이라 `pricing.py:17`에서 정가 그대로. 목록은 `show_member_price`로 칸을 숨긴다 |
| 엣지 | 세션 값 · 설정에 없는 등급 | 문제 없음 | `set_tier`가 `TIERS` 밖의 값을 막고 세션은 서명 쿠키다. 수정 전 목록 · 상세도 같았다(추측: 지금 경로로는 도달 불가) |

## 지적

필수 수정: 없음

| 구분 | 파일:줄 | 무엇이 문제인가 | 고칠 방법 |
|---|---|---|---|
| 참고 | `catalog/pricing.py:17-18` | 골드 할인율이 0이면 `if not rate`에서 정가를 그대로 돌려준다. 정가 2,995원이면 P2 식으로는 2,990원인데 2,995원이 나오고, 배너는 「골드 회원 0% 할인」이 된다. 일반 등급(P1)과 구분하는 규칙이 문서에 없고 현재 설정(10)에서는 드러나지 않는다. 첫 리뷰의 참고 1과 같은 지점이다 | 운영팀이 정할 일이다. 골드도 항상 10원 미만 버림이 맞으면 분기를 `tier == "basic"` 기준으로 바꾸고, 아니면 그대로 둔다 |
| 참고 | `catalog/pricing.py:19` | 정가가 10원 미만이면 회원가가 0원이 된다(5원 → 4원 → 0원). 규칙(10원 미만 버림)에는 맞다. 그런 상품이 있는지는 확인하지 못했다(추측: seed에는 없다) | 조치 불필요. 아주 싼 상품이 생기면 업무 규칙으로 정한다 |
| 참고 | `catalog/pricing.py:19` | 설정에 소수 할인율(예: 12.5)이 들어가면 단가가 float이 될 수 있다. 문서는 % 정수만 가정하고 현재 설정은 정수다 | 소수를 허용한다면 `int()`나 `Decimal`이 필요하다. 이번 요청 범위 밖 |

한계: 담당은 읽기와 `check.py 2` 한 번만 했다. 15% 덮어쓰기는 직접 돌리지 않고 G1 통과로 갈음했다.
