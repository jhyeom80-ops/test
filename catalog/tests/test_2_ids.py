"""ID 검사 — catalog 앱(CATALOG · PRICING · COMMON 영역).

notes/FEATURE_MAP.md의 기능 · 테스트 ID가 규칙대로이고 테스트 주석과 어긋나지 않는지 본다(공통 로직: catalog/tests/ids.py).
문제 1 · 2 · 3의 테스트가 모두 같은 기준을 따른다(주석 ID ↔ 매핑 ↔ 함수 이름 ↔ 「경우」 줄).
뒤쪽 클래스는 검사 자신이 잘못된 입력을 잡고 올바른 입력은 통과시키는지 만든 글로 확인한다.
"""

from django.test import SimpleTestCase

from catalog.tests import ids

HEADER = "| 기능 ID | 기능 | 코드 | 테스트 | 검증 기준 |\n|---|---|---|---|---|\n"
CASE = "할인율 10% → 배너 「골드 회원 10% 할인」"


def map_text(*rows):
    return HEADER + "\n".join(rows) + "\n"


def tagged(feature, test, func, case=CASE, name="이름"):
    """ID 주석 두 줄(기능 줄 + 경우 줄)이 붙은 테스트 파일 글 한 조각. case=None이면 경우 줄을 뺀다."""
    case_line = f"    # 경우: {case}\n" if case is not None else ""
    return f"    # 기능: {name} (P4) · {feature} · {test}\n{case_line}    def {func}(self):\n        pass\n"


class RepositoryIdTests(SimpleTestCase):
    def test_map_ids_match_tests_in_catalog_domains(self):
        errors = ids.check_repo(("CATALOG", "PRICING", "COMMON"))
        self.assertEqual(errors, [], "ID 검사에서 걸린 곳 " + str(len(errors)) + "개:\n" + "\n".join(errors))


