from agents.caller_agent import CallerAgent
from utils import stt_converter as stt
from utils import sarvam_tts as tts
from utils import languageDetector as detect_language
import sounddevice as sd
import numpy as np
import queue
import asyncio
import io
import threading
from pydub import AudioSegment
import time

audio_queue = queue.Queue()
SAMPLE_RATE = 16000
CHANNELS = 1
CHUNK_DURATION_SEC = 5

# 🔒 Talk lock — set = agent is processing/speaking, mic is muted
#               clear = user's turn, mic is open
agent_is_active = threading.Event()

SARVAM_LANG_CODE_MAP = {
    "en": "en-IN",
    "hi": "hi-IN",
    "mr": "mr-IN",
    "gu": "gu-IN",
    "kn": "kn-IN"
}

# Junk transcriptions to ignore (silence, noise artifacts)
JUNK_TRANSCRIPTIONS = {".", ",", "", " ", "...", "…"}


def _set_agent(job_desc, analysis, business_prompt, chat_hist=None):
    return CallerAgent(
        job_description=job_desc,
        analysis=analysis,
        business_prompt=business_prompt,
        conversation_history=chat_hist if chat_hist else []
    )


def generate_questions(job_desc, analysis, business_prompt):
    agent = _set_agent(job_desc, analysis, business_prompt, None)
    return agent.generate_questions()


def audio_callback(indata, frames, time, status):
    """Mic callback — silently drops audio while agent is active."""
    if status:
        print(f"[Audio status] {status}")
    # 🔇 Only enqueue when it's the user's turn
    if not agent_is_active.is_set():
        audio_queue.put(indata.copy())


def numpy_to_audiosegment(audio_chunk: np.ndarray, sample_rate: int = SAMPLE_RATE) -> AudioSegment:
    """Convert float32 numpy array (sounddevice) to pydub AudioSegment."""
    pcm = (audio_chunk * 32767).astype(np.int16)
    return AudioSegment(
        data=pcm.tobytes(),
        sample_width=2,         # int16 = 2 bytes
        frame_rate=sample_rate,
        channels=CHANNELS
    )


def collect_audio_for_duration(seconds: float) -> np.ndarray:
    """Block until `seconds` worth of audio has been accumulated from the queue."""
    required_samples = int(SAMPLE_RATE * seconds)
    collected = []
    total_samples = 0

    while total_samples < required_samples:
        chunk = audio_queue.get()
        collected.append(chunk)
        total_samples += len(chunk)

    return np.concatenate(collected, axis=0)


def flush_audio_queue():
    """Discard stale audio captured while agent was active."""
    discarded = 0
    while not audio_queue.empty():
        try:
            audio_queue.get_nowait()
            discarded += 1
        except queue.Empty:
            break
    if discarded:
        print(f"[Mic] Flushed {discarded} stale chunk(s)")


def _decode_and_play_mp3(mp3_bytes: bytes):
    """Decode MP3 bytes to PCM and play synchronously."""
    try:
        segment = AudioSegment.from_file(io.BytesIO(mp3_bytes), format="mp3")
        pcm = np.array(segment.get_array_of_samples(), dtype=np.int16)

        if segment.channels == 2:
            pcm = pcm.reshape(-1, 2).mean(axis=1).astype(np.int16)

        sd.play(pcm, segment.frame_rate)
        sd.wait()
    except Exception as e:
        print(f"[Audio decode/play error] {e}")


async def stream_and_play_tts(text: str, lang_code: str = "en-IN"):
    """Stream TTS audio chunks and play each burst as it arrives."""
    mp3_buffer = io.BytesIO()

    async for result in tts.tts_stream(text, lang_code):
        if result["status"] == "error":
            print(f"TTS error: {result['message']}")
            break

        if result["isComplete"]:
            # Flush any remaining buffered audio
            mp3_buffer.seek(0)
            remaining = mp3_buffer.read()
            if remaining:
                _decode_and_play_mp3(remaining)
            break

        chunk: bytes = result["audio_chunk"]
        if chunk:
            mp3_buffer.write(chunk)
            if mp3_buffer.tell() >= 32_768:      # ~32 KB burst threshold
                mp3_buffer.seek(0)
                buffered = mp3_buffer.read()
                mp3_buffer = io.BytesIO()
                _decode_and_play_mp3(buffered)


