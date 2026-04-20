from  . import payload
import requests
import base64
import os
from dotenv import load_dotenv
# from faster_whisper import WhisperModel
from . import languageDetector as ld
from sarvamai import AsyncSarvamAI
import asyncio

load_dotenv()
STT_API_BASE = os.getenv("STT_API_BASE")

def _convert_audio_to_base64(audio_bytes):
    '''
    input: audio bytes buffer
    output: base64 encoded string
    '''
    base64_audio = base64.b64encode(audio_bytes).decode("utf-8")
    return base64_audio

def _fetch_audio(file_path):
    with open(file_path, "rb") as audio_file:
        audio_content = audio_file.read()
        base64_audio = _convert_audio_to_base64(audio_content) #base64.b64encode(audio_content).decode("utf-8")
    return base64_audio

def _fetch_stt_response(file_path, source_language):
    base64_audio = _fetch_audio(file_path)
    service_id = payload.STT_SERVICE_IDS.get(source_language)
    stt_payload = payload.get_stt_payload(source_language, service_id, base64_audio)
    response = requests.post(STT_API_BASE, json=stt_payload, headers=payload.HEADERS)
    if response.status_code == 200:
        return response.json()
    else:
        # raise Exception(f"STT API request failed with status code {response.status_code}: {response.text}")
        return None

def convert_stt_audio_bytes(audio_bytes, source_language):
    base64_audio = _convert_audio_to_base64(audio_bytes)

    service_id = payload.STT_SERVICE_IDS.get(source_language)
    stt_payload = payload.get_stt_payload(source_language, service_id, base64_audio)

    response = requests.post(STT_API_BASE, json=stt_payload, headers=payload.HEADERS)
    if response.status_code == 200:
        data = response.json()
        return data.get("pipelineResponse", [])[0].get("output",[])[0].get("source", "")
    else:
        return ""


def convert_stt(file_path, source_language):
    stt_response = _fetch_stt_response(file_path, source_language)
    if stt_response:
        return stt_response.get("pipelineResponse", [])[0].get("output",[])[0].get("source", "")
    return ""

def base64_to_mp3(base64_string, output_file):
    if "," in base64_string:
        base64_string = base64_string.split(",")[1]

    audio_bytes = base64.b64decode(base64_string)

    with open(output_file, "wb") as f:
        f.write(audio_bytes)


# def detect_language(file_path):
    # model = WhisperModel("tiny", device="cpu")
    # segments, info = model.transcribe(file_path, beam_size=5)
    # return info.language


def parse_audios(sample_files):
    history_map = []
    for file in sample_files:
        if file.endswith(".mp3") or file.endswith(".wav"):
            print(f"Processing {file}...")
            lang = ld.aggregate_language_detection(os.path.join("audio_samples", file))
            history_map.append({
                "file": file,
                "language": lang['lang'],
                "isDetected": lang['isDetected']
            })
            
            if lang['isDetected']:
                text = convert_stt(os.path.join("audio_samples", file), lang['lang'])
                # print(f"Transcribed Text: {text}")
                with open(f"transcriptions/{file}.txt", "w", encoding="utf-8") as f:
                    f.write(text)
    
    return history_map
            

# text = convert_stt("test_audio_hindi.mp3", "hi")
# print(text)
# lang = detect_language("test_audio_hindi.mp3")
# print(lang)

async def enhanced_transcription(audio_bytes, lang_code = "hi-IN"):
    audio_data = _convert_audio_to_base64(audio_bytes)
    client = AsyncSarvamAI(api_subscription_key = os.getenv("BEDROCK_NOVA_MODEL_ID"))
    async with client.speech_to_text_streaming.connect(
        model = "saaras:v3",
        mode = "transcribe",             
        language_code = lang_code,
        high_vad_sensitivity = True,     
        vad_signals = True               
    ) as ws:
        await ws.transcribe(
            audio = audio_data,
            encoding = "audio/wav",
            sample_rate = 16000
        )
        
        text = ""
        async for message in ws:
            if message.get("type") == "speech_start":
                print("Speech detected")
            elif message.get("type") == "speech_end":
                print("Speech ended")
            elif message.get("type") == "transcript":
                text = message.get('text')
                print(f"Result: {text}")
                break
        return text
