"""
LaTeX question file parser for the workbench.

Parses files with custom commands:
  wxexample{...} - single question unit
  wxexamples{...wxcase{...}wxcase{...}...} - compound question unit
  thisid{ID}     - question ID (7-digit)
  options{A}{B}{C}{D} - multiple choice options
  picr{includegraphics[...]{path}} - image references
  blank{Xem}     - fill-in-the-blank
  makebox{...}   - blank space (Chinese exam style)

Answer files:
  wxexanswer{...} / wxexanswers{...}
  answer{thisid{ID} letter} / answers{thisid{ID} letter}
  solution{...} / solutions{...}
"""

import re
from dataclasses import dataclass, field
from typing import Optional


# ──────────────────────────────────────────────
# Data classes
# ──────────────────────────────────────────────

@dataclass
class SubQuestion:
    thisid: str
    stem_latex: str
    answer: Optional[str] = None
    solution_latex: Optional[str] = None
    options: Optional[dict] = None
    images: list = field(default_factory=list)


@dataclass
class ParsedUnit:
    primary_question_id: str
    unit_type: str          # "single" | "compound"
    question_type: str      # "single" | "compound"
    subject: Optional[str] = None
    module: Optional[str] = None
    stem_latex: Optional[str] = None
    answer: Optional[str] = None
    solution_latex: Optional[str] = None
    options: Optional[dict] = None
    images: list = field(default_factory=list)
    sub_questions: list = field(default_factory=list)  # List[SubQuestion]
    order_index: int = 0


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────

def _strip_trailing_percent(text: str) -> str:
    """Remove trailing % comments from lines (LaTeX style)."""
    lines = []
    for line in text.splitlines():
        stripped = re.sub(r'%\s*$', '', line)
        lines.append(stripped)
    return '\n'.join(lines)


def _extract_block(text: str, start: int) -> tuple[str, int]:
    """
    Given text and a position just before or at '{', extract the balanced
    braced content. Returns (content_inside_braces, end_position).
    """
    i = text.index('{', start)
    depth = 1
    i += 1
    buf = []
    while i < len(text) and depth > 0:
        ch = text[i]
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                break
        buf.append(ch)
        i += 1
    return ''.join(buf), i + 1


def _extract_thisid(content: str) -> Optional[str]:
    m = re.search(r'\\thisid\{(\d+)\}', content)
    return m.group(1) if m else None


def _extract_all_thisids(content: str) -> list:
    return re.findall(r'\\thisid\{(\d+)\}', content)


def _extract_images(content: str) -> list:
    """Extract image paths from picr/includegraphics patterns."""
    return re.findall(r'\\includegraphics\[.*?\]\{([^}]+)\}', content)


def _extract_options(content: str) -> Optional[dict]:
    """Parse the options block into a dict."""
    pos = content.find(r'\options')
    if pos == -1:
        return None
    labels = ['A', 'B', 'C', 'D']
    options = {}
    cursor = pos + len(r'\options')
    for label in labels:
        if cursor >= len(content):
            break
        while cursor < len(content) and content[cursor] in ' \t\n%':
            if content[cursor] == '%':
                while cursor < len(content) and content[cursor] != '\n':
                    cursor += 1
            else:
                cursor += 1
        if cursor >= len(content) or content[cursor] != '{':
            break
        block, cursor = _extract_block(content, cursor)
        # Clean up the label prefix like "A. " or "B."
        block = re.sub(r'^[A-D]\.\s*', '', block.strip())
        # Clean option content (resolve image refs, blanks, etc.)
        block = _clean_latex_content(block)
        options[label] = block.strip()
    return options if options else None


def _detect_question_type(content: str, options: Optional[dict]) -> str:
    """Question type is simply 'single' — compound is set separately."""
    return "single"


