"""配布物の内容、版、hash、パッケージ内の同一ソースを検証する。"""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile
import zipfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    directory = args.directory.resolve()
    manifest = json.loads((directory / 'manifest.json').read_text())
    for line in (directory / 'SHA256SUMS').read_text().splitlines():
        wanted, relative = line.split('  ', 1)
        path = (directory / relative).resolve()
        if not path.is_relative_to(directory): raise SystemExit('範囲外の成果物です')
        if hashlib.sha256(path.read_bytes()).hexdigest() != wanted: raise SystemExit('hash不一致: ' + relative)
    version = manifest['version']
    archive = directory / ('konnect-cost-mgmt-tagging-' + version + '.tar.gz')
    rockspec = 'kong-plugin-cost-mgmt-tagging-' + version + '-1.rockspec'
    rock = directory / ('kong-plugin-cost-mgmt-tagging-' + version + '-1.src.rock')
    with tarfile.open(archive, 'r:gz') as tar:
        prefix = 'konnect-cost-mgmt-tagging-' + version + '/'
        for member in tar.getmembers():
            if not member.name.startswith(prefix) or '..' in Path(member.name).parts or not member.isfile():
                raise SystemExit('不正なarchive要素です')
        for filename in ['handler.lua', 'schema.lua']:
            raw = tar.extractfile(prefix + 'kong/plugins/cost-mgmt-tagging/' + filename).read()
            if raw != (directory / 'streaming' / filename).read_bytes(): raise SystemExit('両形式のソース不一致')
            if hashlib.sha256(raw).hexdigest() != manifest['sources'][filename]: raise SystemExit('source hash不一致')
        if b'MIT License' not in tar.extractfile(prefix + 'LICENSE').read(): raise SystemExit('MITがありません')
        with zipfile.ZipFile(rock) as z:
            if set(z.namelist()) != {rockspec, archive.name}: raise SystemExit('rock内の要素が不正です')
            if z.read(archive.name) != archive.read_bytes(): raise SystemExit('rock内のarchive不一致')
            if z.read(rockspec) != tar.extractfile(prefix + rockspec).read(): raise SystemExit('rockspec不一致')
    streamed = json.loads((directory / 'streaming/custom-policy.json').read_text())
    installed = json.loads((directory / 'installed/custom-policy.json').read_text())
    if streamed['type'] != 'streaming' or installed['type'] != 'installed': raise SystemExit('type不一致')
    if streamed['schema'] != installed['schema'] or 'handler' in installed: raise SystemExit('登録定義の不一致')
    if streamed['handler'].encode() != (directory / 'streaming/handler.lua').read_bytes(): raise SystemExit('handler登録値の不一致')
    print('配布物検証OK: hash・版・MIT・rock形式・両方式の共通ソース')


if __name__ == '__main__':
    main()
