"""ID 검사: 매핑(notes/FEATURE_MAP.md)과 테스트 주석의 ID가 맞는지 본다. DB를 쓰지 않는다.

사용자가 직접 요청해 만든 검사다(테스트 스킬의 산출물이 아니다). 공통 로직은 ids.py.
"""
from django.test import SimpleTestCase

from . import ids

DOMAINS = ("CATALOG", "PRICING", "COMMON")


def _map(*rows):
    head = "| 기능 ID | 기능 | 코드 | 테스트 | 번호 |\n|---|---|---|---|---|\n"
    return head + "\n".join(rows) + "\n"


def _src(*pairs):
    """(주석 또는 None, 함수 이름) 쌍으로 테스트 파일 텍스트를 만든다."""
    out = ["class X:"]
    for comment, name in pairs:
        if comment:
            out.append("    # " + comment)
        out.append("    " + "def " + name + "(self):")
        out.append("        pass")
    return "\n".join(out)


GOOD_ROW = "| F-COMMON-001 | 메뉴 | a.py:f | T-COMMON-001-FUNC-001 → test_a | C1 |"
GOOD_SRC = _src(("메뉴 · F-COMMON-001 · T-COMMON-001-FUNC-001", "test_a"))


class RealMapIdTest(SimpleTestCase):
    # 기능: 매핑의 ID와 테스트 주석의 ID가 서로 맞는다 (CATALOG · PRICING · COMMON)
    def test_map_matches_tests_for_catalog_pricing_common(self):
        problems = ids.check_ids(ids.load_map(), ids.load_test_files(), DOMAINS)
        self.assertEqual(problems, [], "\n" + "\n".join(problems))


class IdCheckerSelfTest(SimpleTestCase):
    def check(self, map_text, src, domains=None):
        return ids.check_ids(map_text, {"test_9_x.py": src}, domains)

    # 기능: 맞는 입력은 문제 없이 통과한다
    def test_good_input_passes(self):
        self.assertEqual(self.check(_map(GOOD_ROW), GOOD_SRC), [])

    # 기능: 나쁜 형식의 ID를 잡는다
    def test_bad_format_is_caught(self):
        bad_f = "| F-FOO-1 | 메뉴 | a.py:f | T-COMMON-001-FUNC-001 → test_a | C1 |"
        self.assertTrue(any("[형식]" in p for p in self.check(_map(bad_f), GOOD_SRC)))
        bad_type = "| F-COMMON-001 | 메뉴 | a.py:f | T-COMMON-001-XXX-001 → test_a | C1 |"
        self.assertTrue(any("[형식]" in p for p in self.check(_map(bad_type), GOOD_SRC)))
        other_feature = "| F-COMMON-001 | 메뉴 | a.py:f | T-COMMON-002-FUNC-001 → test_a | C1 |"
        self.assertTrue(any("[형식]" in p for p in self.check(_map(other_feature), GOOD_SRC)))

    # 기능: 중복 ID를 잡는다(매핑의 기능 · 테스트 ID, 주석의 테스트 ID)
    def test_duplicates_are_caught(self):
        dup_f = [GOOD_ROW, "| F-COMMON-001 | 또 | a.py:f | | C2 |"]
        self.assertTrue(any("[중복]" in p for p in self.check(_map(*dup_f), GOOD_SRC)))
        dup_t = [GOOD_ROW,
                 "| F-COMMON-002 | 또 | a.py:f | T-COMMON-001-FUNC-001 → test_b | C2 |"]
        src = _src(("T-COMMON-001-FUNC-001", "test_a"), ("T-COMMON-001-FUNC-001", "test_b"))
        self.assertTrue(any("[중복]" in p for p in self.check(_map(*dup_t), src)))
        src2 = _src(("T-COMMON-001-FUNC-001", "test_a"), ("T-COMMON-001-FUNC-001", "test_b"))
        self.assertTrue(any("[중복]" in p and "주석" in p for p in self.check(_map(GOOD_ROW), src2)))

    # 기능: 매핑과 테스트가 어긋난 것을 잡는다(없는 함수 · 매핑에 없는 주석 ID · 다른 함수에 붙은 ID)
    def test_mismatches_are_caught(self):
        self.assertTrue(any("[어긋남]" in p for p in self.check(_map(GOOD_ROW), _src((None, "test_other")))))
        orphan = _src(("T-COMMON-001-FUNC-001", "test_a"), ("T-COMMON-005-FUNC-001", "test_b"))
        self.assertTrue(any("매핑에 없다" in p for p in self.check(_map(GOOD_ROW), orphan)))
        swapped = _src(("T-COMMON-001-FUNC-001", "test_b"), (None, "test_a"))
        self.assertTrue(any("[어긋남]" in p for p in self.check(_map(GOOD_ROW), swapped)))
        no_comment = _src((None, "test_a"))
        self.assertTrue(any("주석에 ID가 없다" in p for p in self.check(_map(GOOD_ROW), no_comment)))

    # 기능: 데코레이터 위에 붙은 주석의 ID도 읽는다
    def test_comment_above_decorator_is_read(self):
        src = "class X:\n    # T-COMMON-001-FUNC-001\n    @decorator(1)\n    def test_a(self):\n        pass\n"
        self.assertEqual(ids.parse_tests(src), [("test_a", "T-COMMON-001-FUNC-001")])

    # 기능: ID 도입 전 파일(test_1_*)은 함수 이름만 본다
    def test_legacy_file_checks_name_only(self):
        problems = ids.check_ids(_map(GOOD_ROW), {"test_1_x.py": _src((None, "test_a"))}, None)
        self.assertEqual(problems, [])

    # 기능: 테스트 칸이 빈 행은 건너뛴다
    def test_empty_test_cell_is_skipped(self):
        row = "| F-COMMON-003 | 아직 | a.py:f | | C3 |"
        self.assertEqual(self.check(_map(row), _src((None, "test_z"))), [])
        self.assertEqual(ids.skipped_rows(_map(row)), ["F-COMMON-003"])

    # 기능: DOMAIN을 좁히면 다른 DOMAIN 행은 보지 않는다
    def test_domain_filter_ignores_other_domains(self):
        row = "| F-PICKUP-001 | 예약 | a.py:f | T-PICKUP-001-FUNC-001 → test_nope | P1 |"
        self.assertEqual(self.check(_map(row), _src((None, "test_z")), ("COMMON",)), [])
        self.assertTrue(self.check(_map(row), _src((None, "test_z")), ("PICKUP",)))
