import os
import re
import time
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

# Add any IndiaBIX Civil Engineering topic URLs you want on your site here:
TOPICS = [
    {
        "title": "RCC Structures Design",
        "slug": "rcc-structures-design",
        "category": "Civil Engineering",
        "url": "https://www.indiabix.com/civil-engineering/rcc-structures-design/",
    },
    # Example for adding another subject later:
    # {
    #     "title": "Strength of Materials",
    #     "slug": "strength-of-materials",
    #     "category": "Civil Engineering",
    #     "url": "https://www.indiabix.com/civil-engineering/strength-of-materials/",
    # },
]

OUTPUT_DIR = "docs"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

session = requests.Session()
session.headers.update(HEADERS)


def get_soup(url: str) -> BeautifulSoup:
    resp = session.get(url, timeout=15)
    resp.raise_for_status()
    time.sleep(1.2)
    return BeautifulSoup(resp.text, "html.parser")


def discover_sections(start_url: str) -> list[tuple[str, str]]:
    soup = get_soup(start_url)
    sections = []
    seen_urls = set()
    base_path = start_url.rstrip("/")

    for a in soup.find_all("a", href=True):
        href = urljoin(start_url, a["href"]).split("?")[0]
        text = a.get_text(" ", strip=True)
        if base_path in href and "#" not in href:
            if "Section" in text or href.rstrip("/") == base_path:
                if href not in seen_urls:
                    seen_urls.add(href)
                    label = text if "Section" in text else "Section 1"
                    sections.append((label, href))

    if not sections:
        sections.append(("Section 1", start_url))
    return sections


def parse_questions(soup: BeautifulSoup, page_url: str) -> list[dict]:
    extracted = []
    for block in soup.select("div.bix-div-container"):
        q_num_el = block.select_one("div.bix-td-qno")
        q_txt_el = block.select_one("div.bix-td-qtxt")
        if not q_txt_el:
            continue

        q_num = q_num_el.get_text(strip=True) if q_num_el else ""
        for img in q_txt_el.find_all("img", src=True):
            img["src"] = urljoin(page_url, img["src"])
        q_html = q_txt_el.decode_contents().strip()

        ans_input = block.select_one("input[id^='hdnAnswer']")
        correct_letter = (
            ans_input["value"].strip().upper()
            if ans_input and ans_input.has_attr("value")
            else ""
        )

        options = []
        for row in block.select("div.bix-tbl-options div.bix-opt-row"):
            opt_letter_el = row.select_one("div.bix-td-option")
            opt_val_el = row.select_one("div.bix-td-option-val")
            if opt_letter_el and opt_val_el:
                raw_letter = opt_letter_el.get_text(strip=True).replace(".", "").upper()
                match = re.search(r"[A-D]", raw_letter)
                letter = match.group(0) if match else raw_letter
                for img in opt_val_el.find_all("img", src=True):
                    img["src"] = urljoin(page_url, img["src"])
                options.append(
                    {
                        "letter": letter,
                        "html": opt_val_el.decode_contents().strip(),
                        "is_correct": (letter == correct_letter),
                    }
                )

        exp_el = block.select_one("div.bix-ans-description")
        if exp_el:
            for img in exp_el.find_all("img", src=True):
                img["src"] = urljoin(page_url, img["src"])
            explanation_html = exp_el.decode_contents().strip()
        else:
            explanation_html = "<em>No detailed explanation provided.</em>"

        discuss_link = ""
        for a in block.find_all("a", href=True):
            if "discussion" in a["href"].lower() or "discuss" in a.get_text(strip=True).lower():
                discuss_link = urljoin(page_url, a["href"])
                break

        extracted.append(
            {
                "number": q_num,
                "question_html": q_html,
                "options": options,
                "correct_letter": correct_letter,
                "explanation_html": explanation_html,
                "discuss_link": discuss_link,
            }
        )
    return extracted


def crawl_section(section_url: str) -> list[dict]:
    all_questions = []
    visited = set()
    current_url = section_url

    while current_url and current_url not in visited:
        print(f"   Fetching: {current_url}")
        visited.add(current_url)
        soup = get_soup(current_url)
        all_questions.extend(parse_questions(soup, current_url))

        next_url = None
        for a in soup.select("ul.pagination a.page-link, div.mx-pager a"):
            if "next" in a.get_text(strip=True).lower() and a.has_attr("href"):
                candidate = urljoin(current_url, a["href"])
                if candidate not in visited and "#" not in a["href"]:
                    next_url = candidate
                    break
        current_url = next_url

    return all_questions


