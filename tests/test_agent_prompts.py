from pathlib import Path


def test_searcher_prompt_mentions_direct_and_indirect_hedges():
    text = Path("opencode-server/.opencode/agents/searcher.md").read_text()
    lowered = text.lower()

    assert "direct hedge" in lowered
    assert "indirect hedge" in lowered
