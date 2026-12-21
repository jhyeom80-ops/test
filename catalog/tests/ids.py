"""ID 검사 공통 로직 — notes/FEATURE_MAP.md의 기능 · 테스트 ID가 규칙대로이고 테스트 주석과 어긋나지 않는지 본다.

규칙은 CLAUDE.md 「이름 규칙」의 「ID 규칙」이다. 문제 1 · 2 · 3 테스트 모두 같은 기준을 따른다.
    기능 ID  F-{DOMAIN}-{NNN}
    테스트 ID T-{DOMAIN}-{NNN}-{TYPE}-{NNN}   (앞 NNN = 그 기능의 번호)
    테스트 바로 위 주석 두 줄:
        # 기능: 기능 이름 (검증 기준 번호) · F-… · T-…
        # 경우: 입력 → 정답
    매핑의 테스트 칸: `T-… → 테스트 이름 (경우 줄의 글 그대로)`

잡는 것:
    1. 형식: 기능 · 테스트 ID가 규칙의 꼴인가(DOMAIN · TYPE이 정해진 값인가, NNN이 세 자리인가)
    2. 중복: 같은 ID가 매핑에 두 번 나오거나, 테스트 주석에 두 번 나오지 않는가
    3. 어긋남: 매핑의 테스트 이름이 실제 테스트 함수인가 · 테스트 바로 위 주석의 ID가 매핑과 같은가 ·
       매핑에 없는 ID가 주석에 있지 않은가 · 주석 아래 함수 이름이 매핑과 같은가 ·
       「경우」 줄이 있고 매핑 괄호의 글과 같은가 · ID 주석이 없는 테스트가 없는가

건너뛰는 것: 매핑의 테스트 칸이 비어 있는 행(아직 테스트를 만들기 전인 기능).

이 파일은 `test*.py`가 아니라서 테스트로 모이지 않는다. 순수 함수(문자열을 받는다)로 나눠 두어 잘못된 입력으로도 시험할 수 있다.
"""

import re
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
MAP_FILE = APP / "notes" / "FEATURE_MAP.md"
TEST_DIRS = (APP / "catalog" / "tests", APP / "reservations" / "tests")

DOMAINS = ("CATALOG", "PRICING", "PICKUP", "COMMON")
TYPES = ("FUNC", "REG", "INT", "PERF")

FEATURE_RE = re.compile(r"^F-([A-Z]+)-(\d{3})$")
TEST_RE = re.compile(r"^T-([A-Z]+)-(\d{3})-([A-Z]+)-(\d{3})$")
TAGGED_COMMENT = re.compile(r"·\s*(F-\S+)\s*·\s*(T-\S+)\s*$")  # 기능 줄의 끝: 「… · F-… · T-…」
CASE_COMMENT = re.compile(r"^#\s*경우:\s*(.*→.*\S)\s*$")  # 경우 줄: 「# 경우: 입력 → 정답」
LOOSE_ID = re.compile(r"\b[FT]-[A-Z]+-\d")  # ID로 보이는 글자(형식이 틀려도 잡는다)
DEF_TEST = re.compile(r"^\s*def (test_\w+)\(")
MAP_ITEM = re.compile(r"(T-\S+) → (\S+)(?: \((.+)\))?$")  # 「T-… → 이름 (경우 → 정답)」
EMPTY_CELLS = ("", "-", "—", "없음")


def split_cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def parse_map(text):
    """매핑 표에서 기능 행을 읽는다. 반환: (행 목록, 오류 목록).

    행 = {"id", "name", "tests": [(테스트 ID, 테스트 이름, 경우 글)], "line"}. 첫 칸이 「F-」로 시작하는 표 줄만 행이다.
    """
    rows, errors = [], []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.lstrip().startswith("|"):
            continue
        cells = split_cells(line)
        if not cells[0].startswith("F-"):
            continue  # 머리글 · 구분선 · 다른 표
        if len(cells) != 5:
            errors.append(f"매핑 {number}행: 칸이 {len(cells)}개다(기능 ID | 기능 | 코드 | 테스트 | 검증 기준 번호 = 5개)")
            continue
        tests = []
        if cells[3] not in EMPTY_CELLS:  # 테스트 칸이 비면 건너뛴다
            for item in re.split(r" · (?=T-\S+ → )", cells[3]):  # 경우 글 안의 「 · 」는 나누지 않는다
                match = MAP_ITEM.fullmatch(item.strip())
                if not match:
                    errors.append(f"매핑 {number}행: 테스트 칸 「{item.strip()}」이 「T-… → 테스트 이름 (경우 → 정답)」 꼴이 아니다")
                    continue
                if not match.group(3):
                    errors.append(f"매핑 {number}행: 테스트 「{match.group(2)}」에 「(경우 → 정답)」 괄호가 없다")
                elif "→" not in match.group(3):
                    errors.append(f"매핑 {number}행: 테스트 「{match.group(2)}」의 괄호가 「경우 → 정답」 꼴이 아니다")
                tests.append((match.group(1), match.group(2), (match.group(3) or "").strip()))
        rows.append({"id": cells[0], "name": cells[1], "tests": tests, "line": number})
    return rows, errors