async def run_agent_async(job_desc, analysis, business_prompt):
    print("Generating Questions...")
    agent = _set_agent(job_desc, analysis, business_prompt)

    resp = agent.generate_questions()
    if resp["status"] == "error":
        print(f"[Error] {resp['message']}")
        return {"status": False, "data": resp}

    language_scores = {}
    chat_hist = []
    loop = asyncio.get_event_loop()

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=CHANNELS, callback=audio_callback):
        while True:

            # ── USER'S TURN ──────────────────────────────────────────────
            agent_is_active.clear()          # 🎤 Open mic
            flush_audio_queue()              # Discard audio from agent's turn
            print("\n🎧 Listening...")

            audio_chunk = await loop.run_in_executor(
                None, collect_audio_for_duration, CHUNK_DURATION_SEC
            )

            agent_is_active.set()            # 🔒 Lock mic immediately
            print("🔒 Processing...")

            # 🔹 Convert numpy → AudioSegment (shared for lang detect + STT)
            audio_segment = numpy_to_audiosegment(audio_chunk)

            # 🔹 Language Detection
            # lang_st_time = time.time()
            # lang, prob = detect_language.detect_language_from_chunk(audio_segment)
            # language_scores[lang] = language_scores.get(lang, 0) + prob
            # best_lang = max(language_scores, key=language_scores.get)
            # # print("=="*50)
            # # print(best_lang)
            # # print("=="*50)
            # lang_code = SARVAM_LANG_CODE_MAP.get(best_lang, "en-IN")
            # lang_end_time = time.time()
            # with open("timeLog.txt", "a") as f:
            #     f.write(f"Language Detection took {lang_end_time - lang_st_time:.2f} seconds\n")
            best_lang = "hi"
            lang_code = "hi-IN"

            # 🔹 Speech to Text
            stt_st_time = time.time()
            audio_bytes = io.BytesIO()
            audio_segment.export(audio_bytes, format="wav")
            audio_bytes.seek(0)
            # text = stt.convert_stt_audio_bytes(audio_bytes.read(), best_lang)
            text = await stt.enhanced_transcription(audio_bytes.read(), best_lang)
            stt_end_time = time.time()
            with open("timeLog.txt", "a") as f:
                f.write(f"STT took {stt_end_time - stt_st_time:.2f} seconds\n")

            # Filter junk/silence transcriptions
            if not text or text.strip() in JUNK_TRANSCRIPTIONS:
                print("(No speech detected, reopening mic...)")
                continue   # agent_is_active stays set; clears at top of loop

            print(f"User: {text}")
            chat_hist.append({"role": "user", "content": text})

            # ── AGENT'S TURN ─────────────────────────────────────────────
            agent_st_ques_time = time.time()
            agent.conversation_history = chat_hist
            agent_resp = agent.conduct_interview()
            

            if agent_resp["status"] == "error":
                print(f"[Agent error] {agent_resp['message']}")
                # Retry once
                agent_resp = agent.conduct_interview()
            
            agent_end_ques_time = time.time()
            with open("timeLog.txt", "a") as f:
                f.write(f"Agent question generation took {agent_end_ques_time - agent_st_ques_time:.2f} seconds\n")

            reply = agent_resp.get("conversation", "").strip()

            if not reply:
                reply = "Sorry, I didn't catch that. Could you please repeat?"

            print(f"Agent: {reply}")
            chat_hist.append({"role": "agent", "content": reply})

            # 🔊 Stream TTS + play — mic stays locked throughout
            tts_st_time = time.time()
            await stream_and_play_tts(reply, lang_code)
            tts_end_time = time.time()
            with open("timeLog.txt", "a") as f:
                f.write(f"TTS streaming and playback took {tts_end_time - tts_st_time:.2f} seconds\n\n")
            # ── Loop back: mic unlocks via agent_is_active.clear() at top ─


def run_agent(job_desc, analysis, business_prompt):
    asyncio.run(run_agent_async(job_desc, analysis, business_prompt))


if __name__ == "__main__":
    with open('job_desc.txt', 'r', errors='ignore') as f:
        job_desc = f.read()

    with open('analysis.txt', 'r', errors='ignore') as f:
        analysis = f.read()

    bs_pr = "ask candidate to tell them about themself in brief, salary expectations and how soon can they join"

    run_agent(job_desc, analysis, bs_pr)