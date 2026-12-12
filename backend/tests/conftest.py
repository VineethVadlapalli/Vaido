"""Every test run gets its own fresh SQLite file, so runs never see each other's patients or demo clock."""
import os
import tempfile

os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(prefix="vaido_tests_"), "test.db")
os.environ["TTS_CACHE_DIR"] = os.path.join(os.path.dirname(os.environ["DB_PATH"]), "tts_cache")
os.environ["SARVAM_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["VAIDO_SAMPLE_STORES"] = "1"   # most tests use the sample chain
os.environ["VAIDO_AUTH"] = "off"   # most tests use one shared database, no sign-in; test_vaido_auth turns it on
os.environ["BACKUP_HANDOVER_WAIT_S"] = "1"
