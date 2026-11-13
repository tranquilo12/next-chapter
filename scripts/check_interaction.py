#!/usr/bin/env python3
"""Count distinct link targets by page and report excess cross-references."""
import argparse
import json
from pathlib import Path

import pymupdf


def label(page, rect):
    clip = (pymupdf.Rect(rect) * page.derotation_matrix) + (-2, -2, 2, 2)
    words = page.get_text('words', clip=clip)
    return ' '.join(word[4] for word in words)


def target(link):
    if link['kind'] == pymupdf.LINK_URI:
        return ('uri', link.get('uri', ''))
    if link['kind'] in (pymupdf.LINK_GOTO, pymupdf.LINK_NAMED) and 'page' in link:
        point = link.get('to') or pymupdf.Point(0, 0)
        return ('page', link.get('page'), round(point.x, 1), round(point.y, 1))
    return ('other', link.get('kind'), str(link.get('file', '')))


def inspect(path):
    result = []
    doc = pymupdf.open(path)
    toc_pages = set()
    for number, page in enumerate(doc):
        top = page.get_text('words', clip=pymupdf.Rect(0, 0, page.rect.width, 140))
        if any(w[4] == 'Contents' for w in top):
            toc_pages.add(number)
    for number, page in enumerate(doc):
        groups = {'contents': set(), 'footer': set(), 'stage': set(), 'index': set(),
                  'author': set(), 'source': set()}
        rectangles = {}
        for link in page.get_links():
            dest = target(link)
            text = label(page, link['from'])
            r = pymupdf.Rect(link['from'])
            if text.strip() == 'Contents' and r.y0 > page.rect.height * .75:
                kind = 'footer'
            elif number in toc_pages:
                kind = 'contents'
            elif 'Next stage:' in text:
                kind = 'stage'
            elif text.startswith('Component ') and 'page' in text:
                kind = 'index'
            elif dest[0] == 'uri':
                kind = 'source'
            else:
                kind = 'author'
            groups[kind].add(dest)
            key = (kind, dest)
            rectangles[key] = rectangles[key] | r if key in rectangles else r
        count = len(groups['author'] | groups['index'])
        exception = len(groups['index']) == 5 and len(groups['author']) == 0
        result.append({'page': number + 1, 'counts': {k: len(v) for k, v in groups.items()},
                       'cross_references': count, 'component_index_exception': exception,
                       'over_limit': count > 4 and not exception,
                       'links': [{'kind': k, 'target': list(dest), 'rectangle': list(rect)}
                                 for (k, dest), rect in rectangles.items()]})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf', type=Path)
    parser.add_argument('--json', type=Path)
    args = parser.parse_args()
    pages = inspect(args.pdf)
    if args.json:
        args.json.write_text(json.dumps({'pages': pages}, indent=2) + '\n')
    bad = [p for p in pages if p['over_limit']]
    for page in bad:
        print(f"Page {page['page']}: {page['cross_references']} author cross-references (limit 4)")
    if not bad:
        print('No pages exceed the author cross-reference limit.')
    return bool(bad)


if __name__ == '__main__':
    raise SystemExit(main())