def _clean_latex_content(text: str) -> str:
    """
    Clean custom LaTeX commands, converting them to pure LaTeX + image markers.
    This is the core data-cleaning function that the reference app does well.
    """
    # 0. Remove stale \r carriage returns first
    text = text.replace('\r', '')
    
    # 1. Replace \picr{\includegraphics[...]{path}} with an image marker
    text = _replace_picr_blocks(text)
    
    # 2. Replace \makebox{...} with just underscores (original text has surrounding parens)
    text = re.sub(r'\\makebox\{[^}]*\}', '____', text)
    
    # 3. Replace \blank{Xem} with ______
    text = re.sub(r'\\blank\{[^}]*\}', '______', text)
    
    # 4. Remove \examlogo, \iseven
    text = re.sub(r'\\examlogo\s*', '', text)
    text = re.sub(r'\\iseven\s*', '', text)
    
    # 5. Handle \CJKunderline*{...} — two cases:
    #    a) Blank markers like \CJKunderline*{　　1　　} → ____1____
    #    b) Underlined text like \CJKunderline*{abruptly} → abruptly
    def _replace_cjk_underline(m):
        inner = m.group(1)
        # Strip fullwidth spaces and check what remains
        stripped = inner.replace('\u3000', '').strip()
        if not stripped or stripped.isdigit():
            # It's a blank marker (empty or just a number like "1")
            return f'____{stripped}____' if stripped else '______'
        # It's real underlined text — keep as-is
        return stripped
    text = re.sub(r'\\CJKunderline\*?\{([^}]*)\}', _replace_cjk_underline, text)
    
    # 5b. Strip other CJK/custom formatting commands → keep content
    text = re.sub(r'\\CJKunderdot\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\uwave\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\wb(?:center|right)\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\emph\{([^}]*)\}', r'\1', text)
    
    # 6. Remove \thiszql{...} (internal metadata)
    text = re.sub(r'\\thiszql\{[^}]*\}\s*', '', text)
    
    # 7. Convert HTML <sup>X</sup> -> ^{X} and <sub>X</sub> -> _{X}
    text = re.sub(r'<sup>(.*?)</sup>', r'^{\1}', text)
    text = re.sub(r'<sub>(.*?)</sub>', r'_{\1}', text)
    
    # 8. Remove leading question numbers like "1. " or "9. " at the very start
    text = re.sub(r'^\d+\.\s+', '', text.strip())
    
    # 9. Convert LaTeX line break \\ to actual newline
    text = re.sub(r'\\\\\s*', '\n', text)
    
    # 10. Replace full-width spaces with normal space (preserve word boundaries)
    text = re.sub(r'\u3000+', ' ', text)
    
    return text.strip()


def _replace_picr_blocks(text: str) -> str:
    """
    Replace \picr{\includegraphics[scale=1]{path}} with ![img](path)
    Uses balanced brace matching to handle nested braces properly.
    """
    result = []
    i = 0
    while i < len(text):
        # Look for \picr{
        if text[i:i+5] == r'\picr' and i + 5 < len(text) and text[i+5] == '{':
            # Extract the full balanced content of \picr{...}
            try:
                inner, end_pos = _extract_block(text, i + 5)
                # From inner, extract the image path
                img_match = re.search(r'\\includegraphics\[.*?\]\{([^}]+)\}', inner)
                if img_match:
                    img_path = img_match.group(1)
                    result.append(f'![img]({img_path})')
                else:
                    result.append(inner)  # fallback
                i = end_pos
            except (ValueError, IndexError):
                result.append(text[i])
                i += 1
        # Also handle bare \includegraphics without \picr wrapper
        elif text[i:i+18] == r'\includegraphics[':
            img_match = re.match(r'\\includegraphics\[.*?\]\{([^}]+)\}', text[i:])
            if img_match:
                img_path = img_match.group(1)
                result.append(f'![img]({img_path})')
                i += img_match.end()
            else:
                result.append(text[i])
                i += 1
        else:
            result.append(text[i])
            i += 1
    return ''.join(result)


def _clean_stem(content: str) -> str:
    """Remove thisid, options block, and clean up stem content."""
    # Remove \thisid{...}
    stem = re.sub(r'\\thisid\{\d+\}%?\s*', '', content)
    # Remove options block
    stem = _remove_options_block(stem)
    # Apply general LaTeX cleaning
    stem = _clean_latex_content(stem)
    return stem


def _clean_solution(content: str) -> str:
    """Clean solution text: resolve image references, remove artifacts."""
    content = _clean_latex_content(content)
    return content


def _remove_options_block(content: str) -> str:
    """Remove the entire options{}{}{}{} block from content."""
    pos = content.find(r'\options')
    if pos == -1:
        return content
    cursor = pos + len(r'\options')
    for _ in range(4):
        while cursor < len(content) and content[cursor] in ' \t\n%':
            if content[cursor] == '%':
                while cursor < len(content) and content[cursor] != '\n':
                    cursor += 1
            else:
                cursor += 1
        if cursor >= len(content) or content[cursor] != '{':
            break
        _, cursor = _extract_block(content, cursor)
    return content[:pos] + content[cursor:]


def _split_wxcases(content: str) -> list:
    """Split a wxexamples block into (preamble, [wxcase_contents])."""
    cases = []
    pattern = r'\\wxcase\{'
    for m in re.finditer(pattern, content):
        block_content, _ = _extract_block(content, m.start() + len(r'\wxcase'))
        cases.append(block_content)
    first_case = re.search(r'\\wxcase\{', content)
    preamble = content[:first_case.start()].strip() if first_case else content.strip()
    return preamble, cases


# ──────────────────────────────────────────────
# Question file parser
# ──────────────────────────────────────────────

