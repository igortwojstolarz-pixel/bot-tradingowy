"""Zamienia GoldGrid.mq5 na C++ tak, żeby ten sam kod bota działał w symulatorze (mt5sim.hpp).
Użycie: python3 mql2cpp.py GoldGrid.mq5 wynik.hpp"""
import re, sys

src = open(sys.argv[1], encoding='utf-8-sig').read()
params, protos, out = [], [], []
for line in src.splitlines():
    if line.startswith(('#property', '#include', 'input group')):
        continue
    m = re.match(r'input\s+(\w+)\s+(\w+)\s*=\s*([^;]+);', line)
    if m:
        params.append(m.group(2))
        line = f'{m.group(1)} {m.group(2)} = ({m.group(1)}){m.group(3)};'
    # MQL5 nie wymaga deklaracji przed użyciem, C++ tak
    m = re.match(r'(int|bool|void|double|string)\s+(\w+)\((.*)\)\s*(\{.*\})?$', line)
    if m:
        protos.append(f'{m.group(1)} {m.group(2)}({m.group(3)});')
    line = re.sub(r"C'\d+,\d+,\d+'", '0', line)
    out.append(line)
code = '\n'.join(out)
at = code.index('CTrade   trade;')
setter = 'inline bool SetParam(const std::string &n, double v) {\n' + ''.join(
    f'  if (n == "{p}") {{ {p} = (decltype({p}))v; return true; }}\n' for p in params) + '  return false;\n}\n'
open(sys.argv[2], 'w').write(code[:at] + '\n'.join(protos) + '\n' + code[at:] + '\n' + setter)
