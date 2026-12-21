# 문제 1 원인 분석 — 상품 목록이 상품 수에 비례해 느려진다

이번에는 코드를 고치지 않았다. 근거는 직접 연 코드(파일:줄)와 `harness/results/1/measure-repro.json`이다.

## 1. 왜 느린가

### 코드를 따라간 순서 (주소 → 뷰 → 템플릿 → 모델)

| 단계 | 위치 | 하는 일 |
|---|---|---|
| 주소 | `catalog/urls.py:10` | `products/` → `views.product_list` (`bakery/urls.py:5`가 루트에 `catalog.urls`를 붙인다) |
| 뷰 | `catalog/views.py:26-40` | `Product.objects.filter(is_active=True).order_by("category__display_order", "name")`만 만들고, `select_related` · `prefetch_related`가 없다. `?category=`가 있으면 `get_object_or_404`로 종류 1번 조회 |
| 뷰 | `catalog/views.py:9-13` `category_nav()` | 종류별 판매 중 상품 수를 집계하는 쿼리 1번(상품 수와 무관) |
| 템플릿 | `templates/catalog/product_list.html:5` | `{{ products|length }}`가 목록을 한 번 읽어 와 결과를 캐시한다(이후 `for`는 같은 결과를 쓴다) |
| 템플릿(상품 한 줄) | `product_list.html:19` | `product.category.name` → 종류를 상품마다 다시 조회 (쿼리 1) |
| 템플릿 | `product_list.html:23` | `product.ingredient_names` → `models.py:52-58`이 `self.ingredients.order_by("name")`로 재료를 조회 (쿼리 1) |
| 템플릿 | `product_list.html:24` | `product.stock_total` → `models.py:60-64`이 `self.stocks.filter(store__is_open=True).aggregate(...)` (쿼리 1) |
| 템플릿 | `product_list.html:27` | `product.rating_summary`를 **두 번** 부른다(`{% if ... == '리뷰 없음' %}`과 본문 출력). `models.py:66-73`이 `self.reviews.filter(is_hidden=False).aggregate(...)`를 매번 실행 (쿼리 2) |

### 계산한 쿼리 수 = 측정한 쿼리 수

- 상품 1개당 쿼리 = 종류 1 + 재료 1 + 재고 1 + 별점 2 = **5개**.
- 고정 쿼리 = 상품 목록 1 + 종류 필터 `category_nav` 1 = **2개**, `?category=`가 있으면 종류 조회가 1개 더 붙어 **3개**. 세션은 서명 쿠키(`bakery/settings.py:31`)라 쿼리가 없다.

| 화면 | 상품 수 | 계산: 5 × 상품 + 고정 | 계산값 | 측정값(`measure-repro.json`) | 맞나 |
|---|---|---|---|---|---|
| `?category=cake` | 20 | 5×20 + 3 | 103 | 103 | 맞음 |
| `?category=bread` | 120 | 5×120 + 3 | 603 | 603 | 맞음 |
| `/products/` | 600 | 5×600 + 2 | 3,002 | 3,002 | 맞음 |

세 화면 모두 정확히 일치하므로, 원인은 **상품마다 모델 속성이 쿼리를 따로 날리는 N+1**이다. 속성(`ingredient_names` · `stock_total` · `rating_summary`)이 `self.xxx.filter(...)`처럼 매번 DB를 직접 부르므로, 뷰에서 `prefetch_related`로 미리 읽어 두어도 쓰이지 않는다. 그래서 뷰만 고쳐서는 안 풀린다.

## 2. 어떻게 고칠까 — 두 방법 비교

