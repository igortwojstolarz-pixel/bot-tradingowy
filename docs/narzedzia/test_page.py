"""Test strony w przeglądarce bez internetu: atrapa API Bitget (dane losowe), zrzut ekranu, błędy konsoli."""
import json, subprocess, sys
from playwright.sync_api import sync_playwright

mock4 = subprocess.check_output(['node', 'make_mock.js', '4']).decode()
mock1 = subprocess.check_output(['node', 'make_mock.js', '1']).decode()
errors, requests = [], []

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 780}, device_scale_factor=2)
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))

    def handle(route):
        u = route.request.url; requests.append(u)
        body = mock1 if 'granularity=1H' in u else mock4
        route.fulfill(status=200, content_type='application/json', body=body, headers={'Access-Control-Allow-Origin': '*'})
    ctx.route('https://api.bitget.com/**', handle)

    page.goto('http://127.0.0.1:8099/index.html')
    page.wait_for_selector('#list li', timeout=15000)
    page.wait_for_timeout(800)
    print('status:', page.inner_text('#status'))
    print('sygnałów na liście:', page.locator('#list li').count())
    page.screenshot(path='shot_h4.png')
    # przełącz na H1, wyłącz filtry, kliknij pierwszy sygnał
    page.click('[data-tf="1H"]'); page.wait_for_timeout(1200)
    print('H1 status:', page.inner_text('#status'))
    page.evaluate("document.querySelector('details').open = true")
    page.uncheck('#fZone'); page.uncheck('#fTrend'); page.wait_for_timeout(500)
    print('H1 bez filtrów, sygnałów:', page.locator('#list li').count())
    page.locator('#list li').first.click(); page.wait_for_timeout(500)
    page.screenshot(path='shot_h1.png')
    print('żądania:', len(requests), requests[0][:110])
    print('BŁĘDY KONSOLI:', errors if errors else 'brak')
    b.close()
