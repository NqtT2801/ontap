"""Parse question.md and emit a self-contained review.html for studying."""
import json
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

SRC = Path(__file__).parent / "question.md"
OUT = Path(__file__).parent / "index.html"

QNUM_RE = re.compile(r"^\s*(\d{1,3})\.\s*(.*)$")
OPT_RE = re.compile(r"^\s*([a-d])\.\s*(.+?)\s*$", re.IGNORECASE)
# Some option lines pack two true/false options on one line, e.g. "a. Đúng.   b. Sai."
TWO_OPT_RE = re.compile(r"^\s*a\.\s*(.+?)\s+b\.\s*(.+?)\s*$", re.IGNORECASE)
DOTS_RE = re.compile(r"^[\.\s]+$")

SECTION_MARKERS = [
    ("Phần mở đầu", "Phần mở đầu"),
    ("Phần I", "Phần I — Thiên Chúa, Đấng Tạo Hóa"),
    ("Phần II", "Phần II — Chúa Giêsu, Đấng Cứu Thế"),
    ("PHẦN III", "Phần III — Chúa Thánh Thần, Đấng Thánh Hóa"),
    ("Phần III", "Phần III — Chúa Thánh Thần, Đấng Thánh Hóa"),
]


def detect_section(line: str) -> str | None:
    s = line.strip()
    for marker, label in SECTION_MARKERS:
        if s == marker or s.startswith(marker + " "):
            return label
    return None


def split_sections(lines: list[str]) -> tuple[list[str], list[str]]:
    """Split source into question half and answer-key half."""
    for i, ln in enumerate(lines):
        if "Lời giải đáp" in ln:
            return lines[:i], lines[i + 1 :]
    raise RuntimeError("Could not find 'Lời giải đáp' marker")


def parse_questions(lines: list[str]) -> dict[int, dict]:
    questions: dict[int, dict] = {}
    current_section = "Phần mở đầu"
    current: dict | None = None

    def flush():
        if current is not None:
            questions[current["n"]] = current

    for raw in lines:
        line = raw.rstrip("\n")
        sec = detect_section(line)
        if sec:
            current_section = sec
            continue
        m = QNUM_RE.match(line)
        if m and not OPT_RE.match(line):
            # Start of a new question
            flush()
            n = int(m.group(1))
            current = {
                "n": n,
                "section": current_section,
                "text": m.group(2).strip(),
                "options": [],
            }
            continue
        if current is None:
            continue
        stripped = line.strip()
        if not stripped or DOTS_RE.match(stripped):
            continue
        two = TWO_OPT_RE.match(stripped)
        if two:
            current["options"].append(("a", two.group(1).strip().rstrip(".").strip()))
            current["options"].append(("b", two.group(2).strip().rstrip(".").strip()))
            continue
        opt = OPT_RE.match(stripped)
        if opt:
            letter = opt.group(1).lower()
            text = opt.group(2).strip().rstrip(".").strip()
            current["options"].append((letter, text))
            continue
        # Continuation of question text
        current["text"] = (current["text"] + " " + stripped).strip()

    flush()
    return questions


def parse_answers(lines: list[str]) -> dict[int, str]:
    answers: dict[int, str] = {}
    current_n: int | None = None
    for raw in lines:
        line = raw.rstrip("\n")
        if detect_section(line):
            continue
        m = QNUM_RE.match(line)
        if m:
            current_n = int(m.group(1))
            answers[current_n] = m.group(2).strip()
        else:
            stripped = line.strip()
            if not stripped or current_n is None:
                continue
            if stripped.startswith("+") or stripped.startswith("Gb."):
                continue
            answers[current_n] = (answers[current_n] + " " + stripped).strip()
    return answers


def answer_letter(ans: str) -> str | None:
    m = re.match(r"^([a-d])\.\s", ans, re.IGNORECASE)
    return m.group(1).lower() if m else None


def build_records(questions: dict[int, dict], answers: dict[int, str]) -> list[dict]:
    records = []
    for n in sorted(questions):
        q = questions[n]
        ans = answers.get(n, "").strip()
        records.append(
            {
                "n": n,
                "section": q["section"],
                "text": q["text"],
                "options": [{"letter": l, "text": t} for l, t in q["options"]],
                "answer": ans,
                "answerLetter": answer_letter(ans),
            }
        )
    return records


