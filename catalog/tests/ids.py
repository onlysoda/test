"""ID 검사 공통 로직(테스트 아님).

notes/FEATURE_MAP.md의 기능 행과 테스트 파일 주석의 ID를 맞춰 보고, 문제 목록(문자열)을 돌려준다.
입력은 텍스트로 받으므로 가짜 입력으로도 시험할 수 있다. ID 규칙은 CLAUDE.md 「이름 규칙」.
"""
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
MAP_PATH = BASE_DIR / "notes" / "FEATURE_MAP.md"
TEST_DIRS = (BASE_DIR / "catalog" / "tests", BASE_DIR / "reservations" / "tests")

DOMAINS = ("CATALOG", "PRICING", "PICKUP", "COMMON")
TYPES = ("FUNC", "REG", "INT", "PERF")

FEATURE_RE = re.compile(r"^F-(%s)-(\d{3})$" % "|".join(DOMAINS))
TEST_RE = re.compile(r"^T-(%s)-(\d{3})-(%s)-(\d{3})$" % ("|".join(DOMAINS), "|".join(TYPES)))
COMMENT_ID_RE = re.compile(r"(?<![A-Za-z0-9])T-[A-Za-z0-9-]+")
DEF_RE = re.compile(r"^\s*def (test_\w+)\(")

# ID 도입 전 파일: 베이스라인 뒤라 주석에 ID가 없다. 함수 이름만 맞춰 본다.
LEGACY_PREFIX = "test_1_"