def scan_test_file(text, file_name):
    """테스트 파일에서 ID 주석을 읽는다. 반환: (주석 목록, 오류 목록).

    주석 = {"feature", "test", "func", "case", "file", "line"}. func = 그 주석 바로 아래 첫 `def test_…`,
    case = 기능 줄 바로 다음 「# 경우:」 줄의 글. 주석이 없는 `def test_…`도 오류로 알린다.
    """
    comments, errors = [], []
    lines = text.splitlines()
    tagged_defs = set()
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped.startswith("#"):
            continue
        match = TAGGED_COMMENT.search(stripped)
        if not match:
            if LOOSE_ID.search(stripped):
                errors.append(f"{file_name}:{index + 1}: 주석의 ID가 「… · F-… · T-…」 꼴로 끝나지 않는다")
            continue
        after = lines[index + 1].strip() if index + 1 < len(lines) else ""
        case_match = CASE_COMMENT.match(after)
        if not case_match:
            errors.append(f"{file_name}:{index + 1}: ID 주석 바로 다음 줄에 「# 경우: 입력 → 정답」이 없다")
        def_index = next((i for i in range(index + 1, len(lines)) if DEF_TEST.match(lines[i])), None)
        if def_index is None:
            errors.append(f"{file_name}:{index + 1}: ID 주석 아래에 테스트 함수가 없다")
            continue
        tagged_defs.add(def_index)
        comments.append({"feature": match.group(1), "test": match.group(2), "func": DEF_TEST.match(lines[def_index]).group(1),
                         "case": case_match.group(1).strip() if case_match else None, "file": file_name, "line": index + 1})
    for index, line in enumerate(lines):
        found = DEF_TEST.match(line)
        if found and index not in tagged_defs:
            errors.append(f"{file_name}:{index + 1}: 테스트 「{found.group(1)}」 위에 ID 주석(기능 줄 + 경우 줄)이 없다")
    return comments, errors


def find_functions(texts):
    """{파일 이름: 글} → {테스트 함수 이름: {파일 이름, …}}."""
    functions = {}
    for file_name, text in texts.items():
        for line in text.splitlines():
            found = DEF_TEST.match(line)
            if found:
                functions.setdefault(found.group(1), set()).add(file_name)
    return functions


