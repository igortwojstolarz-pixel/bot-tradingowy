"""Post mortem każdej transakcji swingbota: cechy wejścia, MAE/MFE w R, przyczyna wyniku wg jawnych reguł oraz zbiorcze statystyki (lessons_auto.md).
Reguły przyczyn są opisowe i mechaniczne; wnioski ocenia nadzorca (patrz SUPERVISOR.md) i nie wolno zmieniać zasad na podstawie mniej niż 20 transakcji."""
import os, csv, json
FEATS = ['tf', 'trend', 'risk', 'width', 'ab', 'share', 'srcrv', 'age_h', 'nt', 'pen', 'wait', 'vrat', 'body', 'rngatr', 'spike', 'imp', 'lvdist', 'room', 'hour', 'dow']
MIN15 = 900000

def cause(cfg, pos, net_r):
    """Przyczyna wyniku: 'cel', 'TP1 potem stop', 'czas', 'nadzorca' albo opis słabego wejścia."""
    k = pos['kind']; bars = (pos['exit_t'] - pos['entry_t']) / MIN15; mfe = pos['mfe_r']; tgt = cfg['tp2_r']
    if k in ('tp2', 'strefa'): return 'cel'          # 'strefa' = zamknięcie na przeciwnej strefie w trybie dyn_flip (rodzaj zostaje w kolumnie kind)
    if k == 'czas': return 'czas_bez_rozstrzygniecia'
    if k == 'nadzorca': return 'wyjscie_nadzorcy'
    if pos['tp1_done']: return 'TP1_potem_stop' if net_r > 0 else 'TP1_potem_stop_strata'
    if mfe >= 0.7 * tgt: return 'blisko_celu_potem_stop'
    if mfe >= 1.0: return 'wrocil_po_1R'
    if bars <= 4 and mfe < 0.3: return 'szybki_stop_brak_kontynuacji'
    if mfe < 0.5: return 'brak_kontynuacji'
    return 'powolny_zwrot'

def make_row(cfg, pos, gross_r, net_r, fund_frac):
    t = pos['trig']; row = dict(bot=cfg['name'], entry_t=pos['entry_t'], exit_t=pos['exit_t'], d=pos['d'], grade=pos['grade'], kind=pos['kind'], gross_r=round(gross_r, 3), net_r=round(net_r, 3),
                                mfe_r=round(pos['mfe_r'], 2), mae_r=round(pos['mae_r'], 2), hold_h=round((pos['exit_t'] - pos['entry_t']) / 3600000, 1), funding_pct=round(fund_frac * 100, 4),
                                cause=cause(cfg, pos, net_r), sweep_po_stopie='')
    for f in FEATS: row[f] = round(t[f], 4) if isinstance(t.get(f), float) else t.get(f)
    return row

def append(path, row):
    new = not os.path.exists(path)
    with open(path, 'a', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(row)); 
        if new: w.writeheader()
        w.writerow(row)

def enrich_sweeps(path, bars_after, pos_of):
    """Dla zamkniętych stopów sprawdza, czy w 12 świecach M15 po stopie cena wróciła za wejście i doszła do +1R (zdjęcie stopu płynnością).
    bars_after(t_exit) -> lista świec (t,o,h,l,c,v) po wyjściu; pos_of(row) -> (entry, stop0, d). Uzupełnia kolumnę sweep_po_stopie."""
    if not os.path.exists(path): return 0
    rows = list(csv.DictReader(open(path))); changed = 0
    for r in rows:
        if r['sweep_po_stopie'] != '' or r['kind'] not in ('stop', 'stop_po_tp1'): continue
        b = bars_after(int(r['exit_t']))
        if len(b) < 12: continue
        entry, stop0, d = pos_of(r); one_r = abs(entry - stop0)
        hit = any(((x[2] >= entry + one_r) if d > 0 else (x[3] <= entry - one_r)) for x in b[:12]); r['sweep_po_stopie'] = '1' if hit else '0'; changed += 1
    if changed:
        with open(path, 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    return changed

def _stats(rows):
    n = len(rows); 
    if not n: return None
    net = [float(r['net_r']) for r in rows]; return n, sum(1 for x in net if x > 0) / n * 100, sum(net) / n

def report(path, out_path):
    if not os.path.exists(path): return
    rows = list(csv.DictReader(open(path))); L = [f'# Statystyki automatyczne ({len(rows)} transakcji)', '', 'Uwaga: przy N < 20 to opis, nie wniosek; zasad nie zmieniamy na tej podstawie.', '']
    def table(title, key):
        g = {}
        for r in rows: g.setdefault(key(r), []).append(r)
        L.extend([f'## {title}', '| grupa | N | zyskowne | średnie R netto |', '|---|---|---|---|'])
        for k in sorted(g, key=str): n, w, a = _stats(g[k]); L.append(f'| {k} | {n}{" (mało)" if n < 10 else ""} | {w:.0f}% | {a:+.2f} |')
        L.append('')
    table('Przyczyna wyniku', lambda r: r['cause']); table('Interwał strefy', lambda r: r['tf']); table('Zgodność z trendem H4', lambda r: r['trend'])
    table('Kierunek', lambda r: 'long' if r['d'] == '1' else 'short'); table('Ocena A/B/C', lambda r: r['grade'])
    table('Pora (UTC)', lambda r: '00-08' if int(r['hour']) < 8 else '08-13' if int(r['hour']) < 13 else '13-21' if int(r['hour']) < 21 else '21-24')
    table('Wolumen wyzwalacza (x MA20)', lambda r: '<2' if float(r['vrat']) < 2 else '2-3' if float(r['vrat']) < 3 else '>=3')
    table('Miejsce do przeciwnej strefy (R)', lambda r: '<2' if float(r['room']) < 2 else '2-4' if float(r['room']) < 4 else '>=4')
    table('Dotknięcia strefy', lambda r: '1' if int(float(r['nt'])) <= 1 else '2' if int(float(r['nt'])) == 2 else '3+')
    sw = [r for r in rows if r['sweep_po_stopie'] in ('0', '1')]
    if sw: L.append(f"Stopy zdjęte płynnością (powrót za wejście i +1R w 12 świecach po stopie): {sum(1 for r in sw if r['sweep_po_stopie']=='1')} z {len(sw)}")
    open(out_path, 'w').write('\n'.join(L) + '\n')
