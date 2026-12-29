"""SQLite local persistence; on ephemeral hosting use external persistent storage."""
import sqlite3, json, os, datetime
DB=os.environ.get('V60_DB_PATH',os.path.join(os.path.dirname(__file__),'v60_data.sqlite3'))
def connect():
    c=sqlite3.connect(DB,timeout=10)
    c.execute('CREATE TABLE IF NOT EXISTS trials (id TEXT PRIMARY KEY, metadata TEXT NOT NULL, observations TEXT NOT NULL, created_at TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS models (id INTEGER PRIMARY KEY AUTOINCREMENT, payload TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)')
    c.commit();return c

def save_trial(key,metadata,observations):
    with connect() as c:
        old=c.execute('SELECT metadata,observations FROM trials WHERE id=?',(key,)).fetchone()
        newmd=json.dumps(metadata,ensure_ascii=False); newobs=json.dumps(observations,ensure_ascii=False)
        if old and (old[0]!=newmd or old[1]!=newobs):
            active=c.execute('SELECT id,payload FROM models WHERE active=1 ORDER BY id DESC LIMIT 1').fetchone()
            if active and key in json.loads(active[1]).get('trials',[]):
                c.execute('UPDATE models SET active=0 WHERE id=?',(active[0],))
        c.execute('INSERT OR REPLACE INTO trials VALUES (?,?,?,?)',(key,newmd,newobs,datetime.datetime.now().isoformat(timespec='seconds')))

def list_trials():
    with connect() as c: return [r[0] for r in c.execute('SELECT id FROM trials ORDER BY id').fetchall()]

def get_trial(key):
    with connect() as c: r=c.execute('SELECT metadata,observations FROM trials WHERE id=?',(key,)).fetchone()
    return (json.loads(r[0]),json.loads(r[1])) if r else None

def save_model(payload):
    with connect() as c:
        c.execute('UPDATE models SET active=0')
        c.execute('INSERT INTO models(payload,active,created_at) VALUES(?,1,?)',(json.dumps(payload,ensure_ascii=False),datetime.datetime.now().isoformat(timespec='seconds')))

def get_active():
    with connect() as c: r=c.execute('SELECT payload FROM models WHERE active=1 ORDER BY id DESC LIMIT 1').fetchone()
    return json.loads(r[0]) if r else None


def delete_trial(key):
    """Delete a dataset; invalidate an active model if it references that dataset."""
    with connect() as c:
        row=c.execute('SELECT id FROM trials WHERE id=?',(key,)).fetchone()
        if not row:return False,False
        c.execute('DELETE FROM trials WHERE id=?',(key,))
        active=c.execute('SELECT id,payload FROM models WHERE active=1 ORDER BY id DESC LIMIT 1').fetchone()
        invalidated=False
        if active:
            try:references=json.loads(active[1]).get('trials',[])
            except (ValueError,TypeError):references=[]
            if key in references:
                c.execute('UPDATE models SET active=0 WHERE id=?',(active[0],))
                invalidated=True
        return True,invalidated

def deactivate_model():
    with connect() as c:c.execute('UPDATE models SET active=0 WHERE active=1')
