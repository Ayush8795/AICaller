
STT_SERVICE_IDS = {
    "en": "ai4bharat/whisper-medium-en--gpu--t4",
    "hi": "bhashini/ai4bharat/conformer-multilingual-asr",
    "mr": "bhashini/ai4bharat/conformer-multilingual-asr",
    "gu": "bhashini/ai4bharat/conformer-multilingual-asr",
    "kn": "bhashini/ai4bharat/conformer-multilingual-asr"
}
HEADERS = {
    "Content-Type": "application/json",
    "Referer": "https://anuvaad.bhashini.gov.in/",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }


def get_stt_payload(source_language, service_id, base64_audio):
    stt_payload = {
        "pipelineTasks": [
        {
        "taskType": "asr",
        "config": {
            "language": {
            "sourceLanguage": source_language,
            },
            "serviceId": service_id,
            "audioFormat": "wav",
            "samplingRate": 16000,
            "preProcessors": [],
            "postProcessors": ["tn"]
        }
        }
    ],
        "inputData": {
        "input": [
        {
            "source": ""
        }
        ],
        "audio": [
        {
            "audioContent": base64_audio,
        }
        ]
        }
    }
    return stt_payload
