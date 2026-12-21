# 문제 3 코드 리뷰 (review-diff)

- 리뷰 방식: `review-diff` 스킬(대화를 모르는 눈으로 `git diff fixed-2` · 파일 직접 읽기). 비교 기준은 문제 2를 고친 커밋 `fixed-2`다. 테스트는 `baseline-3`에 커밋한 그대로인지도 따로 확인했다.
- 기준: `harness/CONTRACT-3.md` 「원인 분석 추천안」 · 「영향 범위」, `docs/rules-3.md`(제약 사항), `docs/request-3.md`(완료 조건)

**결론: 필수 수정 없음. 참고 2건.**

## 확인한 결과

| 구분 | 항목 | 결과 | 근거 |
|---|---|---|---|
| 범위 | 바뀐 앱 파일 | 통과 | `git status`: 바뀐 파일은 `reservations/views.py` 1개 = `CONTRACT-3`의 「수정 파일」 |
| 범위 | 건드리지 않을 파일(status · models · seeding · settings · templates · catalog · docs) | 통과 | `git diff fixed-2`에 `reservations/views.py`만 나온다. `.claude/` · `notes/`는 참여자 변경이라 뺐다 |
| 범위 | 테스트와 검증 도구 | 통과 | `git diff baseline-3 --stat -- reservations/tests catalog/tests harness`가 비어 있다 |
| 범위 | 원인과 관계없는 코드 수정 | 없음 | 변경은 휴무 판정(51줄)과 한도 합계(65~68줄) 두 곳이고 원인 분석의 두 원인과 일치한다 |
| 기능 | 우선순위 순서(수량 → 날짜 → 휴무 → 영업시간 → 2시간 → 한도) | 그대로 | `if/elif` 사슬 순서가 diff 전후로 같고 문구도 그대로다. PRIO 테스트 통과 |
| 기능 | 휴무 요일 판정 | 규칙과 같음 | `pickup_date.weekday()`는 월=0…일=6으로 RP1의 설정 번호와 같다. C1 통과 |
| 기능 | 한도 합계 범위 | 서울 기준 같은 날 | 합계는 `[pickup_date 00:00, 다음날 00:00)`. `settings.TIME_ZONE`=`Asia/Seoul` · `USE_TZ`=True. `status.py:25`의 `localtime(...).date()` 묶음과 같은 기준이다. C2 · RP6 통과 |
| 기능 | 거절 시 저장 0건 · 성공 시 예약 1건 + 알림 1건 | 그대로 | 저장 코드(72~84줄)는 diff에 없고 거절 분기도 안 바뀌었다. OK 테스트 2개 통과 |
| 기능 | 영향 범위 표의 기능(OK · RP2~RP6 · PRIO · ST · C1 · C2) | 통과 | `[영향 범위] 바꿀 코드 6곳 → 영향을 받는 기능 10개 · 그중 테스트가 없는 기능 0개` |
| 기능 | 다른 화면 영향 | 없음 | 바뀐 코드는 `reservation_new` 안뿐이고 「예약 현황」 표 코드는 그대로다 |
| 요청 | 완료 조건 1(휴무와 한도가 규칙과 같음) | 충족 | `[재현 테스트] 2개 중 2개 통과`(C1 · C2) |
| 요청 | 완료 조건 2(RP2~RP5 · 문구 · 우선순위 · 저장 그대로) | 충족 | `[회귀 테스트] 8개 중 8개 통과` |
| 요청 | 테스트 값에 맞춘 분기나 상수 | 없음 | 한도 합계는 `pickup_date`에서 계산하고 하드코딩된 값이 없다 |
| 제약 | 캐시 · 페이지 나누기 같은 우회 | 없음 | diff에 없다 |

검사 출력 요약(리뷰어가 `check.py 3`을 옵션 없이 돌린 것): `[회귀 테스트] 8개 중 8개 통과` · `[재현 테스트] 2개 중 2개 통과` · `[그 밖의 테스트] test_3_ids.py — 1개 중 1개 통과`. `[범위]` 줄은 메인 대화의 `--label after --base fixed-2` 출력이다: `[범위] 통과 — fixed-2 뒤 수정 파일 1개 중 1개 바뀜 · 범위 밖 0개 · 테스트와 검증 도구 그대로`.

## 지적

필수 수정: 없음

| 구분 | 파일:줄 | 무엇이 문제인가 | 고칠 방법 |
|---|---|---|---|
| 참고 | `reservations/views.py:67-68` | 날짜 경계를 `make_aware`로 만든다. 서울은 일광절약시간이 없어 지금은 문제가 없다. 다른 시간대로 바꾸면 모호한 시각 때문에 예외가 날 수 있다 | 지금은 고칠 필요 없음 |
| 참고 | `reservations/views.py:51` | 인라인 주석에 한글 설명을 붙였다. 동작과 무관하다 | 없음 |
| 추측 | 해당 없음 | 리뷰어는 `--label`을 요구하는 `check.py 3 --label after --base fixed-2`를 돌리지 않았다. 범위는 `git diff fixed-2`로 직접 확인했다 | 해당 없음 |
| 추측 | 해당 없음 | 리뷰어는 `check.py all`과 문제 1 · 2 테스트를 돌리지 않았다. **메인 대화가 돌려 확인함**: `check.py all`에서 문제 1 · 2 · 3 모두 통과 | 해당 없음 |

