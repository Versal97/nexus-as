import unittest

from backend.app.dialogue_intelligence import (
    augment_history_with_semantic_context,
    build_dialogue_guidance,
)


class DialogueIntelligenceTests(unittest.TestCase):
    def test_semantic_synonyms_retrieve_older_project_turn(self):
        history = [
            {"role": "user", "content": "Нужно усилить общение и память проекта VERSAL."},
            {"role": "assistant", "content": "Сначала проверим историю диалога."},
        ] + [
            {"role": "user", "content": f"Нейтральное сообщение номер {i}."}
            for i in range(8)
        ]
        selected = augment_history_with_semantic_context(
            history, "Улучши диалог и контекст приложения.", max_messages=4
        )
        contents = [item["content"] for item in selected]
        self.assertIn("Нужно усилить общение и память проекта VERSAL.", contents)
        self.assertIn("Сначала проверим историю диалога.", contents)
        self.assertEqual(contents[-1], "Нейтральное сообщение номер 7.")

    def test_semantic_retrieval_preserves_chronology_and_budget(self):
        history = [
            {"role": "user", "content": "Улучши общение проекта VERSAL."},
            {"role": "assistant", "content": "Проверю архитектуру."},
        ] + [
            {"role": "user", "content": "Текущий контекст " + ("x" * 100)}
            for _ in range(8)
        ]
        selected = augment_history_with_semantic_context(
            history, "Усиль диалог VERSAL.", max_messages=2, max_chars=800
        )
        positions = [history.index(item) for item in selected]
        self.assertEqual(positions, sorted(positions))
        self.assertLessEqual(
            sum(len(item["content"]) + 16 for item in selected), 800
        )

    def test_short_follow_up_does_not_expand_unrelated_history(self):
        history = [
            {"role": "user", "content": "Нужно продолжить проект VERSAL."},
            {"role": "assistant", "content": "Готов продолжать."},
        ] + [
            {"role": "user", "content": f"Сообщение {i}"} for i in range(8)
        ]
        selected = augment_history_with_semantic_context(history, "Давай.")
        self.assertEqual(selected, history)


    def test_semantic_retrieval_never_adds_an_orphan_assistant_answer(self):
        history = [
            {"role": "user", "content": "Расскажи о VERSAL AI памяти и логике."},
            {"role": "assistant", "content": "У VERSAL есть отдельный контур памяти и логики."},
        ] + [
            {"role": "user", "content": f"Несвязанный разговор номер {i}."}
            for i in range(8)
        ]
        selected = augment_history_with_semantic_context(
            history, "Продолжим работу с памятью VERSAL AI.", max_messages=2
        )
        contents = [item["content"] for item in selected]
        answer = "У VERSAL есть отдельный контур памяти и логики."
        if answer in contents:
            self.assertIn("Расскажи о VERSAL AI памяти и логике.", contents)
        positions = [history.index(item) for item in selected]
        self.assertEqual(positions, sorted(positions))

    def test_guidance_detects_language_and_short_follow_up(self):
        guidance = build_dialogue_guidance("Давай.", [
            {"role": "user", "content": "Улучши VERSAL AI."}
        ])
        self.assertIn("русский", guidance)
        self.assertIn("короткое продолжение", guidance)

    def test_guidance_handles_frustration_without_escalation(self):
        guidance = build_dialogue_guidance("Ничего не изменилось, опять ошибка.")
        self.assertIn("без спора и оправданий", guidance)
        self.assertIn("проверь причину", guidance)

    def test_guidance_supports_english_dialogue(self):
        guidance = build_dialogue_guidance("Please continue the project.")
        self.assertIn("английский", guidance)


    def test_chat_history_from_descending_database_order_is_restored(self):
        newest_first = [
            {"role": "assistant", "content": "Ответ на последнюю просьбу."},
            {"role": "user", "content": "Последняя просьба: продолжить VERSAL."},
            {"role": "assistant", "content": "Ответ на старую просьбу."},
            {"role": "user", "content": "Старая просьба о погоде."},
        ]
        chronological = chronological_chat_history_from_newest_first(newest_first)
        self.assertEqual(
            [item["content"] for item in chronological],
            [
                "Старая просьба о погоде.",
                "Ответ на старую просьбу.",
                "Последняя просьба: продолжить VERSAL.",
                "Ответ на последнюю просьбу.",
            ],
        )
        guidance = build_dialogue_guidance("Делай.", chronological)
        self.assertIn("Последняя просьба: продолжить VERSAL.", guidance)
        self.assertNotIn("Старая просьба о погоде.", guidance)



    def test_guidance_uses_newest_user_turn_from_descending_history(self):
        newest_first = [
            {"role": "assistant", "content": "Ответ на последнюю просьбу."},
            {"role": "user", "content": "Последняя просьба: продолжить VERSAL."},
            {"role": "assistant", "content": "Ответ на старую просьбу."},
            {"role": "user", "content": "Старая просьба о погоде."},
        ]
        guidance = build_dialogue_guidance("Делай.", newest_first)
        self.assertIn("Последняя просьба: продолжить VERSAL.", guidance)
        self.assertNotIn("Старая просьба о погоде.", guidance)



if __name__ == "__main__":
    unittest.main()
