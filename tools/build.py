# Inlines data.json into template.html -> index.html
import pathlib
root = pathlib.Path(__file__).resolve().parent.parent
d = (root / 'data.json').read_text()
assert '</' not in d
(root / 'index.html').write_text((root / 'template.html').read_text().replace('__DATA__', d))
