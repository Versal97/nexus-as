import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class FrontendVerificationContractTests(unittest.TestCase):
    def test_second_pass_toggle_is_persisted_and_sent_to_chat(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="verifyAnswerEnabled"', page)
        self.assertIn("versal_verify_answer_v1", app)
        self.assertIn("verify_answer:verifyAnswerToggle?.checked===true", app)
        self.assertIn("data.verification_note", app)
        self.assertNotIn("attachAnswerFeedback", app)
        self.assertNotIn("answer-feedback", app)
        self.assertNotIn("v1/feedback", app)

    def test_service_worker_precaches_current_chat_and_workspace_scripts(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("app.js?v=133", page)
        self.assertIn("./app.js?v=133", worker)
        self.assertIn("./project-workspaces.js?v=1", worker)
        self.assertIn("nexus-pwa-v158", worker)
        self.assertNotIn('data-versal-module="intelligence"', page)
        self.assertIn('id="openIntelligenceSkills"', page)
        self.assertIn('id="versalIntelligenceSkillsPanel" class="versal-intelligence-skills-panel" aria-label="Интеллект и навыки VERSAL" hidden', page)
        self.assertIn('id="versalIntelligenceStatus"', page)
        self.assertIn('id="versalCodeSkill"', page)
        self.assertIn('id="refreshIntelligenceCore"', page)
        self.assertIn("bindToolsLauncher('openIntelligenceSkills','versalIntelligenceSkillsPanel'", page)
        self.assertIn("['openIntelligenceSkills','versalIntelligenceSkillsPanel']", page)
        self.assertIn("versal-modules.js?v=7", page)
        self.assertIn("./versal-modules.js?v=7", worker)
        self.assertIn("versal-modules.css?v=2", page)
        self.assertIn("./versal-modules.css?v=2", worker)
        self.assertNotIn('data-nav="memory"', page)
        self.assertNotIn("nav==='memory'", page)
        self.assertIn('id="openProjectMemory"', page)
        self.assertIn('id="versalWorkspace" class="versal-workspace" aria-label="Память проекта" hidden', page)
        self.assertIn("projectMemoryTrigger?.addEventListener", page)
        self.assertIn("bottom-nav-v60.css?v=66", page)
        self.assertIn("bottom-nav-v60.css?v=66", worker)
        self.assertIn("versal-modules.js?v=7", page)
        self.assertIn('id="openDeviceSupport"', page)
        self.assertIn('id="openBuiltInMemory"', page)
        self.assertIn('<strong>Постоянная память</strong>', page)
        self.assertIn('id="builtInMemoryPanel" class="memory-card" aria-label="Постоянная память" hidden', page)
        self.assertIn('id="openSelfLearning"', page)
        self.assertIn('id="selfLearningPanel" class="self-learning-card" aria-label="Самообучение VERSAL" hidden', page)
        self.assertIn('id="openAutonomousResearch"', page)
        self.assertIn('id="autonomousResearchPanel" class="scientific-lab-panel" aria-label="Автономные исследования VERSAL" hidden', page)
        self.assertNotIn('data-versal-module="autonomousResearch"', page)
        self.assertIn("bindToolsLauncher('openBuiltInMemory','builtInMemoryPanel')", page)
        self.assertIn("bindToolsLauncher('openSelfLearning','selfLearningPanel'", page)
        self.assertIn("bindToolsLauncher('openAutonomousResearch','autonomousResearchPanel'", page)
        self.assertIn("trigger.insertAdjacentElement('afterend',panel)", page)
        self.assertNotIn("section.scrollIntoView({behavior:'smooth',block:'start'})", page)
        self.assertNotIn("workspace.scrollIntoView({behavior:'smooth',block:'start'})", page)
        self.assertIn("['openProjectMemory','versalWorkspace']", page)
        self.assertIn("['openDeviceSupport','deviceCompatibility']", page)
        self.assertNotIn("section.scrollIntoView({behavior:'smooth',block:'start'})", page)
        self.assertNotIn("workspace.scrollIntoView({behavior:'smooth',block:'start'})", page)
        self.assertIn('id="deviceCompatibility" class="device-compatibility" aria-label="Поддержка устройств" hidden', page)
        self.assertNotIn('data-versal-module="devices"', page)
        self.assertIn("device-compatibility.js?v=3", page)
        self.assertIn("./versal-modules.js?v=7", worker)
        self.assertIn("./device-compatibility.js?v=3", worker)


if __name__ == "__main__":
    unittest.main()
