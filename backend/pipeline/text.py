"""Split streamed LLM text into sentences for TTS, and clean text before speaking."""

import re

# sentence end: . ! ? or the Hindi danda (।), optionally followed by quotes/brackets
_END = re.compile(r"[.!?।]+[\"')\]]*(?=\s)")
_MARKDOWN = re.compile(r"[*_#`>~]+")


class SentenceSplitter:
    """push() streamed tokens, get back complete sentences; flush() returns the rest."""

    def __init__(self, min_chars: int = 12):
        self.min_chars = min_chars
        self.buffer = ""

    def push(self, text: str) -> list[str]:
        self.buffer += text
        out = []
        while True:
            cut = None
            for m in _END.finditer(self.buffer):
                if m.end() >= self.min_chars:
                    cut = m.end()
                    break
            if cut is None:
                return out
            sentence, self.buffer = self.buffer[:cut].strip(), self.buffer[cut:].lstrip()
            if sentence:
                out.append(sentence)

    def flush(self) -> list[str]:
        rest, self.buffer = self.buffer.strip(), ""
        return [rest] if rest else []


def clean_for_tts(text: str) -> str:
    """Remove markdown and emojis-like symbols the voice would read aloud."""
    text = _MARKDOWN.sub("", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


# Whisper sometimes "hears" these in noise or near-silence
_HALLUCINATIONS = {"thank you", "thanks for watching", "you", "bye", "thank you for watching", "धन्यवाद"}


def is_probably_noise(text: str, seconds: float) -> bool:
    plain = re.sub(r"[^\w\sऀ-ॿ]", "", text).strip().lower()
    return not plain or (seconds < 1.2 and plain in _HALLUCINATIONS)
