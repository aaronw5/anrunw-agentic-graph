"""Takes the place of a LaTeX program in the tests: writes the text of the sources into a small PDF. A command \\nosuchcommand and a missing file end it with an error, as LaTeX would."""
import os, re, sys


def lines(f, out):
    if not os.path.isfile(f): sys.exit(f'! File {f} not found')
    for i, l in enumerate(open(f).read().split('\n'), 1):
        l = re.sub(r'(?<!\\)%.*', '', l)
        if '\\nosuchcommand' in l: sys.exit(f'{f}:{i}: Undefined control sequence')
        m = re.search(r'\\input\{([^}]+)\}', l); g = re.search(r'\\includegraphics\{([^}]+)\}', l)
        if g and not os.path.isfile(g[1]): sys.exit(f'{f}:{i}: File {g[1]} not found')
        if m: lines(m[1] if m[1].endswith('.tex') else m[1] + '.tex', out)
        elif l.strip() and not re.match(r'\\(documentclass|usepackage|begin|end|label)', l): out.append(re.sub(r'\\\w+|[{}]', '', l).strip())
    return out


def pdf(L):
    esc = lambda s: re.sub(r'([\\()])', r'\\\1', s.encode('latin-1', 'replace').decode('latin-1')); W = [w for l in L for w in (l[i:i + 90] for i in range(0, len(l) or 1, 90))]; P = [W[i:i + 50] for i in range(0, len(W), 50)] or [['']]
    O = ['<< /Type /Catalog /Pages 2 0 R >>', f'<< /Type /Pages /Count {len(P)} /Kids [{" ".join(f"{4 + 2 * i} 0 R" for i in range(len(P)))}] >>', '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    for i, w in enumerate(P):
        t = 'BT /F1 9 Tf 50 740 Td 13 TL ' + ' '.join(f'({esc(x)}) Tj T*' for x in w) + ' ET'
        O += [f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>', f'<< /Length {len(t)} >>\nstream\n{t}\nendstream']
    b = '%PDF-1.4\n'; at = []
    for i, o in enumerate(O, 1): at.append(len(b)); b += f'{i} 0 obj\n{o}\nendobj\n'
    x = len(b); return (b + f'xref\n0 {len(O) + 1}\n0000000000 65535 f \n' + ''.join(f'{a:010d} 00000 n \n' for a in at) + f'trailer << /Size {len(O) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n').encode('latin-1')


if __name__ == '__main__':
    b = pdf(lines(sys.argv[-1], []))
    with open(sys.argv[-1][:-4] + '.pdf', 'wb') as h: h.write(b)
