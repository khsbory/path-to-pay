"""Import ordered, explicitly mapped VoiceOver evidence without guessing gaps."""
from hashlib import sha256
import json
from pathlib import Path
import re
from shutil import copyfile
from .graph import STORE, site_fingerprint, store_writer


def no_duplicate_keys(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError('Duplicate JSON key: '+key)
        out[key] = value
    return out


def load_trace(source):
    source = Path(source)
    if source.stat().st_size > 2_000_000:
        raise ValueError('VoiceOver trace is larger than 2 MB')
    doc = json.loads(source.read_text(encoding='utf-8-sig'), object_pairs_hook=no_duplicate_keys)
    if not isinstance(doc, dict) or set(doc) != {'trace_id','variant','site_sha256','records'}:
        raise ValueError('Expected trace_id, variant, site_sha256 and records')
    if not isinstance(doc['trace_id'],str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}',doc['trace_id']):
        raise ValueError('Invalid trace ID')
    if doc['variant'] not in ('good','bad') or doc['site_sha256'] != site_fingerprint():
        raise ValueError('Trace variant or frozen site SHA-256 does not match this checkout')
    rows = doc['records']
    if not isinstance(rows,list) or not 1 <= len(rows) <= 400:
        raise ValueError('Trace must contain 1 to 400 ordered utterance rows')
    for i, row in enumerate(rows, 1):
        if not isinstance(row,dict) or set(row) != {'order','utterance','element_id'} or type(row['order']) is not int or row['order'] != i:
            raise ValueError(f'Expected exactly one row for utterance order {i}')
        text, element = row['utterance'], row['element_id']
        if not isinstance(text,str) or not text.strip() or len(text) > 4000 or '\x00' in text:
            raise ValueError(f'Invalid utterance text at order {i}')
        if element is not None and (not isinstance(element,str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,79}',element) or element=='start'):
            raise ValueError(f'Use a stable element ID or null at order {i}')
    return doc


def import_trace(source, target=STORE):
    doc = load_trace(source)
    target = Path(target).resolve(strict=True)
    with store_writer(target) as staged:
        copyfile(target, staged)
        result = write_trace(doc, staged)
        if result['status'] == 'imported':
            staged.replace(target)
    return result


def write_trace(doc, target):
    import relate
    trace_id, variant, rows = doc['trace_id'], doc['variant'], doc['records']
    fingerprint = sha256(json.dumps(doc, ensure_ascii=False, sort_keys=True,separators=(',',':')).encode()).hexdigest()
    db = relate.Database(str(target))
    try:
        db.begin_transaction()
        run = db.execute
        params = {'v':variant,'trace':trace_id,'hash':fingerprint}
        pages = run('MATCH (p:Page {variant:$v}) RETURN p.site_sha256 AS hash',params).data
        if pages != [{'hash':doc['site_sha256']}]:
            raise ValueError('Target Relate database was not built for the frozen site/variant')
        prior = run('MATCH (:Page {variant:$v})-[:HAS_TRACE]->(t:VoiceTrace) RETURN t.id AS id, t.payload_sha256 AS hash',params).data
        if prior:
            if prior != [{'id':trace_id,'hash':fingerprint}]:
                raise ValueError('This variant already has a different trace; preserve the existing evidence')
            db.rollback_transaction()
            return {'status':'already_imported','variant':variant,'trace_id':trace_id}
        if run('MATCH (t:VoiceTrace {id:$trace}) RETURN t.id AS id',params).data:
            raise ValueError('Trace ID already belongs to the other variant')
        valid = {r['id'] for r in run('MATCH (:Page {variant:$v})-[:CONTAINS]->(e:Element) RETURN e.element AS id',params).data}
        for row in rows:
            if row['element_id'] is not None and row['element_id'] not in valid:
                raise ValueError(f"Explicit mapping at order {row['order']} is not part of the variant; use null when unresolved")
        run('''MATCH (p:Page {variant:$v}) CREATE (p)-[:HAS_TRACE]->(:VoiceTrace {id:$trace,payload_sha256:$hash})''',params)
        for row in rows:
            i, element = row['order'], row['element_id']
            props = dict(params, ord=i, text=row['utterance'], name=element, mapped=element is not None,
                         uid=f'{trace_id}/{i}', previous=f'{trace_id}/{i-1}',
                         element=variant+'/'+element if element is not None else None)
            run('''MATCH (t:VoiceTrace {id:$trace})
CREATE (t)-[:HAS_UTTERANCE]->(:Utterance {id:$uid,sequence:$ord,utterance:$text,mapped:$mapped,element:$name})''',props)
            if i>1:
                run('MATCH (a:Utterance {id:$previous}), (b:Utterance {id:$uid}) CREATE (a)-[:NEXT_UTTERANCE]->(b)',props)
            if element is not None:
                run('MATCH (u:Utterance {id:$uid}), (e:Element {id:$element}) CREATE (u)-[:MAPS_TO]->(e)',props)
        run('''MATCH (:VoiceTrace {id:$trace})-[:HAS_UTTERANCE]->(a:Utterance)-[:NEXT_UTTERANCE]->(b:Utterance),
(a)-[:MAPS_TO]->(x:Element), (b)-[:MAPS_TO]->(y:Element)
CREATE (x)-[:SPOKEN_NEXT {trace:$trace, from_order:a.sequence, to_order:b.sequence}]->(y)''',params)
        db.commit_transaction()
        db.flush()
    except BaseException:
        if db.transaction_active():
            db.rollback_transaction()
        raise
    finally:
        db.close()
    return {'status':'imported','variant':variant,'trace_id':trace_id,'utterances':len(rows),
            'unmapped':sum(r['element_id'] is None for r in rows)}
