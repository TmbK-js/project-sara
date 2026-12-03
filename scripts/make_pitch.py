"""Build docs/pitch.pptx (8 slides) from results/benchmark.json + charts."""
import json
import os
import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RES = os.path.join(ROOT, "results")
data = json.load(open(os.path.join(RES, "benchmark.json")))
full = data["sizes"][-1]
Q = full["queries_s"]

NAVY = RGBColor(0x14, 0x2B, 0x4F)
BLUE = RGBColor(0x2A, 0x6F, 0xDB)
ORANGE = RGBColor(0xE8, 0x83, 0x3A)
GREY = RGBColor(0x5F, 0x66, 0x70)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def text(slide, x, y, w, h, s, size=20, color=NAVY, bold=False, align=None):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    lines = s if isinstance(s, list) else [s]
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.font.size = Pt(size)
        p.font.color.rgb = color
        p.font.bold = bold
        p.space_after = Pt(6)
        if align:
            p.alignment = align
    return tb


def header(slide, title, kicker, speaker):
    bar = slide.shapes.add_shape(1, 0, 0, prs.slide_width, Inches(0.12))
    bar.fill.solid(); bar.fill.fore_color.rgb = BLUE; bar.line.fill.background()
    text(slide, 0.6, 0.35, 12, 0.5, kicker.upper(), 13, BLUE, True)
    text(slide, 0.6, 0.7, 12, 1.0, title, 32, NAVY, True)
    text(slide, 10.3, 6.9, 2.8, 0.4, f"🎤 {speaker}", 12, GREY)


def notes(slide, s):
    slide.notes_slide.notes_text_frame.text = s


def stat(slide, x, y, big, small, color=BLUE):
    text(slide, x, y, 3.0, 0.9, big, 44, color, True)
    text(slide, x, y + 0.85, 3.0, 0.8, small, 14, GREY)


def ms(v):
    return f"{v * 1e3:,.1f} ms" if v >= 1e-3 else f"{v * 1e6:,.1f} µs"


x_exact = Q["exact"]["brute"] / Q["exact"]["index"]
x_auto = Q["autocomplete"]["brute"] / Q["autocomplete"]["index"]
x_fuzzy = Q["fuzzy_d2"]["brute"] / Q["fuzzy_d2"]["index"]
x_top = Q["topk_cp"]["brute"] / Q["topk_cp"]["index"]
x_range = Q["range"]["brute"] / Q["range"]["index"]
fo = data["bst_vs_avl"]["file_order"]
lru = data["lru"]["rows"]
lru1k = [r for r in lru if r["capacity"] == 1024][0]

# 1 ── Title / hook
s = prs.slides.add_slide(BLANK)
bg = s.shapes.add_shape(1, 0, 0, prs.slide_width, prs.slide_height)
bg.fill.solid(); bg.fill.fore_color.rgb = NAVY; bg.line.fill.background()
text(s, 0.8, 1.6, 11.5, 1.2, "Yucatán Data Labs", 54, WHITE, True)
text(s, 0.8, 2.7, 11.5, 1.0, "Postal search that answers before you finish typing", 28, RGBColor(0xC9, 0xD8, 0xF5))
text(s, 0.8, 4.3, 11.5, 1.6, [f"{data['rows']:,} settlements · 32,467 postal codes · 2,457 municipalities",
                              f"{x_exact:,.0f}× faster exact lookup · {x_auto:,.0f}× faster autocomplete"], 22, WHITE)
text(s, 0.8, 6.6, 11, 0.5, "Team: <names>   ·   Data structures pitch day", 14, RGBColor(0xC9, 0xD8, 0xF5))
notes(s, "SPEAKER 1 (30 s). Hook: 'Type 97000. The current system reads all 144,581 rows of the catalog "
         "before it answers. Ours goes to one slot in memory. We'll show you that live in 3 minutes.'")

