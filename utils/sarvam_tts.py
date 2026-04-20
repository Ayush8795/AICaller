import asyncio
import base64
from sarvamai import AsyncSarvamAI, AudioOutput, EventResponse
import os
from dotenv import load_dotenv

load_dotenv()

SARVAM_API_KEY = os.getenv("SARVAM_API_DEV")

async def tts_stream(text, lang_code="en-IN"):
    client = AsyncSarvamAI(api_subscription_key=SARVAM_API_KEY)
    try:
        async with client.text_to_speech_streaming.connect(
            model="bulbul:v3", send_completion_event=True
        ) as ws:
            await ws.configure(
                target_language_code=lang_code,
                speaker="simran",
            )
            print("Sent configuration")

            await ws.convert(text)
            print("Sent text message")

            await ws.flush()
            print("Flushed buffer")

            chunk_count = 0
            with open("output2.mp3", "wb") as f:
                async for message in ws:
                    if isinstance(message, AudioOutput):
                        chunk_count += 1
                        audio_chunk = base64.b64decode(message.data.audio)
                        f.write(audio_chunk)
                        f.flush()
                        yield {
                            "status": "success",
                            "message": f"Received audio chunk {chunk_count}",
                            "audio_chunk": audio_chunk,
                            "isComplete": False
                        }
                    elif isinstance(message, EventResponse):
                        print(f"Received completion event: {message.data.event_type}")
                        if message.data.event_type == "final":
                            yield {
                                "status": "success",
                                "message": "Audio generation completed.",
                                "audio_chunk": None,
                                "isComplete": True
                            }
                            break

            print(f"All {chunk_count} chunks saved to output.mp3")
            print("Audio generation complete")

    except Exception as e:
        print(f"Error during TTS streaming: {e}")
        # ✅ yield instead of return — async generators cannot return values
        yield {
            "status": "error",
            "message": str(e),
            "audio_file": None,
            "isComplete": True
        }
    # ✅ No return value at the end — bare return (or nothing) is fine