"""Voice note -> text (faster-whisper). Pehli dafa model download hota hai (base ~150MB). ffmpeg chahiye."""
_model = None
def audio_to_text(path, size="base"):
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel(size, device="cpu", compute_type="int8")   # kam RAM
    segs, info = _model.transcribe(path, language="ur")    # Urdu/Roman Urdu bolne walon ke liye
    return " ".join(s.text.strip() for s in segs).strip()

if __name__ == "__main__":
    import sys; print(audio_to_text(sys.argv[1]))
