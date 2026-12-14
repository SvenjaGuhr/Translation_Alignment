"""
Look up page counts of Cora's German editions by ISBN and compare them with
the English page counts from the Harlequin metadata.

Run locally (needs internet):  python german_page_counts.py
Inputs : cora_editions.csv, harlequin_with_translations.csv (same folder)
Outputs: cora_isbn_pages.csv   (one row per ISBN, cached; re-runs only fetch missing ISBNs)
         cora_pages_vs_english.csv (one row per translated work)
Sources, in order of preference (first page count found wins; the source is recorded):
         DNB SRU, K10plus SRU (MARC21 field 300 $a), lobid-resources (hbz, 'extent'),
         Open Library (number_of_pages), Google Books (pageCount; estimates for e-books).
         A source that fails three times in a row is skipped for the rest of the run.
"""
import re, time, json, unicodedata
from pathlib import Path
import xml.etree.ElementTree as ET
import pandas as pd
import requests

CORA = Path('cora_editions.csv')
HARL = Path('harlequin_with_translations.csv')
CACHE = Path('cora_isbn_pages.csv')
PAUSE = 1.0   # seconds between requests, be polite to the APIs
# Identify the script: servers often refuse the default 'python-requests' User-Agent with 403
HEADERS = {'User-Agent': 'CoraPageCounts/1.0 (academic research; mailto:YOUR_EMAIL)'}

MARC = '{http://www.loc.gov/MARC21/slim}'

def parse_extent(text):
    """'447 Seiten' / '144 S.' / '1 Online-Ressource (447 Seiten)' -> 447"""
    if not text:
        return None
    m = re.search(r'(\d+)\s*(?:Seiten|S\.|pages|p\.)', text)
    return int(m.group(1)) if m else None

def parse_dnb_marc(xml_text):
    """Return (extent string, title) of the first record in a DNB SRU MARC21-xml response."""
    root = ET.fromstring(xml_text)
    rec = root.find(f'.//{MARC}record')
    if rec is None:
        return None, None
    extent = title = None
    for df in rec.findall(f'{MARC}datafield'):
        if df.get('tag') == '300' and extent is None:
            a = df.find(f"{MARC}subfield[@code='a']")
            extent = a.text if a is not None else None
        if df.get('tag') == '245' and title is None:
            a = df.find(f"{MARC}subfield[@code='a']")
            title = a.text if a is not None else None
    return extent, title

def dnb_lookup(isbn):
    url = 'https://services.dnb.de/sru/dnb'
    params = dict(version='1.1', operation='searchRetrieve', query=f'num={isbn}',
                  recordSchema='MARC21-xml', maximumRecords='1')
    r = requests.get(url, params=params, headers=HEADERS, timeout=30)
    if r.status_code == 403:
        print('DNB 403 response:', r.text[:300].replace('\n', ' '))
    r.raise_for_status()
    ext, t = parse_dnb_marc(r.text)
    return parse_extent(ext), ext, t

def k10plus_lookup(isbn):
    """K10plus union catalogue (GBV/SWB), SRU with MARC21-xml."""
    url = 'https://sru.k10plus.de/opac-de-627'
    params = dict(version='1.1', operation='searchRetrieve', query=f'pica.isb={isbn}',
                  recordSchema='marcxml', maximumRecords='1')
    r = requests.get(url, params=params, headers=HEADERS, timeout=30)
    r.raise_for_status()
    ext, t = parse_dnb_marc(r.text)
    return parse_extent(ext), ext, t

def lobid_lookup(isbn):
    """hbz union catalogue via lobid-resources (JSON-LD); looks for an 'extent' field."""
    r = requests.get('https://lobid.org/resources/search',
                     params={'q': f'isbn:{isbn}', 'format': 'json', 'size': 1}, headers=HEADERS, timeout=30)
    r.raise_for_status()
    members = r.json().get('member') or []
    if not members:
        return None, None, None
    ext = members[0].get('extent')
    ext = ext if isinstance(ext, str) else json.dumps(ext, ensure_ascii=False) if ext else None
    return parse_extent(ext), ext, members[0].get('title')

def openlibrary_lookup(isbn):
    r = requests.get(f'https://openlibrary.org/isbn/{isbn}.json', headers=HEADERS, timeout=30)
    if r.status_code == 404:
        return None, None, None
    r.raise_for_status()
    d = r.json()
    n = d.get('number_of_pages')
    return n, d.get('pagination'), d.get('title')

def google_lookup(isbn):
    r = requests.get('https://www.googleapis.com/books/v1/volumes',
                     params={'q': f'isbn:{isbn}'}, headers=HEADERS, timeout=30)
    r.raise_for_status()
    items = r.json().get('items') or []
    if not items:
        return None, None, None
    v = items[0]['volumeInfo']
    return v.get('pageCount'), None, v.get('title')

# order = preference; catalogue records first, Google (estimates for e-books) last
PROVIDERS = [('dnb', dnb_lookup), ('k10plus', k10plus_lookup), ('lobid', lobid_lookup),
             ('openlibrary', openlibrary_lookup), ('google', google_lookup)]
COLS = ['isbn', 'de_pages', 'de_pages_source', 'extent_raw', 'title_found', 'errors']

