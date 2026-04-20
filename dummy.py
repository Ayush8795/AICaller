import time
from utils import sarvam_tts as tts
import asyncio
from pydub import AudioSegment
import numpy as np
import sounddevice as sd
import io


statements = ['Hello, My name is Simran from Hiremeclub. I am calling on behalf One Percent Club? Is this the good time to talk?',
              'Oh Great!Could you briefly introduce yourself and your background?',
              'Interesting, What interests you about this role of Talent Accquisition Intern in our company?',
              'That was great talking to you! We will get back to you soon. Have a great day!']

statements_hindi = ['हेलो, मेरा नाम सिमरन है हायरमीक्लब से। मैं वन परसेंट क्लब की ओर से कॉल कर रही हूं? क्या बात करने का यह गुड टाइम है?',
                    'ओह ग्रेट! क्या आप खुद को और अपने बैकग्राउंड को ब्रीफली इंट्रोड्यूस कर सकते हैं?',
                    'इंटरेस्टिंग, इस रोल ऑफ टैलेंट अक्विजिशन इंटर्न में आपकी क्या इंटरेस्ट है हमारी कंपनी में?',
                    'दैट वाज ग्रेट टॉकिंग टू यू! वी विल गेट बैक टू यू सून। हैव अ ग्रेट डे!']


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


async def stream_and_play_tts(text: str, lang_code: str = "hi-IN"):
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


async def _process_statements():
    """Process statements asynchronously."""
    for statement in statements_hindi:
        print(f"[Speaking]... {statement}")
        await stream_and_play_tts(statement)
        print("[Listening]....")
        time.sleep(10) 


print("[Listening]....")
time.sleep(2)
asyncio.run(_process_statements())
