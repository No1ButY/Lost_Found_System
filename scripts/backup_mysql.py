import argparse
from contextlib import closing
from datetime import datetime
import json
from pathlib import Path

from mysql_database import ROOT, backup, connect, maintenance, restore


def main():
    parser = argparse.ArgumentParser(description='Back up MySQL application tables or restore into an empty initialized database.')
    parser.add_argument('--data-dir', type=Path, default=ROOT / 'data')
    parser.add_argument('--config', type=Path)
    parser.add_argument('--restore', type=Path)
    args = parser.parse_args()
    with closing(connect(args.data_dir, args.config)) as connection, maintenance(connection):
        if args.restore:
            restore(connection, json.loads(args.restore.read_text(encoding='utf-8')))
            print('MySQL application backup restored.')
        else:
            destination = args.data_dir / 'backups' / ('mysql-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '.json')
            backup(connection, destination)
            print('MySQL backup:', destination)


if __name__ == '__main__':
    main()