# 2 ── Problem
s = prs.slides.add_slide(BLANK)
header(s, "Every query reads the whole country", "The problem", "Speaker 1")
stat(s, 0.8, 2.0, ms(Q["exact"]["brute"]), "per postal-code lookup\n(brute force, 144k rows)", ORANGE)
stat(s, 4.6, 2.0, ms(Q["autocomplete"]["brute"]), "per keystroke of autocomplete\n→ the UI feels frozen", ORANGE)
stat(s, 8.4, 2.0, f"{Q['fuzzy_d2']['brute']:.1f} s", "per typo-tolerant search\n(edit distance vs every name)", ORANGE)
text(s, 0.8, 4.6, 11.8, 2, ["Cost grows linearly with data: 10× more rows → 10× slower answers.",
                            "The raw catalog is also messy: 1,309 codes lost their leading zero, 1,327 duplicate rows."], 20)
notes(s, "SPEAKER 1. Concrete numbers from our benchmark on the real catalog. Mention the dirty-data finding: "
         "CDMX codes such as 01000 arrived as 1000. Our loader repairs and reports them.")

# 3 ── Solution architecture
s = prs.slides.add_slide(BLANK)
header(s, "One question → the right structure", "Our product", "Speaker 2")
rows = [("Exact code  ‘97000’", "Hash table, double hashing", "O(1)"),
        ("Range  ‘97000–97299’", "AVL tree, self-balancing", "O(log n + k)"),
        ("Autocomplete  ‘san jo…’", "Trie, first-child/next-sibling", "O(|p| + k)"),
        ("Typos  ‘meridda’", "Trie + Levenshtein pruning", "explores a small part of the trie"),
        ("Top-K municipalities", "Binary heap of size K", "O(n log K)"),
        ("Reach / route", "Graph + BFS / Dijkstra", "O((V+E) log V)"),
        ("Undo · batch · repeat", "2 stacks · queue · LRU cache", "O(1)")]
tbl = s.shapes.add_table(len(rows) + 1, 3, Inches(0.8), Inches(1.9), Inches(11.7), Inches(4.6)).table
for j, h in enumerate(("User asks", "We answer with", "Cost")):
    tbl.cell(0, j).text = h
for i, r in enumerate(rows, 1):
    for j, v in enumerate(r):
        tbl.cell(i, j).text = v
for i in range(len(rows) + 1):
    for j in range(3):
        for p in tbl.cell(i, j).text_frame.paragraphs:
            p.font.size = Pt(16)
tbl.columns[0].width, tbl.columns[1].width, tbl.columns[2].width = Inches(3.8), Inches(4.6), Inches(3.3)
notes(s, "SPEAKER 2. Main message: no structure is best at everything, so we build one index per question. "
         "Everything is written from scratch; Python's dict and sorted are only the benchmark baseline.")

# 4 ── Benchmark
s = prs.slides.add_slide(BLANK)
header(s, "Brute force grows with n. Our indexes stay flat.", "Proof: benchmark", "Speaker 2")
s.shapes.add_picture(os.path.join(RES, "queries.png"), Inches(0.4), Inches(1.8), width=Inches(12.5))
text(s, 0.8, 5.6, 12, 1.4, [f"Full catalog: exact {x_exact:,.0f}×  ·  autocomplete {x_auto:,.0f}×  ·  "
                            f"fuzzy {x_fuzzy:,.0f}×  ·  Top-K {x_top:,.0f}×  ·  range {x_range:,.0f}×",
                            "n = 1k / 10k / 50k / 144k, mean of 10–200 random queries each"], 18)
notes(s, "SPEAKER 2. Read the chart: log-log scale. The orange line (brute force) climbs with n; the blue line "
         "(index) stays nearly flat. Range has the smallest gain because it has to return hundreds of rows (k); "
         "the cost is output-sensitive.")

# 5 ── Booster: AVL
s = prs.slides.add_slide(BLANK)
header(s, "The catalog arrives sorted, and that breaks a plain BST", "Booster: AVL tree", "Speaker 3")
s.shapes.add_picture(os.path.join(RES, "bst_vs_avl.png"), Inches(0.4), Inches(1.8), width=Inches(8.2))
if fo:
    stat(s, 9.0, 2.0, f"{fo['BST']['height']:,}", f"plain BST height\n(file order, {fo['BST']['build_s']:.1f} s build)", ORANGE)
    stat(s, 9.0, 4.1, f"{fo['AVLTree']['height']}", f"AVL height\n({fo['AVLTree']['build_s']:.1f} s build)", BLUE)
