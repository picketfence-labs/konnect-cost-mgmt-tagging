"""配布物の内容、版、hash、パッケージ内の同一ソースを検証する。"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tarfile
import zipfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    parser.add_argument('--require-clean', action='store_true', help='正式配布用のclean commitを要求する')
    args = parser.parse_args()
    directory = args.directory.resolve()
    manifest = json.loads((directory / 'manifest.json').read_text())
    version = manifest['version']
    if not re.fullmatch(r'\d+\.\d+\.\d+', version): raise SystemExit('不正な版です')
    if not re.fullmatch(r'[0-9a-f]{40}', manifest['source_commit']): raise SystemExit('不正なcommitです')
    if type(manifest['working_tree_dirty']) is not bool: raise SystemExit('dirty状態が不正です')
    if args.require_clean and manifest['working_tree_dirty']: raise SystemExit('正式配布にはclean commitが必要です')
    if manifest['license'] != 'MIT' or manifest['target'] != 'Kong AI Gateway 2.3.2': raise SystemExit('互換情報が不正です')
    expected = {'konnect-cost-mgmt-tagging-' + version + '.tar.gz',
                'kong-plugin-cost-mgmt-tagging-' + version + '-1.src.rock'}
    for mode in ['streaming', 'installed']:
        expected.update(mode + '/' + item for item in ['LICENSE', 'schema.lua', 'custom-policy.json', 'policy.json'])
    expected.add('streaming/handler.lua')
    paths = list(directory.rglob('*'))
    if any(p.is_symlink() for p in paths): raise SystemExit('配布物にsymlinkがあります')
    actual = {p.relative_to(directory).as_posix() for p in paths if p.is_file()}
    if actual != expected | {'manifest.json', 'SHA256SUMS'}: raise SystemExit('配布物一覧が不一致です')
    if set(manifest['artifacts']) != expected: raise SystemExit('manifest一覧が不一致です')
    checksums = {}
    for line in (directory / 'SHA256SUMS').read_text().splitlines():
        wanted, relative = line.split('  ', 1)
        if relative in checksums or relative not in expected | {'manifest.json'}: raise SystemExit('checksum一覧が不正です')
        checksums[relative] = wanted
        path = directory / relative
        if hashlib.sha256(path.read_bytes()).hexdigest() != wanted: raise SystemExit('hash不一致: ' + relative)
        if relative != 'manifest.json' and manifest['artifacts'][relative] != wanted: raise SystemExit('manifest hash不一致')
    if set(checksums) != expected | {'manifest.json'}: raise SystemExit('checksum一覧が不完全です')
    archive = directory / ('konnect-cost-mgmt-tagging-' + version + '.tar.gz')
    rockspec = 'kong-plugin-cost-mgmt-tagging-' + version + '-1.rockspec'
    rock = directory / ('kong-plugin-cost-mgmt-tagging-' + version + '-1.src.rock')
    with tarfile.open(archive, 'r:gz') as tar:
        prefix = 'konnect-cost-mgmt-tagging-' + version + '/'
        names = [member.name for member in tar.getmembers()]
        if len(names) != len(set(names)): raise SystemExit('重複archive要素です')
        for member in tar.getmembers():
            if not member.name.startswith(prefix) or '..' in Path(member.name).parts or not member.isfile():
                raise SystemExit('不正なarchive要素です')
        for document in ['README.md', 'README.ja.md', 'INSTRUCTION.md', 'INSTRUCTION.ja.md', 'POLICY.md', 'POLICY.ja.md', 'CHANGELOG.md', 'CHANGELOG.ja.md']:
            if prefix + document not in names:
                raise SystemExit('必須ドキュメントがありません: ' + document)
        for filename in ['handler.lua', 'schema.lua']:
            raw = tar.extractfile(prefix + 'kong/plugins/cost-mgmt-tagging/' + filename).read()
            if raw != (directory / 'streaming' / filename).read_bytes(): raise SystemExit('両形式のソース不一致')
            if hashlib.sha256(raw).hexdigest() != manifest['sources'][filename]: raise SystemExit('source hash不一致')
        license_text = tar.extractfile(prefix + 'LICENSE').read()
        if b'MIT License' not in license_text or b'Permission is hereby granted' not in license_text: raise SystemExit('MITがありません')
        for mode in ['streaming', 'installed']:
            if (directory / mode / 'LICENSE').read_bytes() != license_text: raise SystemExit('LICENSE不一致')
        handler = (directory / 'streaming/handler.lua').read_text()
        if re.search(r'VERSION\s*=\s*"(\d+\.\d+\.\d+)"', handler).group(1) != version: raise SystemExit('handler版不一致')
        spec = tar.extractfile(prefix + rockspec).read().decode()
        if not re.search(r'version\s*=\s*"' + re.escape(version) + r'-1"', spec): raise SystemExit('rockspec版不一致')
        with zipfile.ZipFile(rock) as z:
            if len(z.namelist()) != 2 or set(z.namelist()) != {rockspec, archive.name}: raise SystemExit('rock内の要素が不正です')
            if z.read(archive.name) != archive.read_bytes(): raise SystemExit('rock内のarchive不一致')
            if z.read(rockspec) != tar.extractfile(prefix + rockspec).read(): raise SystemExit('rockspec不一致')
    streamed = json.loads((directory / 'streaming/custom-policy.json').read_text())
    installed = json.loads((directory / 'installed/custom-policy.json').read_text())
    if streamed['type'] != 'streaming' or installed['type'] != 'installed': raise SystemExit('type不一致')
    if streamed['schema'] != installed['schema'] or 'handler' in installed: raise SystemExit('登録定義の不一致')
    schema = (directory / 'streaming/schema.lua').read_bytes()
    if streamed['schema'].encode() != schema or (directory / 'installed/schema.lua').read_bytes() != schema: raise SystemExit('schema登録値の不一致')
    if streamed['name'] != 'cost-mgmt-tagging' or installed['name'] != streamed['name']: raise SystemExit('登録名の不一致')
    policies = [json.loads((directory / mode / 'policy.json').read_text()) for mode in ['streaming', 'installed']]
    if policies[0] != policies[1]: raise SystemExit('Policy設定の不一致')
    policy = policies[0]
    if policy['name'] != streamed['name'] or policy['type'] != streamed['name'] or policy['global'] is not True or policy['enabled'] is not True: raise SystemExit('Policyの名前/type/scope/有効状態が不正です')
    if streamed['handler'].encode() != (directory / 'streaming/handler.lua').read_bytes(): raise SystemExit('handler登録値の不一致')
    print('配布物検証OK: hash・版・MIT・rock形式・両方式の共通ソース')


if __name__ == '__main__':
    main()
