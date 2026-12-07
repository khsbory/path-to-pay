"""Build and query a local single-file Relate 1.5.0 store."""
import json
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT/'data'/'path-to-pay.rl'

QUERIES = {
    'shortest': '''MATCH (p:Page)-[:STARTS_AT]->(s:Element), (p)-[:TARGETS]->(t:Element)
MATCH r = shortestPath((s)-[:NEXT_FOCUS|SKIP_TO_LANDMARK*]->(t))
RETURN p.variant AS variant, length(r) AS actions ORDER BY variant''',
    'unnamed': '''MATCH (p:Page)-[:STARTS_AT]->(s:Element), (p)-[:TARGETS]->(t:Element),
(p)-[:CONTAINS]->(u:Element)-[:VIOLATES]->(w:WCAG)
MATCH r = shortestPath((s)-[:NEXT_FOCUS*]->(u))
MATCH q = shortestPath((u)-[:NEXT_FOCUS*]->(t))
RETURN p.variant AS variant, u.element AS element, w.number AS criterion,
length(r) AS unnamed_at_action, length(q) AS remaining_actions ORDER BY variant, element''',
    'unreachable': '''MATCH (p:Page)-[:CONTAINS]->(e:Element)
WHERE e.control = true AND e.sequentially_reached = false
RETURN p.variant AS variant, e.element AS element, e.name AS name ORDER BY variant, element''',
    'landmark': '''MATCH (p:Page)-[:STARTS_AT]->(s:Element), (p)-[:TARGETS]->(t:Element),
(p)-[:CONTAINS]->(k:Element)-[:SKIP_TO_LANDMARK]->(l:Element)
MATCH plain = shortestPath((s)-[:NEXT_FOCUS*]->(t))
MATCH to_skip = shortestPath((s)-[:NEXT_FOCUS*]->(k))
MATCH from_landmark = shortestPath((l)-[:NEXT_FOCUS*]->(t))
RETURN p.variant AS variant, l.name AS landmark, length(plain) AS tab_actions,
length(to_skip) + 1 + length(from_landmark) AS skip_actions,
length(plain) - length(to_skip) - 1 - length(from_landmark) AS saved_actions ORDER BY variant''',
    'compare': '''MATCH (p:Page)-[:STARTS_AT]->(s:Element), (p)-[:TARGETS]->(t:Element)
MATCH tabs = shortestPath((s)-[:NEXT_FOCUS*]->(t))
MATCH all_keys = shortestPath((s)-[:NEXT_FOCUS|SKIP_TO_LANDMARK*]->(t))
OPTIONAL MATCH (p)-[:CONTAINS]->(:Element)-[voice:SPOKEN_NEXT]->(:Element)
RETURN p.variant AS variant, length(tabs) AS tab_actions, length(all_keys) AS best_keyboard_actions,
count(voice) AS spoken_edges ORDER BY variant''',
}


def build(observations, target=STORE):
    import relate
    target = Path(target).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f'.build-{uuid4().hex}.rl')
    db = relate.Database(str(tmp))
    try:
        run = db.execute
        run('CREATE (:WCAG {number:$number, title:$title})', {'number':'4.1.2','title':'Name, Role, Value'})
        for record in observations:
            variant = record['variant']
            nodes = dict(record['nodes'])
            nodes['start'] = {'role':'synthetic-start','name':'Before first Tab','state':{},'labelled_by':[], 'control':False,'landmark':None}
            run('CREATE (:Page {variant:$variant, engine:$engine})', {'variant':variant,'engine':f"Chrome {record['browser']}"})
            for k, n in nodes.items():
                run('''MATCH (p:Page {variant:$v})
CREATE (p)-[:CONTAINS]->(:Element {id:$id, element:$element, role:$role, name:$name, state:$state,
control:$control, sequentially_reached:$reached})''', {'v':variant,'id':variant+'/'+k,'element':k,
                    'role':n['role'],'name':n['name'],'state':json.dumps(n['state'],sort_keys=True),
                    'control':n['control'],'reached':k in record['tab']})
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
    except BaseException:
        db.close()
        tmp.unlink(missing_ok=True)
        raise
    else:
        db.close()
        tmp.replace(target)


def review(target=STORE, names=QUERIES):
    import relate
    target = Path(target).resolve(strict=True)
    db = relate.Database(str(target), read_only=True)
    try:
        return {name:db.execute(QUERIES[name]).data for name in names}
    finally:
        db.close()
