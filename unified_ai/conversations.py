import time

class Conversations:
    def __init__(self, db):
        self.db = db
    def create_project(self, name):
        self.db.execute("INSERT OR IGNORE INTO projects(name) VALUES(?)", (name,))
        self.db.commit()
        return self.db.execute("SELECT id FROM projects WHERE name=?", (name,)).fetchone()[0]
    def projects(self):
        return [dict(r) for r in self.db.execute("SELECT * FROM projects ORDER BY name")]
    def project_name(self, pid):
        r = self.db.execute("SELECT name FROM projects WHERE id=?", (pid,)).fetchone() if pid else None
        return r[0] if r else None
    def create(self, title, project_id=None):
        cur = self.db.execute("INSERT INTO conversations(project_id,title,summary,ts) VALUES(?,?,?,?)",
                              (project_id, title, "", time.time()))
        self.db.commit()
        return cur.lastrowid
    def get(self, cid):
        r = self.db.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()
        return dict(r) if r else None
    def list(self, project_id=None):
        q, a = "SELECT * FROM conversations", ()
        if project_id is not None:
            q, a = q + " WHERE project_id=?", (project_id,)
        return [dict(r) for r in self.db.execute(q + " ORDER BY ts DESC", a)]
    def add_message(self, cid, role, content):
        self.db.execute("INSERT INTO messages(conv_id,role,content,ts) VALUES(?,?,?,?)", (cid, role, content, time.time()))
        self.db.execute("UPDATE conversations SET ts=? WHERE id=?", (time.time(), cid))
        self.db.commit()
    def messages(self, cid):
        return [dict(r) for r in self.db.execute("SELECT role, content FROM messages WHERE conv_id=? ORDER BY id", (cid,))]
    def set_summary(self, cid, summary):
        self.db.execute("UPDATE conversations SET summary=? WHERE id=?", (summary, cid))
        self.db.commit()
    def delete(self, cid):
        self.db.execute("DELETE FROM messages WHERE conv_id=?", (cid,))
        self.db.execute("DELETE FROM conversations WHERE id=?", (cid,))
        self.db.commit()
