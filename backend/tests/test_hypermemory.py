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
    def test_memory_survives_database_reinitialization(self):
        saved = hypermemory.store_memory(
            hypermemory.HyperMemoryIn(
                session_id="restart-check",
                content="VERSAL durable memory survives application database initialization",
                memory_type="project",
                tags=["durability", "restart"],
            )
        )

        # A new application process runs this initializer at startup. Re-running
        # it against the same persistent database must preserve existing rows.
        hypermemory.init_hypermemory_db()

        result = hypermemory.retrieve_memories(
            hypermemory.HyperMemorySearchIn(
                session_id="restart-check",
                query="VERSAL durable memory restart",
            )
        )
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["items"][0]["id"], saved["id"])
        self.assertIn("survives application database initialization", result["items"][0]["content"])

    def test_session_isolation(self):
        hypermemory.store_memory(hypermemory.HyperMemoryIn(session_id="private-a",content="Секретный проект VERSAL"))
        result=hypermemory.retrieve_memories(hypermemory.HyperMemorySearchIn(session_id="private-b",query="VERSAL"))
        self.assertEqual(result["count"],0)
    def test_corrupt_valid_json_tags_and_numeric_metadata_are_normalized(self):
        saved = hypermemory.store_memory(
            hypermemory.HyperMemoryIn(session_id="s1", content="VERSAL memory integrity")
        )
        db = sqlite3.connect(self.path)
        try:
            db.execute(
                "UPDATE hypermemory_records SET tags_json=?, confidence=?, importance=? WHERE id=?",
                ('[{"nested":true}, ["bad"], "Reasoning"]', "NaN", "not-a-number", saved["id"]),
            )
            db.commit()
        finally:
            db.close()
        result = hypermemory.retrieve_memories(
            hypermemory.HyperMemorySearchIn(session_id="s1", query="VERSAL memory")
        )
        self.assertEqual(result["count"], 1)
        item = result["items"][0]
        self.assertEqual(item["tags"], ["reasoning"])
        self.assertEqual(item["confidence"], 0.0)
        self.assertEqual(item["importance"], 1)

    def test_non_list_valid_json_tags_do_not_break_retrieval(self):
        saved = hypermemory.store_memory(
            hypermemory.HyperMemoryIn(session_id="s1", content="VERSAL memory integrity")
        )
        db = sqlite3.connect(self.path)
        try:
            db.execute(
                "UPDATE hypermemory_records SET tags_json=? WHERE id=?",
                ('{"unexpected":"object"}', saved["id"]),
            )
            db.commit()
        finally:
            db.close()
        result = hypermemory.retrieve_memories(
            hypermemory.HyperMemorySearchIn(session_id="s1", query="VERSAL memory")
        )
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["items"][0]["tags"], [])

    def test_retrieval_updates_access_metadata(self):
        saved=hypermemory.store_memory(hypermemory.HyperMemoryIn(session_id="s1",content="Предпочтение: русский язык"))
        hypermemory.retrieve_memories(hypermemory.HyperMemorySearchIn(session_id="s1",query="русский язык"))
        db=sqlite3.connect(self.path)
        try: row=db.execute("SELECT access_count,last_accessed_at FROM hypermemory_records WHERE id=?",(saved["id"],)).fetchone()
        finally: db.close()
        self.assertEqual(row[0],1); self.assertIsNotNone(row[1])


    def test_corrupt_persisted_metadata_does_not_crash_retrieval(self):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO hypermemory_records "
                "(id,session_id,content,memory_type,tags_json,confidence,importance,source,created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                ("corrupt-1", "s1", "VERSAL corrupted metadata", "fact",
                 '{"unexpected":"object"}', "not-a-number", "invalid", "user_supplied",
                 "not-a-date"),
            )
            db.execute(
                "INSERT INTO hypermemory_records "
                "(id,session_id,content,memory_type,tags_json,confidence,importance,source,created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                ("corrupt-2", "s1", "VERSAL invalid tag array", "fact",
                 '42', 9.5, 99, "user_supplied", "not-a-date"),
            )
        result = hypermemory.retrieve_memories(
            hypermemory.HyperMemorySearchIn(session_id="s1", query="VERSAL")
        )
        self.assertEqual(result["count"], 2)
        by_id = {item["id"]: item for item in result["items"]}
        self.assertEqual(by_id["corrupt-1"]["tags"], [])
        self.assertEqual(by_id["corrupt-1"]["confidence"], 0.0)
        self.assertEqual(by_id["corrupt-1"]["importance"], 1)
        self.assertEqual(by_id["corrupt-2"]["tags"], [])
        self.assertEqual(by_id["corrupt-2"]["confidence"], 1.0)
        self.assertEqual(by_id["corrupt-2"]["importance"], 5)

    def test_read_only_retrieval_does_not_update_access_analytics(self):
        saved = hypermemory.store_memory(
            hypermemory.HyperMemoryIn(session_id="s1", content="VERSAL project for iPhone")
        )
        result = hypermemory.retrieve_memories(
            hypermemory.HyperMemorySearchIn(session_id="s1", query="VERSAL iPhone"),
            record_access=False,
        )
        self.assertEqual(result["count"], 1)
        db = sqlite3.connect(self.path)
        try:
            row = db.execute(
                "SELECT access_count, last_accessed_at FROM hypermemory_records WHERE id=?",
                (saved["id"],),
            ).fetchone()
        finally:
            db.close()
        self.assertEqual(row, (0, None))
    def test_archive_is_session_scoped(self):
        saved=hypermemory.store_memory(hypermemory.HyperMemoryIn(session_id="s1",content="Цель: создать систему"))
        with self.assertRaises(HTTPException): hypermemory.archive_hypermemory_record(saved["id"],session_id="s2")
        self.assertTrue(hypermemory.archive_hypermemory_record(saved["id"],session_id="s1")["archived"])
    def test_empty_content_rejected(self):
        with self.assertRaises(HTTPException): hypermemory.store_memory(hypermemory.HyperMemoryIn(session_id="s1",content="   "))
    def test_retrieve_across_explicit_chat_and_account_scopes(self):
        chat = hypermemory.store_memory(hypermemory.HyperMemoryIn(session_id="chat-1",content="Проект VERSAL работает на iPhone"))
        profile = hypermemory.store_memory(hypermemory.HyperMemoryIn(session_id="profile-1",content="Предпочтение: русский язык для VERSAL"))
        result = hypermemory.retrieve_memories_across_sessions(["chat-1", "profile-1"], "VERSAL iPhone русский язык")
        self.assertEqual({item["id"] for item in result["items"]}, {chat["id"], profile["id"]})
        self.assertEqual(result["scope"], "explicit_authorized_sessions")

    def test_multi_session_retrieval_deduplicates_and_respects_budget(self):
        saved = hypermemory.store_memory(hypermemory.HyperMemoryIn(session_id="profile-2",content="VERSAL project detail " + "x" * 100))
        result = hypermemory.retrieve_memories_across_sessions(["profile-2", "profile-2"], "VERSAL project", max_chars=150)
        self.assertEqual([item["id"] for item in result["items"]], [saved["id"]])
        self.assertLessEqual(sum(len(item["content"])+24 for item in result["items"]), 150)

    def test_character_budget(self):
        for i in range(3): hypermemory.store_memory(hypermemory.HyperMemoryIn(session_id="s1",content=f"VERSAL project detail {i} "+"x"*150))
        result=hypermemory.retrieve_memories(hypermemory.HyperMemorySearchIn(session_id="s1",query="VERSAL project",max_chars=200))
        self.assertLessEqual(sum(len(x["content"])+24 for x in result["items"]),200)

    def test_multi_session_access_counts_only_records_returned_after_global_budget(self):
        short = hypermemory.store_memory(
            hypermemory.HyperMemoryIn(session_id="scope-short", content="VERSAL project")
        )
        long = hypermemory.store_memory(
            hypermemory.HyperMemoryIn(session_id="scope-long", content="VERSAL project " + "x" * 200)
        )
        result = hypermemory.retrieve_memories_across_sessions(
            ["scope-short", "scope-long"], "VERSAL project", max_chars=100
        )
        self.assertEqual([item["id"] for item in result["items"]], [short["id"]])
        db = sqlite3.connect(self.path)
        try:
            counts = dict(db.execute(
                "SELECT id, access_count FROM hypermemory_records WHERE id IN (?, ?)",
                (short["id"], long["id"]),
            ).fetchall())
        finally:
            db.close()
        self.assertEqual(counts[short["id"]], 1)
        self.assertEqual(counts[long["id"]], 0)


    def test_single_session_retrieval_survives_read_only_access_analytics(self):
        saved = hypermemory.store_memory(
            hypermemory.HyperMemoryIn(session_id="s1", content="VERSAL durable memory")
        )
        def readonly_connect():
            db = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True)
            db.row_factory = sqlite3.Row
            return db
        with patch.object(hypermemory, "connect", readonly_connect):
            result = hypermemory.retrieve_memories(
                hypermemory.HyperMemorySearchIn(session_id="s1", query="VERSAL durable memory")
            )
        self.assertEqual([item["id"] for item in result["items"]], [saved["id"]])

    def test_multi_session_retrieval_survives_read_only_access_analytics(self):
        saved = hypermemory.store_memory(
            hypermemory.HyperMemoryIn(session_id="s1", content="VERSAL profile memory")
        )
        def readonly_connect():
            db = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True)
            db.row_factory = sqlite3.Row
            return db
        with patch.object(hypermemory, "connect", readonly_connect):
            result = hypermemory.retrieve_memories_across_sessions(["s1"], "VERSAL profile memory")
        self.assertEqual([item["id"] for item in result["items"]], [saved["id"]])



    def test_retrieval_finds_relevant_memory_older_than_500_newer_records(self):
        saved = hypermemory.store_memory(
            hypermemory.HyperMemoryIn(
                session_id="s1", content="VERSAL rare memory from the older archive"
            )
        )
        with sqlite3.connect(self.path) as db:
            db.execute(
                "UPDATE hypermemory_records SET created_at=? WHERE id=?",
                ("2020-01-01T00:00:00+00:00", saved["id"]),
            )
            db.executemany(
                "INSERT INTO hypermemory_records "
                "(id,session_id,content,memory_type,tags_json,confidence,importance,source,created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                [
                    (f"new-{i:04d}", "s1", f"Unrelated recent note {i}", "fact", "[]",
                     0.8, 3, "user_supplied", f"2026-12-{(i % 28) + 1:02d}T12:00:00+00:00")
                    for i in range(501)
                ],
            )
        result = hypermemory.retrieve_memories(
            hypermemory.HyperMemorySearchIn(session_id="s1", query="VERSAL rare memory")
        )
        self.assertIn(saved["id"], [item["id"] for item in result["items"]])


    def test_scan_budget_is_enforced_and_coverage_is_reported(self):
        saved = hypermemory.store_memory(
            hypermemory.HyperMemoryIn(session_id="s1", content="VERSAL rare memory from the archive")
        )
        with sqlite3.connect(self.path) as db:
            db.execute(
                "UPDATE hypermemory_records SET created_at=? WHERE id=?",
                ("2020-01-01T00:00:00+00:00", saved["id"]),
            )
            db.executemany(
                "INSERT INTO hypermemory_records "
                "(id,session_id,content,memory_type,tags_json,confidence,importance,source,created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                [
                    (f"new-{index:04d}", "s1", f"Unrelated recent note {index}", "fact",
                     "[]", 0.8, 3, "user_supplied", f"2026-12-{(index % 28) + 1:02d}T12:00:00+00:00")
                    for index in range(501)
                ],
            )
        with patch.object(hypermemory, "RETRIEVAL_SCAN_LIMIT", 500):
            result = hypermemory.retrieve_memories(
                hypermemory.HyperMemorySearchIn(session_id="s1", query="VERSAL rare memory")
            )
        self.assertEqual(result["retrieval_coverage"]["available_records"], 502)
        self.assertEqual(result["retrieval_coverage"]["scanned_records"], 500)
        self.assertFalse(result["retrieval_coverage"]["complete"])
        self.assertNotIn(saved["id"], [item["id"] for item in result["items"]])
        self.assertTrue(any("capped or incomplete" in item for item in result["limitations"]))

    def test_complete_scan_reports_full_coverage(self):
        hypermemory.store_memory(
            hypermemory.HyperMemoryIn(session_id="s1", content="VERSAL memory complete coverage")
        )
        result = hypermemory.retrieve_memories(
            hypermemory.HyperMemorySearchIn(session_id="s1", query="VERSAL memory")
        )
        self.assertTrue(result["retrieval_coverage"]["complete"])
        self.assertEqual(result["retrieval_coverage"]["available_records"], 1)
        self.assertEqual(result["retrieval_coverage"]["scanned_records"], 1)


    def test_incomplete_coverage_notice_warns_model_not_to_assume_memory_absent(self):
        notice = hypermemory.build_retrieval_coverage_notice({
            "retrieval_coverage": {
                "complete": False,
                "sessions": [
                    {"available_records": 5020, "scanned_records": 5000, "complete": False, "query_succeeded": True},
                    {"available_records": 4, "scanned_records": 4, "complete": True, "query_succeeded": True},
                ],
            },
        })
        self.assertIn("Просмотрено записей: 5004 из 5024.", notice)
        self.assertIn("Не утверждай, что пользователь никогда не сообщал", notice)
        self.assertIn("Не выдумывай воспоминания", notice)

    def test_complete_coverage_does_not_add_warning(self):
        self.assertEqual(hypermemory.build_retrieval_coverage_notice({
            "retrieval_coverage": {"complete": True, "sessions": []},
        }), "")

    def test_failed_memory_search_notice_does_not_claim_no_records_exist(self):
        notice = hypermemory.build_retrieval_coverage_notice({
            "retrieval_coverage": {
                "complete": False,
                "sessions": [{"query_succeeded": False, "available_records": 0, "scanned_records": 0}],
            },
        })
        self.assertIn("завершился с ошибкой", notice)
        self.assertIn("не означает, что такой записи нет", notice)



if __name__=="__main__": unittest.main()