def fetch_all(isbns):
    cache = pd.read_csv(CACHE, dtype={'isbn': str}) if CACHE.exists() and 'de_pages_source' in pd.read_csv(CACHE, nrows=0).columns \
        else pd.DataFrame(columns=COLS)
    cache = cache[cache.de_pages.notna()]          # retry everything without a result
    done = set(cache.isbn)
    disabled, fails = set(), {name: 0 for name, _ in PROVIDERS}
    rows = []
    for k, isbn in enumerate(i for i in isbns if i not in done):
        row = dict(isbn=isbn, errors='')
        for name, fn in PROVIDERS:
            if name in disabled:
                continue
            try:
                n, raw, t = fn(isbn)
                fails[name] = 0
            except Exception as e:
                fails[name] += 1
                row['errors'] += f'{name}: {str(e)[:80]}; '
                if fails[name] >= 3:
                    disabled.add(name); print(f'-> {name} failed 3 times in a row, skipping it from now on')
                time.sleep(PAUSE); continue
            time.sleep(PAUSE)
            if n:
                row.update(de_pages=n, de_pages_source=name, extent_raw=raw, title_found=t)
                break
        rows.append(row)
        if k % 10 == 0:
            print(f'{k} fetched, last: {isbn} -> {row.get("de_pages")} ({row.get("de_pages_source")}) {row["errors"]}')
            pd.concat([cache, pd.DataFrame(rows)]).to_csv(CACHE, index=False)
        if len(disabled) == len(PROVIDERS):
            raise SystemExit('All sources are refusing requests; check your network connection.')
    out = pd.concat([cache, pd.DataFrame(rows)], ignore_index=True)
    out.to_csv(CACHE, index=False)
    return out

norm = lambda s: re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', str(s)).lower())

def build_comparison(pages):
    cora = pd.read_csv(CORA, dtype={'isbn': str})
    harl = pd.read_csv(HARL)
    # works per edition: rows in the file, or the number stated in the title ("6-teilige Serie", "4 Romane"),
    # whichever is larger (bundles list only some of their novels in cora_editions.csv)
    # distinct titles per ISBN (the file lists print and digital rows of the same volume under one ISBN)
    in_file = cora.groupby('isbn').original_title.transform('nunique')
    words = {'zwei': 2, 'drei': 3, 'vier': 4, 'fünf': 5, 'sechs': 6, 'sieben': 7, 'acht': 8,
             'neun': 9, 'zehn': 10, 'elf': 11, 'zwölf': 12}
    num = r'(\d+|' + '|'.join(words) + r')'
    raw = cora.translated_title.str.lower().str.extract(
        num + r'\s*(?:-teilige|teilige|romane|liebesromane|romantische|historische|in\s*1|geschichten)', expand=False)
    stated = pd.to_numeric(raw.replace(words), errors='coerce')
    cora['works_in_edition'] = pd.concat([in_file, stated], axis=1).max(axis=1)
    pages = pages.copy()
    pages['de_pages'] = pd.to_numeric(pages.de_pages, errors='coerce')
    df = cora.merge(pages[['isbn', 'de_pages', 'de_pages_source', 'extent_raw']], on='isbn', how='left')
    # rough per-novel budget in anthologies (includes front/back matter)
    df['de_pages_per_work'] = df.de_pages / df.works_in_edition
    en = harl.drop_duplicates('book_id')[['title', 'authors', 'pages', 'pub_date']].rename(
        columns={'title': 'en_title', 'authors': 'en_authors', 'pages': 'en_pages', 'pub_date': 'en_pub_date'})
    en['key'] = en.en_title.map(norm)
    df['key'] = df.original_title.map(norm)
    df = df.merge(en.drop_duplicates('key'), on='key', how='left').drop(columns='key')
    df['de_per_en_page'] = df.de_pages_per_work / df.en_pages
    df.to_csv('cora_pages_vs_english.csv', index=False)
    return df

if __name__ == '__main__':
    isbns = sorted(pd.read_csv(CORA, dtype={'isbn': str}).isbn.unique())
    print(f'{len(isbns)} unique ISBNs')
    pages = fetch_all(isbns)
    df = build_comparison(pages)
    print('\nCoverage by source:'); print(pages.de_pages_source.fillna('none').value_counts().to_string())
    print('\nPrint editions: pages per volume by series (uniform values = fixed format)')
    pr = df[df.format == 'Print'].drop_duplicates('isbn').copy()
    pr['series_name'] = pr.series.str.replace(r'\s*\d+$', '', regex=True)
    print(pr.groupby('series_name').agg(volumes=('isbn', 'size'), works=('works_in_edition', 'median'),
                                        pages_min=('de_pages', 'min'), pages_median=('de_pages', 'median'),
                                        pages_max=('de_pages', 'max'),
                                        pages_per_work=('de_pages_per_work', 'median')).round(1).to_string())
    m = df[df.en_pages.notna() & df.de_pages.notna()]
    print(f'\nWorks with both English and German page counts: {len(m)}')
    if len(m):
        m = m.drop_duplicates(['isbn', 'original_title'])   # one row per work and volume
        print(m[['original_title', 'series', 'format', 'works_in_edition', 'en_pages', 'de_pages',
                 'de_pages_per_work', 'de_per_en_page']].round(2).to_string())
        print('\nGerman pages per novel, distribution:')
        print(m.de_pages_per_work.round(0).value_counts().head(10).to_string())
