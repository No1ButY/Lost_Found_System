import argparse
from contextlib import closing
from datetime import datetime
from pathlib import Path

from mysql_database import ROOT, backup, connect, maintenance


def seed(data_directory, config=None):
    with closing(connect(data_directory, config)) as connection, maintenance(connection):
        destination = Path(data_directory) / 'backups' / ('before-semantic-demo-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '.json')
        backup(connection, destination)
        contents = (ROOT / 'sql/02-semantic-demo.sql').read_text(encoding='utf-8')
        try:
            for statement in contents.split(';'):
                if statement.strip():
                    connection.execute(statement)
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
    print('Semantic demo ready; existing accounts and item states were preserved.')
    print('Backup:', destination)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Append zero-title-overlap semantic demonstration cases to an initialized MySQL database.')
    parser.add_argument('--data-dir', type=Path, default=ROOT / 'data')
    parser.add_argument('--config', type=Path)
    args = parser.parse_args()
    seed(args.data_dir, args.config)
