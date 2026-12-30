"""Writes the question data (FAQPage) into the articles, copied from the visible text, so the two always match.
Run from the repository root after changing an answer: python3 tools/build-faq.py"""
import html, json, re

# article: questions that are headings on the page
QUESTIONS = {
    'dumpling-dinner-for-four': ['One order or two?'],
    'hotel-food-delivery-negombo': ['Where does the rider meet me at a hotel?'],
    'how-many-dumplings-per-person': ['How many dumplings per person?'],
    'how-to-keep-dumplings-crisp': ['Can I reheat dumplings in a microwave?'],
    'iced-coffee-and-sodas': ['Which iced coffee should I order?'],
    'meat-free-dinner-delivery-negombo': ['What should I ask before ordering without egg or milk?'],
    'rice-or-noodle-dumpling-bowl': ['What does a bowl cost?', 'Which one travels better, rice or noodles?', 'Bowl or a box of 10?'],
    'short-eats-delivery-negombo': ['Need them at a set time?'],
    'what-is-gyoza': ['Gyoza, momo or dim sum?'],
    'which-dumpling-filling': ['Which filling should you pick?'],
}
MARK = '<script type="application/ld+json" id="questions">'

for name, questions in QUESTIONS.items():
    path = f'articles/{name}.html'
    s = open(path, encoding='utf8').read()
    s = re.sub(re.escape(MARK) + r'.*?</script>\n', '', s, flags=re.S)
    items = []
    for q in questions:
        m = re.search(r'<h[12][^>]*>' + re.escape(q) + r'</h[12]>(.*?)(?=<h2|<div class="acts")', s, re.S)
        assert m, (name, q)
        paras = [p for p in re.findall(r'<(?:p|li)>(.*?)</(?:p|li)>', m[1], re.S) if 'Allergy?' not in p]
        text = html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', ' '.join(paras)))).strip()
        assert text, (name, q)
        items.append({'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': text}})
        print(f'{name} | {q}\n   {text}')
    data = json.dumps({'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': items}, ensure_ascii=False)
    s = s.replace('</head>', f'{MARK}{data}</script>\n</head>', 1)
    open(path, 'w', encoding='utf8').write(s)
