"""Command-line entry points for offline graph review and static fixture recapture."""
import argparse
import json
from pathlib import Path
from .graph import QUERIES, STORE, build, review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    query = sub.add_parser('query', help='Read the bundled Relate database; no browser required')
    query.add_argument('names', nargs='*', metavar='QUERY', help=', '.join(QUERIES))
    query.add_argument('--db', type=Path, default=STORE)
    capture = sub.add_parser('capture', help='Rebuild the database from the two bundled fixtures')
    capture.add_argument('--db', type=Path, default=STORE)
    args = parser.parse_args()
    if args.command == 'query':
        names = args.names or list(QUERIES)
        unknown = set(names) - QUERIES.keys()
        if unknown:
            parser.error('unknown query: '+', '.join(sorted(unknown)))
        result = review(args.db, names)
    else:
        from .collect import collect
        observed = collect()
        build(observed, args.db)
        result = {'database':str(args.db), 'observations':[
            {k:r[k] for k in ('variant','browser','tab','skip','activation')} for r in observed]}
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == '__main__':
    main()
