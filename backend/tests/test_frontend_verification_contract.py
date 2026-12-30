import json
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class FrontendVerificationContractTests(unittest.TestCase):
    def test_companion_panel_displays_operational_self_model_and_inner_state(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        cycle = (ROOT / "backend" / "app" / "companion_cycle.py").read_text(encoding="utf-8")
        consciousness = (ROOT / "backend" / "app" / "consciousness_core.py").read_text(encoding="utf-8")
        self.assertIn("if(data.self_model)", app)
        self.assertIn("ФУНКЦИОНАЛЬНАЯ МОДЕЛЬ СЕБЯ", app)
        self.assertIn("if(data.inner_state)", app)
        self.assertIn("ВНУТРЕННЕЕ ВЫЧИСЛЯЕМОЕ СОСТОЯНИЕ", app)
        self.assertIn("subjective_consciousness_verified", cycle)
        self.assertIn("autonomous_weight_training", cycle)
        self.assertIn("background_monitoring", consciousness)

    def test_recursive_evolution_scorecard_is_connected_and_cached(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        script = (ROOT / "web" / "evolution-engine.js").read_text(encoding="utf-8")
        main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn('id="recursiveEvolutionScorecard"', page)
        self.assertIn('id="refreshRecursiveEvolution"', page)
        self.assertIn("evolution-engine.js?v=7", page)
        self.assertIn("evolution-engine.css?v=6", page)
        self.assertIn("nexus-pwa-v195", worker)
        self.assertIn("self-learning.js?v=4", page)
        self.assertIn("./self-learning.js?v=4", worker)
        self.assertIn('id="runLearningAudit"', page)
        self.assertIn('id="learningAuditReport"', page)
        self.assertIn("./evolution-engine.js?v=7", worker)
        self.assertIn("./evolution-engine.css?v=6", worker)
        self.assertIn("/v1/evolution/recursive/report", main)
        self.assertIn("build_recursive_evolution_report", main)
        self.assertIn("renderRecursiveEvolution", script)
        self.assertIn("provider_calls", script)

    def test_custom_voice_profiles_are_created_saved_and_used_for_speech(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn('id="voiceCreateButton"', page)
        self.assertIn('id="voiceCreateConcept"', page)
        self.assertIn("app.js?v=149", page)
        self.assertIn("./app.js?v=149", worker)
        self.assertIn("./file-intelligence.js?v=6", worker)
        self.assertIn("./file-intelligence.css?v=3", worker)
        self.assertIn("/v1/audio/voices", main)
        self.assertIn("versal_voice_profiles", main)
        self.assertIn("instructions=(", main)
        self.assertIn("customVoiceProfiles", app)
        self.assertIn("parseVoiceCreationCommand", app)
        self.assertIn("createVoiceFromChat", app)
        self.assertIn("Создать и сохранить голос", page)
        self.assertIn('id="voiceEngineSelect"', page)
        self.assertIn('id="voiceTimbre"', page)
        self.assertIn('id="voicePitch"', page)
        self.assertIn('id="voiceIntensity"', page)
        self.assertIn('id="voiceSpeed"', page)
        self.assertIn("/v1/audio/providers", main)
        self.assertIn("FAL_KEY", main)
        self.assertIn("fal-ai/minimax/speech-2.8-hd", main)
        self.assertIn("voice_modify", main)
        self.assertIn("minimax_voice_id", main)
        self.assertIn("readVoiceSettings", app)
        self.assertIn("refreshAudioProviders", app)
        self.assertIn('id="voiceDesignPreviews"', page)
        self.assertIn('value="elevenlabs"', page)
        self.assertIn("ELEVENLABS_API_KEY", main)
        self.assertIn("/v1/audio/voices/design", main)
        self.assertIn("/v1/audio/voices/save", main)
        self.assertIn("versal_voice_design_previews", main)
        self.assertIn("eleven_voice_id", main)
        self.assertIn("designElevenLabsVoice", app)
        self.assertIn("audio_base_64", app)
        self.assertIn("enable_logging=false", main)

    def test_office_document_preview_is_authenticated_and_does_not_call_ai(self):
        main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        script = (ROOT / "web" / "file-intelligence.js").read_text(encoding="utf-8")
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        self.assertIn('/v1/documents/preview', main)
        route_start = main.index('/v1/documents/preview')
        self.assertIn('dependencies=[Depends(auth)]', main[route_start-100:route_start+120])
        self.assertIn('extract_docx_text(content)', main)
        self.assertIn('extract_tabular_or_presentation_text(extension, content)', main)
        self.assertIn("fetch(server+'/v1/documents/preview'", script)
        self.assertIn('Authorization:', script)
        self.assertIn('renderOfficePreview', script)
        self.assertIn('file-intelligence.js?v=6', page)
        self.assertIn('file-intelligence.js?v=6', worker)
        self.assertIn('nexus-pwa-v195', worker)

    def test_neutral_russian_pronunciation_mode_is_persisted_and_applied(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        self.assertIn('id="voiceAccentMode"', page)
        self.assertIn('id="voiceTimbreProfile"', page)
        self.assertIn('value="versal_ru_base"', page)
        self.assertIn("versal_voice_timbre_profile_v1", app)
        self.assertIn("applyVersalRussianTimbre", app)
        self.assertIn("Единый голос VERSAL", app)
        self.assertIn('value="neutral_ru"', page)
        self.assertIn("versal_voice_accent_v1", app)
        self.assertIn("accent_mode:voiceAccentMode?.value||'multilingual'", app)
        self.assertIn("без иностранного или регионального акцента", main)
        self.assertIn('"language_code": "ru"', main)
        self.assertIn('"language_boost": "Russian"', main)
        self.assertIn("app.js?v=149", page)
        self.assertIn("./app.js?v=149", worker)
        self.assertIn("nexus-pwa-v195", worker)


    def test_free_device_speech_is_controlled_by_cognitive_core(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        core = (ROOT / "backend" / "app" / "cognitive_core.py").read_text(encoding="utf-8")
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        self.assertIn('value="browser">На iPhone / Safari (бесплатно)', page)
        self.assertIn("/v1/audio/speech/control", app)
        self.assertIn("SpeechSynthesisUtterance", app)
        self.assertIn("synth.speak(utterance)", app)
        self.assertIn("synth.cancel()", app)
        self.assertIn("window.__versalSpeechSequence", app)
        self.assertIn("/v1/audio/speech/control", main)
        self.assertIn("build_speech_control_plan", main)
        self.assertIn("device_local_synthesis", core)
        self.assertIn("paid_api_required", core)
        self.assertIn('_env_enabled("VERSAL_MINIMAX_TTS_ENABLED")', main)
        self.assertIn('def require_cloud_tts_disabled(provider: str = "openai")', main)
        self.assertIn('"cloud_tts_enabled": bool(CLOUD_TTS_ENABLED)', main)
        self.assertIn('"provider_calls": 0', main)
        self.assertIn("bool(OPENAI_TTS_ENABLED and client)", main)
        self.assertIn("bool(MINIMAX_TTS_ENABLED and FAL_KEY)", main)
        self.assertIn("bool(ELEVENLABS_TTS_ENABLED and ELEVENLABS_API_KEY)", main)
        self.assertIn("app.js?v=157", page)
        self.assertIn("./app.js?v=157", worker)

    def test_cloud_voice_requires_feature_flag_and_per_session_user_consent(self):
        main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('_env_enabled("VERSAL_MINIMAX_TTS_ENABLED")', main)
        self.assertIn('if enabled is not True:', main)
        self.assertIn('require_cloud_tts_disabled("minimax")', main)
        self.assertIn("data.cloud_tts_enabled===true", app)
        self.assertIn("!voiceCloudConsent?.checked", app)
        self.assertIn('id="voiceCloudConsent"', page)
        self.assertIn("paid_api_required:(voiceEngineSelect?.value||'browser')!=='browser'", app)

    def test_voice_playback_applies_pitch_timbre_and_dynamics_to_audio(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("voiceAudioSource.detune.value", app)
        self.assertIn("createBiquadFilter", app)
        self.assertIn("voiceToneFilter.gain.value", app)
        self.assertIn("createDynamicsCompressor", app)
        self.assertIn("voiceOutputGain.gain.value", app)
        self.assertIn("voiceToneFilter.disconnect()", app)

    def test_unified_feminine_multilingual_voice_keeps_one_voice_and_adapts_pronunciation(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        self.assertIn('value="shimmer">Shimmer — единый мягкий женский голос VERSAL', page)
        self.assertIn('value="multilingual">Один голос', page)
        self.assertIn("voiceSelect.value=storageGet(voiceChoiceKey)||'shimmer'", app)
        self.assertIn("accent_mode:voiceAccentMode?.value||'multilingual'", app)
        self.assertIn("Единый голос VERSAL:", app)
        self.assertIn("женскую манеру и тембр на всех языках", app)
        self.assertIn('accent_mode: Literal["multilingual", "neutral_ru", "natural"]', main)
        self.assertIn("Сохраняй один и тот же узнаваемый женский голос и тембр на всех языках", main)
        self.assertIn("app.js?v=156", page)
        self.assertIn("app.js?v=155", page)
        self.assertIn("./app.js?v=156", worker)
        self.assertIn("./app.js?v=155", worker)
        self.assertIn("nexus-pwa-v207", worker)

    def test_consciousness_workbench_connects_analysis_forecast_and_reviewed_learning(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        script = (ROOT / "web" / "consciousness.js").read_text(encoding="utf-8")
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        core = (ROOT / "backend" / "app" / "consciousness_core.py").read_text(encoding="utf-8")
        self.assertIn('id="runConsciousnessAnalysis"', page)
        self.assertIn('id="runConsciousnessForecast"', page)
        self.assertIn('id="runConsciousnessLearningCycle"', page)
        self.assertIn("/v1/consciousness/analyze", script)
        self.assertIn("/v1/consciousness/forecast", script)
        self.assertIn("/v1/learning/experiments/run", script)
        self.assertIn("/v1/learning/reflect", script)
        self.assertIn("production_changed", (ROOT / "backend" / "app" / "self_learning.py").read_text(encoding="utf-8"))
        self.assertIn("human_reviewed_self_improvement", core)
        self.assertIn("not_a_guarantee", core)
        self.assertIn("progress", core)
        self.assertIn("nexus-pwa-v195", worker)
        self.assertIn("./consciousness.js?v=3", worker)

    def test_camera_frames_are_sent_during_voice_conversations(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("startVoiceVision", app)
        self.assertIn("captureVoiceVisionFrame", app)
        self.assertIn("setInterval(analyzeVoiceVisionFrame,20000)", app)
        self.assertIn("if(!voiceVisionAuto?.checked)return false", app)
        self.assertIn("voiceVisionSnapshot?.addEventListener", app)
        self.assertIn("if(!attachedImage&&voiceSessionActive)imageData=captureVoiceVisionFrame()", app)
        self.assertIn("stopVoiceVision()", app)
        self.assertIn("/v1/vision/observe", app)
        self.assertIn('{"type": "input_image", "image_url": body.image_data}', main)
        self.assertIn("nexus-pwa-v195", worker)
        self.assertIn("./app.js?v=149", worker)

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

    def test_cognitive_horizons_workflows_use_the_authenticated_account_session(self):
        script = (ROOT / "web" / "cognitive-horizons.js").read_text(encoding="utf-8")
        self.assertIn("function workflowSessionId()", script)
        self.assertIn("safeGet('nexus_session_id')", script)
        self.assertIn("safeGet('nexus_account_email')", script)
        self.assertIn("Защищённая сессия аккаунта не найдена", script)
        self.assertIn("session_id=workflowSessionId()", script)
        self.assertIn("session_id:workflowSessionId()", script)
        self.assertNotIn("session_id:'default'", script)
        self.assertNotIn("?session_id=default", script)

    def test_service_worker_precaches_current_chat_and_workspace_scripts(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("app.js?v=149", page)
        self.assertIn("./app.js?v=149", worker)
        self.assertIn("account-auth.js?v=2", page)
        self.assertIn("./account-auth.js?v=2", worker)
        # Token-only sign-in is the active settings contract; account form fields stay absent.
        self.assertIn('id="token"', page)
        self.assertIn('Авторизация токеном (как раньше)', page)
        self.assertIn("localStorage.setItem('nexus_token',token)", page)
        self.assertIn("Authorization:'Bearer '+token", page)
        self.assertNotIn('id="accountLogin"', page)
        self.assertNotIn('id="accountRegister"', page)
        self.assertNotIn('id="accountLogout"', page)
        self.assertIn("nexus_token", app)
        self.assertIn("Authorization", app)
        self.assertIn("./project-workspaces.js?v=1", worker)
        self.assertIn("nexus-pwa-v195", worker)
        self.assertNotIn('data-versal-module="intelligence"', page)
        self.assertIn('id="openIntelligenceSkills"', page)
        self.assertIn('id="versalIntelligenceSkillsPanel" class="versal-intelligence-skills-panel" aria-label="Интеллект и навыки VERSAL" hidden', page)
        self.assertIn('id="versalIntelligenceStatus"', page)
        self.assertIn('id="scientificLabPanel" class="scientific-lab-panel" aria-label="VERSAL Scientific Modeling & Hypothesis Lab"', page)
        self.assertNotIn('id="scientificLabPanel" class="scientific-lab-panel" aria-label="VERSAL Scientific Modeling & Hypothesis Lab" hidden', page)
        intelligence_start = page.index('id="versalIntelligenceSkillsPanel"')
        scientific_start = page.index('id="scientificLabPanel"')
        code_skills_start = page.index('id="versalCodeSkill"')
        intelligence_end = page.index('</section>', code_skills_start)
        self.assertLess(intelligence_start, scientific_start)
        self.assertLess(scientific_start, code_skills_start)
        self.assertLess(code_skills_start, intelligence_end)
        self.assertIn("VERSAL Scientific Modeling & Hypothesis Lab", page)
        self.assertLess(page.index('id="scientificLabPanel"'), page.index('id="versalCodeSkill"'))
        self.assertIn("nexus-pwa-v195", worker)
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
        self.assertIn('id="deviceCompatibility" class="device-compatibility" aria-label="Универсальная экосистема устройств" hidden', page)
        self.assertNotIn('data-versal-module="devices"', page)
        self.assertIn("device-compatibility.js?v=4", page)
        self.assertIn("device-compatibility.css?v=1", page)
        self.assertIn("./versal-modules.js?v=7", worker)
        self.assertIn("./device-compatibility.js?v=4", worker)
        self.assertIn('id="openConsciousness"', page)
        self.assertIn('id="versalConsciousnessPanel"', page)
        self.assertIn('id="versalConsciousnessGoalForm"', page)
        self.assertIn('id="versalConsciousnessExperienceForm"', page)
        self.assertIn("consciousness.css?v=3", page)
        self.assertIn("./consciousness.css?v=3", worker)
        self.assertIn("consciousness.js?v=3", page)
        self.assertIn("./consciousness.js?v=3", worker)
        consciousness_script = (ROOT / "web" / "consciousness.js").read_text(encoding="utf-8")
        self.assertIn("/v1/consciousness/state", consciousness_script)
        self.assertIn("/v1/consciousness/goals", consciousness_script)
        self.assertIn("/v1/consciousness/experiences", consciousness_script)
        self.assertIn("textContent", consciousness_script)
        self.assertIn('"PATCH"', (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8"))

    def test_iphone_camera_analysis_is_single_shot_not_an_unbounded_paid_loop(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("visionAnalyze?.addEventListener('click'", app)
        self.assertIn("visionAnalyzeFrame=analyzeFrame", app)
        self.assertNotIn("await analyzeFrame();", app)
        self.assertNotIn("visionTimer=setInterval(analyzeFrame", app)
        self.assertIn("Анализ выключен до твоего нажатия", app)
        self.assertIn('id="visionAnalyze"', page)
        self.assertIn("app.js?v=166", page)
        self.assertIn("'./app.js?v=166'", worker)
        self.assertIn("nexus-pwa-v228", worker)

    def test_free_iphone_speech_is_split_into_safe_natural_chunks(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("function splitVersalSpeechText(text,maxLength=220)", app)
        self.assertIn("window.__versalSpeechSequence", app)
        self.assertIn("utterance.onend", app)
        self.assertIn("speakNext()", app)
        self.assertIn("естественные фразы", app)
        self.assertIn("getVersalSpeechPauseMs", app)
        self.assertIn("window.setTimeout", app)
        self.assertIn("app.js?v=166", page)
        self.assertIn("'./app.js?v=166'", worker)
        self.assertIn("nexus-pwa-v228", worker)


    def test_free_iphone_speech_chunker_preserves_unicode_and_sentence_text(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is not installed in this test environment")
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        start = app.index("function splitVersalLongSpeechToken(")
        end = app.index("\nfunction speakWithDeviceSynth(", start)
        splitter = app[start:end]
        script = splitter + r"""
const basic = splitVersalSpeechText("  Привет!\n\nКак дела? Всё хорошо.  ");
const longText = "слово ".repeat(90).trim();
const longChunks = splitVersalSpeechText(longText, 32);
const emoji = "👩🏽‍🚀".repeat(90);
const emojiChunks = splitVersalSpeechText(emoji, 32);
function validSurrogates(value) {
  for (let i = 0; i < value.length; i++) {
    const code = value.charCodeAt(i);
    if (code >= 0xD800 && code <= 0xDBFF) {
      const next = value.charCodeAt(i + 1);
      if (!(next >= 0xDC00 && next <= 0xDFFF)) return false;
      i++;
    } else if (code >= 0xDC00 && code <= 0xDFFF) return false;
  }
  return true;
}
console.log(JSON.stringify({
  basic,
  longChunks,
  longRejoined: longChunks.join(" "),
  longNormalized: longText,
  emojiChunks,
  emojiRejoined: emojiChunks.join(""),
  emoji,
  allEmojiChunksValid: emojiChunks.every(validSurrogates),
  allEmojiChunksBounded: emojiChunks.every(chunk => chunk.length <= 32),
  sentencePause: getVersalSpeechPauseMs("Готово!"),
  commaPause: getVersalSpeechPauseMs("Да,"),
  neutralPause: getVersalSpeechPauseMs("дальше")
}));
"""
        result = subprocess.run(
            [node, "-e", script],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        payload = json.loads(result.stdout)
        self.assertEqual(payload["basic"], ["Привет! Как дела? Всё хорошо."])
        self.assertEqual(payload["longRejoined"], payload["longNormalized"])
        self.assertTrue(all(len(chunk) <= 32 for chunk in payload["longChunks"]))
        self.assertEqual(payload["emojiRejoined"], payload["emoji"])
        self.assertTrue(payload["allEmojiChunksValid"])
        self.assertTrue(payload["allEmojiChunksBounded"])
        self.assertEqual(payload["sentencePause"], 180)
        self.assertEqual(payload["commaPause"], 90)
        self.assertEqual(payload["neutralPause"], 35)




    def test_open_ended_runtime_smoke_retries_gateway_errors_without_duplicate_cycles(self):
        workflow = (ROOT / ".github" / "workflows" / "render-runtime-smoke.yml").read_text(encoding="utf-8")
        start = workflow.index("      - name: Verify open-ended intelligence growth runtime")
        end = workflow.index("      - name: Verify million-idea forge runtime", start)
        section = workflow[start:end]
        self.assertIn("GITHUB_RUN_ID: ${{ github.run_id }}", section)
        self.assertIn("GITHUB_RUN_ATTEMPT: ${{ github.run_attempt }}", section)
        self.assertIn('session_id="versal-runtime-smoke-open-ended-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"', section)
        self.assertIn("for attempt in $(seq 1 36)", section)
        self.assertIn('if [ "$history_state" = "empty" ]; then', section)
        self.assertIn('if [ "$history_state" = "exists" ]; then', section)
        self.assertIn("avoiding a duplicate POST after a lost gateway response", section)
        self.assertIn('if [ "$http_code" = "200" ]; then', section)
        self.assertIn("p.get(\"frontier_size\") == 7", section)
        self.assertIn("p.get(\"production_changed\") is False", section)

    def test_render_idea_skill_smoke_retries_transient_gateway_responses(self):
        workflow = (ROOT / ".github" / "workflows" / "render-runtime-smoke.yml").read_text(encoding="utf-8")
        start = workflow.index('          next_json=""')
        end = workflow.index("      - name: Check authenticated Cognitive Horizons 18-37 API", start)
        block = workflow[start:end]
        self.assertIn("for attempt in $(seq 1 36)", block)
        self.assertIn('http_code="$(curl --silent --show-error -o /tmp/versal-million-idea-next.json', block)
        self.assertIn('if [ "$http_code" = "200" ]; then', block)
        self.assertIn("json.load(sys.stdin)", block)
        self.assertIn('test -n "$next_json"', block)


    def test_voice_playback_supports_sustained_speech_barge_in(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("startVoiceBargeInMonitor", app)
        self.assertIn("stopVoiceBargeInMonitor", app)
        self.assertIn("isVoicePlaybackActive", app)
        self.assertIn("stopVoicePlayback()", app)
        self.assertIn("echoCancellation:true", app)
        self.assertIn("now-voiceBargeInSince>=240", app)
        self.assertIn("startVoiceCapture().catch", app)
        self.assertIn("app.js?v=169", page)
        self.assertIn("./app.js?v=169", worker)

if __name__ == "__main__":
    unittest.main()