SHARED_CSS = """
    :root {
        --bix-green: #5c9624;
        --bix-green-dark: #497a1b;
        --bix-green-light: #eef6e6;
        --bix-border: #e0e0e0;
        --bix-bg: #f5f5f5;
        --bix-text: #333333;
        --bix-muted: #666666;
    }
    * { box-sizing: border-box; }
    body {
        font-family: Arial, Helvetica, sans-serif;
        font-size: 15px;
        line-height: 1.65;
        margin: 0;
        padding: 0;
        background: var(--bix-bg);
        color: var(--bix-text);
    }
    /* IndiaBIX Top Header */
    .bix-header {
        background: #ffffff;
        border-bottom: 3px solid var(--bix-green);
        padding: 12px 20px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.06);
    }
    .bix-header-inner {
        max-width: 980px;
        margin: 0 auto;
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        align-items: center;
        gap: 12px;
    }
    .bix-logo {
        font-size: 24px;
        font-weight: 800;
        text-decoration: none;
        letter-spacing: -0.5px;
    }
    .bix-logo .india { color: #333333; }
    .bix-logo .bix { color: var(--bix-green); }
    .bix-logo .tag {
        font-size: 12px;
        font-weight: normal;
        color: var(--bix-muted);
        margin-left: 8px;
    }
    .bix-container {
        max-width: 980px;
        margin: 18px auto;
        padding: 0 14px;
    }
    /* Breadcrumb Bar */
    .bix-breadcrumb {
        background: #ffffff;
        border: 1px solid var(--bix-border);
        border-radius: 4px;
        padding: 9px 14px;
        font-size: 13px;
        color: var(--bix-muted);
        margin-bottom: 14px;
    }
    .bix-breadcrumb a {
        color: var(--bix-green-dark);
        text-decoration: none;
        font-weight: 600;
    }
    .bix-breadcrumb a:hover { text-decoration: underline; }

    /* Toolbar (Search + Quiz Toggle) */
    .bix-toolbar {
        background: #ffffff;
        border: 1px solid var(--bix-border);
        border-radius: 4px;
        padding: 10px 14px;
        margin-bottom: 14px;
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
        align-items: center;
    }
    #searchBox {
        flex: 1;
        min-width: 220px;
        padding: 8px 12px;
        border: 1px solid #cccccc;
        border-radius: 4px;
        font-size: 14px;
    }
    #searchBox:focus { outline: none; border-color: var(--bix-green); }
    .bix-btn {
        background: var(--bix-green);
        color: #ffffff;
        border: none;
        border-radius: 4px;
        padding: 8px 14px;
        font-size: 13px;
        font-weight: 600;
        cursor: pointer;
    }
    .bix-btn:hover { background: var(--bix-green-dark); }

    /* Section Tabs (Sticky like IndiaBIX section pills) */
    .section-tabs {
        position: sticky;
        top: 0;
        z-index: 99;
        background: #ffffff;
        border: 1px solid var(--bix-border);
        border-radius: 4px;
        padding: 10px 12px;
        margin-bottom: 16px;
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
    }
    .section-tabs a {
        text-decoration: none;
        font-size: 13px;
        color: var(--bix-green-dark);
        background: #f9fbf7;
        border: 1px solid #cde0ba;
        padding: 4px 10px;
        border-radius: 3px;
        font-weight: 600;
    }
    .section-tabs a:hover {
        background: var(--bix-green);
        color: #ffffff;
        border-color: var(--bix-green);
    }

    /* Section Heading */
    .section-header {
        background: #ffffff;
        border: 1px solid var(--bix-border);
        border-left: 4px solid var(--bix-green);
        padding: 10px 14px;
        margin: 24px 0 12px 0;
        font-size: 16px;
        font-weight: 700;
        color: #222222;
        border-radius: 3px;
    }

    /* IndiaBIX Question Card */
    .bix-div-container {
        background: #ffffff;
        border: 1px solid var(--bix-border);
        border-radius: 4px;
        padding: 16px 18px;
        margin-bottom: 14px;
    }
    .bix-q-row {
        display: flex;
        align-items: flex-start;
        gap: 10px;
        margin-bottom: 14px;
        font-size: 15px;
        color: #111111;
    }
    .bix-td-qno {
        font-weight: 700;
        color: var(--bix-green-dark);
        min-width: 28px;
    }
    .bix-td-qtxt { flex: 1; }

    /* Options Table matching IndiaBIX circular A/B/C/D badges */
    .bix-tbl-options {
        display: flex;
        flex-direction: column;
        gap: 8px;
        margin-left: 34px;
        margin-bottom: 14px;
    }
    .bix-opt-row {
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 6px 10px;
        border-radius: 4px;
        border: 1px solid transparent;
    }
    .opt-circle {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 24px;
        height: 24px;
        border-radius: 50%;
        border: 1.5px solid #999999;
        font-size: 12px;
        font-weight: 700;
        color: #444444;
        flex-shrink: 0;
    }
    body:not(.quiz-mode) .bix-opt-row.is-correct {
        background: var(--bix-green-light);
        border-color: #b7d996;
    }
    body:not(.quiz-mode) .bix-opt-row.is-correct .opt-circle {
        background: var(--bix-green);
        border-color: var(--bix-green);
        color: #ffffff;
    }
    body:not(.quiz-mode) .bix-opt-row.is-correct .opt-text {
        font-weight: 700;
        color: #2c4d0d;
    }

    /* IndiaBIX Expanded Answer & Explanation Box */
    .bix-div-answer {
        margin-left: 34px;
        background: #fafafa;
        border: 1px solid #e6e6e6;
        border-left: 3px solid var(--bix-green);
        border-radius: 3px;
        padding: 12px 14px;
        font-size: 14px;
    }
    body.quiz-mode .bix-div-answer { display: none; }
    .bix-ans-label {
        font-weight: 700;
        color: var(--bix-green-dark);
        margin-bottom: 6px;
    }
    .bix-ans-label span { color: #222222; }
    .bix-exp-heading {
        font-weight: 700;
        color: var(--bix-green-dark);
        margin-top: 8px;
        margin-bottom: 4px;
    }
    .bix-ans-description { color: #333333; }

    /* Bottom Action Bar (Discuss in Forum link like IndiaBIX) */
    .bix-footer-links {
        margin-top: 10px;
        padding-top: 8px;
        border-top: 1px dashed #dddddd;
        display: flex;
        gap: 16px;
        font-size: 13px;
    }
    .bix-discuss-link {
        color: var(--bix-green-dark);
        text-decoration: none;
        font-weight: 600;
    }
    .bix-discuss-link:hover { text-decoration: underline; }
    img { max-width: 100%; height: auto; vertical-align: middle; }

    @media (max-width: 600px) {
        .bix-tbl-options, .bix-div-answer { margin-left: 0; }
    }
"""


