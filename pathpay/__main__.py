"""Command-line entry points for offline graph review and static fixture recapture."""
import argparse
import json
from pathlib import Path
from .graph import QUERIES, STORE, build, review, site_fingerprint

BRIEF = ('shortest','unnamed','compare')


def brief_lines(result):
    for name, rows in result.items():
        for r in rows:
            label = f"{r['variant'].upper():<4}"
            if name == 'shortest':
                yield f"{label}  Predicted keyboard path to Pay: {r['actions']} actions"
            elif name == 'unnamed':
                yield f"{label}  Tab #{r['unnamed_at_action']}: {r['element']}  |  WCAG {r['criterion']}"
            elif name == 'compare':
                observed = r['pay_utterance_order']
                pay = f'#{observed}' if observed is not None else 'not observed'
                yield f"{label}  Keyboard: {r['best_keyboard_actions']}  |  Pay VO utterance: {pay}  |  Spoken edges: {r['spoken_edges']}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    query = sub.add_parser('query', help='Read the bundled Relate database; no browser required')
    query.add_argument('names', nargs='*', metavar='QUERY', help=', '.join(QUERIES))
    query.add_argument('--db', type=Path, default=STORE)
    query.add_argument('--brief', action='store_true', help='Compact live output for shortest, unnamed and compare; omit full spoken text')
    capture = sub.add_parser('capture', help='Rebuild the database from the two bundled fixtures')
    capture.add_argument('--db', type=Path, default=STORE)
    sub.add_parser('site-fingerprint', help='Print the normalized SHA-256 of the frozen site files')
    voice = sub.add_parser('import-voiceover', help='Import a manually reviewed VoiceOver trace into an existing database')
    voice.add_argument('trace', type=Path)
    voice.add_argument('--db', type=Path, default=STORE)
    args = parser.parse_args()
    if args.command == 'query':
        names = args.names or list(BRIEF if args.brief else QUERIES)
        unknown = set(names) - QUERIES.keys()
        if unknown:
            parser.error('unknown query: '+', '.join(sorted(unknown)))
        if args.brief and set(names)-set(BRIEF):
            parser.error('--brief is available for '+', '.join(BRIEF))
        result = review(args.db, names, include_utterances=not args.brief)
        if args.brief:
            print(*brief_lines(result),sep='\n')
            return
    elif args.command == 'site-fingerprint':
        print(site_fingerprint())
        return
    elif args.command == 'import-voiceover':
        from .voiceover import import_trace
        try:
            result = import_trace(args.trace, args.db)
        except (ValueError, OSError) as error:
            parser.error(str(error))
    else:
        from .collect import collect
        observed = collect()
        build(observed, args.db)
        result = {'database':str(args.db), 'site_sha256':site_fingerprint(), 'observations':[
            {k:r[k] for k in ('variant','browser','tab','skip','activation','arrow_moves')} for r in observed]}
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == '__main__':
    main()
