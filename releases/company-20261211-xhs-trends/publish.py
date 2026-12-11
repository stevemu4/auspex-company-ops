from pathlib import Path
import tarfile, subprocess, hashlib, shlex
p=Path(__file__).resolve().parent
s=p/'site'
rev='company-20261211-xhs-trends'
new=(s/'.next/BUILD_ID').read_text().strip()
old='F2YCsqdAPlnSrd_cCXqiC'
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
 for f in ['app/admin/collection/brands/trend.tsx','app/api/ingest/xhs/comment-categories/route.ts','app/api/admin/xhs-avatar/[key]/route.ts','app/admin/collection/brands/patrol.tsx', 'app/admin/collection/brands/board-url.ts', 'app/admin/collection/brands/briefing.tsx', 'app/admin/collection/brands/board.css', 'app/admin/collection/brands/live-board.tsx', 'app/admin/collection/brands/page.tsx', 'app/admin/collection/brands/pitches.tsx', 'app/admin/collection/brands/view.tsx', 'lib/archive/xhs-board.ts', 'lib/archive/xhs-pitches.ts', 'lib/archive/xhs-metrics.ts', 'tests/xhs-editorial.test.mjs', 'app/api/health/ping/route.ts', 'PROJECT_LOG.md']:t.add(s/f,'source/'+f)
 for f in ['store.ts','run.ts','trend-store.ts','trend-capture.ts']:
  t.add(p.parent/'auspex/companions/xhs-watch/src'/f, 'worker/'+f)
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
health company-20261211-xhs-patrol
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
restore(){ result=$?;trap - EXIT;if test "$result" != 0; then cp "$d/previous-worker/"{store,run}.ts jobs/xhs/src/; rm -f jobs/xhs/src/{trend-store,trend-capture}.ts; if test -d "$d/previous-www"; then sudo -n systemctl stop "$unit" || :;if test -d www;then mv www "$d/failed-www";fi;mv "$d/previous-www" www;fi;sudo -n systemctl start "$unit";fi;exit "$result"; }
exec 8>>jobs/xhs/data/company-job.lock
flock -w 40 8
for file in store.ts run.ts; do test -f "jobs/xhs/src/$file"; done
echo 'eb62a80a228923d476ca54ff55f85fe9950d2a613ce8b32bae3015907f2d7f66  jobs/xhs/src/run.ts' | sha256sum --status -c
echo '8078f1eebfc227642201797906a3f6e0ff89ef5536a9791088c1d70ff15ddb73  jobs/xhs/src/store.ts' | sha256sum --status -c
test ! -e jobs/xhs/src/trend-store.ts
test ! -e jobs/xhs/src/trend-capture.ts
mkdir "$d/previous-worker"
cp jobs/xhs/src/{store,run}.ts "$d/previous-worker/"
quota(){ python3 -c 'import sqlite3,sys; db=sqlite3.connect("jobs/xhs/data/xhs.db",timeout=10); n=db.execute("UPDATE xhs_quota SET daily_limit=? WHERE id=1 AND daily_limit=?",tuple(map(int,sys.argv[1:]))).rowcount; assert n==1; db.commit()' "$1" "$2"; }
test "$(python3 -c 'import sqlite3;print(sqlite3.connect("file:jobs/xhs/data/xhs.db?mode=ro",uri=True).execute("select daily_limit from xhs_quota where id=1").fetchone()[0])')" = 90
trap restore EXIT
for file in trend-store.ts trend-capture.ts store.ts run.ts; do install -m 600 "$d/worker/$file" "jobs/xhs/src/.$file.release"; mv "jobs/xhs/src/.$file.release" "jobs/xhs/src/$file"; done
sudo -n systemctl stop "$unit"
mv www "$d/previous-www"
mv "$d/www" www
sudo -n systemctl start "$unit"
for i in $(seq 1 30);do if health "$1";then break;fi;sleep 1;done
health "$1"
test "$(curl -s -o /dev/null -w '%{http_code}' "$api/api/merch/workbook")" = 401
systemctl is-active "$unit" auspex-trial-1203-scheduled.timer
for path in /api/ingest/xhs/comment-categories /api/admin/xhs-avatar/test; do
 case "$path" in */comment-categories) code=$(curl -s -X POST -o /dev/null -w '%{http_code}' "$api$path");; *) code=$(curl -s -o /dev/null -w '%{http_code}' "$api$path");; esac
 test "$code" = 401
done
/opt/node-v26.2.0-linux-x64/bin/node --experimental-strip-types --input-type=module -e 'import {Store} from "./jobs/xhs/src/store.ts"; const db=new Store("jobs/xhs/data/xhs.db");db.close()'
quota 120 90
trap - EXIT
echo "$1 active; build $2; rollback $3"
'''
with pkg.open('rb') as f:subprocess.run([remote,shlex.join(['bash','-c',cmd,'--',rev,new,old,book,sha(pkg)])],stdin=f,check=True)
