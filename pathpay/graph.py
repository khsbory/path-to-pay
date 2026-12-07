"""Build and query a local single-file Relate 1.5.0 store."""
import json
import os
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT/'data'/'path-to-pay.rl'


@contextmanager
def store_writer(target):
    """Serialize this CLI's writers and stage changes beside the target."""
    target = Path(target).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    lock = target.with_suffix(target.suffix+'.lock')
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    tmp = target.with_name(f'.build-{uuid4().hex}.rl')
    try:
        yield tmp
    finally:
        try:
            tmp.unlink(missing_ok=True)
        finally:
            os.close(fd)
            lock.unlink()


def site_fingerprint():
    """Hash all static filenames and contents, invariant to a Git CRLF checkout."""
    root = ROOT/'site'
    digest = sha256()
    for path in sorted(p for p in root.rglob('*') if p.is_file()):
        name = path.relative_to(root).as_posix().encode()
        body = path.read_bytes().replace(b'\r\n',b'\n')
        digest.update(name + b'\0' + str(len(body)).encode() + b'\0' + body)
    return digest.hexdigest()

QUERIES = {
    'shortest': '''MATCH (p:Page)-[:STARTS_AT]->(s:Element), (p)-[:TARGETS]->(t:Element)
MATCH r = shortestPath((s)-[:NEXT_FOCUS|SKIP_TO_LANDMARK*]->(t))
RETURN p.variant AS variant, length(r) AS actions ORDER BY variant''',
    'unnamed': '''MATCH (p:Page)-[:STARTS_AT]->(s:Element), (p)-[:TARGETS]->(t:Element),
(p)-[:CONTAINS]->(u:Element)-[:VIOLATES]->(w:WCAG)
MATCH r = shortestPath((s)-[:NEXT_FOCUS*]->(u))
MATCH q = shortestPath((u)-[:NEXT_FOCUS*]->(t))
RETURN p.variant AS variant, u.element AS element, w.number AS criterion,
length(r) AS unnamed_at_action, length(q) AS remaining_actions ORDER BY variant, unnamed_at_action''',
    'unreachable': '''MATCH (p:Page)-[:CONTAINS]->(e:Element)
WHERE e.control = true AND e.sequentially_reached = false AND e.arrow_reached = false
RETURN p.variant AS variant, e.element AS element, e.name AS name ORDER BY variant, element''',
    'landmark': '''MATCH (p:Page)-[:STARTS_AT]->(s:Element), (p)-[:TARGETS]->(t:Element),
(p)-[:CONTAINS]->(k:Element)-[:SKIP_TO_LANDMARK]->(l:Element)
MATCH plain = shortestPath((s)-[:NEXT_FOCUS*]->(t))
MATCH to_skip = shortestPath((s)-[:NEXT_FOCUS*]->(k))
MATCH from_landmark = shortestPath((l)-[:NEXT_FOCUS*]->(t))
RETURN p.variant AS variant, l.name AS landmark, length(plain) AS tab_actions,
length(to_skip) + 1 + length(from_landmark) AS skip_actions,
length(plain) - length(to_skip) - 1 - length(from_landmark) AS saved_actions ORDER BY variant''',
    'compare': '''MATCH (p:Page)-[:STARTS_AT]->(s:Element)-[:NEXT_FOCUS]->(first:Element), (p)-[:TARGETS]->(t:Element)
MATCH tabs = shortestPath((s)-[:NEXT_FOCUS*]->(t))
MATCH all_keys = shortestPath((s)-[:NEXT_FOCUS|SKIP_TO_LANDMARK*]->(t))
OPTIONAL MATCH (p)-[:CONTAINS]->(:Element)-[voice:SPOKEN_NEXT]->(:Element)
WITH p, length(tabs) AS tab_actions, length(all_keys) AS best_keyboard_actions,
first.element AS first_focus, first.tabindex AS first_tabindex, count(voice) AS spoken_edges
OPTIONAL MATCH (p)-[:HAS_TRACE]->(trace:VoiceTrace)
OPTIONAL MATCH (trace)-[:HAS_UTTERANCE]->(u:Utterance)
RETURN p.variant AS variant, tab_actions, best_keyboard_actions, first_focus, first_tabindex, spoken_edges,
CASE WHEN trace.id IS NULL THEN 'not_measured' ELSE 'imported' END AS voiceover_status,
count(u) AS utterances, sum(CASE WHEN u.mapped = false THEN 1 ELSE 0 END) AS unmapped,
min(CASE WHEN u.element = 'pay' THEN u.sequence ELSE null END) AS pay_utterance_order
ORDER BY variant''',
    'divergence': '''MATCH (p:Page {variant:'bad'})-[:STARTS_AT]->(:Element)-[tab:NEXT_FOCUS]->(first:Element)
MATCH (p)-[:HAS_TRACE]->(trace:VoiceTrace)
OPTIONAL MATCH (trace)-[:HAS_UTTERANCE]->(u:Utterance)-[:MAPS_TO]->(e:Element)
WITH p, trace, first, tab,
min(CASE WHEN e.id = first.id THEN u.sequence ELSE null END) AS first_target_vo,
min(CASE WHEN e.sequentially_reached = true THEN u.sequence ELSE null END) AS first_shared_vo
OPTIONAL MATCH (trace)-[:HAS_UTTERANCE]->(first_shared:Utterance {sequence:first_shared_vo})-[:MAPS_TO]->(at_vo:Element)
RETURN p.variant AS variant, first.element AS first_tab_element, tab.step AS first_tab_order,
first_target_vo AS same_element_vo_utterance_order, at_vo.element AS first_shared_vo_element,
first_shared_vo AS first_shared_vo_utterance_order,
CASE WHEN at_vo.id IS NULL THEN null ELSE at_vo.id <> first.id END AS first_step_differs''',
}


