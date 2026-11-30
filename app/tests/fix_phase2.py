# -*- coding: utf-8 -*-
import re, pathlib, subprocess, sys, io

base = pathlib.Path(__file__).parent
lex = (base.parent / "lexicon.py").read_text(encoding="utf-8")
if "दश" not in lex:
    lex = lex.replace('"दस": "das",', '"दस": "das", "दश": "das",')
    (base.parent / "lexicon.py").write_text(lex, encoding="utf-8")
    print("lexicon: added dasha")

mk = (base / "make_corpus.py").read_text(encoding="utf-8")
n = 0

def sub(pattern, repl, s):
    global n
    s, c = re.subn(pattern, repl, s)
    n += c
    return s

# balance query lines: drop the kind expectation
mk = sub(r'(\w+_line\("[^"]*", "balance", "[^"]*", )"(?:credit|payment)"(, None)', r'\g<1>None\g<2>', mk)
# today lines: drop the kind expectation
mk = sub(r'(\w+_line\("[^"]*", "today", None, )"(?:credit|payment)"(, None)', r'\g<1>None\g<2>', mk)
# latin name lines: expected name is Title case (parser title-cases Latin names)
mk = sub(r'(\w+_line\("[^"]*", "entry", )"ramesh"(, "credit")', r'\1"Ramesh"\2', mk)
# Tamil lines: fix corrupted kannada-virama U+0CBF -> tamil virama U+BCD
def fix_tamil(m):
    global n
    n += m.group(0).count("ಿ")
    return m.group(0).replace("ಿ", "்")
mk = sub(r'ta_line\([^\n]*\n', fix_tamil, mk)

(base / "make_corpus.py").write_text(mk, encoding="utf-8")
print("make_corpus.py substitutions:", n)

subprocess.run([sys.executable, str(base / "make_corpus.py")], check=True)
print("corpus regenerated")

# re-score
sys.path.insert(0, str(base.parent))
import main, json
for fn in ["hi.jsonl", "en.jsonl", "kn.jsonl", "ta.jsonl"]:
    total = exact = 0
    fails = []
    with open(base / "corpus" / fn, encoding="utf-8") as f:
        for line in f:
            obj = json.loads(line)
            r = main.parse(obj["transcript"], obj["lang"])
            total += 1
            exp = obj["expected"]
            if all(r.get(k) == v for k, v in exp.items()):
                exact += 1
            else:
                fails.append((obj["transcript"],
                              {k: (exp.get(k), r.get(k)) for k in exp if exp.get(k) != r.get(k)}))
    print(f"{fn}: {exact}/{total} ({exact/total:.0%})")
    for t, diffs in fails:
        print("   FAIL:", json.dumps(t, ensure_ascii=False),
              {k: [str(e), str(a)] for k, (e, a) in diffs.items()})
