#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 - <<'PY'
from pathlib import Path
import re, zipfile

base = Path('deliverables')
archive = base/'SAIG_22_HeritageDesign_v1.1.0.zip'
entries = [
    'README.md', 'CHANGELOG.md', 'requirements.txt',
    'backend/ai_image.py', 'tests/conftest.py', 'tests/test_image.py', 'backend/__init__.py', 'backend/config.py', 'backend/db.py',
    'backend/redline.py', 'backend/artwork.py', 'backend/prepress.py',
    'backend/provenance.py', 'backend/seed_data.py', 'backend/main.py',
    'frontend/index.html', 'frontend/provenance.html', 'frontend/history.html',
    'frontend/css/app.css', 'frontend/css/tokens.css', 'frontend/js/api.js',
    'frontend/js/theme.js', 'frontend/js/studio.js', 'frontend/js/provenance.js',
    'frontend/js/history.js', 'scripts/start.sh', 'scripts/e2e_verify.mjs',
    'scripts/build_pdf.mjs', 'scripts/package_release.sh',
    'tests/test_api.py', 'tests/test_prepress_pdf.py', 'tests/test_redlines.py',
    'docs/DEMO_SCRIPT_5MIN.md', 'docs/DELIVERY_ONEPAGER.html',
    'deliverables/SAIG_22_一页交付说明.pdf',
] + ['deliverables/screenshots/'+stem+'.png' for stem in (
    '01-studio-light','02-studio-dark','03-prepress-bleed',
    '04-provenance','05-mobile-studio','06-history','07-postcard','08-tote','09-magnet')]
entries += [f'backend/presets/{place}_{style}.jpg'
            for place in ('lihuangpi','bagong','jianghanguan')
            for style in ('linework','tile','colorblock')]
forbidden = [
    rb'/Us' + rb'ers/', rb'-----BEGIN [A-Z ]*PRIVATE KEY-----',
    rb'(?i)(?:api[_-]?key|token|secret|password|authorization)["\x27\s]*[:=]\s*["\x27]?[^\s"\x27,}{]{8,}',
    rb'\b(?:sk-[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16}|gh[pousr]_[A-Za-z0-9]{30,}|Bearer\s+[A-Za-z0-9_.-]{16,})'
]
def check(name, data):
    if not data or any(re.search(rule,data) for rule in forbidden):
        raise SystemExit('空文件、敏感特征或个人路径，停止打包：'+name)
    if name.endswith('.png') and not data.startswith(b'\x89PNG\r\n\x1a\n'):
        raise SystemExit('不是 PNG：'+name)
    if name.endswith('.pdf') and (not data.startswith(b'%PDF-') or len(re.findall(rb'/Type\s*/Page\b',data))!=1):
        raise SystemExit('不是单页 PDF：'+name)
    if name.startswith('frontend/') and re.search(rb'https?://|(?:href|src)=["\x27]//',data):
        raise SystemExit('前端含站外地址：'+name)
payload = {}
for name in entries:
    p = Path(name)
    if not p.is_file() or p.resolve()!=p.absolute():
        raise SystemExit('缺少文件或路径含符号链接：'+name)
    payload[name]=p.read_bytes()
    check(name,payload[name])
if archive.is_symlink():
    raise SystemExit('拒绝写入链接目标')
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as out:
    for name,data in payload.items():
        entry=zipfile.ZipInfo.from_file(name,name)
        out.writestr(entry,data,compress_type=zipfile.ZIP_DEFLATED)
with zipfile.ZipFile(archive) as result:
    if result.namelist()!=entries or result.testzip() is not None:
        raise SystemExit('压缩包内容校验失败')
    for name in entries:
        check(name,result.read(name))
print('PASS', archive, len(entries), 'files')
PY
