"""ID 검사(PICKUP): 매핑의 픽업 예약 행과 테스트 주석의 ID가 맞는지 본다. DB를 쓰지 않는다.

PICKUP 행이 아직 없으면 비어 있어도 통과한다. 공통 로직은 catalog/tests/ids.py.
"""
from django.test import SimpleTestCase

from catalog.tests import ids


class PickupIdTest(SimpleTestCase):
    # 기능: 매핑의 ID와 테스트 주석의 ID가 서로 맞는다 (PICKUP)
    def test_map_matches_tests_for_pickup(self):
        problems = ids.check_ids(ids.load_map(), ids.load_test_files(), ("PICKUP",))
        self.assertEqual(problems, [], "\n" + "\n".join(problems))