---

# 두 번째 리뷰 (requesting-code-review)

- 범위: `fixed-2` ~ 지금 커밋 `564c8d4`(문제 3 수정). 첫 리뷰(위)를 읽지 않은 별도 담당이 직접 리뷰했다. 테스트는 `baseline-3` 그대로여야 한다.
- 명세: `docs/request-3.md` · `docs/rules-3.md` · `harness/CONTRACT-3.md`(「문제 기록」 절 변경은 위반 아님)

**결론: 필수 수정 없음. 참고 2건.** 승인한 수정 파일 1개(`reservations/views.py`) 안에서 RP1과 RP6을 일반적인 코드로 바르게 고쳤다.

## 확인한 결과

| 구분 | 항목 | 결과 | 근거 |
|---|---|---|---|
| 범위 | 앱 코드 변경 파일 | `reservations/views.py` 1개만 | `git diff --stat fixed-2 HEAD`: `notes/review-3.md`와 `reservations/views.py`뿐 |
| 범위 | 테스트 · 검증 도구 · seed | 그대로 | `git diff baseline-3 HEAD --stat -- reservations/tests catalog/tests harness`가 비어 있고 seed 변경도 없다 |
| 규칙 | RP1 휴무 요일 | 충족 | `views.py:51` `pickup_date.weekday()`는 월=0으로 설정 `closed_weekday`(`models.py:14`)와 같다. E2(월요일 거절) · E3(일요일 예약)과 맞는다 |
| 규칙 | 휴무 안내 문구의 요일 번호 | 일관됨 | `views.py:52` `WEEKDAYS[closed_weekday]` · `models.py:18` 라벨 · `status.py:30` `WEEKDAYS[weekday()]`가 모두 0=월 |
| 규칙 | RP6 하루 합계 | 충족 | `views.py:66-71`은 `[날짜 00:00, 다음날 00:00)`을 `make_aware`(Asia/Seoul)로 만들고 같은 매장 · 상품만 합산한다. 00:00 포함, 23:59 포함, 다음날 00:00 제외. 서울은 DST가 없어 모호해지지 않는다 |
| 규칙 | 「예약 현황」 표와 하루 기준 | 같다 | `status.py:25`는 `localtime(pickup_at).date()`로 묶어 판단과 표가 같은 서울 날짜 기준이다 |
| 규칙 | 한도 행이 없을 때 | 기본값 20 그대로 | `views.py:63-64` · `settings.py:76` |
| 규칙 | 남은 수량 문구 | 그대로 | `views.py:74` `max(daily_limit - already, 0)` |
| 기능 | 안내 우선순위(제약 1) | 변경 없음 | if/elif 순서(수량 → 날짜 → 휴무 → 영업시간 → 2시간 → 한도) 그대로. 바뀐 것은 휴무 비교식과 한도 합계 쿼리뿐 |
| 기능 | 저장과 알림 · 거절 시 0건 저장(제약 2) | 변경 없음 | `views.py:76-88` diff 없음 |
| 기능 | 문구와 숫자(제약 3) | 변경 없음 | 문구 f-string · settings 변경 없음 |
| 일반성 | 테스트 값에 맞춘 분기 · 상수 | 없음 | 날짜 · 요일에서 계산하는 일반 코드 |
| 실행 | `check.py 3` | 통과 | `[회귀 테스트] 8개 중 8개 통과` · `[재현 테스트] 2개 중 2개 통과` · `[그 밖의 테스트] test_3_ids.py — 1개 중 1개 통과` · `[영향 범위] … 테스트가 없는 기능 0개` |
| 입력 | 날짜 · 시각이 비었거나 잘못됨 | 이번 변경의 영향 없음 | `views.py:30-39`가 `KeyError`/`ValueError`를 잡아 400으로 응답한다. diff 밖 |

## 지적

필수 수정: 없음

| 구분 | 파일:줄 | 무엇이 문제인가 | 고칠 방법 |
|---|---|---|---|
| 참고 | `views.py:68-72` → `82` | 한도 확인(합계 조회)과 저장 사이에 트랜잭션이나 잠금이 없다. 같은 날 같은 매장 · 상품에 두 요청이 거의 동시에 들어오면 둘 다 한도 안으로 읽고 저장해 한도를 넘길 수 있다(추측, 재현하지 못했다). 이번 수정에서 생긴 위험이 아니라 원래 구조이고 문제 3의 범위 밖이다 | 필요하면 별도 요청으로 `transaction.atomic`과 잠금을 검토한다. 지금은 조치하지 않아도 된다 |
| 참고 | `views.py:41-42` | `pickup_time`에 UTC 오프셋이 붙은 값(예: `11:00+09:00`)이 오면 `time.fromisoformat`이 tz-aware 시각을 만들 수 있고, 그러면 `make_aware`가 `ValueError`를 내 500이 될 수 있다(추측, 실행하지 않았다). 이번 diff 이전부터 있던 코드다 | 별도 요청으로 처리한다. 이번 수정의 결함은 아니다 |
