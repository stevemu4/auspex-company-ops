from pathlib import Path
import tarfile, subprocess, hashlib, shlex
p=Path(__file__).resolve().parent
s=p/'site'
rev='company-20261211-review-evidence'
new=(s/'.next/BUILD_ID').read_text().strip()
old='E5Mw7wboB_xl-n9-TNm_e'
book='6e2195b90e02580c3ce928703ab1c5391a9563a840b984c3cbb2610d76e2125a'
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
assert sha(s/'.next/standalone/merch-assets/catalog.xlsx')==book
def allow(member):
 parts=Path(member.name).parts
 if 'merch-assets' in parts or any(x.startswith('.env') or x in ('.git','.DS_Store','.npmrc','.local-runtime','.archive-preview','sharp-darwin-arm64','sharp-libvips-darwin-arm64') or x.endswith(('.db','.sqlite','.pem','.p12')) for x in parts):return None
 return member
pkg=p/'web.tgz'
with tarfile.open(pkg,'w:gz',compresslevel=2) as t:
 for src,dst in [('.next/standalone','www'),('.next/static','www/.next/static'),('public','www/public')]:t.add(s/src,dst,filter=allow)
 for f in ['app/api/collection/tick/route.ts', 'app/api/health/ping/route.ts', 'lib/collection/engine.ts', 'lib/collection/providers.ts', 'lib/collection/review.ts', 'lib/collection/state.ts', 'tests/collection-format.test.mjs', 'tests/collection-progress.test.mjs', 'tests/model-format.test.mjs', 'lib/collection/review-evidence.ts', 'PROJECT_LOG.md']:t.add(s/f,'source/'+f)
with tarfile.open(pkg) as t:
 for name in ['www/server.js','www/.next/server/app/admin/collection/brands/page.js','www/.next/server/app/admin/collection/brands/history/page.js','www/node_modules/@img/sharp-linux-x64/lib/sharp-linux-x64-0.35.5.node']:assert t.getmember(name).size>0,name
 assert not any('merch-assets' in Path(m.name).parts for m in t)
remote=str(p.parent/'remote')
cmd=r'''set -eu
umask 077
cd /home/ubuntu/.local/share/auspex-trial-1203
test "$(hostname)" = VM-100-108-ubuntu
d="$PWD/releases/$1"
unit=auspex-trial-1203.service
api=http://127.0.0.1:39763
health(){ curl --noproxy '*' -fsS --max-time 4 "$api/api/health/ping" 2>/dev/null | grep -Fq "\"revision\":\"$1\""; }
exec 9>>releases/.www-release.lock
flock -w 30 9
test "$(cat www/.next/BUILD_ID)" = "$3"
health company-20261211-xhs-patrol-receipt
echo "$4  www/merch-assets/catalog.xlsx" | sha256sum --status -c
mkdir -p "$d"
test ! -e "$d/previous-www"
test ! -e "$d/failed-www"
upload=$(mktemp "$d/payload.XXXXXX")
trap 'rm -f "$upload"' EXIT
cat > "$upload"
echo "$5  $upload" | sha256sum --status -c
tar xzf "$upload" -C "$d"
test "$(cat "$d/www/.next/BUILD_ID")" = "$2"
test ! -d "$d/www/merch-assets"
cp -a --reflink=auto www/merch-assets "$d/www/"
cp -an www/.next/static/. "$d/www/.next/static/"
cmp -s www/merch-assets/catalog.xlsx "$d/www/merch-assets/catalog.xlsx"
rm -f "$upload"
restore(){ result=$?;trap - EXIT;if test "$result" != 0; then if test -d "$d/previous-www"; then sudo -n systemctl stop "$unit" || :;if test -d www;then mv www "$d/failed-www";fi;mv "$d/previous-www" www;fi;sudo -n systemctl start "$unit";fi;exit "$result"; }
trap restore EXIT
sudo -n systemctl stop "$unit"
mv www "$d/previous-www"
mv "$d/www" www
sudo -n systemctl start "$unit"
for i in $(seq 1 30);do if health "$1";then break;fi;sleep 1;done
health "$1"
test "$(curl -s -o /dev/null -w '%{http_code}' "$api/api/merch/workbook")" = 401
systemctl is-active "$unit" auspex-trial-1203-scheduled.timer
python3 - <<'PREPARE'
from pathlib import Path
import urllib.request,json,time
env=dict(line.split('=',1) for line in Path('state/service.env').read_text().splitlines() if '=' in line and not line.startswith('#'))
token=env['AUSPEX_COLLECTION_TOKEN'].strip().strip('"').strip("'")
req=urllib.request.Request('http://127.0.0.1:39763/api/collection/tick?mode=prepare-review-evidence',method='POST',headers={'Authorization':'Bearer '+token})
for attempt in range(10):
 with urllib.request.urlopen(req,timeout=150) as r: result=json.load(r)
 if result.get('state')=='ready':break
 if result.get('state')!='busy':raise RuntimeError('baseline not ready')
 time.sleep(2)
assert result.get('state')=='ready' and result['baseline']>0,result
print('Production evidence baseline:',result)
PREPARE
trap - EXIT
echo "$1 active; build $2; rollback $3"
'''
with pkg.open('rb') as f:subprocess.run([remote,shlex.join(['bash','-c',cmd,'--',rev,new,old,book,sha(pkg)])],stdin=f,check=True)