def render_topic_page(topic: dict, sections_data: list[dict], out_path: str):
    nav_links = "\n".join(
        f'<a href="#sec-{i}">{sec["title"]} ({len(sec["questions"])})</a>'
        for i, sec in enumerate(sections_data, 1)
    )

    body_blocks = []
    for i, sec in enumerate(sections_data, 1):
        cards = []
        for q in sec["questions"]:
            opts_html = ""
            for opt in q["options"]:
                cls = "bix-opt-row is-correct" if opt["is_correct"] else "bix-opt-row"
                opts_html += (
                    f'<div class="{cls}">'
                    f'<span class="opt-circle">{opt["letter"]}</span>'
                    f'<span class="opt-text">{opt["html"]}</span>'
                    f'</div>\n'
                )

            discuss_html = (
                f'<div class="bix-footer-links">'
                f'<a class="bix-discuss-link" href="{q["discuss_link"]}" target="_blank" rel="noopener">'
                f'💬 Discuss in Forum / View Comments ↗</a>'
                f'</div>'
                if q["discuss_link"]
                else ""
            )

            cards.append(
                f"""
            <div class="bix-div-container">
                <div class="bix-q-row">
                    <div class="bix-td-qno">{q["number"]}</div>
                    <div class="bix-td-qtxt">{q["question_html"]}</div>
                </div>
                <div class="bix-tbl-options">
                    {opts_html}
                </div>
                <div class="bix-div-answer">
                    <div class="bix-ans-label">Answer: <span>Option {q["correct_letter"]}</span></div>
                    <div class="bix-exp-heading">Explanation:</div>
                    <div class="bix-ans-description">{q["explanation_html"]}</div>
                    {discuss_html}
                </div>
            </div>
            """
            )

        body_blocks.append(
            f"""
        <section id="sec-{i}">
            <div class="section-header">{topic["title"]} - {sec["title"]}</div>
            {''.join(cards)}
        </section>
        """
        )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{topic["title"]} - {topic["category"]} Questions and Answers</title>