| | 방법 A (추천): 속성이 미리 읽어 둔 값을 쓰게 한다 | 방법 B: 뷰에서 집계해 템플릿이 그 값을 읽는다 |
|---|---|---|
| 하는 일 | `views.py`: `select_related("category")` + `prefetch_related`(재료, 재고+매장, 리뷰). `models.py`: 세 속성이 `.filter()` 대신 `.all()`로 가져온 목록을 파이썬에서 거른다 | `views.py`: 재고 합계와 리뷰 합계·개수를 `annotate`(조건부 `Sum`/`Count`)로 계산하고 재료는 `Prefetch`. `product_list.html`: 속성 대신 annotate 값을 읽는다. 별점 문구 만드는 코드가 뷰나 모델에 하나 더 필요 |
| 바꾸는 파일 | **2개**: `catalog/models.py` · `catalog/views.py` | **3개**: `catalog/views.py` · `templates/catalog/product_list.html` · `catalog/models.py`(별점 반올림 코드를 공유하려면) |
| 쿼리 수(예상) | 상품 수와 무관하게 약 6~7개(상품 1 · 재료 1 · 재고+매장 1~2 · 리뷰 1 · 종류 필터 1 · 종류 선택 시 +1). 재현 테스트의 8개 이하 기준 안 | 상품 수와 무관하게 약 4~5개 |
| 화면 값 위험 | 규칙 로직(R3 3개까지 · R4 영업 매장만 · R5 숨김 제외·반올림)이 그대로 한 곳에 있다. 상품 상세의 리뷰 별점도 같은 속성을 쓰므로 한 곳을 고치면 둘 다 같은 규칙이다 | 별점 반올림(R5: 4.25 → 4.3, 파이썬 `round`는 4.2)을 SQL이 아니라 새로 짜야 해서 규칙이 두 곳에 갈라진다 |
| 제약 | 제약 1(한 화면에 모두) · 제약 2(저장해 두지 않음) 지킴: 요청마다 다시 읽는다 | 같음 |

추천은 **방법 A**다. 파일이 적고(2개 대 3개), 템플릿과 규칙 계산이 한 곳에 남아 화면 값이 그대로일 가능성이 높다.

- 방법 A에서 주의: 재료 정렬은 DB `order_by("name")`과 같은 순서여야 한다(R3). 한글은 코드포인트 순이 곧 가나다순이라 파이썬 `sorted`와 SQLite 정렬이 같다(추측: 직접 돌려 확인하지 않았다 → 3단계 테스트의 R3 정답 데이터셋으로 확인).
- 캐시(`cache_page` 등)로 푸는 방법은 제약 2 위반이고, 페이지를 나누는 방법은 제약 1 위반이라 후보에서 뺐다. (`harness/problems/p1_product_list.py`의 뮤테이션 이름으로 그런 시도를 막는 장치가 있다는 것까지만 확인했고 내용은 따라가지 않았다.)

## 3. 고치면 어디까지 영향이 가나

### 바꿀 코드를 쓰는 곳 (검색 결과)

| 바꿀 코드 | 쓰는 곳 | 파일:줄 |
|---|---|---|
| `Product.ingredient_names` | 상품 목록의 주요 재료 칸 | `templates/catalog/product_list.html:23` (이 속성은 여기서만 쓴다) |
| `Product.stock_total` | 상품 목록의 재고 칸 | `templates/catalog/product_list.html:24` (여기서만 쓴다) |
| `Product.rating_summary` | 상품 목록의 평균 별점 칸 / **상품 상세의 리뷰 제목 옆 별점** | `product_list.html:27`(두 번) · `templates/catalog/product_detail.html:21` |
| `product_list` 뷰의 상품 조회 | 상품 목록 전체(종류 필터 포함) | `catalog/views.py:26-40` |

### 함께 영향받는 화면

- 상품 목록 `/products/`와 `/products/?category=<slug>` — 고치는 화면 자체.
- **상품 상세 `/products/<slug>/`의 평균 별점(리뷰 제목 옆)** — `rating_summary` 속성을 쓰므로 같이 바뀐다. 상세 뷰(`shop_views.py:16`)는 상품 하나만 읽고 prefetch가 없어, 바뀐 속성이 미리 읽은 값 없이도 같은 결과를 내야 한다.
- 홈 `/`은 `category_nav()`만 쓰고 이 속성들을 쓰지 않는다(`views.py:17-23`). `category_nav()`를 건드리지 않으므로 영향 없다.
- 장바구니 · 주문 화면은 이 속성들을 쓰지 않는다(검색 결과 `product_list.html` · `product_detail.html` 외에 사용처 없음).