class IdCheckerCatchesMistakesTests(SimpleTestCase):
    def run_check(self, map_rows, test_files, domains=None):
        rows, errors = ids.parse_map(map_text(*map_rows))
        comments, functions = [], {}
        for file_name, text in test_files.items():
            found, problems = ids.scan_test_file(text, file_name)
            comments += found
            errors += problems
        return errors + ids.check(rows, comments, ids.find_functions(test_files), domains)

    ROW_OK = f"| F-PRICING-004 | 배너 | `a.py:f` | T-PRICING-004-FUNC-001 → test_p4_banner ({CASE}) | 문제 2 · P4 |"
    FILE_OK = {"test_2_features.py": tagged("F-PRICING-004", "T-PRICING-004-FUNC-001", "test_p4_banner")}

    # ---- 통과하는 경우 ----

    def test_correct_map_and_comment_pass(self):
        self.assertEqual(self.run_check([self.ROW_OK], self.FILE_OK), [])

    def test_problem_1_style_file_passes_with_the_same_rule(self):
        row = f"| F-CATALOG-004 | 재고 | `a.py:f` | T-CATALOG-004-FUNC-001 → test_r4_sum ({CASE}) | 문제 1 · R4 |"
        files = {"test_1_features.py": tagged("F-CATALOG-004", "T-CATALOG-004-FUNC-001", "test_r4_sum")}
        self.assertEqual(self.run_check([row], files), [])

    def test_empty_test_cell_is_skipped(self):
        row = "| F-PRICING-005 | 아직 테스트 전 | `a.py:f` | - | 문제 2 · P5 |"
        self.assertEqual(self.run_check([row], {}), [])

    def test_case_text_with_middle_dot_is_not_split(self):
        case = "재료 3개 · 4개 → 「외」 없음"
        row = (f"| F-PRICING-004 | 배너 | `a.py:f` | T-PRICING-004-FUNC-001 → test_p4_banner ({case})"
               f" · T-PRICING-004-FUNC-002 → test_p4_other ({CASE}) | 문제 2 · P4 |")
        files = {"test_2_features.py": tagged("F-PRICING-004", "T-PRICING-004-FUNC-001", "test_p4_banner", case)
                 + tagged("F-PRICING-004", "T-PRICING-004-FUNC-002", "test_p4_other")}
        self.assertEqual(self.run_check([row], files), [])

    def test_domain_scope_skips_other_domains_mismatch_but_not_format(self):
        row = "| F-PICKUP-001 | 예약 | `a.py:f` | T-PICKUP-001-FUNC-001 → test_missing (입력 → 정답) | 문제 3 · RP1 |"
        self.assertEqual(self.run_check([row], {}, domains=("PRICING",)), [])
        self.assertTrue(self.run_check([row], {}, domains=("PICKUP",)))

    # ---- 잡는 경우: 형식 · 중복 ----

    def test_bad_feature_id_format_is_caught(self):
        row = "| F-PRICING-4 | 배너 | `a.py:f` | - | 문제 2 · P4 |"
        self.assertTrue(any("F-{DOMAIN}-{NNN}" in e for e in self.run_check([row], {})))

    def test_unknown_domain_and_type_are_caught(self):
        row = f"| F-PRICE-004 | 배너 | `a.py:f` | T-PRICE-004-UNIT-001 → test_p4_banner ({CASE}) | 문제 2 · P4 |"
        errors = self.run_check([row], {})
        self.assertTrue(any("DOMAIN" in e for e in errors))
        self.assertTrue(any("TYPE" in e for e in errors))

    def test_duplicate_feature_id_is_caught(self):
        errors = self.run_check([self.ROW_OK, self.ROW_OK.replace("T-PRICING-004-FUNC-001", "T-PRICING-004-FUNC-002")], self.FILE_OK)
        self.assertTrue(any("기능 ID" in e and "중복" in e for e in errors))

    def test_duplicate_test_id_in_map_is_caught(self):
        other = f"| F-PRICING-005 | 다른 | `a.py:f` | T-PRICING-004-FUNC-001 → test_p4_banner ({CASE}) | 문제 2 · P5 |"
        errors = self.run_check([self.ROW_OK, other], self.FILE_OK)
        self.assertTrue(any("테스트 ID" in e and "중복" in e for e in errors))

    def test_test_id_prefix_must_match_its_feature(self):
        row = self.ROW_OK.replace("T-PRICING-004-FUNC-001", "T-PRICING-009-FUNC-001")
        self.assertTrue(any("앞부분이 기능 ID" in e for e in self.run_check([row], {})))

    def test_duplicate_comment_id_is_caught(self):
        files = {"test_2_a.py": self.FILE_OK["test_2_features.py"], "test_2_b.py": self.FILE_OK["test_2_features.py"]}
        self.assertTrue(any("주석에 2번" in e for e in self.run_check([self.ROW_OK], files)))

    # ---- 잡는 경우: 주석 ID ↔ 매핑 ↔ 함수 이름 ↔ 경우 줄 ----

    def test_map_name_without_test_function_is_caught(self):
        errors = self.run_check([self.ROW_OK], {"test_2_features.py": "    def test_other(self):\n        pass\n"})
        self.assertTrue(any("찾을 수 없다" in e for e in errors))

    def test_comment_and_map_disagree_on_function_name_is_caught(self):
        files = {"test_2_features.py": tagged("F-PRICING-004", "T-PRICING-004-FUNC-001", "test_p4_other_name")
                 + "    def test_p4_banner(self):\n        pass\n"}
        self.assertTrue(any("주석 아래 테스트는" in e for e in self.run_check([self.ROW_OK], files)))

    def test_comment_feature_id_differs_from_map_is_caught(self):
        files = {"test_2_features.py": tagged("F-PRICING-005", "T-PRICING-004-FUNC-001", "test_p4_banner")}
        self.assertTrue(any("앞부분이 기능 ID" in e or "기능 ID" in e and "다르다" in e for e in self.run_check([self.ROW_OK], files)))

    def test_missing_id_comment_is_caught_in_any_file_including_problem_1(self):
        bare = "    def test_p4_banner(self):\n        pass\n"
        for name in ("test_2_features.py", "test_1_features.py"):
            with self.subTest(file=name):
                errors = self.run_check([self.ROW_OK], {name: bare})
                self.assertTrue(any("ID 주석" in e and "없다" in e for e in errors))

    def test_test_without_any_comment_is_caught_even_if_not_in_map(self):
        errors = self.run_check([], {"test_2_features.py": "    def test_unmapped(self):\n        pass\n"})
        self.assertTrue(any("test_unmapped" in e and "ID 주석" in e for e in errors))

    def test_missing_case_line_is_caught(self):
        files = {"test_2_features.py": tagged("F-PRICING-004", "T-PRICING-004-FUNC-001", "test_p4_banner", case=None)}
        self.assertTrue(any("「# 경우: 입력 → 정답」이 없다" in e for e in self.run_check([self.ROW_OK], files)))

    def test_case_line_without_arrow_is_caught(self):
        files = {"test_2_features.py": tagged("F-PRICING-004", "T-PRICING-004-FUNC-001", "test_p4_banner", case="화살표 없는 글")}
        self.assertTrue(any("「# 경우: 입력 → 정답」이 없다" in e for e in self.run_check([self.ROW_OK], files)))

    def test_case_line_differs_from_map_parentheses_is_caught(self):
        files = {"test_2_features.py": tagged("F-PRICING-004", "T-PRICING-004-FUNC-001", "test_p4_banner", case="할인율 15% → 배너 「골드 회원 15% 할인」")}
        self.assertTrue(any("「경우」 줄이 매핑 괄호와 다르다" in e for e in self.run_check([self.ROW_OK], files)))

    def test_map_test_without_case_parentheses_is_caught(self):
        row = "| F-PRICING-004 | 배너 | `a.py:f` | T-PRICING-004-FUNC-001 → test_p4_banner | 문제 2 · P4 |"
        self.assertTrue(any("괄호가 없다" in e for e in self.run_check([row], self.FILE_OK)))

    def test_comment_id_missing_from_map_is_caught(self):
        errors = self.run_check([], self.FILE_OK)
        self.assertTrue(any("매핑에 없다" in e for e in errors))

    def test_malformed_comment_is_caught(self):
        files = {"test_2_features.py": "    # 기능: 배너 (P4) · F-PRICING-004\n    def test_p4_banner(self):\n        pass\n"}
        self.assertTrue(any("꼴로 끝나지 않는다" in e for e in self.run_check([self.ROW_OK], files)))
