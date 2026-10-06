from backend.pipeline import prompts


def test_system_prompt_has_names_and_rules():
    p = prompts.build_system_prompt("Riya", "Aditya")
    assert "Riya" in p and "Aditya" in p
    assert "AI assistant" in p
    assert "Devanagari" in p


def test_greetings_disclose_ai_and_recording():
    hi = prompts.greeting("hi")
    en = prompts.greeting("en")
    assert "AI" in hi and "रिकॉर्ड" in hi
    assert "AI assistant" in en and "recorded" in en
