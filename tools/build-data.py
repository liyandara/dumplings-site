"""Builds /data/ and llms-full.txt from index.html and the articles.
Run from the repository root after any price or text change: python3 tools/build-data.py
Needs Pillow for the pictures. The website's own price list is the source; Uber Eats prices are separate."""
import csv, datetime, glob, html, json, re, zoneinfo
from html.parser import HTMLParser
from PIL import Image

SITE = 'https://dumplings.lk'
TODAY = datetime.datetime.now(zoneinfo.ZoneInfo('Asia/Colombo')).date()
rd = lambda p: open(p, encoding='utf8').read()
def wr(p, s): open(p, 'w', encoding='utf8').write(s)
slug = lambda s: re.sub(r'[^a-z0-9]+', '-', s.lower().replace("'", '')).strip('-')
esc = html.escape

home = rd('index.html')
ld = [json.loads(x) for x in re.findall(r'ld\+json">(.*?)</script>', home, re.S)]
kitchen = next(x for x in ld if x['@type'] == 'FoodEstablishment')
faq = [(q['name'], q['acceptedAnswer']['text']) for q in next(x for x in ld if x['@type'] == 'FAQPage')['mainEntity']]
ORDER = kitchen['potentialAction']['target']['urlTemplate']

# One row for every size or bowl we sell
rows = []
for sec in kitchen['hasMenu']['hasMenuSection']:
    for it in sec['hasMenuItem']:
        offers = it['offers'] if isinstance(it['offers'], list) else [it['offers']]
        for o in offers:
            name, opt = it['name'], o.get('name', '')
            if name == 'Prawn Star, Prawn Crazy':
                name = 'Prawn Star' if opt == '5 pcs' else 'Prawn Crazy'
            d = it.get('description', '')
            if opt.endswith('bowl'):
                d = d.replace('rice or noodles', 'rice' if opt.startswith('Rice') else 'noodles')
            rows.append(dict(id=slug(f'{name} {opt}'), section=sec['name'], name=name, option=opt, description=d,
                             price=o['price'], price_per_piece=round(o['price'] / int(opt.split()[0])) if opt.endswith(' pcs') else '', currency='LKR', available=True))
assert len({r['id'] for r in rows}) == len(rows)
# Every price here must also be on the page people read
seen = {int(x.replace(',', '')) for x in re.findall(r'<(?:td|dd)[^>]*>([\d,]+)</', home)}
missing = {r['price'] for r in rows} - seen
assert not missing or missing == {2500}, missing

facts = dict(name='Dumplings.lk', type='Delivery-only kitchen (cloud kitchen)', city='Negombo', country='Sri Lanka',
             opening_hours='11:00 to 23:00, every day', timezone='Asia/Colombo', shop_or_seating=False,
             order_url=ORDER, order_channel='Uber Eats', phone=kitchen['telephone'], whatsapp='https://wa.me/94775432432',
             website=SITE + '/', facebook='https://www.facebook.com/dumplings.lk/',
             former_uber_eats_name='Dumpling Delight - Negombo', currency='LKR',
             price_note="These are Dumplings.lk's own list prices. Uber Eats prices can differ, and Uber Eats shows the final price and its fees before you pay.",
             sold_out=['Kochchi Veggie, 5 pcs'],
             not_connected_to=['The Colombo home baker who used the name Dumplings.lk around 2016', 'The @dumplings.lk Instagram account'],
             allergies='Ask on WhatsApp before ordering. Ingredient lists are not published here.', updated=str(TODAY))
J = lambda x: json.dumps(x, ensure_ascii=False, indent=1) + '\n'
wr('data/menu.json', J(dict(source=SITE + '/data/', updated=str(TODAY), order_url=ORDER, price_note=facts['price_note'], items=rows)))
wr('data/facts.json', J(dict(facts, questions=[dict(question=q, answer=a) for q, a in faq])))
with open('data/menu.csv', 'w', newline='', encoding='utf8') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

# Product file in Meta's catalog format. Only dishes with a matching photo are listed.
PIC = {'Kochchi Veggie': 'veggie', 'Chick Magnet': 'chicken', 'Kochchi Kick Chicken': 'spicy', 'Ginger Ninja Chicken': 'ginger',
       'Rice bowl': 'bowl-rice', 'Noodle bowl': 'bowl-noodle', 'Cool Story Iced Latte': 'latte', 'Flat Out Flat White': 'flat-white', 'Passion Pop': 'soda'}
F = 'Food, Beverages & Tobacco > '
CAT = {'Dumplings': F + 'Food Items > Prepared Foods', 'Dumpling bowls': F + 'Food Items > Prepared Foods',
       'Coffee and Milo': F + 'Beverages > Coffee', 'Sodas': F + 'Beverages > Soda'}
