"""메모 정리와 같은 LLM 호출에서, 입력이 이미 있는 항목을 지우라는 지시인지도 함께 판단한다.

"견적서 할 일 지워"를 메모로 정리하면 "견적서 할 일 삭제"라는 할 일이 새로 생긴다. 단어 목록으로
거르지 않고, 지울 수 있는 항목 목록을 프롬프트에 넣어 LLM이 의도와 대상을 함께 고르게 한다.
"""
from . import llm

BLOCK = """
[지울 수 있는 항목 - 코드: 내용]
{lines}
지우기 지시 판단
- [입력]이 업무 메모가 아니라, 작성자가 봇에게 위 항목을 없애 달라고 하는 말이면(표현은 무엇이든)
  "command"에 {{"action": "delete", "targets": ["코드"]}}를 넣는다. 예: "견적서 할 일 지워",
  "3번 건 필요 없어", "A사 관련 할 일 다 빼", "이거 취소".
- 업무 내용을 적은 메모면 "command"는 null. 예: "김과장이 견적서에서 부가세 항목 삭제해 달라고 함",
  "내일까지 구버전 파일 지우기"(앞으로 할 일을 적은 것).
- targets에는 위 목록의 코드만 쓴다. 어느 항목인지 확실하지 않으면 빈 배열로 둔다(추측하지 않는다).
- [입력]에 [작성자 보충]이 붙어 있으면 앞의 원문은 이미 정리된 기록이다. 마지막 보충만 보고 판단한다.
- "이거", "이 기록"처럼 가리키기만 하면 R 코드(이 스레드의 기록)를 뜻한다(목록에 있을 때만).
- command가 null이 아니면 나머지 필드는 형식만 맞추면 된다.
"""


def block(todos: list[dict], cases: list[dict], record: dict | None = None) -> tuple[str, set[str]]:
    """todos: id·task·owner·case_id·case_title, cases: id·title, record: id·title(스레드 답글일 때).

    프롬프트에 넣을 글과 쓸 수 있는 코드 집합을 돌려준다. 항목이 하나도 없으면 ("", 빈 집합).
    """
    lines = []
    if record:
        lines.append(f"R{record['id']}: 이 스레드의 기록 '{record['title']}'")
    for t in todos:
        lines.append(f"T{t['id']}: 할 일 '{t['task']}'" + (f" (담당 {t['owner']})" if t.get("owner") else "")
                     + (f" · 건 #{t['case_id']} {t['case_title']}" if t.get("case_title") else ""))
    for c in cases:
        lines.append(f"C{c['id']}: 건 #{c['id']} '{c['title']}' 전체")
    if not lines:
        return "", set()
    codes = {ln.split(":", 1)[0] for ln in lines}
    return BLOCK.format(lines=llm.mask("\n".join(lines))), codes


def parse(v, allowed: set[str]) -> list[str] | None:
    """LLM의 "command" 값. None이면 메모. 아니면 지울 대상 코드(비어 있으면 대상을 못 찾음)."""
    if not isinstance(v, dict) or str(v.get("action", "")).strip().lower() != "delete":
        return None
    raw = v.get("targets") or []
    if not isinstance(raw, list):
        raw = [raw]
    codes = []
    for x in raw:
        code = str(x).strip().upper().lstrip("#")
        if code in allowed and code not in codes:
            codes.append(code)
    return codes
