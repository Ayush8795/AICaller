from pydub import AudioSegment
from faster_whisper import WhisperModel
import numpy as np
import io

model = WhisperModel("medium", compute_type="int8")

def stream_audio_chunks(input_file, chunk_duration=3000):
    # audio = AudioSegment.from_file(input_file)
    audio_byte = open(input_file, "rb").read()
    audio = AudioSegment.from_file(io.BytesIO(audio_byte))

    for start in range(0, len(audio), chunk_duration):
        yield audio[start:start + chunk_duration]


def detect_language_from_chunk(chunk):
    chunk = chunk.set_frame_rate(16000).set_channels(1)
    samples = np.array(chunk.get_array_of_samples()).astype(np.float32) / 32768.0

    segments, info = model.transcribe(samples, task="transcribe", multilingual=True)
    return info.language, info.language_probability


def aggregate_language_detection(input_file):
    language_scores = {}
    MIN_CHUNK_MS = 3000
    processed_any = False

    for chunk in stream_audio_chunks(input_file):
        # ✅ Skip short tail chunks instead of returning early
        if len(chunk) < MIN_CHUNK_MS:
            continue

        processed_any = True

        lang, prob = detect_language_from_chunk(chunk)

        # ✅ Fixed typo + use simple accumulation (sum of probs)
        language_scores[lang] = language_scores.get(lang, 0) + prob

    # ✅ Fallback if no valid chunks were processed
    if not processed_any or not language_scores:
        return {
            "lang": "en",
            "type": "default",
            "message": "Sorry, I did not understand could you please repeat?",
            "isDetected": False
        }

    # ✅ Fixed typo: language_scores (not languagee_scores)
    best_lang = max(language_scores, key=language_scores.get)

    return {
        "lang": best_lang,
        "type": "detect",
        "message": "",
        "isDetected": True
    }


# result = aggregate_language_detection("audio-speech.wav")
# print(result)