def check(rows, comments, functions, domains=None):
    """오류 문장 목록(비어 있으면 통과). domains를 주면 그 업무 영역의 행 · 주석만 어긋남을 본다.

    형식 · 중복은 domains와 상관없이 매핑 전체를 본다.
    """
    errors = []
    seen_features, seen_tests = {}, {}

    def in_scope(domain):
        return domains is None or domain in domains

    for row in rows:  # 1 · 2. 형식과 중복 (전체)
        feature = FEATURE_RE.match(row["id"])
        if not feature:
            errors.append(f"매핑 {row['line']}행: 기능 ID 「{row['id']}」가 F-{{DOMAIN}}-{{NNN}} 꼴이 아니다")
        elif feature.group(1) not in DOMAINS:
            errors.append(f"매핑 {row['line']}행: 「{row['id']}」의 DOMAIN은 {' · '.join(DOMAINS)} 중 하나여야 한다")
        if row["id"] in seen_features:
            errors.append(f"매핑 {row['line']}행: 기능 ID 「{row['id']}」가 {seen_features[row['id']]}행에도 있다(중복)")
        seen_features.setdefault(row["id"], row["line"])
        for test_id, _, _ in row["tests"]:
            test = TEST_RE.match(test_id)
            if not test:
                errors.append(f"매핑 {row['line']}행: 테스트 ID 「{test_id}」가 T-{{DOMAIN}}-{{NNN}}-{{TYPE}}-{{NNN}} 꼴이 아니다")
            else:
                if test.group(3) not in TYPES:
                    errors.append(f"매핑 {row['line']}행: 「{test_id}」의 TYPE은 {' · '.join(TYPES)} 중 하나여야 한다")
                if feature and (test.group(1), test.group(2)) != (feature.group(1), feature.group(2)):
                    errors.append(f"매핑 {row['line']}행: 테스트 ID 「{test_id}」의 앞부분이 기능 ID 「{row['id']}」와 다르다")
            if test_id in seen_tests:
                errors.append(f"매핑 {row['line']}행: 테스트 ID 「{test_id}」가 {seen_tests[test_id]}행에도 있다(중복)")
            seen_tests.setdefault(test_id, row["line"])

    by_test = {}  # 테스트 ID → 그 ID를 단 주석들
    for comment in comments:
        by_test.setdefault(comment["test"], []).append(comment)
    for test_id, found in by_test.items():  # 주석끼리 중복 (전체)
        if len(found) > 1:
            where = " · ".join(f"{c['file']}:{c['line']}" for c in found)
            errors.append(f"테스트 ID 「{test_id}」가 주석에 {len(found)}번 있다(중복): {where}")

    for row in rows:  # 3. 매핑 → 테스트 어긋남 (업무 영역 안)
        feature = FEATURE_RE.match(row["id"])
        if not feature or not in_scope(feature.group(1)):
            continue
        for test_id, name, case in row["tests"]:
            if not functions.get(name):
                errors.append(f"매핑 {row['line']}행: 테스트 「{name}」({test_id})를 테스트 파일에서 찾을 수 없다")
                continue
            tagged = by_test.get(test_id)
            if not tagged:
                errors.append(f"매핑 {row['line']}행: 테스트 「{name}」({test_id}) 위에 ID 주석이 없다")
                continue
            comment = tagged[0]
            if comment["feature"] != row["id"]:
                errors.append(f"{comment['file']}:{comment['line']}: 주석의 기능 ID 「{comment['feature']}」가 매핑의 「{row['id']}」와 다르다({test_id})")
            if comment["func"] != name:
                errors.append(f"{comment['file']}:{comment['line']}: 주석 아래 테스트는 「{comment['func']}」인데 매핑의 {test_id}는 「{name}」다")
            if comment["case"] is not None and case and comment["case"] != case:
                errors.append(f"{comment['file']}:{comment['line']}: 「경우」 줄이 매핑 괄호와 다르다({test_id}) — 주석 「{comment['case']}」 / 매핑 「{case}」")

    for comment in comments:  # 3. 테스트 주석 → 매핑 어긋남 (업무 영역 안)
        test = TEST_RE.match(comment["test"])
        feature = FEATURE_RE.match(comment["feature"])
        if not test or not feature:
            errors.append(f"{comment['file']}:{comment['line']}: 주석의 ID 「{comment['feature']} · {comment['test']}」가 규칙의 꼴이 아니다")
            continue
        if not in_scope(test.group(1)):
            continue
        if (test.group(1), test.group(2)) != (feature.group(1), feature.group(2)):
            errors.append(f"{comment['file']}:{comment['line']}: 주석의 테스트 ID 「{comment['test']}」의 앞부분이 기능 ID 「{comment['feature']}」와 다르다")
        if comment["feature"] not in seen_features:
            errors.append(f"{comment['file']}:{comment['line']}: 기능 ID 「{comment['feature']}」가 매핑에 없다")
        elif comment["test"] not in seen_tests:
            errors.append(f"{comment['file']}:{comment['line']}: 테스트 ID 「{comment['test']}」가 매핑에 없다")

    return errors


def read_tests():
    """{파일 이름: 글} — 두 앱의 test_*.py. `*_ids.py`(이 검사 자신)는 빼서 예시 글이 주석으로 읽히지 않게 한다."""
    texts = {}
    for folder in TEST_DIRS:
        for file in sorted(folder.glob("test_*.py")):
            if not file.stem.endswith("_ids"):
                texts[file.name] = file.read_text(encoding="utf-8")
    return texts


def check_repo(domains=None):
    """저장소의 실제 매핑과 테스트 파일을 검사한다. 오류 문장 목록을 돌려준다."""
    if not MAP_FILE.exists():
        return [f"{MAP_FILE.relative_to(APP)} 파일이 없다"]
    rows, errors = parse_map(MAP_FILE.read_text(encoding="utf-8"))
    texts = read_tests()
    comments = []
    for file_name, text in texts.items():
        found, problems = scan_test_file(text, file_name)
        comments += found
        errors += problems
    return errors + check(rows, comments, find_functions(texts), domains)
