import os, sqlite3, tempfile, unittest
from unittest.mock import patch
from fastapi import HTTPException
from backend.app import hypermemory

class HyperMemoryTests(unittest.TestCase):
    def setUp(self):
        handle,self.path=tempfile.mkstemp(suffix=".sqlite3"); os.close(handle)
        def connect():
            db=sqlite3.connect(self.path); db.row_factory=sqlite3.Row; return db
        self.patch_connect=patch.object(hypermemory,"connect",side_effect=connect); self.patch_connect.start()
        hypermemory.init_hypermemory_db()
    def tearDown(self):
        self.patch_connect.stop(); os.unlink(self.path)
    def test_store_and_retrieve_relevant_record(self):
        saved=hypermemory.store_memory(hypermemory.HyperMemoryIn(session_id="s1",content="Проект VERSAL AI предназначен для iPhone",memory_type="project",tags=["VERSAL","iPhone"],importance=5))
        result=hypermemory.retrieve_memories(hypermemory.HyperMemorySearchIn(session_id="s1",query="Как улучшить VERSAL на iPhone?"))
        self.assertEqual(result["count"],1); self.assertEqual(result["items"][0]["id"],saved["id"])
    def test_session_isolation(self):
        hypermemory.store_memory(hypermemory.HyperMemoryIn(session_id="private-a",content="Секретный проект VERSAL"))
        result=hypermemory.retrieve_memories(hypermemory.HyperMemorySearchIn(session_id="private-b",query="VERSAL"))
        self.assertEqual(result["count"],0)
    def test_retrieval_updates_access_metadata(self):
        saved=hypermemory.store_memory(hypermemory.HyperMemoryIn(session_id="s1",content="Предпочтение: русский язык"))
        hypermemory.retrieve_memories(hypermemory.HyperMemorySearchIn(session_id="s1",query="русский язык"))
        db=sqlite3.connect(self.path)
        try: row=db.execute("SELECT access_count,last_accessed_at FROM hypermemory_records WHERE id=?",(saved["id"],)).fetchone()
        finally: db.close()
        self.assertEqual(row[0],1); self.assertIsNotNone(row[1])
    def test_archive_is_session_scoped(self):
        saved=hypermemory.store_memory(hypermemory.HyperMemoryIn(session_id="s1",content="Цель: создать систему"))
        with self.assertRaises(HTTPException): hypermemory.archive_hypermemory_record(saved["id"],session_id="s2")
        self.assertTrue(hypermemory.archive_hypermemory_record(saved["id"],session_id="s1")["archived"])
    def test_empty_content_rejected(self):
        with self.assertRaises(HTTPException): hypermemory.store_memory(hypermemory.HyperMemoryIn(session_id="s1",content="   "))
    def test_character_budget(self):
        for i in range(3): hypermemory.store_memory(hypermemory.HyperMemoryIn(session_id="s1",content=f"VERSAL project detail {i} "+"x"*150))
        result=hypermemory.retrieve_memories(hypermemory.HyperMemorySearchIn(session_id="s1",query="VERSAL project",max_chars=200))
        self.assertLessEqual(sum(len(x["content"])+24 for x in result["items"]),200)

if __name__=="__main__": unittest.main()
