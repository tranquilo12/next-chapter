#!/usr/bin/env python3
"""Check that each known art form is inside PDF artifact marked content."""
import argparse
from pypdf import PdfReader
from pypdf.generic import ContentStream

# Native sizes of the authored PDF forms, before placement: the cover plate, the
# Part plate, the tailpiece steps (72, 108 and 144 pt), the section sprig, the
# margin vine (122 x 144.8 pt) and the legend mark.
ART_SIZES = ((283.46457, 935.43307), (122, 288), (216, 72), (216, 108), (216, 144),
             (122, 36.8), (122, 144.8), (9, 10))


def is_art(obj):
    obj = obj.get_object()
    if obj.get('/Subtype') != '/Form' or not obj.get('/BBox'):
        return False
    x0, y0, x1, y1 = map(float, obj['/BBox'])
    return any(abs((x1-x0)-w) < .1 and abs((y1-y0)-h) < .1 for w, h in ART_SIZES)


def check(path):
    pdf = PdfReader(path)
    errors, count = [], 0
    if not pdf.trailer['/Root'].get('/StructTreeRoot'):
        errors.append('missing structure tree')
    for number, page in enumerate(pdf.pages, 1):
        resources = page.get('/Resources', {}).get_object()
        forms = resources.get('/XObject', {})
        forms = forms.get_object() if forms else {}
        stack = []
        for args, op in ContentStream(page.get_contents(), pdf).operations:
            if op in (b'BMC', b'BDC'):
                stack.append(str(args[0]))
            elif op == b'EMC':
                if stack:
                    stack.pop()
                else:
                    errors.append(f'page {number}: unmatched EMC')
            elif op == b'Do' and args[0] in forms and is_art(forms[args[0]]):
                count += 1
                if not stack or stack[-1] != '/Artifact':
                    errors.append(f'page {number}: art {args[0]} is not an artifact')
        if stack:
            errors.append(f'page {number}: unclosed marked content')
    if not count:
        errors.append('no authored art forms found')
    return count, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf')
    args = parser.parse_args()
    count, errors = check(args.pdf)
    for error in errors:
        print(error)
    print(f'{count} authored art forms; {len(errors)} errors')
    return bool(errors)


if __name__ == '__main__':
    raise SystemExit(main())