def parse_map(text):
    """매핑 텍스트 → 행 목록. 행: {fid, name, tests: [(tid, 함수이름 또는 None)], line}"""
    rows = []
    for no, line in enumerate(text.splitlines(), 1):
        if not line.startswith("| F-"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        cells += [""] * (5 - len(cells))
        tests = []
        for item in filter(None, (t.strip() for t in cells[3].split(" · "))):
            if "→" in item:
                tid, fname = (p.strip() for p in item.split("→", 1))
            else:
                tid, fname = item, None
            tests.append((tid, fname))
        rows.append({"fid": cells[0], "name": cells[1], "tests": tests, "line": no})
    return rows


def parse_tests(text):
    """테스트 파일 텍스트 → [(함수이름, 바로 위 주석의 ID 또는 None)]"""
    found = []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = DEF_RE.match(line)
        if not m:
            continue
        tid = None
        j = i - 1
        while j >= 0 and lines[j].strip().startswith("@"):  # 데코레이터 줄은 건너뛴다
            j -= 1
        if j >= 0 and lines[j].strip().startswith("#"):
            ids = COMMENT_ID_RE.findall(lines[j])
            if ids:
                tid = ids[-1]
        found.append((m.group(1), tid))
    return found


def _domain_of(tid):
    m = re.match(r"^T-([A-Z]+)-", tid or "")
    return m.group(1) if m else None


def check_ids(map_text, test_files, domains=None):
    """문제 목록(문자열)을 돌려준다. 비어 있으면 통과.

    map_text   : FEATURE_MAP.md 텍스트
    test_files : {파일 이름: 텍스트}
    domains    : 검사할 DOMAIN 모음(None이면 전부). 기능 행과 주석 ID를 이 DOMAIN으로 좁힌다.
    """
    problems = []
    rows = parse_map(map_text)

    def in_scope(fid):
        m = FEATURE_RE.match(fid)
        # 형식이 틀린 ID는 어느 검사에서든 걸리도록 범위에 넣는다
        return domains is None or m is None or m.group(1) in domains

    rows = [r for r in rows if in_scope(r["fid"])]

    # 함수 이름 → [(파일, 주석 ID)]
    funcs = {}
    for fname, text in test_files.items():
        for name, tid in parse_tests(text):
            funcs.setdefault(name, []).append((fname, tid))

    # ① 형식 · ② 매핑 안 중복
    seen_f, seen_t = {}, {}
    map_tid_to_name = {}
    for r in rows:
        where = "FEATURE_MAP.md:%d" % r["line"]
        fid = r["fid"]
        m = FEATURE_RE.match(fid)
        if not m:
            problems.append("[형식] 기능 ID가 F-{DOMAIN}-{NNN} 꼴이 아니다: %s (%s)" % (fid, where))
        if fid in seen_f:
            problems.append("[중복] 기능 ID가 두 행에 있다: %s (%s, %s)" % (fid, seen_f[fid], where))
        seen_f.setdefault(fid, where)
        for tid, name in r["tests"]:
            tm = TEST_RE.match(tid)
            if not tm:
                problems.append("[형식] 테스트 ID가 T-{DOMAIN}-{NNN}-{TYPE}-{NNN} 꼴이 아니다: %s (%s)" % (tid, where))
            elif m and (tm.group(1), tm.group(2)) != (m.group(1), m.group(2)):
                problems.append("[형식] 테스트 ID의 DOMAIN · 번호가 기능 ID와 다르다: %s ↔ %s (%s)" % (tid, fid, where))
            if tid in seen_t:
                problems.append("[중복] 테스트 ID가 매핑에 두 번 나온다: %s (%s, %s)" % (tid, seen_t[tid], where))
            seen_t.setdefault(tid, where)
            if name is None:
                problems.append("[형식] 테스트 칸은 `ID → 함수 이름`으로 적는다: %s (%s)" % (tid, where))
                continue
            map_tid_to_name[tid] = name
            # ③ 어긋남: 매핑 이름의 함수가 있는가
            if name not in funcs:
                problems.append("[어긋남] 매핑의 테스트 함수가 없다: %s → %s (%s)" % (tid, name, where))
                continue
            for fname, ctid in funcs[name]:
                if fname.startswith(LEGACY_PREFIX):
                    continue  # ID 도입 전 파일은 이름만 본다
                if ctid is None:
                    problems.append("[어긋남] 주석에 ID가 없다: %s (%s) — 매핑은 %s" % (name, fname, tid))
                elif ctid != tid:
                    problems.append("[어긋남] 주석 ID가 매핑과 다르다: %s (%s) 주석 %s ↔ 매핑 %s" % (name, fname, ctid, tid))

    # ② 주석 안 중복 · ③ 주석 ID가 매핑에 없음 / 다른 함수 이름과 이어짐
    comment_ids = {}
    for name, items in funcs.items():
        for fname, ctid in items:
            if ctid is None:
                continue
            d = _domain_of(ctid)
            if domains is not None and d is not None and d not in domains:
                continue
            comment_ids.setdefault(ctid, []).append((name, fname))
    for ctid, owners in comment_ids.items():
        if len(owners) > 1:
            problems.append("[중복] 주석 ID가 함수 둘 이상에 붙어 있다: %s → %s" % (
                ctid, ", ".join("%s(%s)" % o for o in owners)))
        if not TEST_RE.match(ctid):
            problems.append("[형식] 주석 ID가 T-{DOMAIN}-{NNN}-{TYPE}-{NNN} 꼴이 아니다: %s" % ctid)
        if ctid not in map_tid_to_name and ctid not in seen_t:
            problems.append("[어긋남] 주석 ID가 매핑에 없다: %s → %s" % (ctid, owners[0][0]))
        elif ctid in map_tid_to_name:
            for name, fname in owners:
                if map_tid_to_name[ctid] != name:
                    problems.append("[어긋남] 주석 ID가 매핑과 다른 함수에 붙어 있다: %s — 주석 %s, 매핑 %s" % (
                        ctid, name, map_tid_to_name[ctid]))
    return problems


def skipped_rows(map_text, domains=None):
    """테스트 칸이 비어 건너뛴 기능 ID 목록(안내용)."""
    out = []
    for r in parse_map(map_text):
        m = re.match(r"^F-([A-Z]+)-", r["fid"])
        if domains is not None and not (m and m.group(1) in domains):
            continue
        if not r["tests"]:
            out.append(r["fid"])
    return out


def load_map():
    return MAP_PATH.read_text(encoding="utf-8")


def load_test_files():
    files = {}
    for d in TEST_DIRS:
        for p in sorted(d.glob("test_*.py")):
            files[p.name] = p.read_text(encoding="utf-8")
    return files