<style>{SHARED_CSS}</style>
</head>
<body>
    <header class="bix-header">
        <div class="bix-header-inner">
            <a class="bix-logo" href="index.html">
                <span class="india">Civil</span><span class="bix">BIX</span>
                <span class="tag">All-in-One Study Archive</span>
            </a>
            <button class="bix-btn" id="modeBtn" onclick="toggleMode()">Hide Answers (Practice Mode)</button>
        </div>
    </header>

    <div class="bix-container">
        <div class="bix-breadcrumb">
            <a href="index.html">Home</a> &raquo;
            <a href="index.html">{topic["category"]}</a> &raquo;
            <strong>{topic["title"]}</strong>
        </div>

        <div class="bix-toolbar">
            <input type="text" id="searchBox" placeholder="Filter questions by keyword (e.g., IS 456, shear, beam)..." onkeyup="filterQuestions()">
        </div>

        <nav class="section-tabs">{nav_links}</nav>

        {''.join(body_blocks)}
    </div>

<script>
function toggleMode() {{
    document.body.classList.toggle('quiz-mode');
    const btn = document.getElementById('modeBtn');
    btn.textContent = document.body.classList.contains('quiz-mode')
        ? 'Show All Answers & Explanations'
        : 'Hide Answers (Practice Mode)';
}}

function filterQuestions() {{
    const q = document.getElementById('searchBox').value.toLowerCase();
    document.querySelectorAll('.bix-div-container').forEach(card => {{
        card.style.display = card.innerText.toLowerCase().includes(q) ? '' : 'none';
    }});
}}
</script>
</body>
</html>"""

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)


def render_index_page(built_topics: list[dict], out_path: str):
    cards_html = "\n".join(
        f"""
        <a class="topic-item" href="{t['slug']}.html">
            <div class="topic-folder">📁 {t['title']}</div>
            <div class="topic-meta">{t['section_count']} Sections &bull; {t['question_count']} Questions</div>
        </a>
        """
        for t in built_topics
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Civil Engineering Questions and Answers</title>
<style>
{SHARED_CSS}
.index-box {{
    background: #ffffff;
    border: 1px solid var(--bix-border);
    border-radius: 4px;
    padding: 18px 20px;
}}
.index-box h1 {{
    margin: 0 0 14px 0;
    font-size: 20px;
    color: var(--bix-green-dark);
    border-bottom: 1px solid var(--bix-border);
    padding-bottom: 10px;
}}
.topic-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 12px;
}}
.topic-item {{
    display: block;
    padding: 12px 14px;
    border: 1px solid #e5e5e5;
    border-left: 3px solid var(--bix-green);
    border-radius: 3px;
    text-decoration: none;
    background: #fcfdfc;
}}
.topic-item:hover {{
    background: var(--bix-green-light);
    border-color: var(--bix-green);
}}
.topic-folder {{
    font-weight: 700;
    color: var(--bix-green-dark);
    font-size: 15px;
    margin-bottom: 4px;
}}
.topic-meta {{
    font-size: 13px;
    color: var(--bix-muted);
}}
</style>
</head>
<body>
    <header class="bix-header">
        <div class="bix-header-inner">
            <a class="bix-logo" href="index.html">
                <span class="india">Civil</span><span class="bix">BIX</span>
                <span class="tag">All-in-One Study Archive</span>
            </a>
        </div>
    </header>

    <div class="bix-container">
        <div class="bix-breadcrumb">
            <a href="index.html">Home</a> &raquo; <strong>Civil Engineering</strong>
        </div>

        <div class="index-box">
            <h1>Civil Engineering — Topics List</h1>
            <div class="topic-grid">{cards_html}</div>
        </div>
    </div>
</body>
</html>"""

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)


if __name__ == "__main__":
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    built_summary = []

    for topic in TOPICS:
        print(f"\n=== Building: {topic['title']} ===")
        sections = discover_sections(topic["url"])
        sections_data = []
        total_qs = 0

        for sec_title, sec_url in sections:
            print(f"Crawling {sec_title}...")
            qs = crawl_section(sec_url)
            total_qs += len(qs)
            sections_data.append({"title": sec_title, "questions": qs})

        topic_file = os.path.join(OUTPUT_DIR, f"{topic['slug']}.html")
        render_topic_page(topic, sections_data, topic_file)

        built_summary.append(
            {
                "title": topic["title"],
                "slug": topic["slug"],
                "section_count": len(sections_data),
                "question_count": total_qs,
            }
        )

    render_index_page(built_summary, os.path.join(OUTPUT_DIR, "index.html"))
    print(f"\nDone! Open '{OUTPUT_DIR}/index.html' to preview, or push to GitHub Pages.")