def build(observations, target=STORE):
    import relate
    target = Path(target).resolve()
    with store_writer(target) as tmp:
        if target.exists():
            prior = relate.Database(str(target), read_only=True)
            try:
                exists = prior.execute('MATCH (t:VoiceTrace) RETURN t.id LIMIT 1').data
            finally:
                prior.close()
            if exists:
                raise ValueError('Existing database contains a VoiceOver trace; capture into a new --db instead')
        write_snapshot(observations,tmp)
        tmp.replace(target)


def write_snapshot(observations, tmp):
    import relate
    db = relate.Database(str(tmp))
    try:
        run = db.execute
        run('CREATE (:WCAG {number:$number, title:$title})', {'number':'4.1.2','title':'Name, Role, Value'})
        for record in observations:
            variant = record['variant']
            nodes = dict(record['nodes'])
            arrow_targets = {b for _,b in record['arrow_moves']}
            nodes['start'] = {'role':'synthetic-start','name':'Before first Tab','state':{},'labelled_by':[], 'control':False,'landmark':None}
            run('CREATE (:Page {variant:$variant, engine:$engine, site_sha256:$fingerprint})',
                {'variant':variant,'engine':f"Chrome {record['browser']}",'fingerprint':site_fingerprint()})
            for k, n in nodes.items():
                run('''MATCH (p:Page {variant:$v})
CREATE (p)-[:CONTAINS]->(:Element {id:$id, element:$element, role:$role, name:$name, state:$state,
control:$control, sequentially_reached:$reached, arrow_reached:$arrow, tabindex:$tabindex})''', {'v':variant,'id':variant+'/'+k,'element':k,
                    'role':n['role'],'name':n['name'],'state':json.dumps(n['state'],sort_keys=True),
                    'control':n['control'],'reached':k in record['tab'],'arrow':k in arrow_targets,'tabindex':n.get('tabindex')})
            def edge(a,b,kind,step=1,key=''):
                if a not in nodes or b not in nodes:
                    raise ValueError(f'Observed endpoint absent: {a} -> {b}')
                run(f'MATCH (a:Element {{id:$a}}), (b:Element {{id:$b}}) CREATE (a)-[:{kind} {{step:$step, key:$key}}]->(b)',
                    {'a':variant+'/'+a,'b':variant+'/'+b,'step':step,'key':key})
            for k, rel in (('start','STARTS_AT'),('pay','TARGETS')):
                run(f'MATCH (p:Page {{variant:$v}}), (e:Element {{id:$id}}) CREATE (p)-[:{rel}]->(e)',
                    {'v':variant,'id':variant+'/'+k})
            path = ['start', *record['tab']]
            for i,(a,b) in enumerate(zip(path,path[1:]), 1):
                edge(a,b,'NEXT_FOCUS',i,'Tab')
            for a,b in record['arrow_moves']:
                edge(a,b,'ARROW_IN_GROUP',key='ArrowDown')
            if record['skip']:
                a,b,c = record['skip']
                edge(a,b,'SKIP_TO_LANDMARK',1,'Enter')
                edge(b,c,'NEXT_FOCUS',1,'Tab after skip')
            edge(*record['activation'],'ACTIVATES',key='Enter')
            for k,n in nodes.items():
                if n['landmark'] in nodes:
                    edge(k,n['landmark'],'IN_LANDMARK')
                for label in n['labelled_by']:
                    if label in nodes:
                        edge(k,label,'LABELLED_BY')
                if n['role'] == 'button' and n['control'] and not n['name'].strip():
                    run('MATCH (e:Element {id:$id}), (w:WCAG {number:$num}) CREATE (e)-[:VIOLATES]->(w)',
                        {'id':variant+'/'+k,'num':'4.1.2'})
        db.flush()
    finally:
        db.close()


def review(target=STORE, names=QUERIES, *, include_utterances=True):
    import relate
    target = Path(target).resolve(strict=True)
    db = relate.Database(str(target), read_only=True)
    try:
        result = {name:db.execute(QUERIES[name]).data for name in names}
        for row in result.get('compare', []) if include_utterances else []:
            row['observed_voiceover'] = db.execute('''MATCH (:Page {variant:$v})-[:HAS_TRACE]->(:VoiceTrace)-[:HAS_UTTERANCE]->(u:Utterance)
RETURN u.sequence AS sequence, u.utterance AS utterance, u.element AS element_id ORDER BY sequence''',
                {'v':row['variant']}).data if row['voiceover_status'] == 'imported' else []
        return result
    finally:
        db.close()
