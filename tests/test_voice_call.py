import threading
from main import run_agent

def test_live_voice():
    print("🚀 Starting Voice Test")
    print("Speak into your mic... Press Ctrl+C to stop.")

    try:
        run_agent()
    except KeyboardInterrupt:
        print("\n🛑 Test stopped")

if __name__ == "__main__":
    test_live_voice()