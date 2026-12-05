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


def main():
    handler = (PLUGIN / 'handler.lua').read_text()
    schema = (PLUGIN / 'schema.lua').read_text()
    version = re.search(r'VERSION\s*=\s*"(\d+\.\d+\.\d+)"', handler).group(1)
    name = 'konnect-cost-mgmt-tagging-' + version
    rockspec = 'kong-plugin-cost-mgmt-tagging-' + version + '-1.rockspec'
    if not (ROOT / rockspec).is_file():
        raise SystemExit('VERSIONと一致するrockspecがありません')
    output = ROOT / 'dist' / ('v' + version)
    output.mkdir(parents=True, exist_ok=True)
    sources = [ROOT / p for p in ['README.md', 'LICENSE', 'AGENTS.md', 'CLAUDE.md', rockspec]]
    for directory in ['kong', 'docs', 'tests', 'scripts', 'examples']:
        sources += [p for p in (ROOT / directory).rglob('*')
                    if p.is_file() and (p.suffix in {'.lua', '.json', '.md', '.py'} or p.name == 'Dockerfile.package-test')
                    and '__pycache__' not in p.parts]
    archive = output / (name + '.tar.gz')
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode='w', format=tarfile.PAX_FORMAT) as tar:
        for path in sorted(set(sources)):
            if path.is_symlink():
                raise SystemExit('配布元にsymlinkは許可しません: ' + str(path))
            raw = path.read_bytes()
            info = tarfile.TarInfo(name + '/' + path.relative_to(ROOT).as_posix())
            info.size, info.mode, info.mtime = len(raw), 0o644, 0
            tar.addfile(info, io.BytesIO(raw))
    with archive.open('wb') as f:
        with gzip.GzipFile(filename='', mode='wb', fileobj=f, mtime=0) as compressed:
            compressed.write(data.getvalue())
    rock = output / ('kong-plugin-cost-mgmt-tagging-' + version + '-1.src.rock')
    with zipfile.ZipFile(rock, 'w', zipfile.ZIP_DEFLATED) as z:
        for filename, raw in [(rockspec, (ROOT / rockspec).read_bytes()), (archive.name, archive.read_bytes())]:
            info = zipfile.ZipInfo(filename, date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, raw)
    for mode in ['streaming', 'installed']:
        directory = output / mode
        directory.mkdir(exist_ok=True)
        (directory / 'LICENSE').write_bytes((ROOT / 'LICENSE').read_bytes())
        (directory / 'schema.lua').write_text(schema)
        definition = {'name': 'cost-mgmt-tagging', 'type': mode,
                      'display_name': 'Cost Management汎用タグ付け', 'schema': schema}
        if mode == 'streaming':
            (directory / 'handler.lua').write_text(handler)
            definition['handler'] = handler
        (directory / 'custom-policy.json').write_text(json.dumps(definition, ensure_ascii=False, indent=2) + '\n')
        policy = {'name': 'cost-mgmt-tagging', 'display_name': 'Cost Management汎用タグ付け',
                  'type': 'cost-mgmt-tagging', 'global': True, 'enabled': True,
                  'config': {'client': 'all', 'features': {'orca_project': True}}}
        (directory / 'policy.json').write_text(json.dumps(policy, ensure_ascii=False, indent=2) + '\n')
    artifacts = sorted(p for p in output.rglob('*') if p.is_file() and p.name not in {'manifest.json', 'SHA256SUMS'})
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True, capture_output=True, check=True).stdout.strip()
    dirty = bool(subprocess.run(['git', 'status', '--porcelain'], cwd=ROOT, text=True, capture_output=True, check=True).stdout.strip())
    manifest = {'version': version, 'source_commit': commit, 'working_tree_dirty': dirty,
                'license': 'MIT', 'target': 'Kong AI Gateway 2.3.2',
                'sources': {p.name: digest(p) for p in [PLUGIN / 'handler.lua', PLUGIN / 'schema.lua']},
                'artifacts': {p.relative_to(output).as_posix(): digest(p) for p in artifacts}}
    (output / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    artifacts += [output / 'manifest.json']
    (output / 'SHA256SUMS').write_text(''.join(digest(p) + '  ' + p.relative_to(output).as_posix() + '\n' for p in sorted(artifacts)))
    print(json.dumps({'output': str(output), 'version': version, 'artifacts': len(artifacts)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