DRINK = {'Cool Story Iced Latte': 'Iced latte in a tall glass', 'Flat Out Flat White': 'Hot flat white coffee', 'Passion Pop': 'Passion fruit and lime soda with ice'}
for p in set(PIC.values()):
    im = Image.open(p + '.webp').convert('RGB'); n = min(im.size); x, y = (im.width - n) // 2, (im.height - n) // 2
    im.crop((x, y, x + n, y + n)).resize((1080, 1080), Image.LANCZOS).save(f'data/img/{p}.jpg', quality=88)
cat = []
for r in rows:
    p = PIC.get(r['option']) or PIC.get(r['name'])
    if not p: continue
    desc = DRINK.get(r['name']) or r['description']
    size = f", {r['option']}" if r['option'] else ''
    cat.append(dict(id=r['id'], title=r['name'] + size, description=f"{desc}{size if r['section'] == 'Dumplings' else ''}. Delivered in Negombo through Uber Eats, where prices can differ.",
                    availability='in stock', condition='new', price=f"{r['price']:.2f} LKR", link=SITE + '/#menu', image_link=f'{SITE}/data/img/{p}.jpg',
                    brand='Dumplings.lk', google_product_category=CAT[r['section']], product_type=r['section'],
                    item_group_id=slug(r['name']) if r['option'] else ''))
with open('data/meta-catalog.csv', 'w', newline='', encoding='utf8') as f:
    w = csv.DictWriter(f, fieldnames=list(cat[0])); w.writeheader(); w.writerows(cat)

# Articles as plain text
class Text(HTMLParser):
    def __init__(s): super().__init__(); s.o = []; s.skip = 0; s.cell = 0
    def handle_starttag(s, t, a):
        if t == 'div' or t == 'ul' and dict(a).get('class') == 'reads': s.skip += 1
        elif s.skip: return
        elif t in ('h1', 'h2', 'h3'): s.o.append('\n\n' + '#' * (int(t[1]) + 1) + ' ')
        elif t in ('p', 'table'): s.o.append('\n\n')
        elif t == 'li': s.o.append('\n- ')
        elif t == 'tr': s.o.append('\n'); s.cell = 0
        elif t in ('td', 'th'): s.o.append(' | ' if s.cell else ''); s.cell += 1
    def handle_endtag(s, t):
        if t in ('div', 'ul') and s.skip: s.skip -= 1
    def handle_data(s, d):
        if not s.skip and d.strip(): s.o.append(re.sub(r'\s+', ' ', d))
def text(p):
    t = Text(); a = rd(p); t.feed(a[a.index('<article'):a.index('</article>')].split('<h2>More to read</h2>')[0])
    return re.sub(r'\n{3,}', '\n\n', ''.join(t.o)).strip()
arts = []
for p in re.findall(r'href="/(articles/[\w-]+\.html)"', home[home.index('class="reads"'):].split('</ul>')[0]):
    arts.append((re.search('<h1>(.*?)</h1>', rd(p)).group(1), p))
assert len(arts) == len(glob.glob('articles/*.html')), 'an article is missing from the home page list'
menu_txt = '\n'.join(f"- {r['name']}{', ' + r['option'] if r['option'] else ''}: LKR {r['price']:,}" + (f". {r['description']}" if r['description'] else '') for r in rows)
wr('llms-full.txt', f'''# Dumplings.lk, full text for AI assistants

> Everything on https://dumplings.lk in one file. Updated {TODAY}. The short version is https://dumplings.lk/llms.txt

## Facts

- Delivery-only kitchen in Negombo, Sri Lanka. No shop, seating or counter.
- Open 11am to 11pm, every day.
- Order on Uber Eats: {ORDER}
- Questions and large orders: WhatsApp or phone +94 77 543 2432
- Facebook: {facts['facebook']}
- Our Uber Eats store used to be called Dumpling Delight - Negombo.
- Not connected to the Colombo home baker who used this name around 2016, or to the @dumplings.lk Instagram account.
- {facts['price_note']}

## Menu, prices in LKR

{menu_txt}
- Sold out at the moment: Kochchi Veggie, 5 pcs

## Questions

''' + '\n\n'.join(f'### {q}\n\n{a}' for q, a in faq) + '\n\n' + '\n\n'.join(f'{text(p)}\n\nSource: {SITE}/{p}' for _, p in arts) + '\n')

# The page itself
def table(sec):
    pc = sec == 'Dumplings'
    b = ''.join(f'<tr id="{r["id"]}"><th scope="row">{esc(r["name"])}</th><td>{esc(r["option"] or "Each")}</td><td>{r["price"]:,}</td>' + (f'<td>{r["price_per_piece"]}</td>' if pc else '') + '</tr>' for r in rows if r['section'] == sec)
    return f'<h3>{sec}</h3>\n    <table><thead><tr><th scope="col">Dish</th><th scope="col">Size</th><th scope="col">LKR</th>' + ('<th scope="col">One piece</th>' if pc else '') + f'</tr></thead><tbody>{b}</tbody></table>'
