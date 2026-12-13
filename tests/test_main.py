import subprocess
import sys


def test_importing_main_starts_nothing():
    code = "import sys, talk_to_data_slackbot.main; print([m for m in ('slack_bolt','pandasai','openai') if m in sys.modules])"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
