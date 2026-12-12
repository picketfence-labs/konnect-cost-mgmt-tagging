"""共通ソースから両配布形式を生成する。公開や配備は行わない。"""
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / 'kong/plugins/cost-mgmt-tagging'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_source(path):
    # 最終ファイルだけでなく、追跡パスの途中にあるdirectory symlinkも拒否する。
    current = ROOT
    for part in path.relative_to(ROOT).parts:
        current = current / part
        if current.is_symlink():
            raise SystemExit('配布元にsymlinkは許可しません: ' + str(current.relative_to(ROOT)))
    return path.read_bytes()


def main():
    handler = read_source(PLUGIN / 'handler.lua').decode()
    schema = read_source(PLUGIN / 'schema.lua').decode()
    version = re.search(r'VERSION\s*=\s*"(\d+\.\d+\.\d+)"', handler).group(1)
    name = 'konnect-cost-mgmt-tagging-' + version
    rockspec = 'kong-plugin-cost-mgmt-tagging-' + version + '-1.rockspec'
    if not (ROOT / rockspec).is_file():
        raise SystemExit('VERSIONと一致するrockspecがありません')
    output = ROOT / 'dist' / ('v' + version)
    expected = {name + '.tar.gz', 'kong-plugin-cost-mgmt-tagging-' + version + '-1.src.rock',
                'manifest.json', 'SHA256SUMS'}
    for mode in ['streaming', 'installed']:
        expected.update(mode + '/' + item for item in ['LICENSE', 'schema.lua', 'custom-policy.json', 'policy.json'])
    expected.add('streaming/handler.lua')
    # 以前の生成物やsymlinkを、新しい配布物へ取り込まない。削除せず利用者へ返す。
    if output.is_symlink() or output.parent.is_symlink():
        raise SystemExit('生成先にsymlinkは許可しません')
    if output.exists():
        for path in output.rglob('*'):
            relative = path.relative_to(output).as_posix()
            if path.is_symlink() or (path.is_file() and relative not in expected) or (path.is_dir() and relative not in {'streaming', 'installed'}):
                raise SystemExit('生成先に想定外の要素があります: ' + relative)
    output.mkdir(parents=True, exist_ok=True)
    sources = [ROOT / p for p in ['README.md', 'README.ja.md', 'INSTRUCTION.md', 'INSTRUCTION.ja.md', 'POLICY.md', 'POLICY.ja.md', 'CHANGELOG.md', 'CHANGELOG.ja.md', 'LICENSE', 'AGENTS.md', 'CLAUDE.md', '.dockerignore'] + [rockspec]]
    # ignored/untrackedな要求captureやローカル設定は、拡張子が同じでも配布しない。
    tracked = subprocess.run(['git', 'ls-files', '-z', '--', 'kong', 'docs', 'tests', 'scripts', 'examples', 'deploy', 'docker'],
                             cwd=ROOT, capture_output=True, check=True).stdout.decode().split('\0')
    sources += [ROOT / name for name in tracked if name
                and (Path(name).suffix in {'.lua', '.json', '.md', '.py', '.yaml', '.yml'} or Path(name).name in {'Dockerfile.package-test', 'Dockerfile'})
                and '__pycache__' not in Path(name).parts]
    archive = output / (name + '.tar.gz')
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode='w', format=tarfile.PAX_FORMAT) as tar:
        for path in sorted(set(sources)):
            raw = read_source(path)
            info = tarfile.TarInfo(name + '/' + path.relative_to(ROOT).as_posix())
            info.size, info.mode, info.mtime = len(raw), 0o644, 0
            tar.addfile(info, io.BytesIO(raw))
    with archive.open('wb') as f:
        with gzip.GzipFile(filename='', mode='wb', fileobj=f, mtime=0) as compressed:
            compressed.write(data.getvalue())
    rock = output / ('kong-plugin-cost-mgmt-tagging-' + version + '-1.src.rock')
    with zipfile.ZipFile(rock, 'w', zipfile.ZIP_DEFLATED) as z:
        for filename, raw in [(rockspec, read_source(ROOT / rockspec)), (archive.name, archive.read_bytes())]:
            info = zipfile.ZipInfo(filename, date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, raw)
    for mode in ['streaming', 'installed']:
        directory = output / mode
        directory.mkdir(exist_ok=True)
        (directory / 'LICENSE').write_bytes(read_source(ROOT / 'LICENSE'))
        (directory / 'schema.lua').write_text(schema)
        definition = {'name': 'cost-mgmt-tagging', 'type': mode,
                      'display_name': 'Cost Management project tagging', 'schema': schema}
        if mode == 'streaming':
            (directory / 'handler.lua').write_text(handler)
            definition['handler'] = handler
        (directory / 'custom-policy.json').write_text(json.dumps(definition, ensure_ascii=False, indent=2) + '\n')
        policy = {'name': 'cost-mgmt-tagging', 'display_name': 'Cost Management project tagging',
                  'type': 'cost-mgmt-tagging', 'global': True, 'enabled': True,
                  'config': {'client': 'all', 'features': {'orca_project': True}}}
        (directory / 'policy.json').write_text(json.dumps(policy, ensure_ascii=False, indent=2) + '\n')
    artifacts = sorted(p for p in output.rglob('*') if p.is_file() and p.name not in {'manifest.json', 'SHA256SUMS'})
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True, capture_output=True, check=True).stdout.strip()
    dirty = bool(subprocess.run(['git', 'status', '--porcelain'], cwd=ROOT, text=True, capture_output=True, check=True).stdout.strip())
    manifest = {'version': version, 'source_commit': commit, 'working_tree_dirty': dirty,
                'license': 'MIT', 'target': 'Kong AI Gateway 2.3.2',
                'sources': {'handler.lua': hashlib.sha256(handler.encode()).hexdigest(),
                            'schema.lua': hashlib.sha256(schema.encode()).hexdigest()},
                'artifacts': {p.relative_to(output).as_posix(): digest(p) for p in artifacts}}
    (output / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    artifacts += [output / 'manifest.json']
    (output / 'SHA256SUMS').write_text(''.join(digest(p) + '  ' + p.relative_to(output).as_posix() + '\n' for p in sorted(artifacts)))
    print(json.dumps({'output': str(output), 'version': version, 'artifacts': len(artifacts)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
