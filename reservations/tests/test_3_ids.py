"""ID 검사 — reservations 앱(PICKUP 영역).

notes/FEATURE_MAP.md의 픽업 예약 기능 · 테스트 ID가 규칙대로이고 테스트 주석과 어긋나지 않는지 본다.
공통 로직은 catalog/tests/ids.py에 있고, 검사 자신의 시험은 catalog/tests/test_2_ids.py에 있다.
매핑에 PICKUP 행이 아직 없으면 어긋남을 볼 대상이 없어 통과한다(형식 · 중복은 매핑 전체를 본다).
"""

from django.test import SimpleTestCase

from catalog.tests import ids


class RepositoryIdTests(SimpleTestCase):
    def test_map_ids_match_tests_in_pickup_domain(self):
        errors = ids.check_repo(("PICKUP",))
        self.assertEqual(errors, [], "ID 검사에서 걸린 곳 " + str(len(errors)) + "개:\n" + "\n".join(errors))