notes(s, "SPEAKER 3. Explain one rotation with a hand drawing if asked. Four cases: LL, RR, LR, RL. "
         "On purely sorted input a BST is a linked list (height = n); AVL guarantees ≤ 1.44 log2 n.")

# 6 ── Booster: smart features
s = prs.slides.add_slide(BLANK)
header(s, "Built for real users: typos, repeats, and big files", "Boosters", "Speaker 3")
s.shapes.add_picture(os.path.join(RES, "lru.png"), Inches(0.4), Inches(1.8), width=Inches(6.2))
d = data["disk"]
text(s, 7.0, 1.9, 5.8, 4.8, [
    "Fuzzy search: 'meridda' → Mérida",
    f"   {x_fuzzy:,.0f}× faster than comparing against every name",
    f"LRU cache: {lru1k['hit_rate']:.0%} hit rate at 1,024 entries",
    f"   {lru1k['no_cache_s'] / lru1k['total_s']:.1f}× less time on a Zipf query mix",
    "Disk index: answers without loading the catalog into RAM",
    f"   {d['disk_lookup_s'] * 1e3:.2f} ms per lookup, {d['idx_reads_per_query']:.0f} seeks, "
    f"~{d['query_peak_bytes'] / 1024:.0f} KiB RAM"], 18)
notes(s, "SPEAKER 3. The cache works because real traffic is skewed: a few postal codes (downtown areas, "
         "malls) get most of the searches. The disk index is our plan B for a catalog 10× larger.")

# 7 ── Graph + live demo
s = prs.slides.add_slide(BLANK)
header(s, "Live demo: from search to logistics", "Graph + demo", "Speaker 4")
text(s, 0.8, 1.9, 6.0, 5, ["Graph: 2,457 municipalities",
                           "Edge = share a 3-digit postal district (same delivery area)",
                           "+ trunk edges between hubs (consecutive districts, state borders)",
                           "Weight = postal distance |median CP a − b| + 1",
                           "BFS: everything reachable in N hops",
                           "Dijkstra: Mérida → Cancún in 5 hops"], 18)
text(s, 7.2, 1.9, 5.6, 5, ["$ python cli.py", "cp 97000", "brute cp 97000", "auto san jose", "fuzzy meridda 2",
                           "range 97000 97299", "top 5", "reach Mérida, Yucatán 1",
                           "path Mérida, Yucatán -> Benito Juárez, Quintana Roo", "undo · redo · cache"], 16, BLUE)
notes(s, "SPEAKER 4 runs the demo (3 min). Script in docs/PITCH.md. If the laptop fails: screenshots in results/.")

# 8 ── Ask / roadmap
s = prs.slides.add_slide(BLANK)
header(s, "Ready to launch, with a clear path to scale", "Limits and next steps", "Everyone")
text(s, 0.8, 1.9, 5.8, 5, ["Honest limits", "• Pure Python: ~3× slower than C-backed sorted()",
                           "• Trie takes the most RAM (617k nodes)",
                           "• Postal distance ≠ kilometers",
                           "• Fuzzy cost grows with edit distance 2→3"], 18)
text(s, 7.0, 1.9, 5.8, 5, ["Next", "• Coordinates → haversine weights",
                           "• Compressed (radix) trie: fewer nodes",
                           "• B-tree disk index for 10M+ rows",
                           "• REST API in front of the engine"], 18, BLUE)
notes(s, "EVERYONE: each member says one sentence. Close: 'We replaced a scan of 144k rows with one "
         "structure per question, measured it, and it holds up on dirty and sorted data. Questions?'")

out = os.path.join(ROOT, "docs", "pitch.pptx")
prs.save(out)
print("saved", out)