HTML_TEMPLATE = """<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ôn tập Giáo Lý Dự Tòng — 277 câu trắc nghiệm</title>
<style>
  :root {
    --bg: #f7f5ef;
    --card: #ffffff;
    --ink: #1e2230;
    --muted: #6b7280;
    --accent: #2563eb;
    --accent-soft: #dbeafe;
    --good: #16a34a;
    --good-soft: #dcfce7;
    --border: #e5e7eb;
    --shadow: 0 2px 8px rgba(0,0,0,0.06);
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    background: var(--bg);
    color: var(--ink);
    line-height: 1.55;
    padding: 24px 16px;
    min-height: 100vh;
  }
  .wrap { max-width: 760px; margin: 0 auto; }
  header {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 16px;
  }
  h1 {
    font-size: 18px;
    margin: 0;
    color: var(--muted);
    font-weight: 600;
  }
  .progress {
    font-size: 14px;
    color: var(--muted);
  }
  .progress strong { color: var(--ink); }
  .card {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 24px;
    box-shadow: var(--shadow);
  }
  .section-tag {
    display: inline-block;
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--accent);
    background: var(--accent-soft);
    padding: 4px 10px;
    border-radius: 999px;
    margin-bottom: 12px;
  }
  .qnum {
    font-size: 13px;
    color: var(--muted);
    margin-bottom: 6px;
  }
  .qtext {
    font-size: 18px;
    font-weight: 600;
    margin: 0 0 16px;
    white-space: pre-wrap;
  }
  ul.options {
    list-style: none;
    padding: 0;
    margin: 0 0 18px;
  }
  ul.options li {
    padding: 10px 12px;
    border: 1px solid var(--border);
    border-radius: 8px;
    margin-bottom: 8px;
    background: #fafafa;
    transition: background 0.15s, border-color 0.15s;
  }
  ul.options li .letter {
    display: inline-block;
    font-weight: 700;
    color: var(--muted);
    margin-right: 8px;
    min-width: 18px;
  }
  ul.options li.correct {
    background: var(--good-soft);
    border-color: var(--good);
  }
  ul.options li.correct .letter { color: var(--good); }
  .free-response {
    font-style: italic;
    color: var(--muted);
    margin: 0 0 18px;
  }
  .answer-box {
    border-top: 1px dashed var(--border);
    padding-top: 14px;
    margin-top: 10px;
    display: none;
    white-space: pre-wrap;
  }
  .answer-box.show { display: block; }
  .answer-box .label {
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--good);
    font-weight: 700;
    margin-bottom: 6px;
  }
  .answer-box .answer-text {
    font-weight: 600;
    color: var(--ink);
  }
  .controls {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    margin-top: 18px;
  }
  button, .btn {
    font: inherit;
    cursor: pointer;
    padding: 10px 16px;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: #fff;
    color: var(--ink);
    transition: background 0.15s, border-color 0.15s, color 0.15s;
  }
  button:hover:not(:disabled) {
    border-color: var(--accent);
    color: var(--accent);
  }
  button:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }
  button.primary {
    background: var(--accent);
    border-color: var(--accent);
    color: #fff;
  }
  button.primary:hover:not(:disabled) {
    background: #1d4ed8;
    color: #fff;
  }
  .jump {
    display: flex;
    align-items: center;
    gap: 6px;
    margin-left: auto;
  }
  .jump input {
    width: 70px;
    padding: 8px 10px;
    border-radius: 8px;
    border: 1px solid var(--border);
    font: inherit;
    text-align: center;
  }
  .hint {
    text-align: center;
    font-size: 12px;
    color: var(--muted);
    margin-top: 16px;
  }
  .hint kbd {
    background: #fff;
    border: 1px solid var(--border);
    border-bottom-width: 2px;
    border-radius: 4px;
    padding: 1px 6px;
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, monospace;
    font-size: 11px;
  }
  @media (max-width: 540px) {
    .qtext { font-size: 16px; }
    .card { padding: 18px; }
    .jump { margin-left: 0; width: 100%; justify-content: flex-end; }
  }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>Ôn tập Giáo Lý Dự Tòng</h1>
    <div class="progress">Câu <strong id="cur">1</strong> / <strong id="total">277</strong></div>
  </header>

  <main class="card" id="card">
    <span class="section-tag" id="section">Phần mở đầu</span>
    <div class="qnum" id="qnum">Câu 1</div>
    <p class="qtext" id="qtext"></p>
    <ul class="options" id="options"></ul>
    <p class="free-response" id="freeresp" style="display:none">Câu hỏi tự luận — hãy thử trả lời rồi xem đáp án.</p>

    <div class="answer-box" id="answerBox">
      <div class="label">Đáp án</div>
      <div class="answer-text" id="answerText"></div>
    </div>

    <div class="controls">
      <button id="prevBtn">← Câu trước</button>
      <button id="toggleBtn" class="primary">Hiện đáp án</button>
      <button id="nextBtn">Câu sau →</button>
      <div class="jump">
        <label for="jumpInput" style="font-size:13px;color:var(--muted)">Đến câu</label>
        <input id="jumpInput" type="number" min="1" max="277" inputmode="numeric">
        <button id="jumpBtn">Đi</button>
      </div>
    </div>
  </main>

  <p class="hint">
    Phím tắt: <kbd>←</kbd>/<kbd>→</kbd> chuyển câu · <kbd>Space</kbd> hoặc <kbd>Enter</kbd> hiện/ẩn đáp án
  </p>
</div>

<script id="data" type="application/json">__DATA__</script>
<script>
(function () {
  const QUESTIONS = JSON.parse(document.getElementById('data').textContent);
  const total = QUESTIONS.length;
  let idx = 0;
  let showAnswer = false;

  const els = {
    section: document.getElementById('section'),
    qnum: document.getElementById('qnum'),
    qtext: document.getElementById('qtext'),
    options: document.getElementById('options'),
    freeresp: document.getElementById('freeresp'),
    answerBox: document.getElementById('answerBox'),
    answerText: document.getElementById('answerText'),
    prevBtn: document.getElementById('prevBtn'),
    nextBtn: document.getElementById('nextBtn'),
    toggleBtn: document.getElementById('toggleBtn'),
    jumpInput: document.getElementById('jumpInput'),
    jumpBtn: document.getElementById('jumpBtn'),
    cur: document.getElementById('cur'),
    total: document.getElementById('total'),
  };

  els.total.textContent = total;

  function render() {
    const q = QUESTIONS[idx];
    els.section.textContent = q.section;
    els.qnum.textContent = 'Câu ' + q.n;
    els.qtext.textContent = q.text;
    els.cur.textContent = q.n;

    els.options.innerHTML = '';
    if (q.options && q.options.length) {
      els.freeresp.style.display = 'none';
      q.options.forEach(function (o) {
        const li = document.createElement('li');
        li.dataset.letter = o.letter;
        const sp = document.createElement('span');
        sp.className = 'letter';
        sp.textContent = o.letter + '.';
        li.appendChild(sp);
        li.appendChild(document.createTextNode(' ' + o.text));
        if (showAnswer && q.answerLetter === o.letter) {
          li.classList.add('correct');
        }
        els.options.appendChild(li);
      });
    } else {
      els.freeresp.style.display = 'block';
    }

    els.answerText.textContent = q.answer || '(không có đáp án)';
    els.answerBox.classList.toggle('show', showAnswer);
    els.toggleBtn.textContent = showAnswer ? 'Ẩn đáp án' : 'Hiện đáp án';

    els.prevBtn.disabled = idx === 0;
    els.nextBtn.disabled = idx === total - 1;
  }

  function go(newIdx, opts) {
    opts = opts || {};
    if (newIdx < 0 || newIdx >= total) return;
    idx = newIdx;
    if (!opts.keepAnswer) showAnswer = false;
    render();
  }

  els.prevBtn.addEventListener('click', function () { go(idx - 1); });
  els.nextBtn.addEventListener('click', function () { go(idx + 1); });
  els.toggleBtn.addEventListener('click', function () {
    showAnswer = !showAnswer;
    render();
  });

  function doJump() {
    const v = parseInt(els.jumpInput.value, 10);
    if (!isNaN(v) && v >= 1 && v <= total) {
      go(v - 1);
      els.jumpInput.value = '';
      els.jumpInput.blur();
    }
  }
  els.jumpBtn.addEventListener('click', doJump);
  els.jumpInput.addEventListener('keydown', function (e) {
    if (e.key === 'Enter') { e.preventDefault(); doJump(); }
  });

  document.addEventListener('keydown', function (e) {
    if (document.activeElement === els.jumpInput) return;
    if (e.key === 'ArrowLeft')  { e.preventDefault(); go(idx - 1); }
    else if (e.key === 'ArrowRight') { e.preventDefault(); go(idx + 1); }
    else if (e.key === ' ' || e.key === 'Enter') {
      e.preventDefault();
      showAnswer = !showAnswer;
      render();
    }
  });

  render();
})();
</script>
</body>
</html>
"""


def main():
    text = SRC.read_text(encoding="utf-8")
    lines = text.splitlines()
    q_lines, a_lines = split_sections(lines)
    questions = parse_questions(q_lines)
    answers = parse_answers(a_lines)

    missing_q = [n for n in range(1, 278) if n not in questions]
    missing_a = [n for n in range(1, 278) if n not in answers or not answers[n].strip()]
    if missing_q:
        print(f"WARNING: missing questions: {missing_q}")
    if missing_a:
        print(f"WARNING: missing answers: {missing_a}")

    records = build_records(questions, answers)
    print(f"Parsed {len(records)} questions.")
    # Sanity spot-checks
    for n in (1, 2, 29, 128, 277):
        r = next((x for x in records if x["n"] == n), None)
        if r:
            print(
                f"  #{n} [{r['section']}] options={len(r['options'])} "
                f"ans={'<empty>' if not r['answer'] else r['answer'][:60]}"
            )

    data_json = json.dumps(records, ensure_ascii=False)
    html = HTML_TEMPLATE.replace("__DATA__", data_json)
    OUT.write_text(html, encoding="utf-8")
    print(f"Wrote {OUT} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