def parse_question_file(text: str) -> tuple[str, str, list]:
    """
    Parse a question file.
    Returns: (subject, module, [ParsedUnit])
    """
    text = _strip_trailing_percent(text)

    subject_m = re.search(r'\\chapter\{([^}]+)\}', text, re.DOTALL)
    subject = subject_m.group(1).strip() if subject_m else None

    module_m = re.search(r'\\module\{([^}]*)\}', text, re.DOTALL)
    module = module_m.group(1).strip() if module_m else None

    units = []
    order = 0

    for m in re.finditer(r'\\(wxexample|wxexamples)\{', text):
        cmd = m.group(1)
        block_content, _ = _extract_block(text, m.start() + len('\\' + cmd))
        block_content = _strip_trailing_percent(block_content)

        if cmd == 'wxexample':
            unit = _parse_single_unit(block_content, subject, module, order)
        else:
            unit = _parse_compound_unit(block_content, subject, module, order)

        if unit:
            units.append(unit)
            order += 1

    return subject, module, units


def _parse_single_unit(content: str, subject: str, module: str, order: int) -> Optional[ParsedUnit]:
    thisid = _extract_thisid(content)
    if not thisid:
        return None

    images = _extract_images(content)
    options = _extract_options(content)
    stem = _clean_stem(content)
    qtype = _detect_question_type(content, options)

    return ParsedUnit(
        primary_question_id=thisid,
        unit_type="single",
        question_type=qtype,
        subject=subject,
        module=module,
        stem_latex=stem,
        options=options,
        images=[{"path": p} for p in images],
        order_index=order,
    )


def _parse_compound_unit(content: str, subject: str, module: str, order: int) -> Optional[ParsedUnit]:
    preamble, case_contents = _split_wxcases(content)

    if not case_contents:
        return _parse_single_unit(content, subject, module, order)

    all_ids = _extract_all_thisids(content)
    if not all_ids:
        return None
    primary_id = all_ids[0]

    sub_questions = []
    for case_content in case_contents:
        case_content = _strip_trailing_percent(case_content)
        cid = _extract_thisid(case_content)
        images = _extract_images(case_content)
        options = _extract_options(case_content)
        stem = _clean_stem(case_content)
        sq = SubQuestion(
            thisid=cid or "",
            stem_latex=stem,
            options=options,
            images=[{"path": p} for p in images],
        )
        sub_questions.append(sq)

    preamble_images = _extract_images(preamble)
    preamble_cleaned = _clean_latex_content(preamble)
    # Remove thisid from preamble
    preamble_cleaned = re.sub(r'\\thisid\{\d+\}%?\s*', '', preamble_cleaned)

    return ParsedUnit(
        primary_question_id=primary_id,
        unit_type="compound",
        question_type="compound",
        subject=subject,
        module=module,
        stem_latex=preamble_cleaned.strip(),
        images=[{"path": p} for p in preamble_images],
        sub_questions=sub_questions,
        order_index=order,
    )


# ──────────────────────────────────────────────
# Answer file parser
# ──────────────────────────────────────────────

def parse_answer_file(text: str) -> dict:
    """
    Parse an answer file.
    Returns: {thisid: {"answer": str, "solution": str}}
    """
    text = _strip_trailing_percent(text)
    results = {}

    for m in re.finditer(r'\\wxexanswers?\{', text):
        block_start = m.start() + len(m.group(0)) - 1
        block_content, _ = _extract_block(text, block_start)
        block_content = _strip_trailing_percent(block_content)
        _parse_answer_block(block_content, results)

    return results


def _parse_answer_block(content: str, results: dict):
    """Extract answer and solution from a wxexanswer/wxexanswers block."""
    answer_blocks = _find_command_blocks(content, r'\\answers?')
    solution_blocks = _find_command_blocks(content, r'\\solutions?')

    if not answer_blocks:
        return

    solution_text = _clean_solution(solution_blocks[0].strip()) if solution_blocks else ""

    for i, ans_block in enumerate(answer_blocks):
        thisid_m = re.search(r'\\thisid\{(\d+)\}', ans_block)
        if not thisid_m:
            continue
        thisid = thisid_m.group(1)
        answer_letter = re.sub(r'\\thisid\{\d+\}', '', ans_block).strip()
        # Convert [#] separator to / for display (e.g. "which[#]that" -> "which/that")
        answer_letter = answer_letter.replace('[#]', '/').strip()
        # Clean LaTeX spacing commands for display (e.g. \quad -> space)
        answer_letter = re.sub(r'\\quad\b', ' ', answer_letter)
        
        # For multi-answer (wxexanswers), each answer might have its own solution
        sol = ""
        if len(solution_blocks) > i:
            sol = _clean_solution(solution_blocks[i].strip())
        elif len(solution_blocks) == 1:
            sol = solution_text
        
        if thisid not in results:
            results[thisid] = {
                "answer": answer_letter,
                "solution": sol,
            }


def _find_command_blocks(text: str, pattern: str) -> list:
    """Find all blocks for a given LaTeX command like \\answer or \\solution."""
    blocks = []
    for m in re.finditer(pattern + r'\{', text):
        brace_pos = m.start() + len(m.group(0)) - 1
        try:
            content, _ = _extract_block(text, brace_pos)
            blocks.append(content)
        except (ValueError, IndexError):
            pass
    return blocks