### 지킬 기능 후보 (`notes/keep-1.md`에는 예시 한 줄뿐이다)

| 후보 | 업무 규칙 | 이번 수정 영향 |
|---|---|---|
| 판매 중인 상품만 보인다 | R1 | 뷰의 조회를 바꾸므로 ★ |
| 종류 순서 → 상품명 가나다순 | R2 | 같은 조회라 ★ |
| 주요 재료 3개까지, 「외 N개」 | R3 | 속성을 바꾸므로 ★ |
| 영업 매장 재고만 더함, 0이면 품절 | R4 | 속성을 바꾸므로 ★ |
| 숨김 리뷰 뺀 평균(반올림)과 리뷰 수, 없으면 「리뷰 없음」 | R5 | 속성을 바꾸므로 ★ |
| 상품명을 누르면 상세로 간다 | R6 | 바뀌는 코드와 무관 |
| 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | R7 | prefetch가 요청마다 새로 읽는지 확인 필요 ★ |
| **새 기능**: 상품 상세의 평균 별점(리뷰 제목 옆) | (R5와 같은 속성) | `rating_summary`를 쓰므로 ★ — `keep-1.md`에 없다 |
| 종류 필터의 종류별 상품 수 | (표시 규칙 없음) | 바꾸지 않는다 |

### 건드리지 않을 파일

`templates/catalog/product_list.html` · `templates/catalog/product_detail.html` · `catalog/shop_views.py` · `catalog/context_processors.py` · `catalog/templatetags/*`(회원가 칸은 요청 2) · `catalog/seeding.py` · `bakery/diagnostics.py` · `reservations/*`(요청 3)

## 4. 왜 이 두 파일인가 — 「쓰는 곳」 검색 결과 (추천안의 근거)

저장소 전체의 `*.py` · `*.html`에서(`.venv` 제외) 검색한 결과다.

| 검색어 | 결과 | 뜻 |
|---|---|---|
| `ingredient_names` · `stock_total` · `rating_summary` | 정의: `catalog/models.py:52,60,66`. 호출: `templates/catalog/product_list.html:23,24,27` · `templates/catalog/product_detail.html:21` | 세 속성은 템플릿 두 개에서만 읽힌다. `*.py`에서 부르는 곳은 없다 |
| `.ingredients` · `.stocks` · `.reviews` | `models.py:54,62,68`(속성 안) · `shop_views.py:24-26`(상세 뷰 자기 쿼리) | 느린 쿼리는 `models.py` 안에 있다. 상세 뷰는 속성을 쓰지 않는다 |
| `Product.objects` | `views.py:18,29` · `shop_views.py:62,82` · `reservations/views.py:21,32` · seed · 테스트 도구 · 하네스 | 상품 목록용 쿼리셋은 `views.py:29` 하나. 장바구니 · 주문은 `in_bulk`, 예약은 자기 쿼리셋이다 |
| `product_list`(뷰 · 주소) | `catalog/urls.py:9` · `views.py:27` · 링크(`base.html:54` · `home.html:11,13` · `order_complete.html:20` · `product_detail.html:5`) | 뷰는 하나. 다른 화면은 이 뷰로 링크만 걸 뿐 코드를 공유하지 않는다 |
| `category_nav` | `views.py:9,22,37` | 홈과 목록이 같이 쓰지만 이번에 바꾸지 않는다 |

- 고칠 파일: `catalog/models.py`(느린 쿼리가 있는 곳) · `catalog/views.py`(목록 상품을 읽는 곳, 미리 읽기를 넣는 곳).
- 템플릿을 안 고치는 까닭: 템플릿은 속성 이름만 읽는다. 속성 안을 바꾸면 템플릿은 그대로다(방법 A). 방법 B는 템플릿이 읽는 값을 바꾸므로 `product_list.html`이 추가로 바뀐다.
- 하네스 자료(`harness/problems/p1_product_list.py:18`의 앱 코드 목록)에도 세 파일이 있지만, 이 결론은 그것을 베낀 것이 아니라 위 검색으로 정했다.
