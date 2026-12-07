"""Capture evidence from task-owned static files in a fresh offline Chrome context."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def inspect(page, cdp, url):
    page.goto(url)
    cdp.send('DOM.enable')
    cdp.send('Accessibility.enable')
    root = cdp.send('DOM.getDocument')['root']['nodeId']
    elements = cdp.send('DOM.querySelectorAll', {'nodeId': root, 'selector': '[id]'})['nodeIds']
    by_backend = {n.get('backendDOMNodeId'): n for n in cdp.send('Accessibility.getFullAXTree')['nodes']
                  if not n['ignored'] and n.get('backendDOMNodeId') is not None}
    nodes = {}
    for node_id in elements:
        node = cdp.send('DOM.describeNode', {'nodeId': node_id})['node']
        pairs = iter(node.get('attributes', []))
        attrs = dict(zip(pairs, pairs))
        ax = by_backend.get(node['backendNodeId'])
        if not ax:
            continue
        k = attrs['id']
        nodes[k] = {
            'role': ax.get('role', {}).get('value', ''), 'name': ax.get('name', {}).get('value', ''),
            'state': {p['name']: p['value'].get('value') for p in ax.get('properties', [])
                      if p['name'] in ('focusable', 'disabled', 'expanded', 'hidden', 'required')},
            'labelled_by': attrs.get('aria-labelledby', '').split() or page.locator('#'+k).evaluate("e => Array.from(e.labels || []).map(l => l.id).filter(Boolean)"),
            'control': node['nodeName'] in ('BUTTON', 'INPUT', 'SELECT', 'TEXTAREA'),
            'tabindex': int(attrs['tabindex']) if 'tabindex' in attrs else None,
            'landmark': page.locator('#'+k).evaluate("e => e.parentElement.closest('[data-landmark],nav[id]')?.id ?? null"),
        }
    active = lambda: page.evaluate('document.activeElement.id')
    tab = []
    for _ in range(len(elements) + 3):
        page.keyboard.press('Tab')
        node = active()
        if not node or node in tab:
            break
        if node not in nodes:
            raise ValueError('Focused node was not in the AX snapshot: '+node)
        tab.append(node)
    else:
        raise RuntimeError('Tab sequence did not terminate or wrap')
    if 'pay' not in tab:
        raise RuntimeError('Demo payment is not keyboard reachable')
    arrow_moves = []
    for start in (k for k in tab if nodes[k]['role'] == 'radio'):
        page.locator('#'+start).focus()  # Independent group probe, not a Tab edge.
        page.keyboard.press('ArrowDown')
        dest = active()
        if dest != start and dest in nodes and nodes[dest]['role'] == 'radio':
            arrow_moves.append([start, dest])
    page.locator('#pay').focus()  # Independent activation probe, not a path edge.
    page.keyboard.press('Enter')
    target = '#confirmation'
    page.wait_for_function("document.querySelector('#confirmation').textContent.includes('No payment was made.')")
    if target[1:] not in nodes:
        # An empty live region can be absent from an initial AX tree. Capture its
        # now-observable status role from a second browser probe, not from a guess.
        ax = cdp.send('Accessibility.getPartialAXTree', {'nodeId': cdp.send('DOM.querySelector', {'nodeId': root, 'selector': target})['nodeId'], 'fetchRelatives': False})['nodes'][0]
        nodes[target[1:]] = {'role': ax['role']['value'], 'name': ax['name']['value'], 'state': {}, 'labelled_by': [], 'control': False, 'landmark': 'payment'}
    skip = None
    if 'skip' in nodes:
        page.reload()
        page.keyboard.press('Tab')
        source = active()
        page.keyboard.press('Enter')
        landmark = active()
        page.keyboard.press('Tab')
        destination = active()
        if source != 'skip' or landmark != 'payment' or destination != 'pay':
            raise RuntimeError('Expected skip-link focus movement was not observed')
        skip = [source, landmark, destination]
    return {'variant': url.rsplit('-',1)[-1].split('.')[0], 'nodes': nodes, 'tab': tab,
            'skip': skip, 'activation': ['pay', target[1:]], 'arrow_moves': arrow_moves}


def collect():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome')
        try:
            results = []
            for variant in ('good', 'bad'):
                context = browser.new_context(offline=True)
                try:
                    page = context.new_page()
                    page.route('**/*', lambda route: route.continue_() if route.request.url.startswith('file:') else route.abort())
                    cdp = context.new_cdp_session(page)
                    row = inspect(page, cdp, (ROOT/'site'/f'checkout-{variant}.html').as_uri())
                    row['browser'] = browser.version
                    results.append(row)
                finally:
                    context.close()
            return results
        finally:
            browser.close()