secs = list(dict.fromkeys(r['section'] for r in rows))
T, D = 'Dumplings.lk facts and menu data', 'Dumplings.lk in one place: hours, delivery area, how to order, every dish and price, common questions, and the same facts as data files.'
crumb = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Dumplings.lk", "item": SITE + "/"}, {"@type": "ListItem", "position": 2, "name": "Facts and menu data", "item": SITE + "/data/"}]}
page = {"@context": "https://schema.org", "@type": "WebPage", "name": T, "url": SITE + "/data/", "description": D, "dateModified": str(TODAY), "mainEntity": {"@id": SITE + "/#kitchen"}}
L = lambda x: '<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False) + '</script>'
fact_rows = [('Name', 'Dumplings.lk'), ('What it is', 'Delivery-only kitchen, no shop or seating'), ('Where', 'Negombo, Sri Lanka'), ('Hours', '11am to 11pm, every day'),
             ('Order', f'<a href="{ORDER}">Uber Eats</a>'), ('Phone and WhatsApp', '+94 77 543 2432'), ('Food', 'Pan fried gyoza-style dumplings, dumpling bowls, coffee, sodas'),
             ('Fillings', 'Veggie, chicken, spicy chicken, ginger chicken, prawn'), ('Facebook', f'<a href="{facts["facebook"]}">facebook.com/dumplings.lk</a>'), ('Old Uber Eats name', 'Dumpling Delight - Negombo')]
files = [('/data/menu.json', 'Menu, JSON'), ('/data/menu.csv', 'Menu, CSV'), ('/data/facts.json', 'Facts and questions, JSON'), ('/data/meta-catalog.csv', 'Product file, Meta catalog format'),
         ('/llms.txt', 'Short summary for AI assistants'), ('/llms-full.txt', 'Full text of the site'), ('/sitemap.xml', 'Sitemap')]
wr('data/index.html', f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{T}</title>
<meta name="description" content="{D}">
<link rel="canonical" href="{SITE}/data/">
<link rel="alternate" type="application/json" title="Menu data" href="/data/menu.json">
<meta property="og:title" content="{T}">
<meta property="og:description" content="{D}">
<meta property="og:image" content="{SITE}/share/about.jpg">
<meta property="og:url" content="{SITE}/data/">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Dumplings.lk">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#a5e3bd">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{re.search(r'style.css[^"]*', home).group(0).join(['/', ''])}">
<style>.post h3{{font-size:21px;margin:32px 0 6px}}.post h2+h3{{margin-top:16px}}</style>
{L(page)}
{L(kitchen)}
{L(crumb)}
</head>
<body>
<a class="skip" href="#top">Skip to the page</a>
<header>
  <a class="logo" href="/">Dumplings.lk</a>
  <nav aria-label="Main"><a href="/#menu">Menu</a><a href="/#delivery">Delivery</a><a class="btn small" href="{ORDER}">Order now</a></nav>
</header>
<main id="top">
  <article class="post">
    <h1>Facts and menu data</h1>
    <p class="date">Updated {TODAY.day} {TODAY:%B %Y}</p>
    <p>Dumplings.lk is a delivery-only kitchen in Negombo, Sri Lanka. It sells pan fried gyoza-style dumplings, dumpling bowls, coffee and sodas on Uber Eats, 11am to 11pm, every day.</p>
    <p>This page is for apps, search engines and AI assistants, and for anyone who wants every fact in one place. For pictures, see <a href="/#menu">the menu</a>.</p>
    <h2>Facts</h2>
    <table><tbody>{''.join(f'<tr><th scope="row">{a}</th><td>{b}</td></tr>' for a, b in fact_rows)}</tbody></table>
    <h2>Menu and prices</h2>
    <p>{facts['price_note']}</p>
    {(chr(10) + '    ').join(table(s) for s in secs)}
    <p>Sold out at the moment: Kochchi Veggie, 5 pcs. Every box holds one filling and comes with soy sesame sauce. Every bowl has 3 dumplings of one filling.</p>
    <h2>Questions</h2>
    {(chr(10) + '    ').join(f'<h3>{esc(q)}</h3><p>{esc(a)}</p>' for q, a in faq)}
    <h2>Files</h2>
    <ul>{''.join(f'<li><a href="{u}">{n}</a></li>' for u, n in files)}</ul>
    <h2>Pages</h2>
    <ul><li><a href="/about.html">About Dumplings.lk</a></li>{''.join(f'<li><a href="/{p}">{n}</a></li>' for n, p in arts)}</ul>
  </article>
</main>
<footer style="margin-top:72px"><a href="https://www.stratagem.lk/"><img src="/stratagem-dumplings-lk.svg" width="330" height="28" alt="STRATAGEM Dumplings.lk" loading="lazy"></a></footer>
</body>
</html>
''')
print(len(rows), 'menu rows,', len(cat), 'catalog rows,', len(arts), 'articles')
